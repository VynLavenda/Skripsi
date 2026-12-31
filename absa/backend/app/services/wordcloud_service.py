from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

import pandas as pd

from app.services.dataset_service import DATASETS, DatasetError, get_dataset_config

STOPWORDS = {
    "ada", "adalah", "adanya", "agar", "aja", "akan", "akankah", "akhir", "akhirnya",
    "aku", "alamat", "ambil", "anda", "andai", "aneh", "apa", "apakah", "apalagi",
    "asap", "bagaimana", "bagi", "bahkan", "baik", "banyak", "baru", "bawah",
    "beberapa", "begitu", "benar", "biasa", "bisa", "buat", "cuma", "dan",
    "dapat", "dari", "dengan", "depan", "di", "dia",
    "diberi", "dibuat", "dihasilkan", "dijual", "dikatakan", "dimana", "disebut",
    "doang", "dua", "dulu", "eh", "emang", "gak", "gimana", "gratis", "gua",
    "hal", "hanya", "hari", "hebat", "hmm", "ia", "itu", "jadi", "jauh",
    "jelas", "juga", "kali", "kami", "kan", "karena", "kata", "kebetulan", "kece",
    "kembali", "kemudian", "kena", "kenapa", "kepada", "ketika", "kita", "kok",
    "lagi", "lain", "lalu", "langsung", "lebih", "luar", "maka", "mana", "masih",
    "mau", "melalui", "memang", "memiliki", "mereka", "mengapa", "mungkin", "mulai",
    "nah", "nanti", "nih", "nomor", "ntar", "oleh", "orang", "padahal", "paling",
    "para", "pasti", "penting", "pernah", "persis", "pula", "pun", "ramai", "rasa",
    "saja", "sambil", "sampai", "sangat", "saya", "sebab", "sebelum", "sebegai",
    "sebuah", "sedang", "sedikit", "seenaknya", "segera", "segitu", "sekali", "sekian",
    "sekitar", "selain", "selalu", "selama", "seluruh", "semakin", "semua", "semuanya",
    "seperti", "sering", "serta", "setiap", "siapa", "sih", "sudah", "supaya",
    "tadi", "taukah", "tepat", "terasa", "terdapat", "terhadap", "terlalu",
    "termasuk", "tentang", "terus", "tiba", "tiga", "tolong", "tuh",
    "tuk", "untuk", "up", "user", "utk", "v", "wajar", "waktu", "yang", "yaitu",
    "ya", "yak", "yakin", "yuk",
}

LABEL_ALIASES = {
    "positive": "positive",
    "positif": "positive",
    "negatif": "negative",
    "negative": "negative",
    "neutral": "neutral",
    "netral": "neutral",
    "pos": "positive",
    "neg": "negative",
    "neut": "neutral",
}


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFKD", str(value)).lower()
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.replace("’", "").replace("'", "")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _canonical_label(value: Any) -> str | None:
    if value is None:
        return None
    label = _normalize_text(value)
    label = re.sub(r"\s+", "", label)
    if not label:
        return None
    label = LABEL_ALIASES.get(label, label)
    if label in {"positive", "neutral", "negative"}:
        return label
    return None


def _tokenize_review(text: Any) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    tokens: list[str] = []
    for token in normalized.split():
        if len(token) <= 1:
            continue
        if token.isdigit():
            continue
        if token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens


MAX_WORDS_PER_GROUP = 15


def _to_word_list(
    counter: Counter[str], limit: int = MAX_WORDS_PER_GROUP
) -> list[dict[str, Any]]:
    limit = min(max(limit, 0), MAX_WORDS_PER_GROUP)
    return [
        {"word": word, "count": count}
        for word, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:limit]
    ]


def _iter_valid_text_and_labels(dataset_id: str) -> tuple[int, int, Counter[str], dict[str, Counter[str]]]:
    dataset_ids = [dataset_id] if dataset_id != "all" else ["d1", "d2", "d3"]
    total_reviews = 0
    labeled_reviews = 0
    overall_counter: Counter[str] = Counter()
    sentiment_counters: dict[str, Counter[str]] = {"positive": Counter(), "negative": Counter(), "neutral": Counter()}

    for target_id in dataset_ids:
        try:
            config = get_dataset_config(target_id)
        except DatasetError:
            continue
        if not config.raw_path.is_file():
            continue

        for chunk in pd.read_csv(config.raw_path, chunksize=20_000):
            text_column = config.text_column
            label_column = config.label_column if config.label_column in chunk.columns else None
            for _, row in chunk.iterrows():
                review_text = row.get(text_column)
                clean_text = _normalize_text(review_text)
                if not clean_text:
                    continue
                tokens = _tokenize_review(review_text)
                if not tokens:
                    continue
                total_reviews += 1
                overall_counter.update(tokens)

                if label_column is None:
                    continue
                sentiment = _canonical_label(row.get(label_column))
                if sentiment is None:
                    continue
                labeled_reviews += 1
                sentiment_counters[sentiment].update(tokens)

    return total_reviews, labeled_reviews, overall_counter, sentiment_counters


def get_wordcloud(dataset_id: str = "all", top_n: int = 80) -> dict[str, Any]:
    normalized_id = (dataset_id or "all").strip().lower()
    if normalized_id not in {"all", *DATASETS.keys()}:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose all, d1, d2, or d3.")

    dataset_name = "Semua Dataset" if normalized_id == "all" else DATASETS[normalized_id].name
    total_reviews, labeled_reviews, overall_counter, sentiment_counters = _iter_valid_text_and_labels(normalized_id)

    note = None
    if normalized_id == "all":
        note = "Gabungan D1, D2, dan D3 tanpa deduplikasi lintas dataset."

    return {
        "dataset_id": normalized_id,
        "dataset_name": dataset_name,
        "dataset_label": "Gabungan D1, D2, dan D3" if normalized_id == "all" else DATASETS[normalized_id].source,
        "total_reviews": total_reviews,
        "labeled_reviews": labeled_reviews,
        "unique_words": len(overall_counter),
        "overall": _to_word_list(overall_counter, top_n),
        "positive": _to_word_list(sentiment_counters["positive"], top_n),
        "negative": _to_word_list(sentiment_counters["negative"], top_n),
        "neutral": _to_word_list(sentiment_counters["neutral"], top_n),
        "label_available": labeled_reviews > 0,
        "note": note,
    }
