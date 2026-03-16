import re
import argparse
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analysis.data_loader import load_pvz, load_comments


STOPWORDS = {
    "и", "в", "на", "не", "с", "по", "что", "а", "но", "к", "из", "за", "у",
    "от", "для", "как", "же", "это", "все", "так", "бы", "то", "вы", "мы", "он",
    "она", "они", "его", "её", "ее", "их", "мой", "меня", "нас", "вам", "вас",
    "себя", "только", "уже", "ещё", "еще", "тут", "там", "очень", "был", "была",
    "было", "были", "нет", "да", "если", "при", "когда", "чем", "или", "ни",
    "нам", "мне", "без", "вот", "до", "раз", "тоже", "даже", "ну", "можно",
    "который", "которая", "которые", "которого", "какие", "есть", "будет",
    "свой", "этот", "эта", "эти", "этого", "этой", "самый", "свои", "своей",
    "пункт", "выдачи", "пункта", "озон", "озона", "пунктом",
}


def _tokenize(text):
    return [w for w in re.findall(r"[а-яёА-ЯЁ]{3,}", text.lower())
            if w not in STOPWORDS and len(w) > 3]


def get_bigrams(texts, top_n=15):
    counter = Counter()
    for t in texts.dropna():
        words = _tokenize(t)
        for i in range(len(words) - 1):
            counter[f"{words[i]} {words[i+1]}"] += 1
    return counter.most_common(top_n)


def rating_summary(pvz):
    rated = pvz.dropna(subset=["рейтинг"])
    return rated.groupby("ПВЗ")["рейтинг"].agg(
        ["mean", "median", "count", "std"]
    ).round(2).reset_index()


def quarterly_dynamics(comments, pvz):
    merged = comments.merge(pvz[["id", "ПВЗ"]], on="id", how="left")
    merged["quarter"] = merged["дата"].dt.to_period("Q").astype(str)
    return (merged.groupby(["quarter", "ПВЗ"])["оценка"]
            .agg(["mean", "count"]).reset_index()
            .rename(columns={"mean": "средняя_оценка", "count": "кол_отзывов"}))


def age_analysis(comments, pvz, min_count=10):
    merged = comments.merge(pvz[["id", "ПВЗ"]], on="id", how="left")
    open_dates = merged.groupby("id")["дата"].min().reset_index().rename(columns={"дата": "open_date"})
    merged = merged.merge(open_dates, on="id")
    merged["month_age"] = ((merged["дата"] - merged["open_date"]).dt.days // 30).astype(int)
    merged = merged[merged["month_age"] >= 0]
    result = merged.groupby("month_age")["оценка"].agg(["mean", "count"]).reset_index()
    return result[result["count"] >= min_count]


def schedule_analysis(pvz):
    rated = pvz.dropna(subset=["рейтинг"])
    open_grp = rated.groupby("открытие").agg(
        mean_rating=("рейтинг", "mean"), count=("рейтинг", "count")
    ).reset_index()
    close_grp = rated.groupby("закрытие").agg(
        mean_rating=("рейтинг", "mean"), count=("рейтинг", "count")
    ).reset_index()
    return {
        "opening": open_grp[open_grp["count"] >= 20].sort_values("открытие"),
        "closing": close_grp[close_grp["count"] >= 20].sort_values("закрытие"),
    }


def response_analysis(comments):
    total = len(comments)
    answered = comments.dropna(subset=["дата_ответа"])
    n_answered = len(answered)
    if n_answered == 0:
        return {"total": total, "answered": 0, "rate": 0}
    answered = answered.copy()
    answered["response_hours"] = (
        (answered["дата_ответа"] - answered["дата"]).dt.total_seconds() / 3600
    )
    valid = answered[answered["response_hours"] >= 0]
    return {
        "total": total, "answered": n_answered, "rate": n_answered / total,
        "median_hours": valid["response_hours"].median(),
        "mean_hours": valid["response_hours"].mean(),
        "within_24h": (valid["response_hours"] < 24).mean(),
        "within_72h": (valid["response_hours"] < 72).mean(),
    }


def text_analysis(comments, top_n=12):
    negative = comments[comments["оценка"] <= 2]["текст_комментария"]
    positive = comments[comments["оценка"] >= 4]["текст_комментария"]
    return {
        "negative_bigrams": get_bigrams(negative, top_n),
        "positive_bigrams": get_bigrams(positive, top_n),
    }


COLORS = {"Ozon": "#005BFF", "WB": "#9B59B6", "YM": "#FF4C00"}
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["figure.dpi"] = 150


def plot_rating_distribution(pvz, output):
    fig, ax = plt.subplots(figsize=(8, 5))
    rated = pvz.dropna(subset=["рейтинг"])
    for mp in ["Ozon", "WB", "YM"]:
        d = rated[rated["ПВЗ"] == mp]["рейтинг"]
        if len(d):
            ax.hist(d, bins=20, alpha=0.6,
                    label=f"{mp} (n={len(d)}, μ={d.mean():.2f})",
                    color=COLORS.get(mp, "gray"))
    ax.set_xlabel("Рейтинг на 2GIS")
    ax.set_ylabel("Количество ПВЗ")
    ax.set_title("Распределение рейтингов ПВЗ по маркетплейсам")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(Path(output) / "rating_distribution.png")
    plt.close()


def plot_score_distribution(comments, output):
    fig, ax = plt.subplots(figsize=(7, 5))
    counts = comments["оценка"].value_counts().sort_index()
    colors = ["#E74C3C", "#E67E22", "#F1C40F", "#2ECC71", "#27AE60"]
    bars = ax.bar(counts.index.astype(int), counts.values, color=colors)
    ax.set_xlabel("Оценка")
    ax.set_ylabel("Количество отзывов")
    ax.set_title("Распределение оценок в отзывах")
    ax.set_xticks([1, 2, 3, 4, 5])
    for bar, cnt in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 50,
                str(cnt), ha="center", fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(Path(output) / "score_distribution.png")
    plt.close()


def plot_quarterly(quarterly, output):
    fig, ax1 = plt.subplots(figsize=(10, 5))
    qt = quarterly[quarterly["кол_отзывов"] >= 10]
    ax1.plot(qt["quarter"], qt["средняя_оценка"], "o-", color="#005BFF", linewidth=2)
    ax1.set_xlabel("Квартал")
    ax1.set_ylabel("Средняя оценка", color="#005BFF")
    ax1.set_ylim(1, 5.5)
    ax2 = ax1.twinx()
    ax2.bar(qt["quarter"], qt["кол_отзывов"], alpha=0.2, color="gray")
    ax2.set_ylabel("Количество отзывов", color="gray")
    ax1.set_title("Динамика оценок по кварталам")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(Path(output) / "quarterly_dynamics.png")
    plt.close()


def plot_text_bigrams(text_data, output):
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    for ax, key, color, title in [
        (axes[0], "negative_bigrams", "#E74C3C", "Топ биграммы: НЕГАТИВ (1-2)"),
        (axes[1], "positive_bigrams", "#2ECC71", "Топ биграммы: ПОЗИТИВ (4-5)"),
    ]:
        bigrams = text_data[key]
        if bigrams:
            labels, vals = zip(*reversed(bigrams))
            ax.barh(labels, vals, color=color, alpha=0.7)
        ax.set_title(title)
        ax.set_xlabel("Частота")
    plt.tight_layout()
    plt.savefig(Path(output) / "text_bigrams.png")
    plt.close()


def plot_schedule(sched, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, key, col_name, color, title in [
        (axes[0], "opening", "открытие", "#3498DB", "Рейтинг по времени открытия"),
        (axes[1], "closing", "закрытие", "#E67E22", "Рейтинг по времени закрытия"),
    ]:
        df = sched[key]
        ax.bar(df[col_name], df["mean_rating"], color=color)
        ax.set_ylabel("Средний рейтинг")
        ax.set_title(title)
        ax.set_ylim(2, 4.5)
        for _, row in df.iterrows():
            ax.text(row[col_name], row["mean_rating"] + 0.05,
                    f"n={int(row['count'])}", ha="center", fontsize=8)
    plt.tight_layout()
    plt.savefig(Path(output) / "schedule_rating.png")
    plt.close()


def main():
    parser = argparse.ArgumentParser(description="Аналитика ПВЗ")
    parser.add_argument("--pvz", required=True)
    parser.add_argument("--comments", required=True)
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    pvz = load_pvz(args.pvz)
    comments = load_comments(args.comments)

    print(rating_summary(pvz).to_string(index=False))

    plot_rating_distribution(pvz, output)
    plot_score_distribution(comments, output)
    qt = quarterly_dynamics(comments, pvz)
    plot_quarterly(qt, output)
    sched = schedule_analysis(pvz)
    plot_schedule(sched, output)
    txt = text_analysis(comments)
    plot_text_bigrams(txt, output)



if __name__ == "__main__":
    main()
