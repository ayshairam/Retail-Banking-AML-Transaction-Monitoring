"""ETL orchestration for uploaded files, plus a CLI for offline datasets.

    python -m app.etl.pipeline --input ../data/raw/synthetic_transactions_raw.csv --output ../data/processed
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from bson import ObjectId
from pymongo.database import Database

from app.database import collections as C
from app.etl import extract, load, transform
from app.services import audit_service, storage_service
from app.utils.helpers import serialize, utcnow

log = logging.getLogger(__name__)


def high_risk_countries(db: Database | None) -> set[str]:
    if db is None:
        from app.services.aml.rules import DEFAULT_LOCATIONS
        return {loc["country"] for loc in DEFAULT_LOCATIONS if loc["risk_score"] >= 10}
    return {d["country"] for d in db[C.LOCATION_RISK].find({"risk_score": {"$gte": 10}}, {"country": 1})}


def run_upload(db: Database, data: bytes, filename: str, actor: dict, *, source: str = "UPLOAD") -> dict:
    run_id = ObjectId()
    started = utcnow()
    t0 = time.perf_counter()
    run = {"_id": run_id, "source": source, "filename": filename, "size_bytes": len(data), "status": "RUNNING", "started_at": started,
           "started_by": actor["email"], "storage_backend": storage_service.storage_status()["backend"], "steps": []}
    db[C.ETL_RUNS].insert_one(run)
    steps = []
    try:
        s = time.perf_counter()
        df = extract.read_bytes(data, filename)
        steps.append({"step": "extract", "ms": round((time.perf_counter() - s) * 1000), "rows": len(df)})
        s = time.perf_counter()
        clean, rejected, stats = transform.run(df, high_risk_countries(db))
        steps.append({"step": "transform", "ms": round((time.perf_counter() - s) * 1000), "rows": len(clean)})
        s = time.perf_counter()
        loaded = load.to_mongo(db, clean, run_id)
        steps.append({"step": "load_mongodb", "ms": round((time.perf_counter() - s) * 1000), **loaded})
        s = time.perf_counter()
        files = load.to_storage(run_id, filename, data, clean, rejected)
        steps.append({"step": "load_storage", "ms": round((time.perf_counter() - s) * 1000), "backend": files["raw"]["backend"]})
        preview = [{k: ("" if v is None or (isinstance(v, float) and v != v) or str(v) in ("nan", "NaT", "None") else str(v)) for k, v in r.items()}
                   for r in rejected.head(50).to_dict("records")]
        db[C.ETL_RUNS].update_one({"_id": run_id}, {"$set": {
            "status": "COMPLETED", "finished_at": utcnow(), "duration_ms": round((time.perf_counter() - t0) * 1000), "stats": stats,
            "load": loaded, "files": files, "steps": steps, "rejected_preview": preview}})
        audit_service.record(db, action="ETL_RUN_COMPLETED", actor=actor, entity_type="etl_run", entity_id=run_id,
                             details={"file": filename, "valid": stats["rows_valid"], "rejected": stats["rows_rejected"]})
    except Exception as exc:
        db[C.ETL_RUNS].update_one({"_id": run_id}, {"$set": {"status": "FAILED", "finished_at": utcnow(), "error": getattr(exc, "message", str(exc)),
                                                             "steps": steps}})
        audit_service.record(db, action="ETL_RUN_FAILED", actor=actor, entity_type="etl_run", entity_id=run_id, details={"error": str(exc)[:300]})
        raise
    return serialize(db[C.ETL_RUNS].find_one({"_id": run_id}))


def main() -> None:
    ap = argparse.ArgumentParser(description="CBA platform offline ETL (Pandas)")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    df = extract.read_path(args.input)
    clean, rejected, stats = transform.run(df, high_risk_countries(None))
    clean.drop(columns=["screening_flags"]).to_csv(out / "transactions_clean.csv", index=False)
    rejected.to_csv(out / "transactions_rejected.csv", index=False)
    transform.daily_aggregates(clean).to_csv(out / "daily_aggregates.csv", index=False)
    transform.customer_monthly(clean).to_csv(out / "customer_monthly.csv", index=False)
    stats["duration_seconds"] = round(time.perf_counter() - t0, 2)
    (out / "etl_report.json").write_text(json.dumps(stats, indent=2, default=str))
    print(json.dumps(stats, indent=2, default=str))


if __name__ == "__main__":
    main()
