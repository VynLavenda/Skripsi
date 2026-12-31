from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from app.core.config import BACKEND_ROOT
from app.schemas.requests import AnalyzeRequest, BatchRequest
from app.services.absa_engine import ASPECT_LABELS
from app.services.analysis_service import analyze_review
from app.services.analytics_service import get_analytics, get_aspect_cooccurrences
from app.services.batch_service import run_batch
from app.services.dataset_service import DATASETS, DatasetError, dataset_status
from app.services.experiment_service import get_confusion_matrix, get_experiment_metrics, get_review_examples
from app.services.sentiment_engine import ModelError, sentiment_engine
from app.services.wordcloud_service import get_wordcloud

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "sentimind-api"}


@router.get("/datasets")
def list_datasets() -> list[dict[str, Any]]:
    return dataset_status()


@router.get("/models")
def list_models(dataset_id: str | None = None) -> dict[str, Any]:
    if dataset_id and dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail=f"Unknown dataset '{dataset_id}'.")
    return {
        "models": sentiment_engine.list_models(dataset_id),
        "aspects": [{"id": key, "name": label} for key, label in ASPECT_LABELS.items()],
    }


@router.get("/experiments")
def experiments(dataset_id: str | None = None) -> dict[str, Any]:
    if dataset_id and dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail=f"Unknown dataset '{dataset_id}'.")
    rows = get_experiment_metrics()
    if dataset_id:
        rows = [row for row in rows if row["dataset_id"] == dataset_id]
    return {
        "scope": "overall_sentiment_classification",
        "results": rows,
        "source": "saved research notebook outputs",
    }


@router.get("/experiments/confusion-matrix")
def confusion_matrix(dataset_id: str | None = None, model_id: str | None = None) -> dict[str, Any]:
    if not dataset_id or dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail="Dataset tidak ditemukan.")
    return get_confusion_matrix(dataset_id, model_id)


@router.get("/absa-evaluation/status")
def absa_evaluation_status() -> list[dict[str, Any]]:
    annotation_root = BACKEND_ROOT / "data" / "annotations"
    evaluation_root = annotation_root / "evaluations"
    statuses: list[dict[str, Any]] = []
    for dataset_id in DATASETS:
        templates = []
        for path in annotation_root.glob(f"{dataset_id}_absa_eval_v*_template.csv"):
            match = re.search(r"_v(\d+)_template\.csv$", path.name)
            if match:
                templates.append((int(match.group(1)), path))
        latest = max(templates, key=lambda item: item[0])[1] if templates else None
        sample_count = complete_count = annotation_rows = 0
        status_counts: dict[str, int] = {}
        if latest:
            with latest.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            samples: dict[str, list[dict[str, str]]] = {}
            for row in rows:
                samples.setdefault(row.get("sample_id", ""), []).append(row)
                state = row.get("annotation_status", "")
                status_counts[state] = status_counts.get(state, 0) + 1
            annotation_rows = len(rows)
            sample_count = len([sample for sample in samples if sample])
            complete_count = sum(
                len(sample_rows) == len(ASPECT_LABELS)
                and {row.get("predicted_aspect", "") for row in sample_rows} == set(ASPECT_LABELS)
                and all(row.get("annotation_status") == "complete" for row in sample_rows)
                for sample_rows in samples.values()
            )

        report_path = evaluation_root / f"{dataset_id}_absa_evaluation.json"
        report = None
        evaluation_state = "not_evaluated"
        if report_path.is_file():
            with report_path.open(encoding="utf-8") as source:
                saved_report = json.load(source)
            if saved_report.get("dataset_id") != dataset_id:
                raise HTTPException(
                    status_code=500, detail=f"Evaluation report dataset mismatch for {dataset_id.upper()}."
                )
            evaluated_name = Path(saved_report.get("annotation_file", "")).name
            evaluated_csv = annotation_root / evaluated_name
            if (
                latest is not None
                and evaluated_name.startswith(f"{dataset_id}_")
                and evaluated_csv.is_file()
                and saved_report.get("annotation_sha256") == hashlib.sha256(
                    evaluated_csv.read_bytes()
                ).hexdigest()
            ):
                report = {
                    "aspect_extraction": saved_report.get("aspect_extraction"),
                    "aspect_sentiment_classification": saved_report.get(
                        "aspect_sentiment_classification"
                    ),
                    "end_to_end_aspect_sentiment": saved_report.get(
                        "end_to_end_aspect_sentiment"
                    ),
                    "complete_sample_count": saved_report.get("complete_sample_count"),
                }
                evaluation_state = "evaluated"
            else:
                evaluation_state = "stale"
        statuses.append({
            "dataset_id": dataset_id,
            "template_available": latest is not None,
            "template_name": latest.name if latest else None,
            "sample_count": sample_count,
            "annotation_row_count": annotation_rows,
            "complete_sample_count": complete_count,
            "annotation_status_counts": status_counts,
            "evaluation_status": evaluation_state,
            "report": report,
        })
    return statuses


@router.post("/analyze")
def analyze(request: AnalyzeRequest) -> dict[str, Any]:
    try:
        return analyze_review(request.text)
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/analytics/aspect-cooccurrences")
def aspect_cooccurrences(dataset_id: str = "d1") -> dict[str, Any]:
    try:
        return get_aspect_cooccurrences(dataset_id)
    except DatasetError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/analytics/{dataset_id}")
def analytics(dataset_id: str) -> dict[str, Any]:
    try:
        return get_analytics(dataset_id)
    except DatasetError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/datasets/wordcloud")
@router.get("/wordcloud")
@router.get("/wordcloud/{dataset_id}")
@router.get("/datasets/{dataset_id}/wordcloud")
def dataset_wordcloud(dataset_id: str = "all") -> dict[str, Any]:
    try:
        return get_wordcloud(dataset_id)
    except DatasetError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/datasets/reviews")
def dataset_reviews(dataset_id: str, sentiment: str) -> dict[str, Any]:
    if not dataset_id or dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail="Dataset tidak ditemukan.")
    normalized = (sentiment or "").strip().lower()
    if normalized not in {"positive", "neutral", "negative"}:
        raise HTTPException(status_code=422, detail="Sentimen harus bernilai positive, neutral, atau negative.")
    try:
        return get_review_examples(dataset_id, normalized)
    except DatasetError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/datasets/raw")
def dataset_raw(dataset_id: str, offset: int = 0, limit: int = 500) -> dict[str, Any]:
    if dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail="Dataset tidak ditemukan.")
    if offset < 0:
        raise HTTPException(status_code=422, detail="Offset tidak boleh negatif.")
    if limit < 1 or limit > 1000:
        raise HTTPException(status_code=422, detail="Limit harus bernilai 1 sampai 1000.")

    config = DATASETS[dataset_id]
    if not config.raw_path.is_file():
        raise HTTPException(status_code=404, detail="File data sumber dataset tidak ditemukan.")

    try:
        with config.raw_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            columns = reader.fieldnames or []
            total_rows = sum(1 for _ in reader)

        rows: list[dict[str, str | None]] = []
        with config.raw_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            for index, row in enumerate(reader):
                if index < offset:
                    continue
                if len(rows) >= limit:
                    break
                rows.append({column: row.get(column, "") for column in columns})
    except (OSError, UnicodeError, csv.Error) as error:
        raise HTTPException(status_code=500, detail=f"Data mentah dataset tidak dapat dibaca: {error}") from error

    return {
        "dataset_id": dataset_id,
        "columns": columns,
        "total_rows": total_rows,
        "offset": offset,
        "limit": limit,
        "rows": rows,
    }


def _run_job(job_id: str, request: BatchRequest) -> None:
    try:
        with _jobs_lock:
            _jobs[job_id]["status"] = "running"
        result = run_batch(request.dataset_id, request.method, request.model_id)
        with _jobs_lock:
            _jobs[job_id].update(status="completed", result=result)
    except (DatasetError, ModelError) as error:
        logger.exception("Batch job %s failed", job_id)
        with _jobs_lock:
            _jobs[job_id].update(status="failed", error=str(error))
    except Exception as error:
        logger.exception("Unexpected batch job %s failure", job_id)
        with _jobs_lock:
            _jobs[job_id].update(status="failed", error="Unexpected batch processing error.")


@router.post("/batch/run", status_code=status.HTTP_202_ACCEPTED)
def start_batch(request: BatchRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    if request.method == "model_based" and not request.model_id:
        raise HTTPException(
            status_code=422, detail="model_id is required when method is 'model_based'."
        )
    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {"job_id": job_id, "status": "queued"}
    background_tasks.add_task(_run_job, job_id, request)
    return {"job_id": job_id, "status": "queued"}


@router.get("/batch/status/{job_id}")
def batch_status(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Batch job was not found.")
    return job
