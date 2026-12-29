"""Load: write cleaned records to MongoDB (with $merge-based aggregates) and files to S3/local storage."""
from __future__ import annotations

import io

import pandas as pd
from bson import ObjectId
from pymongo import UpdateOne
from pymongo.database import Database

from app.database import collections as C
from app.services import storage_service
from app.utils.helpers import utcnow


def to_mongo(db: Database, df: pd.DataFrame, run_id: ObjectId) -> dict:
    if df.empty:
        return {"upserted": 0, "modified": 0}
    now = utcnow()
    ops = []
    cols = ["txn_id", "timestamp", "customer_ref", "account_ref", "type", "amount", "currency", "channel", "country", "counterparty_ref",
            "description", "date", "month", "hour", "is_weekend", "is_international", "is_cash", "direction", "amount_band", "near_threshold",
            "screening_flags", "is_flagged"]
    for rec in df[cols].to_dict("records"):
        rec["timestamp"] = rec["timestamp"].to_pydatetime()
        rec = {k: (v.item() if hasattr(v, "item") else v) for k, v in rec.items()}
        src = rec.pop("txn_id")
        ops.append(UpdateOne({"source_txn_id": src}, {"$set": {**rec, "etl_run_id": run_id, "loaded_at": now}, "$setOnInsert": {"source_txn_id": src}},
                             upsert=True))
    upserted = modified = 0
    for i in range(0, len(ops), 5000):
        res = db[C.IMPORTED_TRANSACTIONS].bulk_write(ops[i:i + 5000], ordered=False)
        upserted += res.upserted_count
        modified += res.modified_count
    refresh_aggregates(db, sorted(df["date"].unique().tolist()), sorted(df["customer_ref"].unique().tolist()))
    return {"upserted": upserted, "modified": modified}


def refresh_aggregates(db: Database, dates: list[str], customers: list[str]) -> None:
    """Recompute analytics collections from *all* imported data for affected keys (idempotent re-runs)."""
    db[C.IMPORTED_TRANSACTIONS].aggregate([
        {"$match": {"date": {"$in": dates}}},
        {"$group": {"_id": "$date", "transactions": {"$sum": 1}, "volume": {"$sum": "$amount"}, "avg_amount": {"$avg": "$amount"},
                    "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}, "international": {"$sum": {"$cond": ["$is_international", 1, 0]}},
                    "customers": {"$addToSet": "$customer_ref"}}},
        {"$project": {"_id": 0, "date": "$_id", "source": "etl", "transactions": 1, "volume": {"$round": ["$volume", 2]},
                      "avg_amount": {"$round": ["$avg_amount", 2]}, "flagged": 1, "international": 1, "customers": {"$size": "$customers"},
                      "refreshed_at": "$$NOW"}},
        {"$merge": {"into": C.ANALYTICS_DAILY, "on": ["date", "source"], "whenMatched": "replace", "whenNotMatched": "insert"}},
    ])
    for i in range(0, len(customers), 2000):
        db[C.IMPORTED_TRANSACTIONS].aggregate([
            {"$match": {"customer_ref": {"$in": customers[i:i + 2000]}}},
            {"$group": {"_id": {"c": "$customer_ref", "m": "$month"},
                        "inflow": {"$sum": {"$cond": [{"$eq": ["$direction", "CREDIT"]}, "$amount", 0]}},
                        "outflow": {"$sum": {"$cond": [{"$eq": ["$direction", "DEBIT"]}, "$amount", 0]}},
                        "txn_count": {"$sum": 1}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}}},
            {"$project": {"_id": 0, "customer_ref": "$_id.c", "month": "$_id.m", "inflow": {"$round": ["$inflow", 2]},
                          "outflow": {"$round": ["$outflow", 2]}, "txn_count": 1, "flagged": 1, "refreshed_at": "$$NOW"}},
            {"$merge": {"into": C.ANALYTICS_CUSTOMER_MONTHLY, "on": ["customer_ref", "month"], "whenMatched": "replace", "whenNotMatched": "insert"}},
        ])


def to_storage(run_id: ObjectId, name: str, raw: bytes, clean: pd.DataFrame, rejected: pd.DataFrame) -> dict:
    base = f"etl/{run_id}"
    out = {"raw": storage_service.save_bytes(f"{base}/raw/{name}", raw, "text/csv" if name.lower().endswith(".csv") else "application/octet-stream")}
    buf = io.StringIO()
    clean.drop(columns=["screening_flags"], errors="ignore").to_csv(buf, index=False)
    out["processed"] = storage_service.save_bytes(f"{base}/processed/clean_transactions.csv", buf.getvalue().encode(), "text/csv")
    if not rejected.empty:
        rbuf = io.StringIO()
        rejected.to_csv(rbuf, index=False)
        out["rejected"] = storage_service.save_bytes(f"{base}/rejected/rejected_rows.csv", rbuf.getvalue().encode(), "text/csv")
    return out
