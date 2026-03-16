import re
import json
import csv
import logging
import argparse
from json.decoder import JSONDecodeError

import requests

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import (
    HEADERS, PVZ_FIELDS, COMMENT_FIELDS,
    PVZ_CSV, COMMENTS_CSV, LINKS_FILE,
    MARKETPLACE_LABELS, SCHEDULE_TARGET_DAY,
)

logger = logging.getLogger(__name__)


def extract_address(html: str) -> str | None:
    match = re.search(r'"address_name":"((?:\\"|[^"])+)"', html)
    return match.group(1) if match else None


def extract_review_stats(html: str) -> dict:
    patterns = {
        "general_rating": (r'"general_rating":(\d+\.?\d*)', float),
        "general_review_count": (r'"general_review_count":(\d+)', int),
        "general_review_count_with_stars": (r'"general_review_count_with_stars":(\d+)', int),
    }
    stats = {}
    for key, (pattern, cast) in patterns.items():
        match = re.search(pattern, html)
        stats[key] = cast(match.group(1)) if match else None
    return stats


def extract_schedule(html: str, target_day: str = SCHEDULE_TARGET_DAY) -> dict | None:
    patterns = [
        fr'"{target_day}":\{{"working_hours":\[\{{"from":"(\d{{2}}:\d{{2}})","to":"(\d{{2}}:\d{{2}})"}}\]}}',

        fr'"{target_day}":\{{[^}}]*"working_hours":\[\{{[^}}]*"from":"(\d{{2}}:\d{{2}})",[^}}]*"to":"(\d{{2}}:\d{{2}})"[^}}]*\}}[^}}]*\]}}',
    ]
    for pattern in patterns:
        match = re.search(pattern, html)
        if match:
            return {"open": match.group(1), "close": match.group(2)}
    return None


def extract_reviews_json(html: str) -> str | None:
    start_match = re.search(r'"review":\s*({)', html, re.DOTALL)
    if not start_match:
        return None

    start = start_match.start(1)
    depth = 1
    pos = start + 1

    while depth > 0 and pos < len(html):
        ch = html[pos]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        pos += 1

    return html[start:pos] if depth == 0 else None


def _fix_json(raw: str) -> str:
    s = re.sub(r',\s*([}\]])', r'\1', raw)          # trailing commas
    s = re.sub(r"(?<!\\)'", '"', s)                  # одинарные кавычки
    s = s.replace(r'\\"', '')
    s = s.replace(r"\'", "\\'")
    s = s.replace(r'"code""', r'"code"')
    return s


def _firm_id(url: str) -> str:
    return url.split("firm/")[1].split("/")[0].split("?")[0]


def parse_pvz_stats(url: str, marketplace: str) -> dict | None:
    firm_id = _firm_id(url)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.error("Ошибка %s: %s", url, exc)
        return None

    html = resp.text
    address = extract_address(html)
    schedule = extract_schedule(html)
    stats = extract_review_stats(html)

    return {
        "id": firm_id,
        "ПВЗ": marketplace,
        "Адрес": address,
        "рейтинг": stats["general_rating"],
        "колво_оценок": stats["general_review_count_with_stars"],
        "колво_комментов": stats["general_review_count"],
        "открытие": schedule["open"] if schedule else None,
        "закрытие": schedule["close"] if schedule else None,
    }


def parse_comments(url: str) -> list[dict]:
    firm_id = _firm_id(url)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.error("Ошибка запроса %s: %s", url, exc)
        return []

    raw_json = extract_reviews_json(resp.text)
    if not raw_json:
        logger.warning(url)
        return []
    try:
        data = json.loads(raw_json)
    except JSONDecodeError:
        try:
            data = json.loads(_fix_json(raw_json))
        except JSONDecodeError as exc:
            logger.error("Невалидный JSON %s: %s", firm_id, exc)
            return []

    comments = []
    for comment_id, item in data.items():
        d = item.get("data", {})
        answer = d.get("official_answer") or {}
        comments.append({
            "id": firm_id,
            "comment_id": comment_id,
            "дата": d.get("date_created"),
            "оценка": d.get("rating"),
            "текст_комментария": d.get("text"),
            "дата_ответа": answer.get("date_created"),
            "текст_ответа": answer.get("text"),
        })
    return comments


def run(
    links_path: str,
    marketplace: str,
    pvz_out: str | None = None,
    comments_out: str | None = None,
    skip: int = 0,
    limit: int | None = None,
):
    label = MARKETPLACE_LABELS.get(marketplace, marketplace)
    pvz_path = Path(pvz_out) if pvz_out else PVZ_CSV
    com_path = Path(comments_out) if comments_out else COMMENTS_CSV

    pvz_path.parent.mkdir(parents=True, exist_ok=True)
    com_path.parent.mkdir(parents=True, exist_ok=True)

    with open(links_path, encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip().startswith("http")]

    total = len(urls)
    urls = urls[skip:]
    if limit:
        urls = urls[:limit]

    logger.info(
        "Старт: маркетплейс=%s, ссылок=%d (skip=%d, limit=%s)",
        label, len(urls), skip, limit,
    )

    mode = "a" if skip > 0 else "w"
    with (
        open(pvz_path, mode, encoding="utf-8", newline="") as pvz_f,
        open(com_path, mode, encoding="utf-8", newline="") as com_f,
    ):
        pvz_writer = csv.DictWriter(pvz_f, fieldnames=PVZ_FIELDS)
        com_writer = csv.DictWriter(com_f, fieldnames=COMMENT_FIELDS)

        if mode == "w":
            pvz_writer.writeheader()
            com_writer.writeheader()

        for i, url in enumerate(urls, start=skip + 1):
            try:
                logger.info("[%d/%d] %s", i, total, url)

                stats = parse_pvz_stats(url, label)
                if stats:
                    pvz_writer.writerow(stats)

                comments = parse_comments(url)
                for c in comments:
                    com_writer.writerow(c)

                pvz_f.flush()
                com_f.flush()

            except Exception as exc:
                logger.exception("Ошибка при обработке %s: %s", url, exc)

    logger.info("Готово. ПВЗ → %s, комментарии → %s", pvz_path, com_path)


def main():
    parser = argparse.ArgumentParser(description="Парсер отзывов 2GIS для ПВЗ")
    parser.add_argument(
        "--marketplace", "-m",
        required=True,
        help="Маркетплейс: wb, ym, ozon или произвольная метка",
    )
    parser.add_argument(
        "--links", "-l",
        default=str(LINKS_FILE),
        help="Путь к файлу со ссылками",
    )
    parser.add_argument("--pvz-out", help="Путь выходного CSV для ПВЗ")
    parser.add_argument("--comments-out", help="Путь выходного CSV для комментариев")
    parser.add_argument("--skip", type=int, default=0, help="Пропустить N первых ссылок")
    parser.add_argument("--limit", type=int, default=None, help="Обработать не более N ссылок")
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    run(
        links_path=args.links,
        marketplace=args.marketplace,
        pvz_out=args.pvz_out,
        comments_out=args.comments_out,
        skip=args.skip,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
