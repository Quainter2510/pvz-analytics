import pandas as pd
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import DATA_PROCESSED, DATA_RAW


def _drop_header_rows(df: pd.DataFrame) -> pd.DataFrame:
    header = df.columns.tolist()
    mask = ~(df.astype(str) == pd.Series(header, index=df.columns)).all(axis=1)
    return df[mask].reset_index(drop=True)


def load_pvz(path: str | Path | None = None) -> pd.DataFrame:
    p = Path(path) if path else DATA_PROCESSED / "2gis_pvz.csv"
    df = pd.read_csv(p, dtype=str)
    df = _drop_header_rows(df)

    for col in ["рейтинг"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["колво_оценок", "колво_комментов"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    return df


def load_comments(path: str | Path | None = None) -> pd.DataFrame:
    p = Path(path) if path else DATA_PROCESSED / "2gis_comments.csv"
    df = pd.read_csv(p, dtype=str)
    df = _drop_header_rows(df)

    df["дата"] = pd.to_datetime(df["дата"], utc=True, errors="coerce")
    df["оценка"] = pd.to_numeric(df["оценка"], errors="coerce")
    df = df.dropna(subset=["дата", "оценка"])

    df["дата_ответа"] = pd.to_datetime(df.get("дата_ответа"), utc=True, errors="coerce")
    return df



def load_objects(path: str | Path | None = None) -> pd.DataFrame:
    p = Path(path) if path else DATA_RAW / "objects.csv"
    return pd.read_csv(p)


def load_merged(pvz_path=None, comments_path=None, min_reviews: int = 0) -> pd.DataFrame:
    pvz = load_pvz(pvz_path)
    comments = load_comments(comments_path)
    df = comments.merge(pvz[["id", "ПВЗ"]], on="id", how="left")

    if min_reviews > 0:
        valid = df["id"].value_counts()
        valid = valid[valid >= min_reviews].index
        df = df[df["id"].isin(valid)]

    return df
