from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import BACKEND_ROOT, PROCESSED_DATA_ROOT, RAW_SOURCE_ROOT


def _configured_path(variable: str, default: Path) -> Path:
    configured = Path(os.getenv(variable, str(default)))
    return configured if configured.is_absolute() else BACKEND_ROOT / configured


@dataclass(frozen=True)
class DatasetConfig:
    id: str
    name: str
    source: str
    text_column: str
    label_column: str
    rating_column: str
    raw_path: Path
    label_required: bool = True


DATASETS = {
    "d1": DatasetConfig(
        id="d1",
        name="Mendeley Data Customer Review Indonesia",
        source="Mendeley Data",
        text_column="reviewContent",
        label_column="sentiment_label",
        rating_column="rating",
        raw_path=_configured_path(
            "SENTIMIND_D1_PATH", RAW_SOURCE_ROOT / "raw d1.csv"
        ),
        label_required=False,
    ),
    "d2": DatasetConfig(
        id="d2",
        name="Tokopedia Product Reviews 2019",
        source="Kaggle",
        text_column="review_text",
        label_column="sentiment_label",
        rating_column="rating",
        raw_path=_configured_path(
            "SENTIMIND_D2_PATH", RAW_SOURCE_ROOT / "raw d2.csv"
        ),
    ),
    "d3": DatasetConfig(
        id="d3",
        name="AIbnuHibban/e-commerce-sentiment-bahasa-indonesia",
        source="Hugging Face",
        text_column="comment",
        label_column="sentiment",
        rating_column="rating",
        raw_path=_configured_path(
            "SENTIMIND_D3_PATH", RAW_SOURCE_ROOT / "raw d3.csv"
        ),
    ),
}
MAX_DATASET_ROWS = 100_000
DATASET_CHUNK_ROWS = 5_000


class DatasetError(ValueError):
    pass


def get_dataset_config(dataset_id: str) -> DatasetConfig:
    try:
        return DATASETS[dataset_id.casefold()]
    except (AttributeError, KeyError) as error:
        raise DatasetError(f"Unknown dataset '{dataset_id}'. Choose d1, d2, or d3.") from error


def read_dataset(dataset_id: str) -> tuple[DatasetConfig, pd.DataFrame]:
    config = get_dataset_config(dataset_id)
    if not config.raw_path.is_file():
        raise DatasetError(
            f"Dataset {config.id.upper()} source CSV is unavailable. Set "
            f"SENTIMIND_{config.id.upper()}_PATH to the source file."
        )
    try:
        frame = pd.read_csv(config.raw_path, nrows=MAX_DATASET_ROWS + 1)
    except (OSError, UnicodeError, pd.errors.ParserError) as error:
        raise DatasetError(f"Could not read dataset {config.id.upper()}: {error}") from error

    required_columns = [config.text_column]
    if config.label_required:
        required_columns.append(config.label_column)
    missing_columns = [column for column in required_columns if column not in frame.columns]
    if missing_columns:
        raise DatasetError(
            f"Dataset {config.id.upper()} is missing required columns: "
            f"{', '.join(missing_columns)}."
        )
    return config, frame


def iter_dataset_chunks(
    dataset_id: str, chunksize: int = DATASET_CHUNK_ROWS
) -> tuple[DatasetConfig, Any]:
    config = get_dataset_config(dataset_id)
    if not config.raw_path.is_file():
        raise DatasetError(
            f"Dataset {config.id.upper()} source CSV is unavailable. Set "
            f"SENTIMIND_{config.id.upper()}_PATH or place its source CSV at "
            f"{config.raw_path}."
        )
    required_columns = [config.text_column]
    if config.label_required:
        required_columns.append(config.label_column)
    try:
        columns = pd.read_csv(config.raw_path, nrows=0).columns
        missing_columns = [column for column in required_columns if column not in columns]
        if missing_columns:
            raise DatasetError(
                f"Dataset {config.id.upper()} is missing required columns: "
                f"{', '.join(missing_columns)}."
            )
        return config, pd.read_csv(config.raw_path, chunksize=chunksize)
    except DatasetError:
        raise
    except (OSError, UnicodeError, pd.errors.ParserError, ValueError) as error:
        raise DatasetError(f"Could not read dataset {config.id.upper()}: {error}") from error


def dataset_status() -> list[dict[str, Any]]:
    statuses: list[dict[str, Any]] = []
    for config in DATASETS.values():
        status: dict[str, Any] = {
            "id": config.id,
            "name": config.name,
            "source": config.source,
            "text_column": config.text_column,
            "label_column": config.label_column,
            "rating_column": config.rating_column,
            "available": config.raw_path.is_file(),
            "label_available": False,
            "total_reviews": None,
            "missing_text_rows": None,
            "missing_label_rows": None,
            "processed": False,
            "processed_reviews": 0,
            "columns": [],
            "note": "Raw dataset not found." if not config.raw_path.is_file() else None,
        }
        if config.raw_path.is_file():
            try:
                columns = pd.read_csv(config.raw_path, nrows=0).columns
                status["columns"] = [str(column) for column in columns]
                status["label_available"] = config.label_column in columns
                required_columns = [config.text_column]
                if config.label_required:
                    required_columns.append(config.label_column)
                missing_columns = [
                    column for column in required_columns if column not in columns
                ]
                if missing_columns:
                    raise ValueError(
                        f"missing required columns: {', '.join(missing_columns)}"
                    )
                status["total_reviews"] = 0
                status["missing_text_rows"] = 0
                status["missing_label_rows"] = None
                for chunk in pd.read_csv(config.raw_path, chunksize=50_000):
                    status["total_reviews"] += len(chunk)
                    status["missing_text_rows"] += int(
                        chunk[config.text_column].isna().sum()
                        + chunk[config.text_column].astype("string").str.strip().eq("").sum()
                    )
                    if status["label_available"]:
                        status["missing_label_rows"] = (
                            (status["missing_label_rows"] or 0)
                            + int(
                                chunk[config.label_column].isna().sum()
                                + chunk[config.label_column]
                                .astype("string")
                                .str.strip()
                                .eq("")
                                .sum()
                            )
                        )
                if not status["label_available"]:
                    status["note"] = (
                        f"Overall label column '{config.label_column}' is absent; "
                        "overall sentiment requires an explicit prediction method."
                    )
            except (OSError, ValueError, pd.errors.ParserError) as error:
                status["note"] = f"Dataset could not be validated: {error}"
                status["available"] = False

        summary_path = PROCESSED_DATA_ROOT / config.id / "summary.json"
        if summary_path.is_file():
            import json

            with summary_path.open(encoding="utf-8") as file:
                summary = json.load(file)
            status["processed"] = True
            status["processed_reviews"] = summary.get("processed_reviews", 0)
            status["processing_summary"] = summary
        statuses.append(status)
    return statuses
