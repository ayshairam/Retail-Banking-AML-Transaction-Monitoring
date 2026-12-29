"""Machine learning: model registry/metrics, live predictions and EDA figures."""
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import Field
from pymongo.database import Database

from app.core.config import get_settings
from app.core.deps import db_dep, require_permission
from app.core.exceptions import NotFoundError
from app.database import collections as C
from app.ml_models.features import FEATURE_DESCRIPTIONS
from app.schemas.common import StrictModel
from app.services import audit_service, ml_service
from app.utils.helpers import oid, serialize, utcnow

router = APIRouter(prefix="/ml", tags=["Machine learning"])


class TxnFeatures(StrictModel):
    amount: float = Field(gt=0, le=100_000_000)
    txn_type: Literal["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"]
    channel: Literal["WEB", "MOBILE", "BRANCH", "ATM"]
    hour: int = Field(ge=0, le=23)
    is_weekend: bool = False
    country_risk: int = Field(0, ge=0, le=15, description="Location risk score")
    is_international: bool = False
    txn_count_1h: int = Field(1, ge=1, le=500)
    txn_count_24h: int = Field(1, ge=1, le=2000)
    amount_to_avg_ratio: float = Field(1.0, ge=0, le=10_000)
    account_age_days: float = Field(365, ge=0, le=36500)
    customer_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    monthly_income: float = Field(50_000, gt=0, le=100_000_000)
    days_since_last_activity: float = Field(1, ge=0, le=36500)
    inflow_48h: float = Field(0, ge=0, le=1_000_000_000)


class OutflowFeatures(StrictModel):
    lag1_outflow: float = Field(ge=0)
    lag2_outflow: float = Field(ge=0)
    lag3_outflow: float = Field(ge=0)
    lag1_inflow: float = Field(ge=0)
    lag1_txn_count: float = Field(ge=0)
    annual_income: float = Field(ge=0)
    risk_num: int = Field(0, ge=0, le=3)


class SegmentFeatures(StrictModel):
    avg_amount: float = Field(gt=0)
    txns_per_month: float = Field(ge=0)
    international_share: float = Field(ge=0, le=1)
    cash_share: float = Field(ge=0, le=1)
    night_share: float = Field(ge=0, le=1)
    annual_income: float = Field(ge=0)


def _log(db: Database, model: str, inputs: dict, output: dict, user: dict) -> None:
    db[C.ML_PREDICTIONS].insert_one({"model": model, "inputs": inputs, "output": output, "user": user["email"], "created_at": utcnow()})


@router.get("/models")
def models(user: dict = Depends(require_permission("analytics:read"))):
    return {"status": ml_service.status(), "metrics": ml_service.metrics(), "feature_descriptions": FEATURE_DESCRIPTIONS}


@router.get("/evaluation")
def evaluation(days: int = 30, user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    """Offline test-set evaluation, live feedback from investigator decisions, and score/feature drift."""
    from app.services import ml_evaluation_service
    return ml_evaluation_service.summary(db, max(7, min(days, 365)))


@router.post("/predict/transaction")
def predict_transaction(body: TxnFeatures, user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    import math
    from app.ml_models.features import RISK_LEVEL_NUM
    f = {"log_amount": math.log1p(body.amount), "hour": body.hour, "is_weekend": int(body.is_weekend), "is_international": int(body.is_international),
         "location_risk": float(body.country_risk), "txn_count_1h": body.txn_count_1h, "txn_count_24h": body.txn_count_24h,
         "amount_to_avg_ratio": body.amount_to_avg_ratio, "account_age_days": body.account_age_days,
         "customer_risk_num": RISK_LEVEL_NUM[body.customer_risk], "near_threshold": int(900_000 <= body.amount < 1_000_000),
         "amount_to_income_ratio": body.amount / body.monthly_income, "days_since_last_activity": body.days_since_last_activity,
         "inflow_48h_log": math.log1p(body.inflow_48h), "txn_type": body.txn_type, "channel": body.channel}
    out = ml_service.predict_transaction(f)
    out["features"] = f
    out["limitations"] = ("Trained on labelled synthetic data generated for this project; it estimates similarity to known typologies, "
                          "is one input to the risk decision, and must not be used alone to accuse a customer.")
    _log(db, "transaction_risk_classifier", body.model_dump(), {k: v for k, v in out.items() if k != "features"}, user)
    return out


@router.get("/predict/transaction/{txn_id}")
def rescore_transaction(txn_id: str, user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    t = db[C.TRANSACTIONS].find_one({"_id": oid(txn_id, "Transaction")})
    if not t or not t.get("risk", {}).get("ml", {}).get("features"):
        raise NotFoundError("Transaction or its stored features not found.")
    out = ml_service.predict_transaction(t["risk"]["ml"]["features"])
    return {**out, "features": t["risk"]["ml"]["features"], "stored_prediction": {k: v for k, v in t["risk"]["ml"].items() if k != "features"}}


@router.post("/predict/outflow")
def predict_outflow(body: OutflowFeatures, user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    out = ml_service.predict_monthly_outflow(body.model_dump())
    _log(db, "monthly_outflow_regressor", body.model_dump(), out, user)
    return out


@router.post("/predict/segment")
def predict_segment(body: SegmentFeatures, user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    import math
    f = {"log_avg_amount": math.log1p(body.avg_amount), "txns_per_month": body.txns_per_month, "international_share": body.international_share,
         "cash_share": body.cash_share, "night_share": body.night_share, "log_income": math.log1p(body.annual_income)}
    out = ml_service.assign_segment(f)
    _log(db, "customer_segmentation", body.model_dump(), out, user)
    return out


@router.get("/predictions")
def recent_predictions(user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    return serialize(list(db[C.ML_PREDICTIONS].find({}).sort("created_at", -1).limit(20)))


@router.post("/reload")
def reload_models(user: dict = Depends(require_permission("ml:manage")), db: Database = Depends(db_dep)):
    ml_service.reload_all()
    audit_service.record(db, action="ML_MODELS_RELOADED", actor=user, entity_type="ml_model")
    return ml_service.status()


@router.get("/figures/{name}")
def figure(name: str, user: dict = Depends(require_permission("analytics:read"))):
    base = Path(get_settings().ml_artifacts_dir) / "figures"
    path = (base / name).resolve()
    if path.parent != base.resolve() or path.suffix != ".png" or not path.exists():
        raise NotFoundError("Figure not found.")
    return FileResponse(path, media_type="image/png")
