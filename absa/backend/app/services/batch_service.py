from __future__ import annotations

import json
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import PROCESSED_DATA_ROOT
from app.services.absa_engine import analyze_aspects, classify_lexicon
from app.services.dataset_service import DATASET_CHUNK_ROWS, DatasetError, iter_dataset_chunks
from app.services.sentiment_engine import ModelError, sentiment_engine

logger = logging.getLogger(__name__)
RESULT_COLUMNS = (
    "review_id",
    "dataset_id",
    "review_text",
    "overall_sentiment",
    "overall_sentiment_source",
    "source_overall_label",
    "aspect",
    "aspect_context",
    "aspect_sentiment",
    "aspect_method",
    "model_name",
    "rating",
)
REVIEW_COLUMNS = (
    "row",
    "review_id",
    "dataset_id",
    "overall_sentiment",
    "overall_sentiment_source",
    "source_overall_label",
    "rating",
)
_SOURCE_LABELS = {
    "positive": "positive",
    "positif": "positive",
    "neutral": "neutral",
    "netral": "neutral",
    "negative": "negative",
    "negatif": "negative",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_batch(
    dataset_id: str,
    method: str = "lexicon_baseline",
    model_id: str | None = None,
) -> dict[str, Any]:
    if method not in ("lexicon_baseline", "model_based"):
        raise DatasetError("method must be 'lexicon_baseline' or 'model_based'.")
    if method == "model_based" and not model_id:
        raise DatasetError("model_id is required when method is 'model_based'.")

    config, chunks = iter_dataset_chunks(dataset_id)

    model_name = None
    if method == "model_based":
        matching = [
            item for item in sentiment_engine.list_models(config.id)
            if item["id"] == model_id and item["available"]
        ]
        if not matching:
            raise ModelError(f"Model '{model_id}' is unavailable for dataset {config.id.upper()}.")
        model_name = matching[0]["name"]

    output_dir = PROCESSED_DATA_ROOT / config.id
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "aspect_results.csv"
    reviews_path = output_dir / "review_results.csv"
    errors_path = output_dir / "errors.csv"
    summary_path = output_dir / "summary.json"
    metadata_path = output_dir / "run_metadata.json"
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc).isoformat()
    source_hash_before = _sha256(config.raw_path)
    source_size_bytes = config.raw_path.stat().st_size
    result_row_count = 0
    error_count = 0
    processed_reviews = 0
    aspect_covered_reviews = 0
    total_rows = 0
    missing_text_rows = 0
    missing_label_rows = 0
    source_label_distribution: dict[str, int] = {}
    aspect_counts: dict[tuple[str, str], int] = {}
    overall_counts = {"positive": 0, "neutral": 0, "negative": 0}
    label_available = False
    results_header_written = False
    errors_header_written = False
    reviews_header_written = False
    used_ids: set[str] = set()
    with (
        results_path.open("w", encoding="utf-8-sig", newline="") as results_file,
        errors_path.open("w", encoding="utf-8-sig", newline="") as errors_file,
        reviews_path.open("w", encoding="utf-8-sig", newline="") as reviews_file,
    ):
        for chunk in chunks:
            result_rows: list[dict[str, Any]] = []
            review_rows: list[dict[str, Any]] = []
            review_errors: list[dict[str, Any]] = []
            source_id_column = "review_id" if "review_id" in chunk.columns else None
            ratings_present = config.rating_column in chunk.columns
            labels_present = config.label_column in chunk.columns
            label_available = labels_present
            for offset, (_, row) in enumerate(chunk.iterrows()):
                global_row_number = total_rows + offset
                source_label: str | None = None
                unsupported_source_label: str | None = None
                if labels_present and pd.notna(row.get(config.label_column)):
                    raw_label = str(row[config.label_column]).strip().casefold()
                    if raw_label:
                        source_label_distribution[raw_label] = (
                            source_label_distribution.get(raw_label, 0) + 1
                        )
                        source_label = _SOURCE_LABELS.get(raw_label)
                        if source_label is None:
                            unsupported_source_label = raw_label
                    else:
                        missing_label_rows += 1
                elif labels_present:
                    missing_label_rows += 1

                raw_text = row.get(config.text_column)
                if not isinstance(raw_text, str) or not raw_text.strip():
                    missing_text_rows += 1
                    error_count += 1
                    review_errors.append({
                        "row": global_row_number,
                        "review_id": "",
                        "error": (
                            "Empty or missing review text."
                            if unsupported_source_label is None
                            else "Empty or missing review text; "
                            f"unsupported source sentiment label: {unsupported_source_label!r}."
                        ),
                    })
                    continue
                if unsupported_source_label is not None:
                    error_count += 1
                    review_errors.append({
                        "row": global_row_number,
                        "review_id": "",
                        "error": (
                            "Unsupported source sentiment label: "
                            f"{unsupported_source_label!r}."
                        ),
                    })
                    continue

                provided_id = row.get(source_id_column) if source_id_column else None
                review_id = (
                    str(provided_id).strip()
                    if pd.notna(provided_id) and str(provided_id).strip()
                    else ""
                )
                if not review_id or review_id in used_ids:
                    review_id = f"{config.id}-{global_row_number + 1}"
                used_ids.add(review_id)

                try:
                    if method == "model_based":
                        overall_prediction = sentiment_engine.predict(
                            config.id, model_id or "", raw_text
                        )
                        overall_sentiment = overall_prediction["sentiment"]
                        overall_sentiment_source = f"model:{model_id}"
                    else:
                        overall_sentiment = source_label or classify_lexicon(raw_text)
                        overall_sentiment_source = (
                            config.label_column if source_label else "lexicon_baseline"
                        )

                    aspects = analyze_aspects(raw_text)
                    staged_rows: list[dict[str, Any]] = []
                    for aspect in aspects:
                        aspect_sentiment = aspect.label
                        if method == "model_based":
                            aspect_sentiment = sentiment_engine.predict(
                                config.id, model_id or "", aspect.context
                            )["sentiment"]
                        staged_rows.append({
                            "review_id": review_id,
                            "dataset_id": config.id,
                            "review_text": raw_text,
                            "overall_sentiment": overall_sentiment,
                            "overall_sentiment_source": overall_sentiment_source,
                            "source_overall_label": source_label,
                            "aspect": aspect.aspect,
                            "aspect_context": aspect.context,
                            "aspect_sentiment": aspect_sentiment,
                            "aspect_method": method,
                            "model_name": model_name,
                            "rating": row.get(config.rating_column) if ratings_present else None,
                        })
                    result_rows.extend(staged_rows)
                    review_rows.append({
                        "row": global_row_number,
                        "review_id": review_id,
                        "dataset_id": config.id,
                        "overall_sentiment": overall_sentiment,
                        "overall_sentiment_source": overall_sentiment_source,
                        "source_overall_label": source_label,
                        "rating": row.get(config.rating_column) if ratings_present else None,
                    })
                    processed_reviews += 1
                    if aspects:
                        aspect_covered_reviews += 1
                    if overall_sentiment in overall_counts:
                        overall_counts[overall_sentiment] += 1
                    for aspect in staged_rows:
                        key = (aspect["aspect"], aspect["aspect_sentiment"])
                        aspect_counts[key] = aspect_counts.get(key, 0) + 1
                except (ValueError, TypeError, ModelError) as error:
                    logger.exception("Could not process %s row %s", config.id, global_row_number)
                    error_count += 1
                    review_errors.append({
                        "row": global_row_number,
                        "review_id": review_id,
                        "error": str(error),
                    })

            if result_rows:
                pd.DataFrame(result_rows, columns=RESULT_COLUMNS).to_csv(
                    results_file, index=False, header=not results_header_written
                )
                results_header_written = True
                result_row_count += len(result_rows)
            if review_errors:
                pd.DataFrame(
                    review_errors, columns=["row", "review_id", "error"]
                ).to_csv(errors_file, index=False, header=not errors_header_written)
                errors_header_written = True
            if review_rows:
                pd.DataFrame(review_rows, columns=REVIEW_COLUMNS).to_csv(
                    reviews_file, index=False, header=not reviews_header_written
                )
                reviews_header_written = True
            total_rows += len(chunk)

    if not results_header_written:
        pd.DataFrame(columns=RESULT_COLUMNS).to_csv(results_path, index=False)
    if not errors_header_written:
        pd.DataFrame(columns=["row", "review_id", "error"]).to_csv(errors_path, index=False)
    if not reviews_header_written:
        pd.DataFrame(columns=REVIEW_COLUMNS).to_csv(reviews_path, index=False)
    source_hash_after = _sha256(config.raw_path)
    source_unchanged = source_hash_before == source_hash_after
    if not source_unchanged:
        logger.error("Source dataset changed while batch %s was running.", config.id)
    summary = {
        "run_id": run_id,
        "dataset_id": config.id,
        "dataset_name": config.name,
        "method": method,
        "model_id": model_id,
        "model_name": model_name,
        "total_rows": total_rows,
        "processed_reviews": processed_reviews,
        "error_count": error_count,
        "missing_text_rows": missing_text_rows,
        "missing_label_rows": missing_label_rows if label_available else None,
        "label_available": label_available,
        "source_label_distribution": source_label_distribution,
        "aspect_covered_reviews": aspect_covered_reviews,
        "aspect_coverage": (
            aspect_covered_reviews / max(1, processed_reviews)
        ),
        "aspect_mentions": result_row_count,
        "overall_sentiment_source": (
            f"model:{model_id}" if method == "model_based"
            else config.label_column
            if label_available and missing_label_rows == 0
            else f"{config.label_column}+lexicon_baseline"
            if label_available
            else "lexicon_baseline"
        ),
        "overall_sentiment_distribution": overall_counts,
        "aspect_sentiment_distribution": (
            {
                f"{aspect}:{sentiment}": int(count)
                for (aspect, sentiment), count in aspect_counts.items()
            }
            if aspect_counts else {}
        ),
        "output_csv": str(results_path.relative_to(PROCESSED_DATA_ROOT)),
        "review_output_csv": str(reviews_path.relative_to(PROCESSED_DATA_ROOT)),
        "errors_csv": str(errors_path.relative_to(PROCESSED_DATA_ROOT)),
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    metadata = {
        "run_id": run_id,
        "started_at": started_at,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": config.id,
        "source_file": config.raw_path.name,
        "source_size_bytes": source_size_bytes,
        "source_sha256_before": source_hash_before,
        "source_sha256_after": source_hash_after,
        "source_unchanged": source_unchanged,
        "text_column": config.text_column,
        "label_column": config.label_column,
        "label_available": label_available,
        "label_required_by_source_config": config.label_required,
        "chunk_rows": DATASET_CHUNK_ROWS,
        "method": method,
        "model_id": model_id,
        "preprocessing": (
            "Rule-based aspect extraction + lexicon sentiment baseline"
            if method == "lexicon_baseline"
            else "Notebook basic cleaning + saved vectorizer/tokenizer/model; "
            "external slang dictionary not configured"
        ),
        "summary_csv": summary["output_csv"],
        "review_results_csv": summary["review_output_csv"],
        "errors_csv": summary["errors_csv"],
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    logger.info(
        "Batch %s complete: %s/%s processed reviews, %s aspect rows, %s errors",
        config.id,
        summary["processed_reviews"],
        summary["total_rows"],
        summary["aspect_mentions"],
        summary["error_count"],
    )
    return summary
