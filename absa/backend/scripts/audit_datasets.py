from __future__ import annotations

import csv
import hashlib
import json
import logging
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.dataset_service import DATASETS  # noqa: E402
from app.services.sentiment_engine import preprocess_model_text  # noqa: E402


BACKEND_ROOT = Path(__file__).resolve().parents[1]
AUDIT_ROOT = BACKEND_ROOT / "data" / "audit"
CHUNK_SIZE = 10_000
logger = logging.getLogger("sentimind.dataset_audit")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit_dataset(dataset_id: str) -> dict[str, Any]:
    config = DATASETS[dataset_id]
    if not config.raw_path.is_file():
        raise FileNotFoundError(f"Dataset {dataset_id.upper()} is missing: {config.raw_path}")

    columns = list(pd.read_csv(config.raw_path, nrows=0).columns)
    if config.text_column not in columns:
        raise ValueError(f"{dataset_id.upper()} is missing text column {config.text_column!r}.")
    label_available = config.label_column in columns
    missing: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    ratings: Counter[str] = Counter()
    seen_text: set[str] = set()
    seen_rows: set[int] = set()
    duplicate_text_rows = 0
    exact_duplicate_rows = 0
    total_rows = 0
    missing_text_rows = 0
    empty_after_basic_preprocessing_rows = 0

    for chunk in pd.read_csv(config.raw_path, chunksize=CHUNK_SIZE, dtype="string"):
        total_rows += len(chunk)
        for column in columns:
            missing[column] += int(
                chunk[column].isna().sum()
                + chunk[column].astype("string").str.strip().eq("").sum()
            )
        text_values = chunk[config.text_column]
        missing_text_rows += int(
            text_values.isna().sum()
            + text_values.astype("string").str.strip().eq("").sum()
        )
        empty_after_basic_preprocessing_rows += sum(
            not preprocess_model_text(str(text))
            for text in text_values
            if not pd.isna(text)
        )
        if label_available:
            for label, count in chunk[config.label_column].dropna().astype(str).value_counts().items():
                labels[label.strip()] += int(count)
        if config.rating_column in chunk.columns:
            for rating, count in chunk[config.rating_column].dropna().astype(str).value_counts().items():
                ratings[rating.strip()] += int(count)

        for text in text_values:
            if pd.isna(text) or not str(text).strip():
                continue
            normalized = str(text)
            if normalized in seen_text:
                duplicate_text_rows += 1
            else:
                seen_text.add(normalized)
        row_hashes = pd.util.hash_pandas_object(chunk, index=False)
        for row_hash in row_hashes:
            value = int(row_hash)
            if value in seen_rows:
                exact_duplicate_rows += 1
            else:
                seen_rows.add(value)

    return {
        "dataset_id": config.id,
        "dataset_name": config.name,
        "source_file": config.raw_path.name,
        "source_size_bytes": config.raw_path.stat().st_size,
        "source_sha256": _sha256(config.raw_path),
        "columns": columns,
        "text_column": config.text_column,
        "label_column": config.label_column,
        "label_available": label_available,
        "total_rows": total_rows,
        "missing_values_by_column": dict(missing),
        "missing_text_rows": missing_text_rows,
        "nonempty_text_rows_before_preprocessing": total_rows - missing_text_rows,
        "empty_after_basic_preprocessing_rows": empty_after_basic_preprocessing_rows,
        "nonempty_text_rows_after_basic_preprocessing": (
            total_rows - missing_text_rows - empty_after_basic_preprocessing_rows
        ),
        "missing_label_rows": missing.get(config.label_column) if label_available else None,
        "duplicate_text_rows_excluding_missing": duplicate_text_rows,
        "exact_duplicate_rows": exact_duplicate_rows,
        "label_distribution": dict(labels),
        "rating_distribution": dict(ratings),
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Audit configured SENTIMIND raw CSVs.")
    parser.add_argument("--dataset", choices=("d1", "d2", "d3", "all"), default="all")
    args = parser.parse_args()
    AUDIT_ROOT.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=AUDIT_ROOT / "dataset_audit.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    dataset_ids = tuple(DATASETS) if args.dataset == "all" else (args.dataset,)
    results = []
    for dataset_id in dataset_ids:
        result = audit_dataset(dataset_id)
        results.append(result)
        logger.info(
            "%s rows=%s missing_text=%s duplicate_text=%s exact_duplicate=%s sha256=%s",
            dataset_id,
            result["total_rows"],
            result["missing_text_rows"],
            result["duplicate_text_rows_excluding_missing"],
            result["exact_duplicate_rows"],
            result["source_sha256"],
        )
    output_json = AUDIT_ROOT / "dataset_quality.json"
    output_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    with (AUDIT_ROOT / "dataset_quality.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=(
                "dataset_id",
                "source_file",
                "source_size_bytes",
                "source_sha256",
                "total_rows",
                "missing_text_rows",
                "nonempty_text_rows_before_preprocessing",
                "empty_after_basic_preprocessing_rows",
                "nonempty_text_rows_after_basic_preprocessing",
                "missing_label_rows",
                "duplicate_text_rows_excluding_missing",
                "exact_duplicate_rows",
                "label_available",
                "label_distribution",
                "rating_distribution",
                "columns",
            ),
        )
        writer.writeheader()
        for result in results:
            writer.writerow({
                key: result[key]
                for key in writer.fieldnames
                if key not in ("label_distribution", "rating_distribution", "columns")
            } | {
                "label_distribution": json.dumps(result["label_distribution"], ensure_ascii=False),
                "rating_distribution": json.dumps(result["rating_distribution"], ensure_ascii=False),
                "columns": json.dumps(result["columns"], ensure_ascii=False),
            })
    for result in results:
        print(
            f"{result['dataset_id'].upper()}: rows={result['total_rows']}, "
            f"missing_text={result['missing_text_rows']}, "
            f"duplicate_text={result['duplicate_text_rows_excluding_missing']}, "
            f"exact_duplicate={result['exact_duplicate_rows']}, "
            f"label_available={result['label_available']}"
        )
    print(f"Audit report: {output_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
