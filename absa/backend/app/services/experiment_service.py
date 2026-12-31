import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import BACKEND_ROOT, PROCESSED_DATA_ROOT
from app.services.dataset_service import DATASETS, DatasetError, iter_dataset_chunks

EXPERIMENTS_PATH = BACKEND_ROOT / "data" / "experiment_metrics.json"


def get_experiment_metrics() -> list[dict[str, Any]]:
    if not EXPERIMENTS_PATH.is_file():
        return []
    with EXPERIMENTS_PATH.open(encoding="utf-8") as file:
        return json.load(file)


def get_review_examples(dataset_id: str, sentiment: str) -> dict[str, Any]:
    if dataset_id not in DATASETS:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, or d3.")

    normalized_sentiment = (sentiment or "").strip().lower()
    sentiment_label = {
        "positive": "Positif",
        "neutral": "Netral",
        "negative": "Negatif",
    }.get(normalized_sentiment, normalized_sentiment)

    config, chunks = iter_dataset_chunks(dataset_id)
    if config.label_column not in pd.read_csv(config.raw_path, nrows=0).columns:
        return {
            "dataset_id": dataset_id,
            "sentiment": normalized_sentiment,
            "label": sentiment_label,
            "count": 0,
            "reviews": [],
        }

    source_label_map = {
        "positive": "positive",
        "positif": "positive",
        "neutral": "neutral",
        "netral": "neutral",
        "negative": "negative",
        "negatif": "negative",
    }
    matches: list[dict[str, str]] = []
    count = 0
    row_offset = 0
    for frame in chunks:
        for row_index, (raw_text, raw_label) in enumerate(
            zip(frame[config.text_column], frame[config.label_column])
        ):
            if pd.isna(raw_label) or pd.isna(raw_text):
                continue
            source_label = str(raw_label).strip()
            normalized_label = source_label.lower()
            review_text = str(raw_text).strip()
            if (
                source_label_map.get(normalized_label) != normalized_sentiment
                or not review_text
            ):
                continue

            count += 1
            if len(matches) < 3:
                matches.append({
                    "review_id": str(row_offset + row_index + 1),
                    "review_text": review_text,
                    "label": normalized_sentiment,
                    "source_label": source_label,
                })
        row_offset += len(frame)

    return {
        "dataset_id": dataset_id,
        "sentiment": normalized_sentiment,
        "label": sentiment_label,
        "count": count,
        "reviews": matches,
    }


def get_confusion_matrix(dataset_id: str, model_id: str | None = None) -> dict[str, Any]:
    if dataset_id not in DATASETS:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, or d3.")

    predictions_path = PROCESSED_DATA_ROOT / dataset_id / "review_results.csv"
    if not predictions_path.is_file():
        return {
            "available": False,
            "dataset_id": dataset_id,
            "model_name": model_id or "Prediksi tersimpan",
            "labels": ["Negative", "Neutral", "Positive"],
            "matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "message": "Confusion matrix belum tersedia untuk model tersebut.",
        }

    try:
        frame = pd.read_csv(predictions_path)
    except (OSError, ValueError, pd.errors.ParserError):
        return {
            "available": False,
            "dataset_id": dataset_id,
            "model_name": model_id or "Prediksi tersimpan",
            "labels": ["Negative", "Neutral", "Positive"],
            "matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "message": "Confusion matrix belum tersedia untuk model tersebut.",
        }

    required_columns = {"overall_sentiment", "source_overall_label"}
    if not required_columns.issubset(frame.columns):
        return {
            "available": False,
            "dataset_id": dataset_id,
            "model_name": model_id or "Prediksi tersimpan",
            "labels": ["Negative", "Neutral", "Positive"],
            "matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "message": "Confusion matrix belum tersedia untuk model tersebut.",
        }

    if model_id:
        filtered = frame.loc[
            frame["overall_sentiment_source"].fillna("").astype(str).str.contains(
                f"model:{model_id}", case=False, na=False
            )
        ] if "overall_sentiment_source" in frame.columns else frame.iloc[0:0]
        if filtered.empty:
            return {
                "available": False,
                "dataset_id": dataset_id,
                "model_name": model_id,
                "labels": ["Negative", "Neutral", "Positive"],
                "matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
                "message": "Confusion matrix belum tersedia untuk model tersebut.",
            }
        frame = filtered

    labels = ["negative", "neutral", "positive"]
    matrix = [[0 for _ in range(len(labels))] for _ in range(len(labels))]
    actual_values = frame["source_overall_label"].fillna("").astype(str).str.strip().str.lower()
    predicted_values = frame["overall_sentiment"].fillna("").astype(str).str.strip().str.lower()

    for actual_label, predicted_label in zip(actual_values, predicted_values):
        if actual_label not in labels or predicted_label not in labels:
            continue
        actual_index = labels.index(actual_label)
        predicted_index = labels.index(predicted_label)
        matrix[actual_index][predicted_index] += 1

    return {
        "available": True,
        "dataset_id": dataset_id,
        "model_name": model_id or "Prediksi data uji tersimpan",
        "labels": ["Negative", "Neutral", "Positive"],
        "matrix": matrix,
        "total": int(len(frame)),
    }

