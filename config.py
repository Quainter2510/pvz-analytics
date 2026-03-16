from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_RAW = ROOT_DIR / "data" / "raw"
DATA_PROCESSED = ROOT_DIR / "data" / "processed"

WB_ADDRESSES_CSV = DATA_RAW / "wildberries_addresses.csv"
YM_ADDRESSES_TXT = DATA_RAW / "ym_addresses.txt"
OZON_ADDRESSES_CSV = DATA_RAW / "ozon_addresses.csv"
OBJECTS_CSV = DATA_RAW / "objects.csv" 
LINKS_FILE = DATA_RAW / "unique_links.txt"

PVZ_CSV = DATA_PROCESSED / "2gis_pvz.csv"
COMMENTS_CSV = DATA_PROCESSED / "2gis_comments.csv"
LINKS_OUTPUT = DATA_RAW / "links_found.txt"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9",
}

PVZ_FIELDS = [
    "id", "ПВЗ", "Адрес",
    "рейтинг", "колво_оценок", "колво_комментов",
    "открытие", "закрытие",
]

COMMENT_FIELDS = [
    "id", "comment_id",
    "дата", "оценка", "текст_комментария",
    "дата_ответа", "текст_ответа",
]

MARKETPLACE_LABELS = {
    "wb": "Wildberries",
    "ym": "Яндекс Маркет",
    "ozon": "Ozon",
}

SCHEDULE_TARGET_DAY = "Fri"
