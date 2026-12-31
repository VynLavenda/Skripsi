from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import PROCESSED_DATA_ROOT  # noqa: E402
from app.services.absa_engine import ASPECT_LABELS  # noqa: E402
from app.services.dataset_service import DATASETS  # noqa: E402


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_batch(dataset_id: str) -> dict[str, Any]:
    config = DATASETS[dataset_id]
    output_dir = PROCESSED_DATA_ROOT / dataset_id
    with (output_dir / "summary.json").open(encoding="utf-8") as file:
        summary = json.load(file)
    with (output_dir / "run_metadata.json").open(encoding="utf-8") as file:
        metadata = json.load(file)

    review_path = output_dir / "review_results.csv"
    aspects_path = output_dir / "aspect_results.csv"
    errors_path = output_dir / "errors.csv"
    reviews = pd.read_csv(review_path, keep_default_na=False)
    aspects = pd.read_csv(aspects_path, keep_default_na=False)
    errors = pd.read_csv(errors_path, keep_default_na=False)
    overall_by_review_id = reviews.set_index("review_id")["overall_sentiment"].to_dict()

    raw_rows = 0
    raw_missing_text = 0
    raw_label_counts: Counter[str] = Counter()
    for chunk in pd.read_csv(config.raw_path, chunksize=10_000):
        raw_rows += len(chunk)
        raw_missing_text += int(
            chunk[config.text_column].isna().sum()
            + chunk[config.text_column].astype("string").str.strip().eq("").sum()
        )
        if config.label_column in chunk.columns:
            raw_label_counts.update(
                label.strip().casefold()
                for label in chunk[config.label_column].dropna().astype(str)
                if label.strip()
            )

    checks = {
        "raw_row_count_matches_summary": raw_rows == summary["total_rows"],
        "raw_missing_text_matches_summary": raw_missing_text == summary["missing_text_rows"],
        "review_csv_rows_match_processed": len(reviews) == summary["processed_reviews"],
        "review_ids_unique": reviews["review_id"].nunique() == len(reviews),
        "aspect_csv_rows_match_summary": len(aspects) == summary["aspect_mentions"],
        "error_csv_rows_match_summary": len(errors) == summary["error_count"],
        "aspect_categories_are_fixed_five": set(aspects["aspect"].dropna()).issubset(ASPECT_LABELS),
        "overall_distribution_matches_review_csv": (
            reviews["overall_sentiment"].value_counts().to_dict()
            == summary["overall_sentiment_distribution"]
        ),
        "aspect_distribution_matches_aspect_csv": (
            {
                f"{aspect}:{sentiment}": int(count)
                for (aspect, sentiment), count in aspects.groupby(
                    ["aspect", "aspect_sentiment"], dropna=False
                ).size().items()
            }
            == summary["aspect_sentiment_distribution"]
        ),
        "aspect_overall_values_match_review_csv": all(
            row.review_id in overall_by_review_id
            and row.overall_sentiment == overall_by_review_id[row.review_id]
            for row in aspects.itertuples()
        ),
        "source_hash_matches_before_and_after": (
            metadata["source_sha256_before"]
            == metadata["source_sha256_after"]
            == _sha256(config.raw_path)
            and metadata["source_unchanged"] is True
        ),
    }
    if config.label_column in pd.read_csv(config.raw_path, nrows=0).columns:
        checks["source_label_distribution_matches_csv"] = (
            dict(raw_label_counts) == summary["source_label_distribution"]
        )
        checks["source_label_column_is_preserved_separately"] = (
            summary["overall_sentiment_source"]
            in (config.label_column, f"{config.label_column}+lexicon_baseline")
            and all(
                row.overall_sentiment == row.source_overall_label
                for row in reviews.itertuples()
                if row.overall_sentiment_source == config.label_column
            )
        )
    else:
        checks["absent_label_is_not_claimed_as_ground_truth"] = (
            summary["label_available"] is False
            and summary["missing_label_rows"] is None
            and summary["overall_sentiment_source"] == "lexicon_baseline"
        )

    report = {
        "dataset_id": dataset_id,
        "checks": checks,
        "passed": all(checks.values()),
        "validated_at": datetime.now(timezone.utc).isoformat(),
    }
    (output_dir / "batch_validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconcile batch outputs against source CSVs.")
    parser.add_argument("--dataset", choices=("d1", "d2", "d3"), required=True)
    args = parser.parse_args()
    report = validate_batch(args.dataset)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
