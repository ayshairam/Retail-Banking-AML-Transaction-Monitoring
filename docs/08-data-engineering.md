# 8. Data Engineering Documentation

## 8.1 Overview
```
CSV/XLSX upload (UI or API)        data/raw/*.csv (offline)        synthetic_transactions_large.csv
          │                                 │                                │
          ▼                                 ▼                                ▼
  Pandas ETL (app/etl)  ◀────────── same transform code ─────────▶   PySpark job (app/etl/spark_job.py)
  extract → transform → load                                         read → clean → validate → screen → aggregate
          │                                                                  │
  MongoDB: etl_runs, imported_transactions,                         Parquet/CSV outputs + MongoDB aggregates
  analytics_daily, analytics_customer_monthly                       + run record in etl_runs
          │                                                                  │
  Storage: S3 (if S3_BUCKET set) else local storage/ — the run records which backend was really used
```

## 8.2 Pandas ETL
**Extract** (`extract.py`): CSV or XLSX (upload ≤ 50 MB, ≤ 2,000,000 rows — larger files go to the PySpark job), header normalisation and column aliasing (e.g. `Amount (INR)` → `amount`), required-column check with a clear error.

**Transform** (`transform.py`):
| Problem | Handling |
|---|---|
| Exact duplicates / repeated IDs | Removed, counted |
| Type aliases (`trf`, `dep`, …) | Mapped to DEPOSIT/WITHDRAWAL/TRANSFER/PAYMENT |
| Amounts as text with separators | Parsed, counted as reformatted |
| Missing/invalid amount or timestamp, amount ≤ 0 | **Rejected** with reason (kept in rejected file) |
| Mixed date formats | Parsed with explicit formats, normalised to UTC |
| Missing channel/country/counterparty/description/currency | Imputed with `UNKNOWN` / `IN` / empty / empty / `INR`, counted |
| Screening | Flags: large (> ₹10 lakh), structuring (3+ near-threshold ₹9–10 lakh transactions by one customer in a day), high-risk country (risk score ≥ 10 in `location_risk`), night cash (cash ≥ ₹2 lakh between 00:00 and 04:59) |

**Load** (`load.py`): bulk upsert to `imported_transactions` (unique `source_txn_id`), daily and customer-monthly aggregates; raw, clean and rejected files to storage. Every step's duration and row counts are stored on the run (`etl_runs.steps`).

**Measured result** on `synthetic_transactions_raw.csv` (offline CLI, `data/processed/etl_report.json`):
| Metric | Value |
|---|---|
| Rows extracted | 110,609 |
| Exact duplicates removed | 1,635 |
| Amounts reformatted | 1,907 |
| Nulls imputed | channel 1,058 · country 499 · counterparty 37,767 · description 53 |
| Rejected | 313 (invalid amount 199, invalid timestamp 114) |
| Valid rows | 108,661 |
| Flagged | 273 (large 63, structuring 102, high-risk country 51, night cash 60) |
| Total volume | ₹3,49,62,39,339.94 |
| Duration | 5.54 s |

## 8.3 PySpark batch job
`backend/app/etl/spark_job.py` — same rules expressed in Spark SQL functions; Spark 4 ANSI mode handled with `try_cast` / `try_to_timestamp`. Run from the Data & ETL page (PySpark tab, background job with status) or CLI:
```
cd backend && python -m app.etl.spark_job --input ../data/raw/synthetic_transactions_large.csv --output ../data/processed/spark/cli_test
```
**Measured run** (local[*], container CPU, 1,120,656-row file generated with 10,000 customers):
| Metric | Value |
|---|---|
| Raw rows | 1,120,656 |
| Valid rows | 1,100,840 |
| Removed as duplicate or rejected | 19,816 (of which validation rejects 3,255) |
| Flagged | 2,259 |
| Aggregates | daily 365 · customer-monthly 114,632 · country 9 · monthly-by-type 48 |
| Duration | 94.0 s (CLI) · 96.5 s (same job started from the UI, run recorded in `etl_runs`) |

On AWS the same job can run on EMR Serverless or a larger EC2 instance reading `s3a://` paths; this was not executed (no AWS account available in the build environment).

## 8.4 Data quality and lineage
- Every run is recorded (`etl_runs`) with file name, size, user, storage backend, step timings, stats, rejected-row preview and download links.
- Rejected rows are never silently dropped — downloadable with reasons.
- Imported rows carry `etl_run_id`; the Data & ETL analytics tab aggregates only imported data, separate from live banking transactions.

## 8.5 S3 layout (when `S3_BUCKET` is set)
```
s3://<bucket>/sentinelbank/etl/<run_id>/raw/<file>
                          /etl/<run_id>/processed/clean_transactions.csv
                          /etl/<run_id>/rejected/rejected_rows.csv
                          /reports/ai/<yyyy>/<mm>/<report_id>.pdf   (archived approved AI reports)
                          /landing/                          (drop zone watched by the Lambda validator)
                          /validation/<file>.json            (Lambda output)
```
Without a bucket, the same layout is written under `backend/storage/` and the UI says "local storage".
