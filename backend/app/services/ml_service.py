"""Loads trained scikit-learn pipelines (joblib) and serves predictions.

Models are trained offline by ``python -m ml.train_models`` which writes the artifacts and
a ``metrics.json`` with the real evaluation results. If an artifact is missing the API
says so explicitly; it never fabricates a prediction.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

import joblib
import pandas as pd

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.ml_models.features import FEATURES

log = logging.getLogger(__name__)

ARTIFACTS = {
    "transaction_risk_classifier": "transaction_risk_classifier.joblib",
    "monthly_outflow_regressor": "monthly_outflow_regressor.joblib",
    "customer_segmentation": "customer_segmentation.joblib",
}

_lock = threading.Lock()
_cache: dict[str, object] = {}


def _dir() -> Path:
    return Path(get_settings().ml_artifacts_dir)


def load(name: str):
    with _lock:
        if name not in _cache:
            path = _dir() / ARTIFACTS[name]
            if not path.exists():
                return None
            _cache[name] = joblib.load(path)
            log.info("Loaded ML artifact %s", path.name)
        return _cache[name]


def reload_all() -> None:
    with _lock:
        _cache.clear()


def metrics() -> dict | None:
    path = _dir() / "metrics.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def status() -> dict:
    m = metrics() or {}
    return {
        name: {
            "available": (_dir() / fname).exists(),
            "artifact": fname,
            "trained_at": m.get(name, {}).get("trained_at"),
            "selected_algorithm": m.get(name, {}).get("selected_algorithm"),
            "version": m.get(name, {}).get("version"),
        }
        for name, fname in ARTIFACTS.items()
    }


def _require(name: str):
    bundle = load(name)
    if bundle is None:
        raise ServiceUnavailableError(
            f"ML model '{name}' has not been trained yet. Run `python -m ml.train_models` in the backend.",
            code="MODEL_NOT_TRAINED")
    return bundle


# ---------------------------------------------------------------- classification
def predict_transaction(features: dict) -> dict:
    bundle = _require("transaction_risk_classifier")
    X = pd.DataFrame([features])[FEATURES]
    proba = float(bundle["pipeline"].predict_proba(X)[0][1])
    band = "HIGH" if proba >= 0.7 else "MEDIUM" if proba >= 0.4 else "LOW"
    return {"model": "transaction_risk_classifier", "algorithm": bundle["algorithm"], "version": bundle["version"],
            "probability_suspicious": round(proba, 4), "predicted_label": "SUSPICIOUS" if proba >= 0.5 else "NORMAL", "risk_band": band}


def try_predict_transaction(features: dict) -> dict:
    """Used inside the transaction pipeline: a missing model must not block banking."""
    try:
        return {"available": True, **predict_transaction(features)}
    except ServiceUnavailableError as exc:
        return {"available": False, "reason": exc.message}
    except Exception as exc:  # pragma: no cover
        log.exception("ML inference failed")
        return {"available": False, "reason": f"Inference error: {exc}"}


# ---------------------------------------------------------------- regression
def predict_monthly_outflow(features: dict) -> dict:
    bundle = _require("monthly_outflow_regressor")
    X = pd.DataFrame([features])[bundle["features"]]
    pred = max(0.0, float(bundle["pipeline"].predict(X)[0]))
    return {"model": "monthly_outflow_regressor", "algorithm": bundle["algorithm"], "version": bundle["version"],
            "predicted_monthly_outflow": round(pred, 2), "test_mae": bundle["metrics"]["MAE"], "test_r2": bundle["metrics"]["R2"]}


# ---------------------------------------------------------------- clustering
def assign_segment(features: dict) -> dict:
    bundle = _require("customer_segmentation")
    X = pd.DataFrame([features])[bundle["features"]]
    cluster = int(bundle["pipeline"].predict(X)[0])
    return {"model": "customer_segmentation", "algorithm": "KMeans", "version": bundle["version"], "cluster": cluster,
            "segment": bundle["cluster_names"][str(cluster)], "description": bundle["cluster_descriptions"][str(cluster)]}
