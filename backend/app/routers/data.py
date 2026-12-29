"""Data upload, ETL runs, PySpark jobs and imported-data analytics."""
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from pymongo.database import Database

from app.core.deps import db_dep, require_permission
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.database import collections as C
from app.etl import pipeline
from app.services import audit_service, spark_service, storage_service
from app.utils.helpers import oid, paginate, serialize, utcnow

router = APIRouter(prefix="/data", tags=["Data engineering"])
MAX_UPLOAD = 50 * 1024 * 1024

TEMPLATE = ("txn_id,timestamp,customer_ref,account_ref,type,amount,currency,channel,country,counterparty_ref,description\n"
            "EXT-0001,2026-10-01 09:15:00,CUST-1001,ACC-551001,DEPOSIT,25000,INR,BRANCH,IN,,Salary\n"
            "EXT-0002,2026-10-01 18:40:00,CUST-1001,ACC-551001,UPI,1250.50,INR,MOBILE,IN,MERCHANT-77,Groceries\n"
            "EXT-0003,02/10/2026 11:05,CUST-1002,ACC-551002,NEFT,\"9,50,000\",INR,WEB,IN,CUST-2001,Supplier payment\n")


@router.get("/template")
def template(user: dict = Depends(require_permission("etl:run"))):
    return Response(TEMPLATE, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="cba_import_template.csv"'})


@router.post("/upload", status_code=201)
async def upload(file: UploadFile = File(...), user: dict = Depends(require_permission("etl:run")), db: Database = Depends(db_dep)):
    name = Path(file.filename or "upload.csv").name
    if not name.lower().endswith((".csv", ".xlsx", ".xls")):
        raise BusinessRuleError("Only .csv, .xlsx and .xls files are supported.", code="UNSUPPORTED_FILE")
    data = await file.read()
    if not data:
        raise BusinessRuleError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD:
        raise BusinessRuleError("Files are limited to 50 MB. Use the PySpark job for larger datasets.", code="FILE_TOO_LARGE")
    # Pandas work is CPU-bound; run it off the event loop.
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(pipeline.run_upload, db, data, name, user)


@router.get("/runs")
def runs(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), user: dict = Depends(require_permission("etl:run")),
         db: Database = Depends(db_dep)):
    total = db[C.ETL_RUNS].count_documents({})
    items = list(db[C.ETL_RUNS].find({}, {"rejected_preview": 0}).sort("started_at", -1).skip((page - 1) * page_size).limit(page_size))
    return {"items": serialize(items), "storage": storage_service.storage_status(), **paginate(page, page_size, total)}


@router.get("/runs/{run_id}")
def run_detail(run_id: str, user: dict = Depends(require_permission("etl:run")), db: Database = Depends(db_dep)):
    run = db[C.ETL_RUNS].find_one({"_id": oid(run_id, "ETL run")})
    if not run:
        raise NotFoundError("ETL run not found.")
    sample = list(db[C.IMPORTED_TRANSACTIONS].find({"etl_run_id": run["_id"]}).sort("is_flagged", -1).limit(25))
    out = serialize(run)
    out["sample_records"] = serialize(sample)
    return out


@router.get("/runs/{run_id}/files/{kind}")
def run_file(run_id: str, kind: str, user: dict = Depends(require_permission("etl:run")), db: Database = Depends(db_dep)):
    run = db[C.ETL_RUNS].find_one({"_id": oid(run_id, "ETL run")})
    if not run or kind not in (run.get("files") or {}):
        raise NotFoundError("File not found for this run.")
    data = storage_service.read_bytes(run["files"][kind])
    fname = run["files"][kind]["key"].rsplit("/", 1)[-1]
    return Response(data, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{kind}_{fname}"'})


@router.get("/analytics")
def imported_analytics(user: dict = Depends(require_permission("etl:run")), db: Database = Depends(db_dep)):
    daily = list(db[C.ANALYTICS_DAILY].find({"source": "etl"}, {"_id": 0}).sort("date", 1))
    totals = list(db[C.IMPORTED_TRANSACTIONS].aggregate([
        {"$group": {"_id": None, "n": {"$sum": 1}, "vol": {"$sum": "$amount"}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}},
                    "customers": {"$addToSet": "$customer_ref"}}},
        {"$project": {"n": 1, "vol": 1, "flagged": 1, "customers": {"$size": "$customers"}}}]))
    flags = list(db[C.IMPORTED_TRANSACTIONS].aggregate([{"$unwind": "$screening_flags"}, {"$group": {"_id": "$screening_flags", "n": {"$sum": 1}}}]))
    by_type = list(db[C.IMPORTED_TRANSACTIONS].aggregate([{"$group": {"_id": "$type", "n": {"$sum": 1}, "vol": {"$sum": "$amount"}}}]))
    t = totals[0] if totals else {"n": 0, "vol": 0, "flagged": 0, "customers": 0}
    return serialize({"totals": {"transactions": t["n"], "volume": round(t["vol"], 2), "flagged": t["flagged"], "customers": t["customers"]},
                      "daily": daily, "screening_flags": [{"flag": f["_id"], "count": f["n"]} for f in flags],
                      "by_type": [{"type": b["_id"], "count": b["n"], "volume": round(b["vol"], 2)} for b in by_type]})


# ------------------------------------------------------------------ PySpark
@router.get("/spark/status")
def spark_status(user: dict = Depends(require_permission("etl:run")), db: Database = Depends(db_dep)):
    spark_service.recover_stale(db)
    return spark_service.status()


@router.get("/spark/datasets")
def spark_datasets(user: dict = Depends(require_permission("etl:run"))):
    return spark_service.datasets()


@router.post("/spark/run", status_code=202)
def spark_run(dataset: str = Query(..., pattern=r"^[A-Za-z0-9_.-]+\.csv$"), user: dict = Depends(require_permission("etl:run")),
              db: Database = Depends(db_dep)):
    run = spark_service.start(db, dataset, user)
    audit_service.record(db, action="SPARK_JOB_STARTED", actor=user, entity_type="etl_run", entity_id=run["_id"], details={"dataset": dataset})
    return serialize(run)
