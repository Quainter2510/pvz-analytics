import time
import logging
import argparse
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options


def search_links(
    addresses_path: str,
    output_path: str,
    exclude_keywords: list[str] | None = None,
    sleep_sec: float = 1.0,
):

    exclude_keywords = exclude_keywords or []

    with open(addresses_path, encoding="utf-8") as f:
        queries = [
            line.strip() for line in f
            if line.strip()
            and not any(kw.lower() in line.lower() for kw in exclude_keywords)
        ]


    opts = Options()
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    opts.add_argument("--headless")

    driver = webdriver.Chrome(service=Service(), options=opts)
    card_xpath = (
        '//*[@id="root"]/div/div/div[1]/div[1]/div[3]/div[1]/div/div[2]'
        "/div/div/div/div[2]/div[2]/div[1]/div/div/div/div[2]/div/div[1]"
        "/div/div[1]/a"
    )

    found, errors = 0, 0

    with open(output_path, "w", encoding="utf-8") as out:
        for i, query in enumerate(queries, 1):
            encoded = query.replace(" ", "%20")
            url = f"https://2gis.ru/moscow/search/{encoded}"
            try:
                driver.get(url)
                time.sleep(sleep_sec)

                card = driver.find_element(By.XPATH, card_xpath)
                link = card.get_attribute("href").split("?")[0]
                out.write(link + "\n")
                out.flush()
                found += 1

            except Exception as exc:
                errors += 1
                out.write(f"{query}: NOT FOUND\n")
                out.flush()

    driver.quit()


def deduplicate_links(input_path: str, output_path: str):
    with open(input_path, encoding="utf-8") as f:
        unique = sorted({
            line.strip() for line in f
            if line.strip().startswith("http")
        })

    with open(output_path, "w", encoding="utf-8") as f:
        for link in unique:
            f.write(link + "\n")


def main():
    parser = argparse.ArgumentParser(description="Поиск ссылок ПВЗ в 2GIS")
    parser.add_argument("--input", "-i", required=True, help="Файл с адресами / ссылками")
    parser.add_argument("--output", "-o", required=True, help="Файл для результата")
    parser.add_argument(
        "--deduplicate", action="store_true",
        help="Только дедупликация",
    )
    parser.add_argument(
        "--exclude", nargs="*", default=["Постамат"],
        help="Исключить адреса с этими словами",
    )
    parser.add_argument("--sleep", type=float, default=1.0, help="Пауза между запросами")
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.deduplicate:
        deduplicate_links(args.input, args.output)
    else:
        search_links(args.input, args.output, args.exclude, args.sleep)


if __name__ == "__main__":
    main()
