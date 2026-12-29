"""AML evaluation pipeline: rules -> risk score -> ML prediction -> decision."""
from __future__ import annotations

import logging

from pymongo.database import Database

from app.database import collections as C
from app.ml_models import features as feat
from app.services import ml_service, settings_service
from app.services.aml.context import TxnContext
from app.services.aml.risk_scoring import score as risk_score
from app.services.aml.rules import RULE_TYPES

log = logging.getLogger(__name__)
SEVERITY_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def max_severity(*sevs: str) -> str:
    return max(sevs, key=lambda s: SEVERITY_RANK[s])


def build_context(db: Database, txn: dict, customer: dict, account: dict) -> TxnContext:
    rules = list(db[C.AML_RULES].find({}))
    # Parameters of the first *enabled* rule of each type feed the risk score (fall back to any).
    params: dict[str, dict] = {}
    for r in sorted(rules, key=lambda r: not r["enabled"]):
        params.setdefault(r["rule_type"], r["parameters"])
    loc = db[C.LOCATION_RISK].find_one({"country": txn.get("location_country", "IN")})
    ctx = TxnContext(txn=txn, customer=customer, account=account, location=loc, rule_params=params, db=db)
    ctx._cache["rules"] = rules
    return ctx


def evaluate(db: Database, ctx: TxnContext) -> dict:
    triggered = []
    for rule in ctx._cache["rules"]:
        if not rule["enabled"]:
            continue
        impl = RULE_TYPES.get(rule["rule_type"])
        if not impl:
            log.warning("Unknown rule type %s on rule %s", rule["rule_type"], rule["code"])
            continue
        try:
            res = impl.evaluate(ctx, rule["parameters"])
        except Exception:  # a broken rule must not stop the others
            log.exception("Rule %s failed", rule["code"])
            continue
        if res.triggered:
            triggered.append({"rule_id": rule["_id"], "code": rule["code"], "name": rule["name"], "rule_type": rule["rule_type"],
                              "severity": rule["severity"], "score_weight": rule["score_weight"], "reason": res.reason,
                              "evidence": res.evidence, "rule_version": rule.get("version", 1)})

    features = feat.from_context(ctx)
    ml = ml_service.try_predict_transaction(features)
    ml["features"] = features
    risk = risk_score(ctx, [t["score_weight"] for t in triggered], ml.get("probability_suspicious") if ml.get("available") else None)

    cfg = settings_service.get_all(db)
    reasons = []
    severity = None
    if triggered:
        reasons.append("RULES")
        severity = max_severity(risk["level"], *[t["severity"] for t in triggered])
    if ml.get("available") and ml["probability_suspicious"] >= cfg["alert_ml_probability_threshold"]:
        reasons.append("ML_MODEL")
        ml_sev = "HIGH" if ml["probability_suspicious"] >= 0.95 else "MEDIUM"
        severity = max_severity(severity, ml_sev) if severity else ml_sev
    if risk["score"] >= cfg["alert_min_risk_score_without_rule"]:
        reasons.append("RISK_SCORE")
        severity = max_severity(severity, risk["level"]) if severity else risk["level"]

    hold = bool(cfg["hold_enabled"] and risk["score"] >= cfg["hold_risk_score_threshold"])
    return {
        "triggered_rules": triggered,
        "risk": risk,
        "ml": ml,
        "alert": bool(reasons),
        "alert_reasons": reasons,
        "severity": severity,
        "hold": hold,
        "settings_snapshot": cfg,
    }
