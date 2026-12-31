import unittest
from unittest.mock import patch

import numpy as np

from app.services.analysis_service import _predict_ensemble_many, analyze_review, hard_vote
from app.services.sentiment_engine import ModelError, SentimentEngine


class EnsembleTests(unittest.TestCase):
    def test_hard_vote_selects_unique_majority(self) -> None:
        self.assertEqual(hard_vote(["positive", "positive", "negative"]), "positive")

    def test_hard_vote_returns_none_for_ties_or_no_votes(self) -> None:
        self.assertIsNone(hard_vote(["positive", "negative"]))
        self.assertIsNone(hard_vote([]))

    def test_hard_vote_rejects_incompatible_class(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported sentiment"):
            hard_vote(["positive", "mixed"])

    def test_dataset_votes_have_equal_weight_regardless_of_model_count(self) -> None:
        model_ids = {
            "d1": ("d1a", "d1b", "d1c", "d1d", "d1e"),
            "d2": ("d2a",),
            "d3": ("d3a",),
        }
        predictions = {
            ("d1", model_id): "negative" for model_id in model_ids["d1"]
        }
        predictions.update({
            ("d2", "d2a"): "positive",
            ("d3", "d3a"): "positive",
        })

        def predict(
            dataset: str,
            model: str,
            texts: list[str],
            *,
            include_confidence: bool,
        ) -> list[dict[str, str]]:
            self.assertFalse(include_confidence)
            return [
                {"sentiment": predictions[(dataset, model)]}
                for _ in texts
            ]

        with (
            patch("app.services.analysis_service.MODEL_IDS_BY_DATASET", model_ids),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=predict,
            ),
        ):
            result, votes, count = _predict_ensemble_many(["review"])[0]

        self.assertEqual(votes, {"d1": "negative", "d2": "positive", "d3": "positive"})
        self.assertEqual(result, "positive")
        self.assertEqual(count, 7)

    def test_dataset_without_valid_model_is_omitted(self) -> None:
        model_ids = {"d1": ("broken",), "d2": ("working",), "d3": ("working",)}

        def predict(
            dataset: str,
            _model: str,
            texts: list[str],
            *,
            include_confidence: bool,
        ) -> list[dict[str, str]]:
            self.assertFalse(include_confidence)
            if dataset == "d1":
                raise ModelError("invalid artifact")
            return [
                {"sentiment": "positive" if dataset == "d2" else "negative"}
                for _ in texts
            ]

        with (
            patch("app.services.analysis_service.MODEL_IDS_BY_DATASET", model_ids),
            patch("app.services.analysis_service.sentiment_engine.predict_many", side_effect=predict),
        ):
            result, votes, count = _predict_ensemble_many(["review"])[0]

        self.assertEqual(votes, {"d2": "positive", "d3": "negative"})
        self.assertIsNone(result)
        self.assertEqual(count, 2)

    def test_tied_dataset_abstains_and_cross_dataset_tie_is_undetermined(self) -> None:
        model_ids = {
            "d1": ("p", "n"),
            "d2": ("n",),
            "d3": ("p",),
        }
        predictions = {
            ("d1", "p"): "positive",
            ("d1", "n"): "negative",
            ("d2", "n"): "negative",
            ("d3", "p"): "positive",
        }

        def predict(
            dataset: str,
            model: str,
            texts: list[str],
            *,
            include_confidence: bool,
        ) -> list[dict[str, str]]:
            self.assertFalse(include_confidence)
            return [
                {"sentiment": predictions[(dataset, model)]}
                for _ in texts
            ]

        with (
            patch("app.services.analysis_service.MODEL_IDS_BY_DATASET", model_ids),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=predict,
            ),
        ):
            result, votes, count = _predict_ensemble_many(["review"])[0]

        self.assertEqual(votes, {"d2": "negative", "d3": "positive"})
        self.assertIsNone(result)
        self.assertEqual(count, 4)

    def test_all_model_errors_produce_no_ensemble_votes(self) -> None:
        with (
            patch(
                "app.services.analysis_service.MODEL_IDS_BY_DATASET",
                {"d1": ("broken",), "d2": ("broken",), "d3": ("broken",)},
            ),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=ModelError("load failed"),
            ),
        ):
            result, votes, count = _predict_ensemble_many(["review"])[0]

        self.assertIsNone(result)
        self.assertEqual(votes, {})
        self.assertEqual(count, 0)

    def test_partial_model_failure_does_not_use_lexicon_fallback(self) -> None:
        def predict(
            _dataset: str,
            model: str,
            texts: list[str],
            *,
            include_confidence: bool,
        ) -> list[dict[str, str]]:
            self.assertFalse(include_confidence)
            if model == "broken":
                raise ModelError("load failed")
            return [{"sentiment": "negative"} for _ in texts]

        with (
            patch(
                "app.services.analysis_service.MODEL_IDS_BY_DATASET",
                {"d1": ("broken",), "d2": ("working",), "d3": ()},
            ),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=predict,
            ),
            patch("app.services.analysis_service._lexicon_fallback") as fallback,
        ):
            result = analyze_review("Produk bagus dan pengiriman cepat.")

        self.assertEqual(result["method"], "ensemble")
        self.assertEqual(result["overall_sentiment"], "negative")
        self.assertEqual(
            [aspect["sentiment"] for aspect in result["aspects"]],
            ["negative", "negative"],
        )
        fallback.assert_not_called()

    def test_unsupported_model_class_is_discarded(self) -> None:
        with (
            patch(
                "app.services.analysis_service.MODEL_IDS_BY_DATASET",
                {"d1": ("bad",), "d2": (), "d3": ()},
            ),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                return_value=[{"sentiment": "mixed"}],
            ),
        ):
            result, votes, count = _predict_ensemble_many(["review"])[0]

        self.assertIsNone(result)
        self.assertEqual(votes, {})
        self.assertEqual(count, 0)

    def test_traditional_model_predicts_a_context_batch(self) -> None:
        class Vectorizer:
            transformed_texts: list[str] = []

            def transform(self, texts: list[str]) -> np.ndarray:
                self.transformed_texts = texts
                return np.asarray([[1], [2]])

        class Model:
            def predict(self, features: np.ndarray) -> np.ndarray:
                self.features = features
                return np.asarray([0, 2])

            def predict_proba(self, features: np.ndarray) -> np.ndarray:
                return np.asarray([[0.8, 0.1, 0.1], [0.1, 0.1, 0.8]])

        class Encoder:
            def inverse_transform(self, values: np.ndarray) -> np.ndarray:
                return np.asarray(["negative", "neutral", "positive"])[values]

        vectorizer = Vectorizer()
        predictions = SentimentEngine()._predict_traditional_many(
            {
                "model": Model(),
                "vectorizer": vectorizer,
                "label_encoder": Encoder(),
            },
            ["first context", "second context"],
            False,
            True,
        )

        self.assertEqual(vectorizer.transformed_texts, ["first context", "second context"])
        self.assertEqual(
            [prediction["sentiment"] for prediction in predictions],
            ["negative", "positive"],
        )
        self.assertEqual([prediction["confidence"] for prediction in predictions], [0.8, 0.8])


if __name__ == "__main__":
    unittest.main()
