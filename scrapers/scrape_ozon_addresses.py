import csv
import time
import logging
import argparse
from pathlib import Path

import requests
from lxml import html

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException



HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}

SPRAVKER_BASE = "https://msk.spravker.ru/chain/ozon-punkty-vydachi-zakazov/"
SPRAVKER_BLOCK_XPATH = (
    '//*[@id="project"]/main/div/div/div/div[1]'
    "/div[2]/div[3]/div/div[1]/div/div"
)

SEARCH_QUERIES_2GIS = [
    "Ozon пункт выдачи заказов",
    "Ozon пункт выдачи товара",
    "OZON пункт выдачи",
]

EXCLUDE_KEYWORDS = ["постамат", "postamat", "склад", "warehouse", "ozon box"]


def _is_pvz(name: str) -> bool:
    low = name.lower()
    return not any(kw in low for kw in EXCLUDE_KEYWORDS)


def scrape_spravker(pages: int = 80, output_path: str | None = None) -> list[tuple[str, str]]:
    all_addresses = []

    for page in range(1, pages + 1):
        url = f"{SPRAVKER_BASE}?page={page}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as exc:
            continue

        tree = html.fromstring(resp.content)
        blocks = tree.xpath(SPRAVKER_BLOCK_XPATH)

        if not blocks:
            break

        page_count = 0
        for block in blocks:
            name_parts = block.xpath(".//div/div/div[1]/h3/a/text()")
            name = name_parts[0].strip() if name_parts else ""

            if not _is_pvz(name):
                continue

            addr_parts = block.xpath(".//div/div/div[1]/span/text()")
            address = addr_parts[0].strip() if addr_parts else ""
            if name or address:
                all_addresses.append((name, address))
                page_count += 1

    if output_path:
        _save_csv(all_addresses, output_path)

    return all_addresses


def scrape_2gis(output_path: str | None = None, max_pages: int = 50) -> list[tuple[str, str]]:
    opts = Options()
    opts.add_argument("--headless")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument(f"user-agent={HEADERS['User-Agent']}")
    driver = webdriver.Chrome(service=Service(), options=opts)

    all_addresses: list[tuple[str, str]] = []
    seen: set[str] = set()


    NEXT_BTN_XPATH = '//div[contains(@class, "_n5hmn7")]//a[contains(text(), "Дальше")]'

    for query in SEARCH_QUERIES_2GIS:
        encoded = query.replace(" ", "%20")
        base_url = f"https://2gis.ru/moscow/search/{encoded}"

        driver.get(base_url)
        time.sleep(3)

        for page_num in range(1, max_pages + 1):
            cards = driver.find_elements(By.XPATH, '//a[contains(@href, "/firm/")]')
            page_found = 0

            for card in cards:
                try:
                    href = card.get_attribute("href") or ""
                    name = card.text.strip()

                    try:
                        parent = card.find_element(By.XPATH, "./ancestor::div[3]")
                        addr_el = parent.find_elements(
                            By.XPATH,
                            './/div[contains(@class, "_er2xx6")]'
                        )
                        address = addr_el[0].text.strip() if addr_el else ""
                    except Exception:
                        address = ""

                    key = f"{name}|{address}".lower()
                    if key in seen or not name:
                        continue

                    if not _is_pvz(name):
                        continue

                    if "ozon" not in name.lower() and "ozon" not in href.lower():
                        continue

                    seen.add(key)
                    all_addresses.append((name, address))
                    page_found += 1

                except Exception:
                    continue

            try:
                next_btn = driver.find_element(By.XPATH, NEXT_BTN_XPATH)
                driver.execute_script("arguments[0].click();", next_btn)
                time.sleep(2)
            except (NoSuchElementException, Exception):
                break

    driver.quit()

    if output_path:
        _save_csv(all_addresses, output_path)

    return all_addresses


def _save_csv(addresses: list[tuple[str, str]], output_path: str):
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Название", "Адрес"])
        for name, addr in addresses:
            writer.writerow([name, addr])


def merge_and_deduplicate(
    *address_lists: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    seen: set[str] = set()
    result: list[tuple[str, str]] = []

    for addresses in address_lists:
        for name, addr in addresses:
            key = addr.strip().lower()
            if key and key not in seen:
                seen.add(key)
                result.append((name, addr))
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Сбор адресов ПВЗ Ozon",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--strategy", "-s",
        choices=["spravker", "2gis", "both"],
        default="spravker"
    )
    parser.add_argument(
        "--output", "-o",
        default="data/raw/ozon_addresses.csv",
        help="Путь выходного CSV",
    )
    parser.add_argument(
        "--pages", "-p",
        type=int,
        default=80
    )
    parser.add_argument(
        "--max-2gis-pages",
        type=int,
        default=50,
        help="Макс. страниц выдачи 2GIS на запрос",
    )
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()

    if args.strategy == "spravker":
        addresses = scrape_spravker(pages=args.pages, output_path=args.output)

    elif args.strategy == "2gis":
        addresses = scrape_2gis(output_path=args.output, max_pages=args.max_2gis_pages)

    elif args.strategy == "both":
        list1 = scrape_spravker(pages=args.pages)

        list2 = scrape_2gis(max_pages=args.max_2gis_pages)

        addresses = merge_and_deduplicate(list1, list2)
        _save_csv(addresses, args.output)


if __name__ == "__main__":
    main()
