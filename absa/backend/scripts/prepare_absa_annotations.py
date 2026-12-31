from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import PROCESSED_DATA_ROOT  # noqa: E402
from app.services.absa_engine import ASPECT_LABELS  # noqa: E402
from app.services.dataset_service import DATASETS  # noqa: E402
from app.services.sentiment_engine import ModelError, sentiment_engine  # noqa: E402
from scripts.annotation_config import DEFAULT_MODELS  # noqa: E402


BACKEND_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = BACKEND_ROOT / "data" / "annotations"
ANNOTATION_COLUMNS = (
    "dataset_id",
    "sample_id",
    "review_id",
    "source_row_number",
    "review_text",
    "predicted_overall_sentiment",
    "prediction_source",
    "prediction_method",
    "prediction_model_id",
    "predicted_aspect",
    "predicted_aspect_present",
    "predicted_aspect_sentiment",
    "predicted_aspect_context",
    "gold_aspect_present",
    "gold_aspect_sentiment",
    "gold_aspect_context",
    "annotator_id",
    "annotation_status",
    "reviewer_notes",
)
BLIND_ANNOTATION_COLUMNS = (
    "dataset_id",
    "sample_id",
    "review_id",
    "source_row_number",
    "review_text",
    "aspect",
    "gold_aspect_present",
    "gold_aspect_sentiment",
    "gold_aspect_context",
    "annotator_id",
    "annotation_status",
    "reviewer_notes",
)


def _score(seed: str, dataset_id: str, row_number: int) -> str:
    return hashlib.sha256(f"{seed}|{dataset_id}|{row_number}".encode("utf-8")).hexdigest()


def _select_samples(
    dataset_id: str, limit_per_aspect: int, seed: str
) -> tuple[dict[int, dict[str, Any]], dict[str, int]]:
    output_dir = PROCESSED_DATA_ROOT / dataset_id
    reviews_path = output_dir / "review_results.csv"
    aspects_path = output_dir / "aspect_results.csv"
    if not reviews_path.is_file() or not aspects_path.is_file():
        raise FileNotFoundError(
            f"Processed batch outputs are required for {dataset_id.upper()}: {output_dir}"
        )

    reviews = pd.read_csv(reviews_path, keep_default_na=False)
    aspects = pd.read_csv(aspects_path, keep_default_na=False)
    required_review_columns = {"row", "review_id", "overall_sentiment"}
    required_aspect_columns = {"review_id", "aspect", "aspect_context"}
    if not required_review_columns.issubset(reviews.columns):
        raise ValueError(f"{reviews_path} is missing required review columns.")
    if not required_aspect_columns.issubset(aspects.columns):
        raise ValueError(f"{aspects_path} is missing required aspect columns.")

    review_by_row = {
        int(row.row): {
            "review_id": str(row.review_id),
            "overall_sentiment": str(row.overall_sentiment),
            "aspects": [],
        }
        for row in reviews.itertuples(index=False)
    }
    id_to_row = {item["review_id"]: row for row, item in review_by_row.items()}
    natural_counts = dict.fromkeys(ASPECT_LABELS, 0)
    for row in aspects.itertuples(index=False):
        review_row = id_to_row.get(str(row.review_id))
        aspect = str(row.aspect).strip().casefold()
        if review_row is None or aspect not in ASPECT_LABELS or not str(row.aspect_context).strip():
            continue
        natural_counts[aspect] += 1
        review_by_row[review_row]["aspects"].append(
            {"aspect": aspect, "context": str(row.aspect_context).strip()}
        )

    candidates: dict[int, dict[str, Any]] = {}
    for aspect in ASPECT_LABELS:
        rows = [
            row for row, review in review_by_row.items()
            if any(item["aspect"] == aspect for item in review["aspects"])
        ]
        for row in sorted(rows, key=lambda value: _score(seed, dataset_id, value))[
            :limit_per_aspect
        ]:
            candidates[row] = review_by_row[row]
    no_aspect_rows = [
        row for row, review in review_by_row.items() if not review["aspects"]
    ]
    for row in sorted(
        no_aspect_rows, key=lambda value: _score(f"{seed}|no-aspect", dataset_id, value)
    )[:limit_per_aspect]:
        candidates[row] = review_by_row[row]
    return candidates, natural_counts


def _read_selected_texts(
    dataset_id: str, selected: dict[int, dict[str, Any]]
) -> None:
    config = DATASETS[dataset_id]
    if not config.raw_path.is_file():
        raise FileNotFoundError(f"Dataset {dataset_id.upper()} is missing: {config.raw_path}")
    selected_rows = set(selected)
    row_offset = 0
    for chunk in pd.read_csv(
        config.raw_path, usecols=[config.text_column], chunksize=10_000
    ):
        for offset, raw_text in enumerate(chunk[config.text_column]):
            row_number = row_offset + offset
            if row_number not in selected_rows:
                continue
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise ValueError(
                    f"Selected processed review points to empty source text at row {row_number + 1}."
                )
            selected[row_number]["review_text"] = raw_text
        row_offset += len(chunk)

    missing = [row + 1 for row, review in selected.items() if "review_text" not in review]
    if missing:
        raise ValueError(f"Could not trace sampled rows to source text: {missing[:10]}.")


def _unused_output_path(dataset_id: str) -> Path:
    version = 1
    while True:
        candidate = OUTPUT_ROOT / f"{dataset_id}_absa_eval_v{version}_template.csv"
        blind_candidate = OUTPUT_ROOT / f"{dataset_id}_absa_eval_v{version}_blind_annotation_sheet.csv"
        metadata_candidate = OUTPUT_ROOT / f"{dataset_id}_absa_eval_v{version}_metadata.json"
        if (
            not candidate.exists()
            and not blind_candidate.exists()
            and not metadata_candidate.exists()
        ):
            return candidate
        version += 1


def prepare_annotations(
    dataset_id: str,
    limit_per_aspect: int = 10,
    seed: str = "sentimind-absa-eval-v1",
    model_id: str | None = None,
) -> dict[str, Any]:
    if dataset_id not in DATASETS:
        raise ValueError(f"Unknown dataset: {dataset_id}.")
    if limit_per_aspect < 1:
        raise ValueError("limit_per_aspect must be at least 1.")
    selected, natural_counts = _select_samples(dataset_id, limit_per_aspect, seed)
    if not selected:
        raise ValueError(f"No processed reviews are available to sample for {dataset_id.upper()}.")
    _read_selected_texts(dataset_id, selected)

    selected_model_id = model_id or DEFAULT_MODELS[dataset_id]
    model = next(
        (
            item for item in sentiment_engine.list_models(dataset_id)
            if item["id"] == selected_model_id and item["available"]
        ),
        None,
    )
    if model is None:
        raise ModelError(
            f"Model '{selected_model_id}' is unavailable for dataset {dataset_id.upper()}."
        )

    records: list[dict[str, Any]] = []
    sample_aspect_counts = dict.fromkeys(ASPECT_LABELS, 0)
    for row_number, review in sorted(selected.items()):
        aspect_by_id = {item["aspect"]: item for item in review["aspects"]}
        overall = sentiment_engine.predict(
            dataset_id, selected_model_id, review["review_text"]
        )["sentiment"]
        sample_id = f"{dataset_id}-row-{row_number + 1}"
        for aspect in ASPECT_LABELS:
            predicted = aspect_by_id.get(aspect)
            aspect_sentiment = ""
            aspect_context = ""
            if predicted:
                aspect_context = predicted["context"]
                aspect_sentiment = sentiment_engine.predict(
                    dataset_id, selected_model_id, aspect_context
                )["sentiment"]
                sample_aspect_counts[aspect] += 1
            records.append({
                "dataset_id": dataset_id,
                "sample_id": sample_id,
                "review_id": review["review_id"],
                "source_row_number": row_number + 1,
                "review_text": review["review_text"],
                "predicted_overall_sentiment": overall,
                "prediction_source": "sentimind_model_prediction_not_gold",
                "prediction_method": "general_sentiment_model_for_overall_and_aspect_contexts",
                "prediction_model_id": selected_model_id,
                "predicted_aspect": aspect,
                "predicted_aspect_present": "yes" if predicted else "no",
                "predicted_aspect_sentiment": aspect_sentiment,
                "predicted_aspect_context": aspect_context,
                "gold_aspect_present": "",
                "gold_aspect_sentiment": "",
                "gold_aspect_context": "",
                "annotator_id": "",
                "annotation_status": "pending",
                "reviewer_notes": "",
            })

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    output_path = _unused_output_path(dataset_id)
    blind_path = output_path.with_name(
        output_path.name.replace("_template.csv", "_blind_annotation_sheet.csv")
    )
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=ANNOTATION_COLUMNS)
        writer.writeheader()
        writer.writerows(records)
    with blind_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=BLIND_ANNOTATION_COLUMNS)
        writer.writeheader()
        writer.writerows({
            "dataset_id": row["dataset_id"],
            "sample_id": row["sample_id"],
            "review_id": row["review_id"],
            "source_row_number": row["source_row_number"],
            "review_text": row["review_text"],
            "aspect": row["predicted_aspect"],
            "gold_aspect_present": "",
            "gold_aspect_sentiment": "",
            "gold_aspect_context": "",
            "annotator_id": "",
            "annotation_status": "pending",
            "reviewer_notes": "",
        } for row in records)

    metadata = {
        "dataset_id": dataset_id,
        "source_file": DATASETS[dataset_id].raw_path.name,
        "processed_reviews_file": str(PROCESSED_DATA_ROOT / dataset_id / "review_results.csv"),
        "processed_aspects_file": str(PROCESSED_DATA_ROOT / dataset_id / "aspect_results.csv"),
        "sampling_method": (
            "Deterministic SHA-256 ranking, stratified by rule-predicted aspect, with "
            "an additional no-predicted-aspect sample. Not a representative probability sample."
        ),
        "seed": seed,
        "limit_per_predicted_aspect": limit_per_aspect,
        "selected_review_count": len(selected),
        "annotation_rows": len(records),
        "rows_per_review": len(ASPECT_LABELS),
        "aspect_order": list(ASPECT_LABELS),
        "natural_aspect_prediction_rows": natural_counts,
        "sample_predicted_aspect_review_counts": sample_aspect_counts,
        "model_id": selected_model_id,
        "gold_labels_generated": False,
        "prediction_fields_are_not_gold": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "template_file": output_path.name,
        "blind_annotation_file": blind_path.name,
    }
    metadata_path = output_path.with_name(output_path.stem.replace("_template", "_metadata") + ".json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "template": str(output_path),
        "blind_annotation_path": str(blind_path),
        "metadata": str(metadata_path),
        **metadata,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a reproducible five-aspect manual ABSA evaluation template."
    )
    parser.add_argument("--dataset", choices=("d1", "d2", "d3"), required=True)
    parser.add_argument("--limit-per-aspect", type=int, default=10)
    parser.add_argument("--seed", default="sentimind-absa-eval-v1")
    parser.add_argument("--model")
    args = parser.parse_args()
    result = prepare_annotations(args.dataset, args.limit_per_aspect, args.seed, args.model)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
