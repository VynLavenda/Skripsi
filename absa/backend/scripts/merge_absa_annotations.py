from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from scripts.annotation_config import DEFAULT_MODELS


GOLD_COLUMNS = (
    "gold_aspect_present",
    "gold_aspect_sentiment",
    "gold_aspect_context",
    "annotator_id",
    "annotation_status",
    "reviewer_notes",
)
UNIT_COLUMNS = ("dataset_id", "sample_id", "review_id", "source_row_number", "review_text")
ASPECTS = ("produk", "harga", "pengiriman", "seller", "kemasan")
SENTIMENTS = {"positive", "neutral", "negative"}
GOLD_PRESENCE = {"yes", "no", "uncertain"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def merge_annotations(
    prediction_template: Path,
    blind_annotations: Path,
    output_path: Path,
) -> dict[str, object]:
    metadata_path = output_path.with_suffix(".metadata.json")
    if output_path.exists() or metadata_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing annotations: {output_path}")
    predictions = pd.read_csv(prediction_template, keep_default_na=False, dtype=str)
    annotations = pd.read_csv(blind_annotations, keep_default_na=False, dtype=str)
    prediction_required = set(UNIT_COLUMNS) | {
        "predicted_aspect",
        "predicted_overall_sentiment",
        "predicted_aspect_context",
    } | set(GOLD_COLUMNS)
    annotation_required = set(UNIT_COLUMNS) | {"aspect"} | set(GOLD_COLUMNS)
    prediction_required |= {
        "predicted_aspect_present",
        "predicted_aspect_sentiment",
        "prediction_source",
        "prediction_method",
        "prediction_model_id",
    }
    missing_predictions = prediction_required - set(predictions.columns)
    missing_annotations = annotation_required - set(annotations.columns)
    if missing_predictions:
        raise ValueError(f"Prediction template missing columns: {', '.join(sorted(missing_predictions))}.")
    if missing_annotations:
        raise ValueError(f"Blind annotation sheet missing columns: {', '.join(sorted(missing_annotations))}.")
    if predictions.duplicated(["sample_id", "predicted_aspect"]).any():
        raise ValueError("Prediction template contains duplicate sample/aspect units.")
    if annotations.duplicated(["sample_id", "aspect"]).any():
        raise ValueError("Blind annotation sheet contains duplicate sample/aspect units.")
    if annotations.empty:
        raise ValueError("Blind annotation sheet has no rows.")
    if predictions.empty:
        raise ValueError("Prediction template has no rows.")

    dataset_ids = set(predictions["dataset_id"].str.strip())
    if len(dataset_ids) != 1 or set(annotations["dataset_id"].str.strip()) != dataset_ids:
        raise ValueError("Prediction template and annotations must have one matching dataset_id.")
    dataset_id = next(iter(dataset_ids))
    if dataset_id not in {"d1", "d2", "d3"}:
        raise ValueError(f"Unknown dataset_id in annotations: {dataset_id!r}.")

    prediction_units = {
        (row.sample_id, row.predicted_aspect): row
        for row in predictions.itertuples(index=False)
    }
    annotation_units = {
        (row.sample_id, row.aspect): row
        for row in annotations.itertuples(index=False)
    }
    if prediction_units.keys() != annotation_units.keys():
        missing = sorted(prediction_units.keys() - annotation_units.keys())[:5]
        extra = sorted(annotation_units.keys() - prediction_units.keys())[:5]
        raise ValueError(
            f"Sample/aspect units differ between files; missing={missing}, extra={extra}."
        )
    grouped_annotations: dict[str, list[object]] = {}
    for row in annotations.itertuples(index=False):
        grouped_annotations.setdefault(row.sample_id, []).append(row)
    for sample_id, rows in grouped_annotations.items():
        if len(rows) != len(ASPECTS) or {row.aspect for row in rows} != set(ASPECTS):
            raise ValueError(f"Sample {sample_id!r} must contain exactly one row for all five aspects.")
        expected_dataset, expected_row = sample_id.split("-row-", maxsplit=1) if "-row-" in sample_id else ("", "")
        if (
            expected_dataset != dataset_id
            or not re.fullmatch(r"[1-9]\d*", expected_row)
        ):
            raise ValueError(f"Sample ID {sample_id!r} does not match the dataset/source-row format.")
        signatures = {
            (
                row.dataset_id,
                row.review_id,
                row.source_row_number,
                row.review_text,
            )
            for row in rows
        }
        if len(signatures) != 1 or str(rows[0].source_row_number) != expected_row:
            raise ValueError(f"Sample {sample_id!r} has inconsistent review identity/source data.")
        if not rows[0].review_id.strip() or not rows[0].review_text.strip():
            raise ValueError(f"Sample {sample_id!r} requires non-empty review_id and review_text.")
        annotators = {row.annotator_id.strip() for row in rows}
        if len(annotators) != 1 or not next(iter(annotators)):
            raise ValueError(f"Sample {sample_id!r} requires one non-empty annotator_id.")
        for row in rows:
            if row.annotation_status != "complete":
                raise ValueError(
                    f"Sample {sample_id!r} is not complete for all five aspects; "
                    "refusing to merge incomplete human labels."
                )
            if row.gold_aspect_present not in GOLD_PRESENCE:
                raise ValueError(
                    f"Sample {sample_id!r}, aspect {row.aspect!r}: "
                    "gold_aspect_present must be yes/no/uncertain."
                )
            if row.gold_aspect_present == "yes":
                if row.gold_aspect_sentiment not in SENTIMENTS:
                    raise ValueError(
                        f"Sample {sample_id!r}, aspect {row.aspect!r}: "
                        "gold-present aspect requires positive/neutral/negative sentiment."
                    )
                if (
                    not row.gold_aspect_context
                    or row.gold_aspect_context.casefold() not in row.review_text.casefold()
                ):
                    raise ValueError(
                        f"Sample {sample_id!r}, aspect {row.aspect!r}: "
                        "gold context must be a non-empty quote from review_text."
                    )
            elif row.gold_aspect_sentiment or row.gold_aspect_context:
                raise ValueError(
                    f"Sample {sample_id!r}, aspect {row.aspect!r}: "
                    "absent/uncertain gold aspects cannot have sentiment or context."
                )

    for key, prediction in prediction_units.items():
        annotation = annotation_units[key]
        for column in UNIT_COLUMNS:
            if str(getattr(prediction, column)) != str(getattr(annotation, column)):
                raise ValueError(f"Blind annotation changed {column} for unit {key}.")
        if prediction.predicted_aspect_present not in {"yes", "no"}:
            raise ValueError(f"Prediction unit {key} has invalid predicted_aspect_present.")
        if prediction.predicted_aspect_present == "yes":
            if prediction.predicted_aspect_sentiment not in SENTIMENTS:
                raise ValueError(f"Prediction unit {key} has invalid aspect sentiment.")
            if not prediction.predicted_aspect_context:
                raise ValueError(f"Prediction unit {key} lacks predicted aspect context.")
        elif prediction.predicted_aspect_sentiment:
            raise ValueError(f"Absent prediction unit {key} cannot have an aspect sentiment.")
        if prediction.predicted_overall_sentiment not in SENTIMENTS:
            raise ValueError(f"Prediction unit {key} has invalid overall sentiment.")
        if (
            prediction.prediction_source != "sentimind_model_prediction_not_gold"
            or not prediction.prediction_method
            or not prediction.prediction_model_id
        ):
            raise ValueError(f"Prediction unit {key} lacks explicit prediction provenance.")
        if prediction.prediction_model_id != DEFAULT_MODELS[dataset_id]:
            raise ValueError(
                f"Prediction unit {key} uses {prediction.prediction_model_id!r}, but "
                f"{dataset_id.upper()} is configured for {DEFAULT_MODELS[dataset_id]!r}."
            )
        manual_values = (
            "gold_aspect_present",
            "gold_aspect_sentiment",
            "gold_aspect_context",
            "annotator_id",
            "reviewer_notes",
        )
        if (
            any(str(getattr(prediction, column)).strip() for column in manual_values)
            or getattr(prediction, "annotation_status") != "pending"
        ):
            raise ValueError(
                f"Prediction template already contains annotation fields for {key}; "
                "use an untouched template to avoid overwriting human work."
            )

    gold_by_unit = {
        key: {column: getattr(annotation, column) for column in GOLD_COLUMNS}
        for key, annotation in annotation_units.items()
    }
    for index, row in predictions.iterrows():
        key = (row["sample_id"], row["predicted_aspect"])
        for column, value in gold_by_unit[key].items():
            predictions.at[index, column] = value
    output_path.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output_path, index=False, encoding="utf-8-sig")
    metadata = {
        "merged_file": str(output_path),
        "prediction_template": str(prediction_template),
        "blind_annotation_file": str(blind_annotations),
        "sample_aspect_units": len(predictions),
        "dataset_id": dataset_id,
        "prediction_model_id": DEFAULT_MODELS[dataset_id],
        "prediction_template_sha256": _sha256(prediction_template),
        "blind_annotation_sha256": _sha256(blind_annotations),
        "merged_sha256": _sha256(output_path),
        "gold_labels_generated_by_model": False,
        "merged_at": datetime.now(timezone.utc).isoformat(),
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metadata


def main() -> int:
    sys.path.insert(0, str(BACKEND_ROOT))
    parser = argparse.ArgumentParser(
        description="Copy manually entered blind gold fields into a prediction template."
    )
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = merge_annotations(args.predictions, args.annotations, args.output)
    except (FileNotFoundError, FileExistsError, ValueError, pd.errors.ParserError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
