from __future__ import annotations

import importlib.util
import hashlib
import logging
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import MODEL_ROOT

logger = logging.getLogger(__name__)

_URL_PATTERN = re.compile(r"http\S+|www\S+")
_HTML_PATTERN = re.compile(r"<.*?>")
_NON_ALPHANUMERIC_PATTERN = re.compile(r"[^a-zA-Z0-9\s]")
_WHITESPACE_PATTERN = re.compile(r"\s+")


def preprocess_model_text(text: str) -> str:
    cleaned = _URL_PATTERN.sub("", text)
    cleaned = _HTML_PATTERN.sub("", cleaned)
    cleaned = _NON_ALPHANUMERIC_PATTERN.sub(" ", cleaned)
    return _WHITESPACE_PATTERN.sub(" ", cleaned).strip().lower()


@dataclass(frozen=True)
class ModelDefinition:
    dataset_id: str
    model_id: str
    name: str
    family: str
    artifact_paths: tuple[Path, ...]
    needs_xlmr: bool = False
    needs_deep_learning: bool = False
    uses_xlmr: bool = False
    description: str = ""


def _definition(
    dataset_id: str,
    model_id: str,
    name: str,
    family: str,
    paths: tuple[str, ...],
    *,
    xlmr: bool = False,
    deep_learning: bool = False,
) -> ModelDefinition:
    return ModelDefinition(
        dataset_id=dataset_id,
        model_id=model_id,
        name=name,
        family=family,
        artifact_paths=tuple(MODEL_ROOT / path for path in paths),
        needs_xlmr=xlmr,
        needs_deep_learning=deep_learning,
        uses_xlmr=xlmr or model_id.endswith("_xlmr"),
        description="Original experiment artifact; loaded only when selected.",
    )


def _build_registry() -> dict[tuple[str, str], ModelDefinition]:
    registry: dict[tuple[str, str], ModelDefinition] = {}
    for dataset_id in ("d1", "d2", "d3"):
        traditional = f"{dataset_id}/traditional"
        deep = f"{dataset_id}/deep_learning"
        shared = (f"{traditional}/label_encoder.pkl",)
        models = [
            ("logistic_regression", "Logistic Regression", "traditional", f"{traditional}/logistic_regression.pkl"),
            ("tuned_logistic_regression", "Tuned Logistic Regression", "traditional", f"{traditional}/tuned_logistic_regression.pkl"),
            ("svm", "Linear SVM", "traditional", f"{traditional}/svm.pkl"),
            ("svm_no_class_weight", "Linear SVM (no class weight)", "traditional", f"{traditional}/svm_no_class_weight.pkl"),
        ]
        for model_id, name, family, model_path in models:
            if model_id == "svm_no_class_weight" and dataset_id == "d3":
                continue
            registry[(dataset_id, model_id)] = _definition(
                dataset_id,
                model_id,
                name,
                family,
                (model_path, f"{traditional}/tfidf.pkl", *shared),
            )
        for model_id, name in (("lstm", "LSTM"), ("bilstm", "BiLSTM")):
            registry[(dataset_id, model_id)] = _definition(
                dataset_id,
                model_id,
                name,
                "deep_learning",
                (f"{deep}/{model_id}.keras", f"{deep}/tokenizer.pkl", *shared),
                deep_learning=True,
            )

    xlmr_dir = "d1/xlmr"
    xlmr_shared = ("d1/traditional/label_encoder.pkl",)
    for model_id, name, artifact in (
        ("logistic_regression_xlmr", "Logistic Regression + XLM-R", "logistic_regression_xlmr.pkl"),
        ("svm_xlmr", "Linear SVM + XLM-R", "svm_xlmr.pkl"),
        ("svm_xlmr_no_class_weight", "Linear SVM + XLM-R (no class weight)", "svm_xlmr_no_class_weight.pkl"),
    ):
        registry[("d1", model_id)] = _definition(
            "d1",
            model_id,
            name,
            "xlmr_tfidf",
            (
                f"{xlmr_dir}/{artifact}",
                f"{xlmr_dir}/tfidf.pkl",
                *xlmr_shared,
                f"{xlmr_dir}/xlm_roberta/config.json",
                f"{xlmr_dir}/xlm_roberta/model.safetensors",
                f"{xlmr_dir}/xlm_roberta/tokenizer.json",
                f"{xlmr_dir}/xlm_roberta/tokenizer_config.json",
            ),
            xlmr=True,
        )
    for model_id, name in (("lstm_xlmr", "LSTM + XLM-R"), ("bilstm_xlmr", "BiLSTM + XLM-R")):
        registry[("d1", model_id)] = _definition(
            "d1",
            model_id,
            name,
            "deep_learning",
            (
                f"{xlmr_dir}/{model_id}.keras",
                f"{xlmr_dir}/tokenizer_dl_xlmr.pkl",
                *xlmr_shared,
                f"{xlmr_dir}/xlm_roberta/config.json",
                f"{xlmr_dir}/xlm_roberta/model.safetensors",
                f"{xlmr_dir}/xlm_roberta/tokenizer.json",
                f"{xlmr_dir}/xlm_roberta/tokenizer_config.json",
            ),
            deep_learning=True,
            xlmr=True,
        )
    return registry


MODEL_REGISTRY = _build_registry()


class ModelError(ValueError):
    pass


class SentimentEngine:
    def __init__(self) -> None:
        self._cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._xlmr_cache: dict[str, Any] | None = None
        self._xlmr_embedding_cache: OrderedDict[tuple[str, ...], np.ndarray] = OrderedDict()
        self._validated_models: set[tuple[str, str]] = set()
        self._lock = threading.RLock()

    def list_models(self, dataset_id: str | None = None) -> list[dict[str, Any]]:
        entries = []
        for key, definition in MODEL_REGISTRY.items():
            if dataset_id and key[0] != dataset_id.casefold():
                continue
            missing = [str(path) for path in definition.artifact_paths if not path.is_file()]
            missing_packages = self._missing_packages(definition)
            available = not missing and not missing_packages
            if missing:
                reason = "Missing model artifact(s): " + ", ".join(Path(path).name for path in missing)
            elif missing_packages:
                reason = "Missing runtime package(s): " + ", ".join(missing_packages)
            elif key in self._validated_models:
                reason = "Model loaded and completed inference in this process."
            else:
                reason = (
                    "Artifacts and runtime packages are present; inference has not been verified in this process."
                )
            entries.append({
                "dataset_id": definition.dataset_id,
                "id": definition.model_id,
                "name": definition.name,
                "family": definition.family,
                "available": available,
                "status": (
                    "unavailable"
                    if not available
                    else "verified"
                    if key in self._validated_models
                    else "available"
                ),
                "reason": reason,
                "needs_xlmr": definition.needs_xlmr,
                "uses_xlmr": definition.uses_xlmr,
            })
        return entries

    @staticmethod
    def _missing_packages(definition: ModelDefinition) -> list[str]:
        required = ["sklearn", "joblib", "numpy"]
        if definition.needs_deep_learning:
            required.extend(("tensorflow", "keras", "dill"))
        if definition.needs_xlmr:
            required.extend(("torch", "transformers", "safetensors"))
            if not definition.needs_deep_learning:
                required.append("scipy")
        return [package for package in required if importlib.util.find_spec(package) is None]

    def predict(self, dataset_id: str, model_id: str, text: str) -> dict[str, Any]:
        return self.predict_many(dataset_id, model_id, [text])[0]

    def predict_many(
        self,
        dataset_id: str,
        model_id: str,
        texts: list[str],
        *,
        include_confidence: bool = True,
    ) -> list[dict[str, Any]]:
        if not texts or any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ModelError("Review text must be a non-empty string.")
        key = (dataset_id.casefold(), model_id.casefold())
        definition = MODEL_REGISTRY.get(key)
        if definition is None:
            raise ModelError(f"Model '{model_id}' is not registered for dataset '{dataset_id}'.")
        status = next(item for item in self.list_models(dataset_id) if item["id"] == model_id)
        if not status["available"]:
            raise ModelError(status["reason"])
        model_texts = [preprocess_model_text(text) for text in texts]
        if any(not model_text for model_text in model_texts):
            raise ValueError("Review text is empty after the saved model preprocessing steps.")
        try:
            loaded = self._load(key, definition)
            if definition.needs_deep_learning:
                predictions = self._predict_deep_many(
                    loaded, model_texts, include_confidence
                )
            else:
                predictions = self._predict_traditional_many(
                    loaded, model_texts, definition.needs_xlmr, include_confidence
                )
            with self._lock:
                self._validated_models.add(key)
            return predictions
        except ModelError:
            raise
        except (
            OSError,
            ValueError,
            TypeError,
            RuntimeError,
            MemoryError,
            ImportError,
            AttributeError,
            IndexError,
            KeyError,
        ) as error:
            logger.exception("Model prediction failed for %s/%s", dataset_id, model_id)
            raise ModelError(
                f"Model '{definition.name}' could not be used ({type(error).__name__}). "
                "Check backend logs for details."
            ) from error

    def _load(self, key: tuple[str, str], definition: ModelDefinition) -> dict[str, Any]:
        with self._lock:
            if key in self._cache:
                return self._cache[key]
            import joblib

            if definition.family in ("traditional", "xlmr_tfidf"):
                base = MODEL_ROOT / definition.dataset_id / "traditional"
                if definition.needs_xlmr:
                    base = MODEL_ROOT / "d1" / "xlmr"
                model_path = next(
                    path for path in definition.artifact_paths
                    if path.suffix == ".pkl"
                    and path.name not in ("tfidf.pkl", "label_encoder.pkl", "tokenizer_dl_xlmr.pkl")
                )
                vectorizer_path = base / "tfidf.pkl"
                label_path = MODEL_ROOT / definition.dataset_id / "traditional" / "label_encoder.pkl"
                loaded = {
                    "model": joblib.load(model_path),
                    "vectorizer": joblib.load(vectorizer_path),
                    "label_encoder": joblib.load(label_path),
                }
                if definition.needs_xlmr:
                    loaded.update(self._load_xlmr())
            else:
                import tensorflow as tf

                model_path = next(path for path in definition.artifact_paths if path.suffix == ".keras")
                tokenizer_path = next(path for path in definition.artifact_paths if path.suffix == ".pkl")
                label_path = MODEL_ROOT / definition.dataset_id / "traditional" / "label_encoder.pkl"
                loaded = {
                    "model": tf.keras.models.load_model(model_path, safe_mode=True),
                    "tokenizer": joblib.load(tokenizer_path),
                    "label_encoder": joblib.load(label_path),
                }
                if definition.needs_xlmr:
                    loaded.update(self._load_xlmr())
            self._validate_model(loaded, definition)
            self._cache[key] = loaded
            return loaded

    def _load_xlmr(self) -> dict[str, Any]:
        if self._xlmr_cache is None:
            from transformers import AutoModel, AutoTokenizer

            encoder_path = MODEL_ROOT / "d1" / "xlmr" / "xlm_roberta"
            tokenizer = AutoTokenizer.from_pretrained(
                encoder_path, local_files_only=True
            )
            model = AutoModel.from_pretrained(
                encoder_path, local_files_only=True, use_safetensors=True
            )
            model.eval()
            model.to("cpu")
            self._xlmr_cache = {"xlmr_tokenizer": tokenizer, "xlmr_model": model}
        return self._xlmr_cache

    @staticmethod
    def _validate_model(loaded: dict[str, Any], definition: ModelDefinition) -> None:
        model = loaded["model"]
        if definition.family in ("traditional", "xlmr_tfidf"):
            expected = getattr(model, "n_features_in_", None)
            actual = loaded["vectorizer"].transform([""]).shape[1]
            if definition.needs_xlmr:
                actual += 768
            if expected is not None and expected != actual:
                raise ModelError(
                    f"Model expects {expected} features but configured preprocessing produces {actual}."
                )
            if not hasattr(model, "predict"):
                raise ModelError("Model artifact does not expose a compatible predict method.")
        else:
            shape = getattr(model, "input_shape", None)
            if definition.needs_xlmr:
                if shape != [(None, 80), (None, 768)]:
                    raise ModelError(
                        f"Unsupported XLM-R sequence input shape: {shape!r}; "
                        "expected [(None, 80), (None, 768)]."
                    )
            elif not shape or len(shape) != 2 or shape[-1] not in (80, None):
                raise ModelError(f"Unsupported sequence input shape: {shape!r}; expected length 80.")

    def _xlmr_embeddings(self, loaded: dict[str, Any], texts: list[str]) -> np.ndarray:
        import torch

        cache_key = tuple(
            hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts
        )
        with self._lock:
            cached = self._xlmr_embedding_cache.get(cache_key)
            if cached is not None:
                self._xlmr_embedding_cache.move_to_end(cache_key)
                return cached
        tokenizer = loaded["xlmr_tokenizer"]
        model = loaded["xlmr_model"]
        embeddings: list[np.ndarray] = []
        with torch.no_grad():
            for start in range(0, len(texts), 32):
                encoded = tokenizer(
                    texts[start:start + 32],
                    padding=True,
                    truncation=True,
                    max_length=80,
                    return_tensors="pt",
                )
                output = model(**encoded)
                mask = encoded["attention_mask"].unsqueeze(-1).expand(output.last_hidden_state.size()).float()
                pooled = (output.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
                embeddings.append(pooled.cpu().numpy())
        result = np.concatenate(embeddings, axis=0)
        with self._lock:
            self._xlmr_embedding_cache[cache_key] = result
            self._xlmr_embedding_cache.move_to_end(cache_key)
            if len(self._xlmr_embedding_cache) > 8:
                self._xlmr_embedding_cache.popitem(last=False)
        return result

    def _predict_traditional_many(
        self,
        loaded: dict[str, Any],
        texts: list[str],
        needs_xlmr: bool,
        include_confidence: bool,
    ) -> list[dict[str, Any]]:
        from scipy.sparse import csr_matrix, hstack

        features = loaded["vectorizer"].transform(texts)
        if needs_xlmr:
            embeddings = self._xlmr_embeddings(loaded, texts)
            features = hstack([features, csr_matrix(embeddings)]).tocsr()
        model = loaded["model"]
        raw_labels = model.predict(features)
        if len(raw_labels) != len(texts):
            raise ModelError("Traditional model returned an unexpected number of predictions.")
        confidences: list[float | None] = [None] * len(texts)
        if include_confidence and hasattr(model, "predict_proba"):
            probabilities = np.asarray(model.predict_proba(features))
            if probabilities.ndim != 2 or probabilities.shape[0] != len(texts):
                raise ModelError("Traditional model returned an unsupported probability shape.")
            confidences = [float(np.max(row)) for row in probabilities]
        return [
            {
                "sentiment": self._decode_label(raw_label, loaded["label_encoder"]),
                "confidence": confidence,
            }
            for raw_label, confidence in zip(raw_labels, confidences, strict=True)
        ]

    def _predict_deep_many(
        self, loaded: dict[str, Any], texts: list[str], include_confidence: bool
    ) -> list[dict[str, Any]]:
        from tensorflow.keras.preprocessing.sequence import pad_sequences

        sequences = loaded["tokenizer"].texts_to_sequences(texts)
        padded = pad_sequences(sequences, maxlen=80, padding="post", truncating="post")
        model_input: Any = padded
        if "xlmr_model" in loaded:
            embeddings = self._xlmr_embeddings(loaded, texts)
            model_input = [padded, embeddings]
        probabilities = np.asarray(loaded["model"](model_input, training=False))
        if probabilities.ndim != 2 or probabilities.shape[0] != len(texts):
            raise ModelError(f"Unsupported deep model output shape: {probabilities.shape}.")
        classes = list(loaded["label_encoder"].classes_)
        predictions = []
        for row in probabilities:
            index = int(np.argmax(row))
            if index >= len(classes):
                raise ModelError(
                    "Deep model output class index exceeds the saved label encoder."
                )
            prediction: dict[str, Any] = {
                "sentiment": self._decode_label(classes[index], loaded["label_encoder"])
            }
            if include_confidence:
                prediction["confidence"] = float(row[index])
            predictions.append(prediction)
        return predictions

    @staticmethod
    def _decode_label(raw_label: Any, label_encoder: Any) -> str:
        if isinstance(raw_label, (str, np.str_)):
            label = str(raw_label)
        else:
            label = str(label_encoder.inverse_transform(np.asarray([raw_label], dtype=int))[0])
        normalized = label.casefold().strip()
        aliases = {
            "positive": "positive", "positif": "positive", "1": "positive",
            "neutral": "neutral", "netral": "neutral",
            "negative": "negative", "negatif": "negative", "0": "negative",
        }
        if normalized not in aliases:
            raise ModelError(f"Unsupported model label: {label!r}.")
        return aliases[normalized]

sentiment_engine = SentimentEngine()
