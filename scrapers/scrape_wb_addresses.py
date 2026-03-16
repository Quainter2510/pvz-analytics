import csv
import time
import logging
import argparse
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import NoSuchElementException

logger = logging.getLogger(__name__)

BASE_URL = "https://punkt-vydachi-wildberries.ru"
ADDRESS_XPATH = (
    "/html/body/div[1]/div/div/main/div[2]/div[1]"
    "/div/div/div/ul/li[1]/span"
)
SHOW_MORE_XPATH = "/html/body/div[1]/div/div/main/div[2]/div[2]/a"
REGION_LINKS_XPATH = "/html/body/div[1]/div/div/main/div[4]/header/div[2]/div/a"


def scrape_wb_addresses(region_slug: str, output_path: str):
    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless")
    driver = webdriver.Chrome(service=Service(), options=opts)

    region_url = f"{BASE_URL}/{region_slug}"
    driver.get(region_url)
    time.sleep(5)

    links = driver.find_elements(By.XPATH, REGION_LINKS_XPATH)
    regions = [(el.text.strip(), el.get_attribute("href")) for el in links]

    all_addresses = []

    for region_name, url in regions:
        driver.get(url)
        time.sleep(3)

        prev_count = -1
        while True:
            elements = driver.find_elements(By.XPATH, ADDRESS_XPATH)
            current_count = len(elements)

            try:
                button = driver.find_element(By.XPATH, SHOW_MORE_XPATH)
                driver.execute_script("arguments[0].click();", button)
                time.sleep(1.5)
            except NoSuchElementException:
                break

            if current_count == prev_count:
                break
            prev_count = current_count

        addresses = [el.text.strip() for el in elements]
        for addr in addresses:
            all_addresses.append((region_name, addr))

    driver.quit()

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["№", "Населённый пункт", "Адрес ПВЗ"])
        for i, (region, addr) in enumerate(all_addresses, 1):
            writer.writerow([i, region, addr])


def main():
    parser = argparse.ArgumentParser(description="Сбор адресов ПВЗ Wildberries")
    parser.add_argument(
        "--region", "-r",
        default="moskva-i-moskovskaya-oblast",
    )
    parser.add_argument(
        "--output", "-o",
        default="data/raw/wildberries_addresses.csv",
        help="Путь выходного CSV",
    )
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    scrape_wb_addresses(args.region, args.output)


if __name__ == "__main__":
    main()
