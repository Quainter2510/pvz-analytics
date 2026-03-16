import logging
import argparse
from pathlib import Path

import requests
from lxml import html

logger = logging.getLogger(__name__)

BASE_URL = "https://msk.spravker.ru/chain/postamaty-iandeks-marketa/"
BLOCK_XPATH = "//*[@id='project']/main/div/div/div/div[1]/div[2]/div[3]/div/div[1]/div/div"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def scrape_ym_addresses(pages: int, output_path: str):
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    total = 0

    with open(out, "w", encoding="utf-8") as f:
        for page in range(1, pages + 1):
            url = f"{BASE_URL}?page={page}"
            try:
                resp = requests.get(url, headers=HEADERS, timeout=15)
                resp.raise_for_status()
            except requests.RequestException as exc:
                continue

            tree = html.fromstring(resp.content)
            blocks = tree.xpath(BLOCK_XPATH)
            print(len(blocks))
            for block in blocks:
                name_parts = block.xpath(".//div/div/div[1]/h3/a/text()")
                name = name_parts[0].strip() if name_parts else ""

                if "постамат" not in name.lower():
                    addr_parts = block.xpath(".//div/div/div[1]/span/text()")
                else:
                    addr_parts = name_parts  
                address = addr_parts[0].strip() if addr_parts else ""

                if name or address:
                    f.write(f"{name} {address}\n")
                    total += 1


def main():
    parser = argparse.ArgumentParser(description="Сбор адресов ПВЗ Яндекс Маркета")
    parser.add_argument("--pages", "-p", type=int, default=26, help="Количество страниц")
    parser.add_argument(
        "--output", "-o",
        default="data/raw/ym_addresses.txt",
        help="Путь выходного файла",
    )
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    scrape_ym_addresses(args.pages, args.output)


if __name__ == "__main__":
    main()
