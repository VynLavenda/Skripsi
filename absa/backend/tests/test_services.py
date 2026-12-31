import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import numpy as np

from app.services.absa_engine import analyze_aspects
from app.services.batch_service import run_batch
from app.services.dataset_service import DATASETS, DatasetError, read_dataset
from app.services.sentiment_engine import (
    MODEL_REGISTRY,
    ModelError,
    SentimentEngine,
    preprocess_model_text,
)
from app.services.wordcloud_service import get_wordcloud


class ServiceTests(unittest.TestCase):
    def test_unknown_language_does_not_invent_aspects(self) -> None:
        self.assertEqual(analyze_aspects("asdf qwer zxvc"), [])

    def test_model_preprocessing_matches_notebook_cleaning(self) -> None:
        self.assertEqual(
            preprocess_model_text("  PRODUK!!! <b>bagus</b> www.example.com  "),
            "produk bagus",
        )

    def test_model_input_removed_by_preprocessing_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "empty after the saved model preprocessing"):
            SentimentEngine().predict("d2", "logistic_regression", "😊")

    def test_missing_model_artifact_is_rejected_before_prediction(self) -> None:
        definition = MODEL_REGISTRY[("d2", "logistic_regression")]
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_definition = replace(
                definition,
                artifact_paths=(Path(temp_dir) / "missing.pkl",),
            )
            with patch.dict(
                MODEL_REGISTRY,
                {("d2", "logistic_regression"): missing_definition},
            ):
                with self.assertRaisesRegex(ModelError, "Missing model artifact"):
                    SentimentEngine().predict("d2", "logistic_regression", "Produk bagus")

    def test_label_mapping_uses_saved_label_encoder_order(self) -> None:
        class Encoder:
            def inverse_transform(self, values: object) -> list[str]:
                return np.asarray(["negative", "neutral", "positive"])[
                    np.asarray(values, dtype=int)
                ]

        self.assertEqual(SentimentEngine._decode_label(0, Encoder()), "negative")
        self.assertEqual(SentimentEngine._decode_label(2, Encoder()), "positive")
        self.assertEqual(SentimentEngine._decode_label("positif", Encoder()), "positive")

    def test_incompatible_vectorizer_and_model_is_rejected(self) -> None:
        class Vectorizer:
            def transform(self, _: list[str]) -> object:
                return type("Features", (), {"shape": (1, 2)})()

        class Model:
            n_features_in_ = 3

        definition = MODEL_REGISTRY[("d2", "logistic_regression")]
        with self.assertRaisesRegex(ModelError, "expects 3 features"):
            SentimentEngine._validate_model(
                {"model": Model(), "vectorizer": Vectorizer()}, definition
            )

    def test_dataset_schema_mismatch_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "bad.csv"
            pd.DataFrame({"text": ["a"], "label": ["positive"]}).to_csv(csv_path, index=False)
            invalid_config = replace(DATASETS["d2"], raw_path=csv_path)
            with patch.dict(DATASETS, {"d2": invalid_config}):
                with self.assertRaisesRegex(DatasetError, "review_text"):
                    read_dataset("d2")

    def test_duplicate_review_ids_are_kept_as_distinct_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "d1.csv"
            original = pd.DataFrame({
                "review_id": ["same", "same"],
                "reviewContent": ["Produk bagus.", "Produk jelek."],
                "sentiment_label": ["positive", "negative"],
            })
            original.to_csv(source, index=False)
            config = replace(DATASETS["d1"], raw_path=source)
            with patch.dict(DATASETS, {"d1": config}), patch(
                "app.services.batch_service.PROCESSED_DATA_ROOT", root / "processed"
            ):
                summary = run_batch("d1")
                output = pd.read_csv(root / "processed" / "d1" / "aspect_results.csv")
            self.assertEqual(summary["processed_reviews"], 2)
            self.assertEqual(summary["aspect_covered_reviews"], 2)
            self.assertEqual(output["review_id"].nunique(), 2)
            self.assertEqual(len(pd.read_csv(source)), 2)

    def test_d1_batch_without_overall_labels_is_explicit_and_chunked(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "d1.csv"
            pd.DataFrame({
                "reviewContent": [
                    "Produk bagus dan pengiriman cepat.",
                    "Harga mahal, tetapi kemasan rapi.",
                ],
            }).to_csv(source, index=False)
            config = replace(DATASETS["d1"], raw_path=source)
            with patch.dict(DATASETS, {"d1": config}), patch(
                "app.services.dataset_service.DATASET_CHUNK_ROWS", 1
            ), patch(
                "app.services.batch_service.DATASET_CHUNK_ROWS", 1
            ), patch(
                "app.services.batch_service.PROCESSED_DATA_ROOT", root / "processed"
            ):
                summary = run_batch("d1")
                output = pd.read_csv(root / "processed" / "d1" / "aspect_results.csv")
                metadata = pd.read_json(root / "processed" / "d1" / "run_metadata.json", typ="series")

            self.assertEqual(summary["total_rows"], 2)
            self.assertEqual(summary["processed_reviews"], 2)
            self.assertIsNone(summary["missing_label_rows"])
            self.assertEqual(summary["overall_sentiment_source"], "lexicon_baseline")
            self.assertTrue(output["overall_sentiment"].isin({"positive", "neutral", "negative"}).all())
            self.assertTrue(metadata["source_unchanged"])
            self.assertFalse(metadata["label_available"])

    def test_empty_d1_batch_writes_headers_and_no_fake_labels(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "empty.csv"
            pd.DataFrame(columns=["reviewContent"]).to_csv(source, index=False)
            config = replace(DATASETS["d1"], raw_path=source)
            with patch.dict(DATASETS, {"d1": config}), patch(
                "app.services.batch_service.PROCESSED_DATA_ROOT", root / "processed"
            ):
                summary = run_batch("d1")
                output = pd.read_csv(root / "processed" / "d1" / "aspect_results.csv")
            self.assertEqual(summary["total_rows"], 0)
            self.assertIsNone(summary["missing_label_rows"])
            self.assertFalse(summary["label_available"])
            self.assertTrue(output.empty)

    def test_batch_does_not_count_or_write_partial_failed_model_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "d2.csv"
            pd.DataFrame({
                "review_text": ["Produk bagus dan pengiriman cepat."],
                "sentiment_label": ["positive"],
            }).to_csv(source, index=False)
            config = replace(DATASETS["d2"], raw_path=source)
            with patch.dict(DATASETS, {"d2": config}), patch(
                "app.services.batch_service.PROCESSED_DATA_ROOT", root / "processed"
            ), patch(
                "app.services.batch_service.sentiment_engine.list_models",
                return_value=[{"id": "logistic_regression", "available": True, "name": "Logistic Regression"}],
            ), patch(
                "app.services.batch_service.sentiment_engine.predict",
                side_effect=[
                    {"sentiment": "positive", "confidence": 0.9},
                    {"sentiment": "positive", "confidence": 0.9},
                    ModelError("simulated aspect prediction failure"),
                ],
            ):
                summary = run_batch("d2", "model_based", "logistic_regression")
            output = pd.read_csv(root / "processed" / "d2" / "aspect_results.csv")

            self.assertEqual(summary["processed_reviews"], 0)
            self.assertEqual(summary["error_count"], 1)
            self.assertEqual(summary["aspect_mentions"], 0)
            self.assertEqual(summary["overall_sentiment_distribution"]["positive"], 0)
            self.assertTrue(output.empty)

    def test_wordcloud_preserves_negations_and_removes_stopwords(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "d1.csv"
            pd.DataFrame({
                "reviewContent": [
                    "tidak bagus dan pengiriman cepat",
                    "jangan beli lagi karena kualitas kurang",
                    "produk bagus dan aman",
                ],
                "sentiment_label": ["negative", "negative", "positive"],
            }).to_csv(source, index=False)
            config = replace(DATASETS["d1"], raw_path=source)
            with patch.dict(DATASETS, {"d1": config}):
                result = get_wordcloud("d1")

        words = [item["word"] for item in result["overall"]]
        self.assertIn("tidak", words)
        self.assertIn("bagus", words)
        self.assertNotIn("dan", words)
        self.assertNotIn("lagi", words)

    def test_wordcloud_returns_at_most_fifteen_words_in_frequency_order(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "d1.csv"
            reviews = [f"kata{index} kata00" for index in range(20)]
            pd.DataFrame({
                "reviewContent": reviews,
                "sentiment_label": ["positive"] * len(reviews),
            }).to_csv(source, index=False)
            config = replace(DATASETS["d1"], raw_path=source)
            with patch.dict(DATASETS, {"d1": config}):
                result = get_wordcloud("d1", top_n=100)

        for group in ("overall", "positive", "negative", "neutral"):
            self.assertLessEqual(len(result[group]), 15)
            counts = [item["count"] for item in result[group]]
            self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(result["overall"][0], {"word": "kata00", "count": 20})

    def test_wordcloud_combines_all_datasets_without_deduplication(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            d1 = root / "d1.csv"
            d2 = root / "d2.csv"
            d3 = root / "d3.csv"
            pd.DataFrame({
                "reviewContent": ["produk bagus"],
                "sentiment_label": ["positive"],
            }).to_csv(d1, index=False)
            pd.DataFrame({
                "review_text": ["pengiriman cepat dan aman"],
                "sentiment_label": ["positive"],
            }).to_csv(d2, index=False)
            pd.DataFrame({
                "comment": ["harga mahal tidak bagus"],
                "sentiment": ["negative"],
            }).to_csv(d3, index=False)

            with patch.dict(DATASETS, {
                "d1": replace(DATASETS["d1"], raw_path=d1),
                "d2": replace(DATASETS["d2"], raw_path=d2),
                "d3": replace(DATASETS["d3"], raw_path=d3),
            }):
                result = get_wordcloud("all")

        self.assertEqual(result["dataset_id"], "all")
        self.assertEqual(result["total_reviews"], 3)
        self.assertEqual(result["labeled_reviews"], 3)
        self.assertIn("bagus", [item["word"] for item in result["overall"]])
        self.assertIn("pengiriman", [item["word"] for item in result["overall"]])
        self.assertIn("mahal", [item["word"] for item in result["overall"]])


if __name__ == "__main__":
    unittest.main()
