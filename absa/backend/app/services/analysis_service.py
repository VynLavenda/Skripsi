from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Iterable

from app.services.absa_engine import ASPECT_LABELS, analyze_aspects, classify_lexicon
from app.services.sentiment_engine import MODEL_REGISTRY, ModelError, sentiment_engine

logger = logging.getLogger(__name__)

SENTIMENT_LABELS = frozenset({"positive", "neutral", "negative"})
MODEL_IDS_BY_DATASET = {
    dataset_id: tuple(
        model_id
        for registered_dataset, model_id in MODEL_REGISTRY
        if registered_dataset == dataset_id
    )
    for dataset_id in ("d1", "d2", "d3")
}


def hard_vote(labels: Iterable[str]) -> str | None:
    votes = list(labels)
    if not votes:
        return None
    invalid = sorted(set(votes) - SENTIMENT_LABELS)
    if invalid:
        raise ValueError(f"Unsupported sentiment label(s): {', '.join(invalid)}.")
    counts = Counter(votes)
    leaders = [label for label, count in counts.items() if count == max(counts.values())]
    return leaders[0] if len(leaders) == 1 else None


def _predict_ensemble_many(
    texts: list[str],
) -> list[tuple[str | None, dict[str, str], int]]:
    dataset_votes: list[dict[str, str]] = [{} for _ in texts]
    model_votes_by_text: list[list[str]] = [[] for _ in texts]
    prediction_counts = [0 for _ in texts]
    for dataset_id, model_ids in MODEL_IDS_BY_DATASET.items():
        model_votes = [[] for _ in texts]
        for model_id in model_ids:
            try:
                predictions = sentiment_engine.predict_many(
                    dataset_id, model_id, texts, include_confidence=False
                )
                if len(predictions) != len(texts):
                    raise ModelError("Model returned an unexpected number of predictions.")
                for index, prediction in enumerate(predictions):
                    label = prediction.get("sentiment")
                    if label not in SENTIMENT_LABELS:
                        raise ModelError(
                            f"Model returned an unsupported sentiment: {label!r}."
                        )
                    model_votes[index].append(label)
                    prediction_counts[index] += 1
            except ModelError as error:
                logger.warning(
                    "Analyzer model %s/%s failed for an input batch: %s",
                    dataset_id,
                    model_id,
                    error,
                )
        dataset_labels = [hard_vote(votes) for votes in model_votes]
        tied_indexes = [
            index
            for index, (vote, votes) in enumerate(zip(dataset_labels, model_votes))
            if vote is None and votes
        ]
        if tied_indexes:
            logger.warning(
                "Analyzer dataset vote for %s was tied for input indexes %s; omitting those votes.",
                dataset_id,
                tied_indexes,
            )
        for index, dataset_vote in enumerate(dataset_labels):
            if dataset_vote is not None:
                dataset_votes[index][dataset_id] = dataset_vote

    logger.info(
        "Analyzer ensemble completed for dataset groups %s; model predictions=%d; "
        "dataset votes=%s; results=%s",
        tuple(MODEL_IDS_BY_DATASET),
        sum(prediction_counts),
        dataset_votes,
        [hard_vote(votes.values()) or "undetermined" for votes in dataset_votes],
    )
    return [
        (hard_vote(votes.values()), votes, prediction_counts[index])
        for index, votes in enumerate(dataset_votes)
    ]


def _predict_ensemble(text: str) -> tuple[str | None, dict[str, str], int]:
    return _predict_ensemble_many([text])[0]


def _lexicon_fallback(text: str) -> dict[str, Any]:
    aspects = analyze_aspects(text)
    logger.warning("Analyzer used the documented lexicon fallback because all models failed.")
    return {
        "text": text,
        "method": "lexicon_fallback",
        "overall_sentiment": classify_lexicon(text),
        "aspects": [
            {
                "aspect": aspect.aspect,
                "name": ASPECT_LABELS[aspect.aspect],
                "sentiment": aspect.label,
                "context": aspect.context,
            }
            for aspect in aspects
        ],
        "message": (
            "Tidak ada aspek terdeteksi oleh aturan pada teks ini. "
            "Ini bukan bukti bahwa ulasan sama sekali tidak membahas aspek penelitian."
            if not aspects else None
        ),
        "method_description": "Analisis otomatis menggunakan sistem SENTIMIND.",
    }


def analyze_review(text: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Masukkan teks ulasan yang tidak kosong.")

    review_text = text.strip()
    aspects = analyze_aspects(review_text)
    context_results = _predict_ensemble_many(
        [review_text, *(aspect.context for aspect in aspects)]
    )
    overall, _, prediction_count = context_results[0]
    if prediction_count == 0:
        return _lexicon_fallback(review_text)

    aspect_predictions = []
    for aspect, (sentiment, _, _) in zip(aspects, context_results[1:], strict=True):
        aspect_predictions.append({
            "aspect": aspect.aspect,
            "name": ASPECT_LABELS[aspect.aspect],
            "sentiment": sentiment or "undetermined",
            "context": aspect.context,
        })

    return {
        "text": review_text,
        "method": "ensemble",
        "overall_sentiment": overall or "undetermined",
        "aspects": aspect_predictions,
        "message": (
            "Tidak ada aspek terdeteksi oleh aturan pada teks ini. "
            "Ini bukan bukti bahwa ulasan sama sekali tidak membahas aspek penelitian."
            if not aspects
            else (
                "Sentimen keseluruhan tidak dapat ditentukan karena hasil model seri."
                if overall is None
                else None
            )
        ),
        "method_description": "Analisis otomatis menggunakan sistem SENTIMIND.",
    }
