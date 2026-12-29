"""PySpark job orchestration: pre-flight checks, background execution and recovery.

Fixes for running inside Docker:
* checks that PySpark is installed and a Java runtime exists *before* a job is queued,
  so the UI gets an actionable message instead of a run stuck in RUNNING;
* reads datasets from ``DATA_DIR/raw`` (read-only mount) and writes outputs to a writable
  directory (``SPARK_OUTPUT_DIR``, default ``<storage>/spark``) instead of the bind mount;
* any failure (timeout, crash, missing report) marks the run FAILED with the reason;
* runs left in RUNNING by a container restart are marked FAILED on the next check.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path

from pymongo.database import Database

from app.core.config import BASE_DIR, get_settings
from app.database import collections as C
from app.database.mongo import get_db
from app.utils.helpers import utcnow

_lock = threading.Lock()


def raw_dir() -> Path:
    return Path(get_settings().data_dir) / "raw"


def output_root() -> Path:
    s = get_settings()
    return Path(s.spark_output_dir) if s.spark_output_dir else Path(s.local_storage_dir) / "spark"


def _java() -> str | None:
    home = os.environ.get("JAVA_HOME")
    if home and (Path(home) / "bin" / "java").exists():
        return str(Path(home) / "bin" / "java")
    return shutil.which("java")


def status() -> dict:
    """Whether a PySpark job can run in this process's environment, and why not."""
    pyspark = importlib.util.find_spec("pyspark") is not None
    java = _java()
    out_root = output_root()
    writable = True
    try:
        out_root.mkdir(parents=True, exist_ok=True)
        probe = out_root / ".write_test"
        probe.write_text("ok")
        probe.unlink()
    except OSError:
        writable = False
    problems = []
    if not pyspark:
        problems.append("PySpark is not installed. In Docker, build the backend with INSTALL_SPARK=true (the default in docker-compose.yml); "
                        "locally run `pip install -r requirements-dev.txt`.")
    if not java:
        problems.append("No Java runtime was found. PySpark 4 needs Java 17 or 21 (the Docker image installs it when INSTALL_SPARK=true).")
    if not writable:
        problems.append(f"The Spark output folder {out_root} is not writable. Set SPARK_OUTPUT_DIR to a writable path or volume.")
    if not raw_dir().exists():
        problems.append(f"The dataset folder {raw_dir()} does not exist. In Docker, mount ./data to /data (see docker-compose.yml).")
    return {"available": not problems, "pyspark_installed": pyspark, "java": java, "output_dir": str(out_root),
            "output_writable": writable, "dataset_dir": str(raw_dir()), "problems": problems}


REQUIRED_COLUMNS = ("txn_id", "timestamp", "type", "amount", "currency", "channel", "country")


def missing_columns(path: Path) -> list[str]:
    """Columns the Spark job needs that the CSV header doesn't have (checked before starting a JVM)."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            header = {h.strip().lower() for h in next(csv.reader(fh), [])}
    except (OSError, UnicodeDecodeError):
        return list(REQUIRED_COLUMNS)
    return [c for c in REQUIRED_COLUMNS if c not in header]


def datasets() -> list[dict]:
    """Transaction CSVs in data/raw that the Spark job can process (other CSVs, e.g. customer lists, are skipped)."""
    d = raw_dir()
    if not d.exists():
        return []
    return [{"name": p.name, "size_mb": round(p.stat().st_size / 1e6, 1)} for p in sorted(d.glob("*.csv"), key=lambda p: -p.stat().st_size)
            if not missing_columns(p)]


def recover_stale(db: Database) -> int:
    """Mark runs that can no longer be running (process restarted / exceeded timeout) as FAILED."""
    limit = get_settings().spark_timeout_seconds + 300
    cutoff = utcnow() - timedelta(seconds=limit)
    flt = {"source": "PYSPARK", "status": "RUNNING"}
    if not _lock.locked():  # nothing running in this process, so any RUNNING run was interrupted
        res = db[C.ETL_RUNS].update_many(flt, {"$set": {"status": "FAILED", "finished_at": utcnow(),
                                                       "error": "The job was interrupted (API restarted) before it finished."}})
    else:
        res = db[C.ETL_RUNS].update_many({**flt, "started_at": {"$lt": cutoff}},
                                         {"$set": {"status": "FAILED", "finished_at": utcnow(), "error": "The job exceeded its time limit."}})
    return res.modified_count


def _finish(run_id, **fields) -> None:
    get_db()[C.ETL_RUNS].update_one({"_id": run_id}, {"$set": {"finished_at": utcnow(), **fields}})


def _worker(run_id, input_path: str, output: str) -> None:
    s = get_settings()
    env = {**os.environ, "SPARK_DRIVER_MEMORY": s.spark_driver_memory, "PYSPARK_PYTHON": sys.executable,
           "SPARK_LOCAL_IP": os.environ.get("SPARK_LOCAL_IP", "127.0.0.1")}
    try:
        proc = subprocess.run([sys.executable, "-m", "app.etl.spark_job", "--input", input_path, "--output", output],
                              cwd=str(BASE_DIR), capture_output=True, text=True, timeout=s.spark_timeout_seconds, env=env)
        log_tail = (proc.stdout + "\n" + proc.stderr)[-4000:]
        report = None
        if proc.returncode == 0:
            try:
                report = json.loads((Path(output) / "spark_report.json").read_text())
            except (OSError, ValueError):
                report = None
        if proc.returncode == 0 and report:
            daily = _daily_preview(Path(output) / "daily")
            _finish(run_id, status="COMPLETED", spark_report=report, daily_preview=daily, log_tail=log_tail[-1500:])
        else:
            reason = "Spark exited with code %s." % proc.returncode if proc.returncode else "Spark finished without writing spark_report.json."
            cause = [ln.strip() for ln in proc.stderr.splitlines() if re.search(r"(Exception|Error)(\]|:)", ln)]
            if cause:
                reason += " " + cause[-1][:400]
            _finish(run_id, status="FAILED", error=reason, log_tail=log_tail)
    except subprocess.TimeoutExpired:
        _finish(run_id, status="FAILED", error=f"The job exceeded {s.spark_timeout_seconds} seconds and was stopped.")
    except Exception as exc:  # never leave a run stuck in RUNNING
        _finish(run_id, status="FAILED", error=f"{exc.__class__.__name__}: {exc}")
    finally:
        _lock.release()


def _daily_preview(folder: Path, limit: int = 120) -> list[dict]:
    """First rows of the daily aggregate written by Spark (single CSV part file)."""
    import csv
    parts = sorted(folder.glob("part-*.csv")) if folder.exists() else []
    if not parts:
        return []
    with parts[0].open(newline="") as fh:
        rows = list(csv.DictReader(fh))[:limit]
    out = []
    for r in rows:
        out.append({"date": r.get("date"), "transactions": int(float(r.get("transactions") or 0)), "volume": float(r.get("volume") or 0),
                    "flagged": int(float(r.get("flagged") or 0))})
    return out


def start(db: Database, dataset: str, user: dict) -> dict:
    from app.core.exceptions import BusinessRuleError, NotFoundError, ServiceUnavailableError

    st = status()
    if not st["available"]:
        raise ServiceUnavailableError("PySpark can't run here: " + " ".join(st["problems"]), code="SPARK_UNAVAILABLE")
    path = raw_dir() / dataset
    if path.parent.resolve() != raw_dir().resolve() or not path.exists():
        raise NotFoundError("Dataset not found in data/raw.")
    if missing := missing_columns(path):
        raise BusinessRuleError(f"{dataset} is not a transaction file: it has no {', '.join(missing)} column(s).", code="SPARK_BAD_DATASET")
    recover_stale(db)
    if not _lock.acquire(blocking=False):
        raise BusinessRuleError("A PySpark job is already running. Wait for it to finish.", code="SPARK_BUSY")
    try:
        run = {"source": "PYSPARK", "filename": dataset, "size_bytes": path.stat().st_size, "status": "RUNNING", "started_at": utcnow(),
               "started_by": user["email"]}
        run["_id"] = db[C.ETL_RUNS].insert_one(run).inserted_id
        out = output_root() / str(run["_id"])
        db[C.ETL_RUNS].update_one({"_id": run["_id"]}, {"$set": {"output_dir": str(out)}})
        threading.Thread(target=_worker, args=(run["_id"], str(path), str(out)), daemon=True).start()
    except Exception:
        _lock.release()
        raise
    return run
