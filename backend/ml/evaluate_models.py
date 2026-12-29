"""Detailed offline evaluation of the deployed models (no retraining).

Loads the saved model bundles from app/ml_models/artifacts, rebuilds the SAME grouped
80/20 test split used in train_models.py (GroupShuffleSplit by customer, random_state=42)
and writes ``evaluation.json`` with:

* classifier: ROC and precision-recall curves, threshold table, calibration (reliability)
  bins, confusion matrix at the deployed threshold, per-segment metrics, score histogram
  (used as the drift baseline), Brier score and log loss;
* regressor: residual summary, error by income band, predicted-vs-actual sample;
* segmentation: per-cluster silhouette and size.

All values are computed from the synthetic dataset. Run:

    python -m ml.evaluate_models
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, f1_score, log_loss, mean_absolute_error,
                             precision_recall_curve, precision_score, r2_score, recall_score, roc_auc_score, roc_curve, silhouette_samples)
from sklearn.model_selection import GroupShuffleSplit

from app.core.config import get_settings
from app.ml_models.customer_features import CLUSTER_FEATURES, REG_FEATURES, REG_TARGET
from app.ml_models.features import FEATURES

DATA = Path(__file__).resolve().parents[2] / "data" / "processed"
SEED = 42
SCORE_BINS = [0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]


def r(x, n=4):
    return None if x is None or not np.isfinite(float(x)) else round(float(x), n)


def _thin(xs, ys, extra=None, n=60):
    """Down-sample a curve to ~n points for the API/UI, keeping both ends."""
    idx = np.unique(np.linspace(0, len(xs) - 1, min(n, len(xs))).astype(int))
    pts = [{"x": r(xs[i]), "y": r(ys[i])} for i in idx]
    if extra is not None:
        for p, i in zip(pts, idx):
            p["threshold"] = r(extra[min(i, len(extra) - 1)])
    return pts


def _binary(y, pred):
    return {"precision": r(precision_score(y, pred, zero_division=0)), "recall": r(recall_score(y, pred, zero_division=0)),
            "f1": r(f1_score(y, pred, zero_division=0)), "flagged": int(pred.sum()), "positives": int(y.sum()), "rows": int(len(y))}


def evaluate_classifier() -> dict:
    bundle = joblib.load(Path(get_settings().ml_artifacts_dir) / "transaction_risk_classifier.joblib")
    df = pd.read_csv(DATA / "ml_transaction_features.csv")
    X, y, groups = df[FEATURES], df["label_suspicious"].to_numpy(), df["customer_ref"].to_numpy()
    _, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(X, y, groups))
    Xte, yte = X.iloc[te], y[te]
    proba = bundle["pipeline"].predict_proba(Xte)[:, 1]
    threshold = 0.5
    pred = (proba >= threshold).astype(int)
    fpr, tpr, roc_t = roc_curve(yte, proba)
    prec, rec, pr_t = precision_recall_curve(yte, proba)
    thresholds = []
    for t in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        p = (proba >= t).astype(int)
        tn, fp, fn, tp = confusion_matrix(yte, p, labels=[0, 1]).ravel()
        thresholds.append({"threshold": t, **_binary(yte, p), "false_positives": int(fp), "false_negatives": int(fn),
                           "alerts_per_1000": r(1000 * p.mean(), 2)})
    calib = []
    edges = np.linspace(0, 1, 11)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (proba >= lo) & (proba < hi if hi < 1 else proba <= hi)
        if m.sum():
            calib.append({"bin": f"{lo:.1f}-{hi:.1f}", "predicted": r(proba[m].mean()), "observed": r(yte[m].mean()), "count": int(m.sum())})
    segments = {}
    for col in ("txn_type", "channel"):
        rows = []
        for val in sorted(Xte[col].astype(str).unique()):
            m = (Xte[col].astype(str) == val).to_numpy()
            if m.sum() >= 50:
                rows.append({"segment": val, **_binary(yte[m], pred[m])})
        segments[col] = rows
    hist, _ = np.histogram(proba, bins=SCORE_BINS)
    from app.ml_models.features import NUMERIC_FEATURES
    baseline = {f: {"mean": r(Xte[f].mean()), "std": r(Xte[f].std())} for f in NUMERIC_FEATURES}
    tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
    return {"algorithm": bundle["algorithm"], "version": bundle["version"], "test_rows": int(len(yte)), "positives": int(yte.sum()),
            "deployed_threshold": threshold, "roc_auc": r(roc_auc_score(yte, proba)), "pr_auc": r(average_precision_score(yte, proba)),
            "brier_score": r(brier_score_loss(yte, proba)), "log_loss": r(log_loss(yte, np.clip(proba, 1e-6, 1 - 1e-6))),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
            "at_threshold": _binary(yte, pred), "roc_curve": _thin(fpr, tpr, roc_t), "pr_curve": _thin(rec[::-1], prec[::-1], pr_t[::-1]),
            "threshold_table": thresholds, "calibration": calib, "segments": segments,
            "score_bins": SCORE_BINS[:-1] + [1.0], "score_distribution": [r(h / len(proba), 6) for h in hist], "feature_baseline": baseline}


def evaluate_regressor() -> dict:
    bundle = joblib.load(Path(get_settings().ml_artifacts_dir) / "monthly_outflow_regressor.joblib")
    df = pd.read_csv(DATA / "ml_customer_monthly.csv")
    X, y, groups = df[REG_FEATURES], df[REG_TARGET].to_numpy(), df["customer_ref"].to_numpy()
    _, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(X, y, groups))
    Xte, yte = X.iloc[te], y[te]
    pred = bundle["pipeline"].predict(Xte)
    err = pred - yte
    bands = pd.cut(Xte["annual_income"], [-1, 300_000, 1_000_000, 2_500_000, np.inf], labels=["< 3 L", "3–10 L", "10–25 L", "> 25 L"])
    by_band = []
    for b in bands.cat.categories:
        m = (bands == b).to_numpy()
        if m.sum():
            by_band.append({"band": str(b), "rows": int(m.sum()), "mae": r(mean_absolute_error(yte[m], pred[m]), 2),
                            "median_actual": r(np.median(yte[m]), 2)})
    rng = np.random.default_rng(SEED)
    sample = rng.choice(len(yte), size=min(250, len(yte)), replace=False)
    within = lambda pct: r(np.mean(np.abs(err) <= pct * np.maximum(yte, 1)))  # noqa: E731
    return {"algorithm": bundle["algorithm"], "version": bundle["version"], "test_rows": int(len(yte)),
            "mae": r(mean_absolute_error(yte, pred), 2), "rmse": r(np.sqrt(np.mean(err ** 2)), 2), "r2": r(r2_score(yte, pred)),
            "median_absolute_error": r(np.median(np.abs(err)), 2), "bias_mean_error": r(err.mean(), 2),
            "within_20_percent": within(0.2), "within_50_percent": within(0.5),
            "error_by_income_band": by_band,
            "predicted_vs_actual": [{"actual": r(yte[i], 0), "predicted": r(max(pred[i], 0), 0)} for i in sample]}


def evaluate_segmentation() -> dict:
    bundle = joblib.load(Path(get_settings().ml_artifacts_dir) / "customer_segmentation.joblib")
    df = pd.read_csv(DATA / "ml_customer_clusters.csv")
    X = df[CLUSTER_FEATURES]
    pipe = bundle["pipeline"]
    labels = pipe.predict(X)
    Z = pipe[:-1].transform(X) if hasattr(pipe, "__getitem__") and len(pipe.steps) > 1 else X.to_numpy()
    sil = silhouette_samples(Z, labels)
    names = bundle.get("cluster_names", {})
    rows = []
    for c in sorted(np.unique(labels)):
        m = labels == c
        rows.append({"cluster": int(c), "name": names.get(int(c), names.get(str(c), f"Cluster {c}")), "customers": int(m.sum()),
                     "silhouette": r(sil[m].mean())})
    return {"algorithm": bundle["algorithm"], "version": bundle["version"], "customers": int(len(X)), "silhouette": r(sil.mean()), "clusters": rows}


def main():
    out = {"SYNTHETIC_DATA": True, "generated_at": datetime.now(timezone.utc).isoformat(),
           "method": "Saved models re-scored on the held-out grouped test split from train_models.py (GroupShuffleSplit by customer, 80/20, seed 42).",
           "transaction_risk_classifier": evaluate_classifier(), "monthly_outflow_regressor": evaluate_regressor(),
           "customer_segmentation": evaluate_segmentation()}
    path = Path(get_settings().ml_artifacts_dir) / "evaluation.json"
    path.write_text(json.dumps(out, indent=1))
    c = out["transaction_risk_classifier"]
    print(f"Wrote {path}\n  classifier ROC-AUC={c['roc_auc']} PR-AUC={c['pr_auc']} Brier={c['brier_score']} "
          f"F1@0.5={c['at_threshold']['f1']}\n  regressor MAE={out['monthly_outflow_regressor']['mae']} R2={out['monthly_outflow_regressor']['r2']}"
          f"\n  segmentation silhouette={out['customer_segmentation']['silhouette']}")


if __name__ == "__main__":
    main()
