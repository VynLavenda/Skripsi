from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.absa_engine import ASPECT_LABELS  # noqa: E402
from app.services.dataset_service import DATASETS  # noqa: E402
from scripts.annotation_config import DEFAULT_MODELS  # noqa: E402


ASPECTS = tuple(ASPECT_LABELS)
SENTIMENTS = ("positive", "neutral", "negative")
PRESENCE_VALUES = ("yes", "no", "uncertain")
REQUIRED_COLUMNS = {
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
}
ANNOTATION_STATUSES = {"pending", "needs_review", "complete"}


def _normalize(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip().casefold()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _binary_metrics(gold: list[str], predicted: list[str]) -> dict[str, Any]:
    tp = sum(actual == "yes" and guess == "yes" for actual, guess in zip(gold, predicted))
    fp = sum(actual == "no" and guess == "yes" for actual, guess in zip(gold, predicted))
    fn = sum(actual == "yes" and guess == "no" for actual, guess in zip(gold, predicted))
    tn = sum(actual == "no" and guess == "no" for actual, guess in zip(gold, predicted))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    per_class: dict[str, dict[str, float | int]] = {}
    for label in ("no", "yes"):
        class_tp = sum(actual == label and guess == label for actual, guess in zip(gold, predicted))
        class_fp = sum(actual != label and guess == label for actual, guess in zip(gold, predicted))
        class_fn = sum(actual == label and guess != label for actual, guess in zip(gold, predicted))
        support = class_tp + class_fn
        class_precision = class_tp / (class_tp + class_fp) if class_tp + class_fp else 0.0
        class_recall = class_tp / support if support else 0.0
        per_class[label] = {
            "precision": class_precision,
            "recall": class_recall,
            "f1": (
                2 * class_precision * class_recall / (class_precision + class_recall)
                if class_precision + class_recall else 0.0
            ),
            "gold_support": support,
            "predicted_support": class_tp + class_fp,
        }
    return {
        "status": "evaluated",
        "support": len(gold),
        "accuracy": (tp + tn) / len(gold) if gold else 0.0,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        "macro_precision": sum(item["precision"] for item in per_class.values()) / 2,
        "macro_recall": sum(item["recall"] for item in per_class.values()) / 2,
        "macro_f1": sum(item["f1"] for item in per_class.values()) / 2,
        "zero_division": 0,
        "per_class": per_class,
        "confusion_matrix": {
            "labels": ["no", "yes"],
            "rows_gold_columns_predicted": [[tn, fp], [fn, tp]],
        },
        "counts": {"true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn},
    }


def _sentiment_metrics(gold: list[str], predicted: list[str]) -> dict[str, Any] | None:
    if not gold:
        return None
    per_class: dict[str, dict[str, float | int]] = {}
    matrix = [[0 for _ in SENTIMENTS] for _ in SENTIMENTS]
    for actual, guess in zip(gold, predicted):
        matrix[SENTIMENTS.index(actual)][SENTIMENTS.index(guess)] += 1
    for label in SENTIMENTS:
        tp = sum(actual == label and guess == label for actual, guess in zip(gold, predicted))
        fp = sum(actual != label and guess == label for actual, guess in zip(gold, predicted))
        fn = sum(actual == label and guess != label for actual, guess in zip(gold, predicted))
        support = tp + fn
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "gold_support": support,
            "predicted_support": tp + fp,
        }
    return {
        "status": "evaluated",
        "support": len(gold),
        "accuracy": sum(actual == guess for actual, guess in zip(gold, predicted)) / len(gold),
        "macro_precision": sum(item["precision"] for item in per_class.values()) / len(SENTIMENTS),
        "macro_recall": sum(item["recall"] for item in per_class.values()) / len(SENTIMENTS),
        "macro_f1": sum(item["f1"] for item in per_class.values()) / len(SENTIMENTS),
        "zero_division": 0,
        "labels": list(SENTIMENTS),
        "confusion_matrix": {"rows_gold_columns_predicted": matrix},
        "per_class": per_class,
    }


def _validate_source(frame: pd.DataFrame, dataset_id: str, source_path: Path) -> None:
    if not source_path.is_file():
        raise FileNotFoundError(f"Original dataset for source validation is missing: {source_path}")
    config = DATASETS[dataset_id]
    wanted = {
        int(row.source_row_number) - 1: str(row.review_text)
        for row in frame.drop_duplicates("sample_id").itertuples(index=False)
    }
    found: set[int] = set()
    row_offset = 0
    for chunk in pd.read_csv(source_path, usecols=[config.text_column], chunksize=10_000):
        for offset, raw_text in enumerate(chunk[config.text_column]):
            row_number = row_offset + offset
            if row_number in wanted:
                if not isinstance(raw_text, str) or raw_text != wanted[row_number]:
                    raise ValueError(
                        f"Source text mismatch for sample row {row_number + 1}; "
                        "review text must remain unchanged."
                    )
                found.add(row_number)
        row_offset += len(chunk)
    missing = sorted(set(wanted) - found)
    if missing:
        raise ValueError(f"Source row numbers are outside the dataset: {[row + 1 for row in missing[:10]]}.")


def _validate_rows(frame: pd.DataFrame, dataset_id: str) -> tuple[dict[str, list[dict[str, Any]]], Counter[str]]:
    missing_columns = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing_columns:
        raise ValueError(f"Annotation CSV is missing columns: {', '.join(missing_columns)}.")
    if frame.empty:
        raise ValueError("Annotation CSV has no rows.")
    if set(frame["dataset_id"].map(_normalize)) != {dataset_id}:
        raise ValueError(f"Every annotation row must have dataset_id={dataset_id!r}.")

    normalized_rows: list[dict[str, Any]] = []
    seen_units: set[tuple[str, str]] = set()
    for index, row in frame.iterrows():
        item = {
            column: (
                str(row[column])
                if column in {"review_text", "predicted_aspect_context", "gold_aspect_context"}
                else _normalize(row[column])
            )
            for column in REQUIRED_COLUMNS
        }
        item["_line"] = int(index) + 2
        if not item["sample_id"] or not item["review_id"]:
            raise ValueError(f"CSV line {item['_line']}: sample_id and review_id are required.")
        if not item["review_text"]:
            raise ValueError(f"CSV line {item['_line']}: review_text cannot be empty.")
        row_number_text = _normalize(row["source_row_number"])
        if not re.fullmatch(r"[1-9]\d*", row_number_text):
            raise ValueError(f"CSV line {item['_line']}: source_row_number must be a positive integer.")
        item["source_row_number"] = int(row_number_text)
        if item["sample_id"] != f"{dataset_id}-row-{item['source_row_number']}":
            raise ValueError(f"CSV line {item['_line']}: sample_id does not match dataset/source row.")
        if item["predicted_overall_sentiment"] not in SENTIMENTS:
            raise ValueError(f"CSV line {item['_line']}: invalid predicted overall sentiment.")
        if (
            item["prediction_source"] != "sentimind_model_prediction_not_gold"
            or not item["prediction_method"]
            or not item["prediction_model_id"]
        ):
            raise ValueError(
                f"CSV line {item['_line']}: prediction source, method, and model ID are required."
            )
        if item["prediction_model_id"] != DEFAULT_MODELS[dataset_id]:
            raise ValueError(
                f"CSV line {item['_line']}: model {item['prediction_model_id']!r} "
                f"does not match configured {dataset_id.upper()} annotation model "
                f"{DEFAULT_MODELS[dataset_id]!r}."
            )
        aspect = item["predicted_aspect"]
        if aspect not in ASPECTS:
            raise ValueError(f"CSV line {item['_line']}: invalid predicted_aspect {aspect!r}.")
        prediction_presence = item["predicted_aspect_present"]
        if prediction_presence not in {"yes", "no"}:
            raise ValueError(f"CSV line {item['_line']}: predicted_aspect_present must be yes/no.")
        if prediction_presence == "yes":
            if item["predicted_aspect_sentiment"] not in SENTIMENTS:
                raise ValueError(f"CSV line {item['_line']}: predicted aspects require a valid sentiment.")
            if not item["predicted_aspect_context"]:
                raise ValueError(f"CSV line {item['_line']}: predicted aspects require a context.")
        elif item["predicted_aspect_sentiment"] or item["predicted_aspect_context"]:
            raise ValueError(f"CSV line {item['_line']}: absent predictions cannot have sentiment/context.")
        if item["annotation_status"] not in ANNOTATION_STATUSES:
            raise ValueError(f"CSV line {item['_line']}: invalid annotation_status.")

        unit = (item["sample_id"], aspect)
        if unit in seen_units:
            raise ValueError(f"Duplicate sample/aspect unit: {unit}.")
        seen_units.add(unit)
        normalized_rows.append(item)

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in normalized_rows:
        groups[item["sample_id"]].append(item)
    for sample_id, rows in groups.items():
        present_aspects = [row["predicted_aspect"] for row in rows]
        if len(rows) != len(ASPECTS) or set(present_aspects) != set(ASPECTS):
            raise ValueError(f"Sample {sample_id!r} must contain exactly one row for all five aspects.")
        for field in ("dataset_id", "review_id", "source_row_number", "review_text"):
            if len({row[field] for row in rows}) != 1:
                raise ValueError(f"Sample {sample_id!r} has inconsistent {field} values.")
        statuses = {row["annotation_status"] for row in rows}
        if "complete" in statuses and statuses != {"complete"}:
            raise ValueError(f"Sample {sample_id!r} is only partially marked complete.")
        if statuses == {"complete"}:
            annotators = {row["annotator_id"] for row in rows}
            if len(annotators) != 1 or not next(iter(annotators)):
                raise ValueError(f"Sample {sample_id!r} requires one non-empty annotator_id.")
            for row in rows:
                presence = row["gold_aspect_present"]
                if presence not in PRESENCE_VALUES:
                    raise ValueError(
                        f"Completed sample {sample_id!r} needs gold_aspect_present yes/no/uncertain "
                        "for every aspect."
                    )
                sentiment = row["gold_aspect_sentiment"]
                context = row["gold_aspect_context"]
                if presence == "yes":
                    if sentiment not in SENTIMENTS or not context:
                        raise ValueError(
                            f"Gold-present aspect {row['predicted_aspect']!r} in {sample_id!r} "
                            "requires valid gold sentiment and context."
                        )
                    if context.casefold() not in row["review_text"].casefold():
                        raise ValueError(
                            f"Gold context for {row['predicted_aspect']!r} in {sample_id!r} "
                            "must be quoted from review_text."
                        )
                elif sentiment or context:
                    raise ValueError(
                        f"Gold-absent/uncertain aspect {row['predicted_aspect']!r} in "
                        f"{sample_id!r} cannot have sentiment or context."
                    )
    return groups, Counter(
        row["annotation_status"] for row in normalized_rows
    )


def evaluate_annotations(
    path: Path,
    dataset_id: str | None = None,
    source_path: Path | None = None,
) -> dict[str, Any]:
    frame = pd.read_csv(path, keep_default_na=False, dtype=str)
    if dataset_id is None:
        dataset_values = {_normalize(value) for value in frame.get("dataset_id", [])}
        if len(dataset_values) != 1:
            raise ValueError("Annotation CSV must contain exactly one supported dataset_id.")
        dataset_id = next(iter(dataset_values))
    if dataset_id not in DATASETS:
        raise ValueError(f"Unknown dataset: {dataset_id}.")
    groups, status_counts = _validate_rows(frame, dataset_id)
    if source_path is not None:
        _validate_source(frame, dataset_id, source_path)
    complete_groups = {
        sample_id: rows for sample_id, rows in groups.items()
        if all(row["annotation_status"] == "complete" for row in rows)
    }
    if not complete_groups:
        raise ValueError(
            "No fully completed manual annotations found. Complete all five aspect decisions "
            "for a review and identify the annotator; predictions are not gold labels."
        )

    exclusions: Counter[str] = Counter()
    extraction_gold: list[str] = []
    extraction_predicted: list[str] = []
    sentiment_pairs: list[tuple[str, str, str]] = []
    end_to_end: list[tuple[str, str, str]] = []
    per_aspect_rows: dict[str, list[dict[str, str]]] = {aspect: [] for aspect in ASPECTS}
    for sample_id, rows in complete_groups.items():
        for row in rows:
            aspect = row["predicted_aspect"]
            gold_presence = row["gold_aspect_present"]
            if gold_presence == "uncertain":
                exclusions["uncertain_gold_presence_units"] += 1
                continue
            predicted_presence = row["predicted_aspect_present"]
            extraction_gold.append(gold_presence)
            extraction_predicted.append(predicted_presence)
            per_aspect_rows[aspect].append({
                "gold_presence": gold_presence,
                "predicted_presence": predicted_presence,
            })
            if gold_presence == "yes":
                if predicted_presence == "yes":
                    sentiment_pairs.append((
                        aspect,
                        row["gold_aspect_sentiment"],
                        row["predicted_aspect_sentiment"],
                    ))
                end_to_end.append((
                    aspect,
                    row["gold_aspect_sentiment"],
                    row["predicted_aspect_sentiment"] if predicted_presence == "yes" else "",
                ))
            elif predicted_presence == "yes":
                end_to_end.append((aspect, "", row["predicted_aspect_sentiment"]))

    extraction_by_aspect = {
        aspect: _binary_metrics(
            [row["gold_presence"] for row in rows],
            [row["predicted_presence"] for row in rows],
        ) if rows else {"status": "not_evaluated", "reason": "No certain gold presence decisions."}
        for aspect, rows in per_aspect_rows.items()
    }
    extraction_macro = None
    evaluated_extraction = [
        extraction_by_aspect[aspect]
        for aspect in ASPECTS
        if extraction_by_aspect[aspect]["status"] == "evaluated"
    ]
    if extraction_gold:
        macro_aspect_count = len(evaluated_extraction)
        extraction_macro = {
            "precision": sum(item["precision"] for item in evaluated_extraction) / macro_aspect_count,
            "recall": sum(item["recall"] for item in evaluated_extraction) / macro_aspect_count,
            "f1": sum(item["f1"] for item in evaluated_extraction) / macro_aspect_count,
            "aspect_count": macro_aspect_count,
            "expected_aspect_count": len(ASPECTS),
            "zero_division": 0,
        }
    sentiment_by_aspect: dict[str, Any] = {}
    for aspect in ASPECTS:
        pairs = [pair for pair in sentiment_pairs if pair[0] == aspect]
        sentiment_by_aspect[aspect] = _sentiment_metrics(
            [pair[1] for pair in pairs], [pair[2] for pair in pairs]
        ) or {"status": "not_evaluated", "reason": "No gold-present aspect with predicted presence."}

    total_gold_present = sum(
        row["gold_aspect_present"] == "yes"
        for rows in complete_groups.values()
        for row in rows
        if row["gold_aspect_present"] != "uncertain"
    )
    total_predicted_present = sum(bool(predicted) for _, _, predicted in end_to_end)
    exact_matches = sum(
        bool(gold_sentiment) and gold_sentiment == predicted_sentiment
        for _, gold_sentiment, predicted_sentiment in end_to_end
    )
    end_to_end_denominator = total_gold_present + total_predicted_present
    end_to_end_report = {
        "status": "evaluated" if end_to_end_denominator else "not_evaluated",
        "support_gold_present_aspects": total_gold_present,
        "predicted_present_aspects": total_predicted_present,
        "exact_aspect_and_sentiment_matches": exact_matches,
        "precision": exact_matches / total_predicted_present if total_predicted_present else None,
        "recall": exact_matches / total_gold_present if total_gold_present else None,
        "per_aspect": {},
        "definition": (
            "A true positive requires the same aspect to be manually present and the predicted "
            "aspect sentiment to exactly match its gold sentiment; unmatched/incorrect sentiment "
            "counts as a false positive and/or false negative."
        ),
    }
    for aspect in ASPECTS:
        aspect_rows = [item for item in end_to_end if item[0] == aspect]
        gold_count = sum(bool(gold) for _, gold, _ in aspect_rows)
        predicted_count = sum(bool(predicted) for _, _, predicted in aspect_rows)
        matches = sum(bool(gold) and gold == predicted for _, gold, predicted in aspect_rows)
        precision = matches / predicted_count if predicted_count else None
        recall = matches / gold_count if gold_count else None
        end_to_end_report["per_aspect"][aspect] = {
            "support_gold_present_aspects": gold_count,
            "predicted_present_aspects": predicted_count,
            "exact_matches": matches,
            "precision": precision,
            "recall": recall,
            "f1": (
                2 * matches / (predicted_count + gold_count)
                if predicted_count + gold_count else None
            ),
        }
    end_to_end_report["f1"] = (
        2 * exact_matches / end_to_end_denominator if end_to_end_denominator else None
    )
    if not end_to_end_denominator:
        end_to_end_report["reason"] = "No certain gold-present or predicted-present aspects."
    sentiment_all = _sentiment_metrics(
        [pair[1] for pair in sentiment_pairs], [pair[2] for pair in sentiment_pairs]
    )
    return {
        "dataset_id": dataset_id,
        "status": "evaluated",
        "annotation_file": str(path),
        "annotation_sha256": _sha256(path),
        "prediction_configuration": {
            "expected_model_id": DEFAULT_MODELS[dataset_id],
            "model_ids_in_input": sorted(set(frame["prediction_model_id"].map(_normalize))),
            "verified": True,
            "scope": "overall sentiment plus extracted aspect contexts; not a validated ABSA model",
        },
        "source_validation": {
            "status": "passed",
            "source_file": source_path.name,
            "source_sha256": _sha256(source_path),
        } if source_path is not None else {"status": "not_requested"},
        "sample_count": len(groups),
        "complete_sample_count": len(complete_groups),
        "annotation_status_counts": dict(status_counts),
        "excluded_incomplete_samples": len(groups) - len(complete_groups),
        "excluded_uncertain_gold_presence_units": exclusions["uncertain_gold_presence_units"],
        "aspect_extraction": {
            "status": "evaluated" if extraction_gold else "not_evaluated",
            "unit_count": len(extraction_gold),
            "micro": _binary_metrics(extraction_gold, extraction_predicted) if extraction_gold else None,
            "macro_over_five_aspects": extraction_macro,
            "per_aspect": extraction_by_aspect,
        },
        "aspect_sentiment_classification": {
            "status": "evaluated on manually present aspects also predicted present"
            if sentiment_all else "not_evaluated",
            "unit_count": len(sentiment_pairs),
            "micro": sentiment_all,
            "per_aspect": sentiment_by_aspect,
        },
        "end_to_end_aspect_sentiment": end_to_end_report,
        "notes": [
            "Every sample is five aspect decisions: Produk, Harga, Pengiriman, Seller, Kemasan.",
            "Uncertain aspect-presence decisions are excluded from extraction and counted explicitly.",
            "Sentiment classification is conditional on both manual and predicted aspect presence.",
            "Overall sentiment and ratings are never used as aspect-level gold labels.",
            "Macro sentiment metrics average all three fixed classes; zero-denominator class metrics use zero_division=0 and retain support counts.",
            "Sampling is prediction-stratified and does not support population-level prevalence claims.",
        ],
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Strictly evaluate human-completed five-aspect annotations."
    )
    parser.add_argument("--dataset", choices=("d1", "d2", "d3"), required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    source_path = args.source or DATASETS[args.dataset].raw_path
    try:
        result = evaluate_annotations(args.input, args.dataset, source_path)
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        parser.error(str(error))
    output_path = args.output or (
        args.input.parent / "evaluations" / f"{args.dataset}_absa_evaluation.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**result, "report_file": str(output_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
