"""ML evaluation: offline test-set evaluation plus live monitoring against investigator outcomes.

* Offline: ``evaluation.json`` written by ``python -m ml.evaluate_models`` (curves, thresholds,
  calibration, segments, residuals). Served as-is.
* Live feedback: for alerts an investigator has closed (CONFIRMED_SUSPICIOUS / CLEARED), compares the
  classifier's stored probability with the human decision. Small samples are labelled as such.
* Drift: population stability index (PSI) of live classifier scores against the test-set score
  distribution, and standardised mean shift of each numeric feature.
"""
from __future__ import annotations

import json
import math
from datetime import timedelta
from pathlib import Path

from pymongo.database import Database

from app.core.config import get_settings
from app.database import collections as C
from app.utils.helpers import utcnow

MIN_RELIABLE_SAMPLE = 30


def offline() -> dict | None:
    path = Path(get_settings().ml_artifacts_dir) / "evaluation.json"
    return json.loads(path.read_text()) if path.exists() else None


def _psi(expected: list[float], actual: list[float]) -> float:
    eps = 1e-4
    total = 0.0
    for e, a in zip(expected, actual):
        e, a = max(e, eps), max(a, eps)
        total += (a - e) * math.log(a / e)
    return round(total, 4)


def _psi_band(psi: float) -> str:
    return "stable" if psi < 0.1 else "moderate shift" if psi < 0.25 else "significant shift"


def live_feedback(db: Database, threshold: float = 0.5) -> dict:
    pipeline = [
        {"$match": {"status": {"$in": ["CONFIRMED_SUSPICIOUS", "CLEARED"]}}},
        {"$lookup": {"from": C.TRANSACTIONS, "localField": "transaction_id", "foreignField": "_id", "as": "t",
                     "pipeline": [{"$project": {"p": "$risk.ml.probability_suspicious"}}]}},
        {"$project": {"status": 1, "risk_score": 1, "p": {"$first": "$t.p"}}},
    ]
    rows = [r for r in db[C.AML_ALERTS].aggregate(pipeline) if r.get("p") is not None]
    tp = sum(1 for r in rows if r["status"] == "CONFIRMED_SUSPICIOUS" and r["p"] >= threshold)
    fp = sum(1 for r in rows if r["status"] == "CLEARED" and r["p"] >= threshold)
    fn = sum(1 for r in rows if r["status"] == "CONFIRMED_SUSPICIOUS" and r["p"] < threshold)
    tn = sum(1 for r in rows if r["status"] == "CLEARED" and r["p"] < threshold)
    confirmed = [r["p"] for r in rows if r["status"] == "CONFIRMED_SUSPICIOUS"]
    cleared = [r["p"] for r in rows if r["status"] == "CLEARED"]
    rule_precision = round(len(confirmed) / len(rows), 4) if rows else None
    return {
        "closed_alerts_with_ml_score": len(rows), "confirmed": len(confirmed), "cleared": len(cleared), "threshold": threshold,
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "ml_precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "ml_recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "rules_precision": rule_precision,
        "avg_probability_confirmed": round(sum(confirmed) / len(confirmed), 4) if confirmed else None,
        "avg_probability_cleared": round(sum(cleared) / len(cleared), 4) if cleared else None,
        "reliable": len(rows) >= MIN_RELIABLE_SAMPLE,
        "note": ("Labels are investigators' decisions on alerts raised by the rules, so this only covers transactions that alerted "
                 "(it cannot measure missed cases that never alerted)."
                 + ("" if len(rows) >= MIN_RELIABLE_SAMPLE else f" Fewer than {MIN_RELIABLE_SAMPLE} closed alerts: treat as indicative only.")),
    }


def drift(db: Database, days: int = 30) -> dict:
    off = offline()
    if not off:
        return {"available": False, "reason": "Run `python -m ml.evaluate_models` to create the baseline."}
    clf = off["transaction_risk_classifier"]
    since = utcnow() - timedelta(days=days)
    docs = list(db[C.TRANSACTIONS].find({"created_at": {"$gte": since}, "risk.ml.probability_suspicious": {"$ne": None}},
                                        {"risk.ml.probability_suspicious": 1, "risk.ml.features": 1}).limit(50_000))
    n = len(docs)
    if not n:
        return {"available": False, "reason": f"No scored transactions in the last {days} days."}
    bins = clf["score_bins"]
    counts = [0] * (len(bins) - 1)
    for d in docs:
        p = d["risk"]["ml"]["probability_suspicious"]
        for i in range(len(bins) - 1):
            if bins[i] <= p < bins[i + 1] or (i == len(bins) - 2 and p >= bins[i]):
                counts[i] += 1
                break
    actual = [c / n for c in counts]
    psi = _psi(clf["score_distribution"], actual)
    features = []
    for f, base in (clf.get("feature_baseline") or {}).items():
        vals = [d["risk"]["ml"].get("features", {}).get(f) for d in docs]
        vals = [float(v) for v in vals if isinstance(v, (int, float))]
        if not vals or not base.get("std"):
            continue
        mean = sum(vals) / len(vals)
        shift = (mean - base["mean"]) / base["std"]
        features.append({"feature": f, "baseline_mean": base["mean"], "live_mean": round(mean, 4), "shift_in_std": round(shift, 3),
                         "flag": abs(shift) >= 0.5})
    features.sort(key=lambda x: -abs(x["shift_in_std"]))
    return {"available": True, "days": days, "transactions": n, "score_psi": psi, "score_psi_band": _psi_band(psi),
            "score_distribution": [{"bin": f"{bins[i]:.2f}–{bins[i + 1]:.2f}", "baseline": clf["score_distribution"][i], "live": round(actual[i], 6)}
                                   for i in range(len(actual))],
            "feature_shift": features,
            "note": "PSI < 0.1 stable, 0.1–0.25 moderate, > 0.25 significant. Live data here is the synthetic demo database."}


def summary(db: Database, days: int = 30) -> dict:
    return {"offline": offline(), "live_feedback": live_feedback(db), "drift": drift(db, days)}
