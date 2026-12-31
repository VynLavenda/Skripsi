import hashlib
import csv
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.dataset_service import DATASETS
from app.services.sentiment_engine import ModelError


client = TestClient(app)


class ApiTests(unittest.TestCase):
    def test_health(self) -> None:
        response = client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_dataset_status_does_not_expose_raw_paths(self) -> None:
        response = client.get("/api/datasets")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all("raw_path" not in dataset for dataset in response.json()))

    def test_dataset_status_reports_actual_source_columns(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_path = Path(temp_dir) / "raw d1.csv"
            raw_path.write_text(
                "reviewContent,rating,originalRating\nreview,5,positive\n",
                encoding="utf-8",
            )
            d1_config = replace(DATASETS["d1"], raw_path=raw_path)
            with patch.dict(DATASETS, {"d1": d1_config}):
                response = client.get("/api/datasets")

        self.assertEqual(response.status_code, 200)
        d1_status = next(item for item in response.json() if item["id"] == "d1")
        self.assertEqual(
            d1_status["columns"], ["reviewContent", "rating", "originalRating"]
        )
        self.assertFalse(d1_status["label_available"])

    def test_raw_dataset_endpoint_returns_source_columns_and_paginated_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_path = Path(temp_dir) / "raw d2.csv"
            raw_path.write_text(
                "review_text,rating,review_id\n"
                "review one,5,r1\n"
                ",4,r2\n"
                "review three,3,r3\n",
                encoding="utf-8",
            )
            d2_config = replace(DATASETS["d2"], raw_path=raw_path)
            with patch.dict(DATASETS, {"d2": d2_config}):
                response = client.get("/api/datasets/raw?dataset_id=d2&offset=1&limit=1")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["columns"], ["review_text", "rating", "review_id"])
        self.assertEqual(body["total_rows"], 3)
        self.assertEqual(body["rows"], [{"review_text": "", "rating": "4", "review_id": "r2"}])

    def test_absa_evaluation_status_never_shows_stale_or_missing_scores(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            annotations = root / "data" / "annotations"
            evaluations = annotations / "evaluations"
            evaluations.mkdir(parents=True)
            template = annotations / "d2_absa_eval_v1_template.csv"
            with template.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=(
                    "sample_id", "predicted_aspect", "annotation_status"
                ))
                writer.writeheader()
                for aspect in ("produk", "harga", "pengiriman", "seller", "kemasan"):
                    writer.writerow({
                        "sample_id": "d2-row-1",
                        "predicted_aspect": aspect,
                        "annotation_status": "pending",
                    })
            (evaluations / "d2_absa_evaluation.json").write_text(
                json.dumps({"dataset_id": "d2", "annotation_sha256": "old-hash"}),
                encoding="utf-8",
            )
            with patch("app.api.routes.BACKEND_ROOT", root):
                response = client.get("/api/absa-evaluation/status")
        self.assertEqual(response.status_code, 200)
        d2_status = next(item for item in response.json() if item["dataset_id"] == "d2")
        self.assertEqual(d2_status["sample_count"], 1)
        self.assertEqual(d2_status["complete_sample_count"], 0)
        self.assertEqual(d2_status["evaluation_status"], "stale")
        self.assertIsNone(d2_status["report"])

    def test_absa_evaluation_status_exposes_hash_matching_report_input(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            annotations = root / "data" / "annotations"
            evaluations = annotations / "evaluations"
            evaluations.mkdir(parents=True)
            (annotations / "d2_absa_eval_v1_template.csv").write_text(
                "sample_id,predicted_aspect,annotation_status\n", encoding="utf-8"
            )
            adjudicated = annotations / "d2_adjudicated.csv"
            adjudicated.write_text("manual labels,kept separately\n", encoding="utf-8")
            report = {
                "dataset_id": "d2",
                "annotation_file": str(adjudicated),
                "annotation_sha256": hashlib.sha256(adjudicated.read_bytes()).hexdigest(),
                "aspect_extraction": {"status": "evaluated", "unit_count": 5, "micro": {"f1": 0.5}},
                "aspect_sentiment_classification": {"status": "not_evaluated", "unit_count": 0, "micro": None},
                "end_to_end_aspect_sentiment": {"status": "not_evaluated", "f1": None},
                "complete_sample_count": 1,
            }
            (evaluations / "d2_absa_evaluation.json").write_text(
                json.dumps(report), encoding="utf-8"
            )
            with patch("app.api.routes.BACKEND_ROOT", root):
                response = client.get("/api/absa-evaluation/status")
        d2_status = next(item for item in response.json() if item["dataset_id"] == "d2")
        self.assertEqual(d2_status["evaluation_status"], "evaluated")
        self.assertEqual(d2_status["report"]["aspect_extraction"]["micro"]["f1"], 0.5)

    def test_analyzer_uses_ensemble_for_overall_and_aspect_contexts(self) -> None:
        with patch(
            "app.services.analysis_service._predict_ensemble_many",
            return_value=[
                ("positive", {"d1": "positive", "d2": "positive"}, 17),
                ("positive", {"d1": "positive", "d2": "positive"}, 17),
                ("negative", {"d1": "negative", "d2": "negative"}, 17),
            ],
        ) as predict:
            response = client.post(
                "/api/analyze",
                json={"text": "Produk bagus, tetapi pengiriman lambat."},
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["overall_sentiment"], "positive")
        self.assertEqual(body["method"], "ensemble")
        self.assertEqual(
            [(item["aspect"], item["sentiment"]) for item in body["aspects"]],
            [("produk", "positive"), ("pengiriman", "negative")],
        )
        self.assertEqual(predict.call_count, 1)
        self.assertEqual(
            predict.call_args.args[0],
            [
                "Produk bagus, tetapi pengiriman lambat.",
                "produk bagus",
                "pengiriman lambat",
            ],
        )
        self.assertEqual(body["method_description"], "Analisis otomatis menggunakan sistem SENTIMIND.")
        self.assertNotIn("model_name", body)
        self.assertNotIn("overall_confidence", body)

    def test_analyzer_marks_lexicon_fallback_when_model_fails(self) -> None:
        with (
            patch(
                "app.services.analysis_service.MODEL_IDS_BY_DATASET",
                {"d1": ("svm",), "d2": ("svm",), "d3": ("svm",)},
            ),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=ModelError("model artifact unavailable"),
            ),
        ):
            response = client.post(
                "/api/analyze",
                json={"text": "Produk bagus dan pengiriman cepat."},
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["overall_sentiment"], "positive")
        self.assertEqual(body["method"], "lexicon_fallback")
        self.assertEqual([item["sentiment"] for item in body["aspects"]], ["positive", "positive"])

    def test_partial_model_failure_keeps_ensemble_method(self) -> None:
        def predict(
            _dataset: str,
            model: str,
            texts: list[str],
            *,
            include_confidence: bool,
        ) -> list[dict[str, str]]:
            self.assertFalse(include_confidence)
            if model == "broken":
                raise ModelError("model artifact unavailable")
            return [{"sentiment": "positive"} for _ in texts]

        with (
            patch(
                "app.services.analysis_service.MODEL_IDS_BY_DATASET",
                {"d1": ("broken",), "d2": ("working",), "d3": ()},
            ),
            patch(
                "app.services.analysis_service.sentiment_engine.predict_many",
                side_effect=predict,
            ),
        ):
            response = client.post(
                "/api/analyze",
                json={"text": "Produk bagus dan pengiriman cepat."},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["method"], "ensemble")
        self.assertEqual(body["overall_sentiment"], "positive")
        self.assertEqual([item["sentiment"] for item in body["aspects"]], ["positive", "positive"])

    def test_d1_dashboard_distributions_cover_source_and_processed_rows(self) -> None:
        response = client.get("/api/analytics/d1")
        self.assertEqual(response.status_code, 200)
        summary = response.json()
        self.assertEqual(summary["total_rows"], 41711)
        self.assertEqual(summary["processed_reviews"], 41709)
        self.assertEqual(summary["missing_text_rows"], 2)
        self.assertEqual(sum(summary["source_label_distribution"].values()), 41711)
        self.assertEqual(sum(summary["overall_sentiment_distribution"].values()), 41709)
        self.assertEqual(summary["overall_sentiment_source"], "sentiment_label")
        self.assertEqual(summary["batch_status"], "completed")
        self.assertEqual(summary["validation_status"], "passed")

    def test_dataset_reviews_return_source_labeled_nonempty_examples(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_path = Path(temp_dir) / "raw d2.csv"
            raw_path.write_text(
                "review_text,sentiment_label\n"
                "review one,positive\n"
                "   ,positive\n"
                "review two,positive\n"
                "review three,positive\n"
                "review four,positive\n"
                "negative review,negative\n",
                encoding="utf-8",
            )
            d2_config = replace(DATASETS["d2"], raw_path=raw_path)
            with patch.dict(DATASETS, {"d2": d2_config}):
                response = client.get(
                    "/api/datasets/reviews?dataset_id=d2&sentiment=positive"
                )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["count"], 4)
        self.assertEqual(len(body["reviews"]), 3)
        self.assertEqual(
            [review["review_text"] for review in body["reviews"]],
            ["review one", "review two", "review three"],
        )
        self.assertTrue(all(review["label"] == "positive" for review in body["reviews"]))
        self.assertTrue(
            all(review["source_label"] == "positive" for review in body["reviews"])
        )

    def test_no_aspect_is_an_empty_list(self) -> None:
        with patch(
            "app.services.analysis_service._predict_ensemble_many",
            return_value=[("neutral", {"d1": "neutral"}, 5)],
        ):
            response = client.post(
                "/api/analyze",
                json={"text": "Barang sudah diterima."},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["aspects"], [])

    def test_analyzer_rejects_client_model_or_dataset_selection(self) -> None:
        response = client.post(
            "/api/analyze",
            json={"text": "Barang bagus.", "dataset_id": "d1", "model_id": "svm"},
        )
        self.assertEqual(response.status_code, 422)

    def test_unknown_analytics_dataset(self) -> None:
        response = client.get("/api/analytics/unknown")
        self.assertEqual(response.status_code, 404)

    def test_experiments_contains_real_d1_xlmr_results(self) -> None:
        response = client.get("/api/experiments?dataset_id=d1")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        xlmr_svm = next(row for row in results if row["model_id"] == "svm_xlmr")
        self.assertAlmostEqual(xlmr_svm["macro_f1"], 0.798553)
        self.assertEqual(xlmr_svm["metric_scope"], "overall_sentiment_classification")
        self.assertNotIn("sample_count", xlmr_svm)
        self.assertNotIn("experiment_date", xlmr_svm)

    def test_empty_text_is_rejected(self) -> None:
        response = client.post(
            "/api/analyze", json={"text": "   "}
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
