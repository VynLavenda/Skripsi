import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from app.services.absa_engine import ASPECT_LABELS
from app.services.dataset_service import DATASETS
from scripts.evaluate_absa_annotations import evaluate_annotations
from scripts.merge_absa_annotations import merge_annotations
from scripts.prepare_absa_annotations import (
    ANNOTATION_COLUMNS,
    BLIND_ANNOTATION_COLUMNS,
    prepare_annotations,
)


ASPECT_CONTEXTS = {
    "produk": "Produk bagus",
    "harga": "Harga mahal",
    "pengiriman": "Pengiriman lambat",
    "seller": "Seller ramah",
    "kemasan": "Kemasan rapi",
}
REVIEW_TEXT = ". ".join(ASPECT_CONTEXTS.values()) + "."


def _annotation_rows(
    *,
    gold_presence: dict[str, str] | None = None,
    predicted_presence: dict[str, str] | None = None,
    gold_sentiments: dict[str, str] | None = None,
    predicted_sentiments: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    gold_presence = gold_presence or dict.fromkeys(ASPECT_LABELS, "yes")
    predicted_presence = predicted_presence or dict.fromkeys(ASPECT_LABELS, "yes")
    gold_sentiments = gold_sentiments or dict.fromkeys(ASPECT_LABELS, "positive")
    predicted_sentiments = predicted_sentiments or gold_sentiments
    rows = []
    for aspect in ASPECT_LABELS:
        predicted = predicted_presence[aspect]
        gold = gold_presence[aspect]
        rows.append({
            "dataset_id": "d2",
            "sample_id": "d2-row-1",
            "review_id": "source-review-1",
            "source_row_number": "1",
            "review_text": REVIEW_TEXT,
            "predicted_overall_sentiment": "positive",
            "prediction_source": "sentimind_model_prediction_not_gold",
            "prediction_method": "general_sentiment_model_for_overall_and_aspect_contexts",
            "prediction_model_id": "logistic_regression",
            "predicted_aspect": aspect,
            "predicted_aspect_present": predicted,
            "predicted_aspect_sentiment": predicted_sentiments[aspect] if predicted == "yes" else "",
            "predicted_aspect_context": ASPECT_CONTEXTS[aspect] if predicted == "yes" else "",
            "gold_aspect_present": gold,
            "gold_aspect_sentiment": gold_sentiments[aspect] if gold == "yes" else "",
            "gold_aspect_context": ASPECT_CONTEXTS[aspect] if gold == "yes" else "",
            "annotator_id": "reviewer-a",
            "annotation_status": "complete",
            "reviewer_notes": "",
        })
    return rows


class AnnotationEvaluationTests(unittest.TestCase):
    def test_generator_creates_five_rows_and_blind_sheet_for_real_source_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "raw.csv"
            pd.DataFrame({
                "review_text": [REVIEW_TEXT, "Pesanan sudah diterima."],
                "sentiment_label": ["positive", "neutral"],
            }).to_csv(source, index=False)
            processed = root / "processed"
            dataset_dir = processed / "d2"
            dataset_dir.mkdir(parents=True)
            pd.DataFrame([
                {"row": 0, "review_id": "r1", "overall_sentiment": "positive"},
                {"row": 1, "review_id": "r2", "overall_sentiment": "neutral"},
            ]).to_csv(dataset_dir / "review_results.csv", index=False)
            pd.DataFrame([
                {
                    "review_id": "r1",
                    "aspect": aspect,
                    "aspect_context": context,
                }
                for aspect, context in ASPECT_CONTEXTS.items()
            ]).to_csv(dataset_dir / "aspect_results.csv", index=False)
            config = replace(DATASETS["d2"], raw_path=source)
            with (
                patch.dict(DATASETS, {"d2": config}),
                patch("scripts.prepare_absa_annotations.PROCESSED_DATA_ROOT", processed),
                patch("scripts.prepare_absa_annotations.OUTPUT_ROOT", root / "annotations"),
                patch(
                    "scripts.prepare_absa_annotations.sentiment_engine.list_models",
                    return_value=[{"id": "logistic_regression", "available": True}],
                ),
                patch(
                    "scripts.prepare_absa_annotations.sentiment_engine.predict",
                    return_value={"sentiment": "positive"},
                ),
            ):
                result = prepare_annotations("d2", limit_per_aspect=1, seed="fixed")
            template = pd.read_csv(result["template"], keep_default_na=False)
            blind = pd.read_csv(result["blind_annotation_path"], keep_default_na=False)

        self.assertEqual(len(template), 10)
        self.assertEqual(template.groupby("sample_id").size().tolist(), [5, 5])
        self.assertEqual(set(template["predicted_aspect"]), set(ASPECT_LABELS))
        self.assertTrue((template["gold_aspect_present"] == "").all())
        self.assertFalse({"predicted_aspect", "predicted_aspect_sentiment"} & set(blind.columns))
        self.assertEqual(len(blind.columns), len(BLIND_ANNOTATION_COLUMNS))
        self.assertEqual(len(template.columns), len(ANNOTATION_COLUMNS))
        self.assertEqual(result["gold_labels_generated"], False)

    def test_metrics_separate_extraction_conditional_sentiment_and_end_to_end(self) -> None:
        rows = _annotation_rows(
            gold_presence={"produk": "yes", "harga": "no", "pengiriman": "yes", "seller": "no", "kemasan": "yes"},
            predicted_presence={"produk": "yes", "harga": "yes", "pengiriman": "no", "seller": "no", "kemasan": "yes"},
            gold_sentiments={"produk": "positive", "harga": "positive", "pengiriman": "negative", "seller": "positive", "kemasan": "neutral"},
            predicted_sentiments={"produk": "negative", "harga": "positive", "pengiriman": "negative", "seller": "positive", "kemasan": "neutral"},
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "annotations.csv"
            pd.DataFrame(rows).to_csv(path, index=False)
            result = evaluate_annotations(path, "d2")

        self.assertEqual(result["complete_sample_count"], 1)
        self.assertEqual(result["aspect_extraction"]["unit_count"], 5)
        self.assertEqual(result["aspect_extraction"]["per_aspect"]["pengiriman"]["recall"], 0.0)
        self.assertEqual(result["aspect_extraction"]["macro_over_five_aspects"]["aspect_count"], 5)
        self.assertEqual(result["aspect_sentiment_classification"]["unit_count"], 2)
        self.assertEqual(
            result["aspect_sentiment_classification"]["micro"]["labels"],
            ["positive", "neutral", "negative"],
        )
        self.assertEqual(result["end_to_end_aspect_sentiment"]["exact_aspect_and_sentiment_matches"], 1)

    def test_multiple_aspects_have_independent_gold_sentiments(self) -> None:
        rows = _annotation_rows(
            gold_sentiments={
                "produk": "positive", "harga": "negative", "pengiriman": "neutral",
                "seller": "positive", "kemasan": "negative",
            }
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "annotations.csv"
            pd.DataFrame(rows).to_csv(path, index=False)
            result = evaluate_annotations(path, "d2")
        self.assertEqual(result["aspect_sentiment_classification"]["micro"]["support"], 5)
        self.assertEqual(result["aspect_sentiment_classification"]["micro"]["accuracy"], 1.0)

    def test_uncertain_presence_is_excluded_and_counted(self) -> None:
        rows = _annotation_rows(
            gold_presence={
                "produk": "uncertain", "harga": "yes", "pengiriman": "no",
                "seller": "no", "kemasan": "no",
            }
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "annotations.csv"
            pd.DataFrame(rows).to_csv(path, index=False)
            result = evaluate_annotations(path, "d2")
        self.assertEqual(result["excluded_uncertain_gold_presence_units"], 1)
        self.assertEqual(result["aspect_extraction"]["unit_count"], 4)

    def test_incomplete_sample_is_excluded_and_no_gold_is_not_evaluated(self) -> None:
        rows = _annotation_rows()
        for row in rows:
            row["annotation_status"] = "pending"
            row["gold_aspect_present"] = ""
            row["gold_aspect_sentiment"] = ""
            row["gold_aspect_context"] = ""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "annotations.csv"
            pd.DataFrame(rows).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "No fully completed manual annotations"):
                evaluate_annotations(path, "d2")

    def test_rejects_partial_duplicate_or_missing_aspect_units(self) -> None:
        cases = []
        partial = _annotation_rows()
        partial[0]["annotation_status"] = "pending"
        cases.append(partial)
        duplicate = _annotation_rows()
        duplicate[-1] = dict(duplicate[0])
        cases.append(duplicate)
        missing_aspect = _annotation_rows()[:-1]
        cases.append(missing_aspect)
        for rows in cases:
            with self.subTest(rows=len(rows), status=rows[0]["annotation_status"]):
                with tempfile.TemporaryDirectory() as temp_dir:
                    path = Path(temp_dir) / "annotations.csv"
                    pd.DataFrame(rows).to_csv(path, index=False)
                    with self.assertRaises(ValueError):
                        evaluate_annotations(path, "d2")

    def test_rejects_invalid_gold_presence_sentiment_and_context(self) -> None:
        invalid_rows = []
        invalid = _annotation_rows()
        invalid[0]["gold_aspect_present"] = "maybe"
        invalid_rows.append(invalid)
        invalid = _annotation_rows()
        invalid[0]["gold_aspect_sentiment"] = "mixed"
        invalid_rows.append(invalid)
        invalid = _annotation_rows()
        invalid[0]["gold_aspect_context"] = ""
        invalid_rows.append(invalid)
        invalid = _annotation_rows()
        invalid[0]["gold_aspect_context"] = "text absent"
        invalid_rows.append(invalid)
        for rows in invalid_rows:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "annotations.csv"
                pd.DataFrame(rows).to_csv(path, index=False)
                with self.assertRaises(ValueError):
                    evaluate_annotations(path, "d2")

    def test_rejects_missing_schema_invalid_predictions_and_incomplete_gold(self) -> None:
        cases = []
        missing_column = pd.DataFrame(_annotation_rows()).drop(columns=["annotator_id"])
        cases.append((missing_column, None))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "predicted_overall_sentiment"] = "mixed"
        cases.append((invalid, "overall"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "predicted_aspect"] = "rating"
        cases.append((invalid, "aspect"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "predicted_aspect_sentiment"] = ""
        cases.append((invalid, "predicted sentiment"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "gold_aspect_present"] = "no"
        cases.append((invalid, "absent"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "annotator_id"] = ""
        cases.append((invalid, "annotator"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid.loc[0, "annotation_status"] = "done"
        cases.append((invalid, "status"))
        invalid = pd.DataFrame(_annotation_rows())
        invalid["review_text"] = ""
        cases.append((invalid, "empty text"))
        for frame, expected in cases:
            with self.subTest(expected=expected):
                with tempfile.TemporaryDirectory() as temp_dir:
                    path = Path(temp_dir) / "annotations.csv"
                    frame.to_csv(path, index=False)
                    with self.assertRaises(ValueError):
                        evaluate_annotations(path, "d2")

    def test_rejects_dataset_and_sample_identity_mismatches(self) -> None:
        invalid_rows = _annotation_rows()
        invalid_rows[0]["dataset_id"] = "d3"
        bad_sample = _annotation_rows()
        bad_sample[0]["sample_id"] = "d2-row-2"
        for rows in (invalid_rows, bad_sample):
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "annotations.csv"
                pd.DataFrame(rows).to_csv(path, index=False)
                with self.assertRaises(ValueError):
                    evaluate_annotations(path, "d2")

    def test_source_row_must_match_original_text(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "raw.csv"
            path = Path(temp_dir) / "annotations.csv"
            pd.DataFrame({"review_text": ["different text"]}).to_csv(source, index=False)
            pd.DataFrame(_annotation_rows()).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "Source text mismatch"):
                evaluate_annotations(path, "d2", source)

    def test_blind_merge_preserves_predictions_and_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            prediction_path = root / "prediction.csv"
            blind_path = root / "blind.csv"
            output_path = root / "merged.csv"
            predictions = pd.DataFrame(_annotation_rows())
            predictions["gold_aspect_present"] = ""
            predictions["gold_aspect_sentiment"] = ""
            predictions["gold_aspect_context"] = ""
            predictions["annotator_id"] = ""
            predictions["annotation_status"] = "pending"
            predictions["reviewer_notes"] = ""
            predictions.to_csv(prediction_path, index=False)
            blind = pd.DataFrame([
                {
                    **{column: row[column] for column in (
                        "dataset_id", "sample_id", "review_id", "source_row_number", "review_text"
                    )},
                    "aspect": row["predicted_aspect"],
                    **{column: row[column] for column in (
                        "gold_aspect_present", "gold_aspect_sentiment", "gold_aspect_context",
                        "annotator_id", "annotation_status", "reviewer_notes",
                    )},
                }
                for row in _annotation_rows()
            ])
            blind.to_csv(blind_path, index=False)
            merge_annotations(prediction_path, blind_path, output_path)
            merged = pd.read_csv(output_path, keep_default_na=False)
            self.assertEqual(merged.loc[0, "predicted_aspect_sentiment"], "positive")
            self.assertEqual(merged.loc[0, "gold_aspect_sentiment"], "positive")
            with self.assertRaises(FileExistsError):
                merge_annotations(prediction_path, blind_path, output_path)

    def test_blind_merge_rejects_incomplete_or_invalid_human_annotations(self) -> None:
        for mutation in (
            "pending",
            "invalid_presence",
            "invalid_sentiment",
            "invalid_aspect",
            "wrong_model",
        ):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                prediction_path = root / "prediction.csv"
                blind_path = root / "blind.csv"
                output_path = root / "merged.csv"
                predictions = pd.DataFrame(_annotation_rows())
                for column in (
                    "gold_aspect_present", "gold_aspect_sentiment", "gold_aspect_context",
                    "annotator_id", "reviewer_notes",
                ):
                    predictions[column] = ""
                predictions["annotation_status"] = "pending"
                predictions.to_csv(prediction_path, index=False)
                blind = pd.DataFrame([
                    {
                        "dataset_id": row["dataset_id"],
                        "sample_id": row["sample_id"],
                        "review_id": row["review_id"],
                        "source_row_number": row["source_row_number"],
                        "review_text": row["review_text"],
                        "aspect": row["predicted_aspect"],
                        "gold_aspect_present": row["gold_aspect_present"],
                        "gold_aspect_sentiment": row["gold_aspect_sentiment"],
                        "gold_aspect_context": row["gold_aspect_context"],
                        "annotator_id": row["annotator_id"],
                        "annotation_status": row["annotation_status"],
                        "reviewer_notes": row["reviewer_notes"],
                    }
                    for row in _annotation_rows()
                ])
                if mutation == "pending":
                    blind.loc[0, "annotation_status"] = "pending"
                elif mutation == "invalid_presence":
                    blind.loc[0, "gold_aspect_present"] = "maybe"
                elif mutation == "invalid_sentiment":
                    blind.loc[0, "gold_aspect_sentiment"] = "mixed"
                elif mutation == "invalid_aspect":
                    blind.loc[0, "aspect"] = "overall"
                else:
                    predictions.loc[0, "prediction_model_id"] = "svm"
                    predictions.to_csv(prediction_path, index=False)
                blind.to_csv(blind_path, index=False)
                with self.assertRaises(ValueError):
                    merge_annotations(prediction_path, blind_path, output_path)
                self.assertFalse(output_path.exists())
                self.assertFalse(output_path.with_suffix(".metadata.json").exists())


if __name__ == "__main__":
    unittest.main()
