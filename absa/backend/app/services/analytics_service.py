import json
from pathlib import Path
from typing import Any
from itertools import combinations

import pandas as pd

from app.core.config import PROCESSED_DATA_ROOT
from app.services.dataset_service import DATASETS, DatasetError


def get_analytics(dataset_id: str) -> dict[str, Any]:
    if dataset_id not in DATASETS:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, or d3.")
    summary_path = PROCESSED_DATA_ROOT / dataset_id / "summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(
            f"No batch analytics are available for {dataset_id.upper()}. "
            "Run the batch pipeline after configuring its raw CSV."
        )
    with summary_path.open(encoding="utf-8") as file:
        summary = json.load(file)
    validation_path = PROCESSED_DATA_ROOT / dataset_id / "batch_validation.json"
    validation_status = "not_available"
    if validation_path.is_file():
        with validation_path.open(encoding="utf-8") as file:
            validation = json.load(file)
        validation_status = "passed" if validation.get("passed") is True else "failed"
    return {
        **summary,
        "batch_status": "completed",
        "validation_status": validation_status,
    }


def get_aspect_results_path(dataset_id: str) -> Path:
    if dataset_id not in DATASETS:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, or d3.")
    return PROCESSED_DATA_ROOT / dataset_id / "aspect_results.csv"


ASPECT_NAMES = ("produk", "harga", "pengiriman", "seller", "kemasan")


def get_aspect_cooccurrences(dataset_id: str) -> dict[str, Any]:
    if dataset_id == "all":
        dataset_ids = tuple(DATASETS)
    elif dataset_id in DATASETS:
        dataset_ids = (dataset_id,)
    else:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, d3, or all.")

    matrices = {
        aspect: {other: 0 for other in ASPECT_NAMES}
        for aspect in ASPECT_NAMES
    }
    pair_counts: dict[tuple[str, str], int] = {}
    review_ids: set[str] = set()
    reviews_with_aspects = 0
    reviews_with_multiple_aspects = 0

    for current_dataset_id in dataset_ids:
        path = get_aspect_results_path(current_dataset_id)
        if not path.is_file():
            continue
        frame = pd.read_csv(path, usecols=["review_id", "aspect"])
        frame["review_id"] = (
            frame["review_id"].fillna("").astype(str).str.strip()
        )
        frame["aspect"] = frame["aspect"].fillna("").astype(str).str.strip().str.lower()
        frame = frame[
            frame["review_id"].ne("")
            & frame["aspect"].isin(ASPECT_NAMES)
        ]

        for raw_review_id, aspect_frame in frame.groupby("review_id", sort=False):
            review_id = f"{current_dataset_id}:{raw_review_id}"
            if review_id in review_ids:
                continue
            review_ids.add(review_id)
            aspects = sorted(set(aspect_frame["aspect"].tolist()))
            if not aspects:
                continue
            reviews_with_aspects += 1
            if len(aspects) >= 2:
                reviews_with_multiple_aspects += 1
            for left, right in combinations(aspects, 2):
                pair = tuple(sorted((left, right)))
                pair_counts[pair] = pair_counts.get(pair, 0) + 1
                matrices[left][right] += 1
                matrices[right][left] += 1

    pairs = [
        {
            "aspects": [left, right],
            "count": count,
            "percentage": (
                round(count / reviews_with_aspects * 100, 2)
                if reviews_with_aspects
                else 0.0
            ),
        }
        for (left, right), count in sorted(
            pair_counts.items(),
            key=lambda item: (-item[1], item[0][0], item[0][1]),
        )
    ]

    return {
        "dataset_id": dataset_id,
        "aspects": list(ASPECT_NAMES),
        "total_reviews_with_aspects": reviews_with_aspects,
        "reviews_with_multiple_aspects": reviews_with_multiple_aspects,
        "denominator": "ulasan dengan minimal satu aspek terdeteksi",
        "matrix": matrices,
        "pairs": pairs,
        "highest_pair": pairs[0] if pairs else None,
        "source": "backend/data/processed/{d1,d2,d3}/aspect_results.csv",
    }
