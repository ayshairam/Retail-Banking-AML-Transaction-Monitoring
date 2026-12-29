"""AWS Lambda: validate transaction files dropped into the S3 landing prefix.

Trigger: S3 ObjectCreated on  s3://<bucket>/<prefix>/landing/*.csv
Action : streams the CSV, checks the header and every row against the same basic rules as the
         Pandas ETL (required columns, positive numeric amount, known type, parseable timestamp),
         then writes a JSON validation report to <prefix>/validation/<file>.json and logs a
         one-line JSON summary (picked up by CloudWatch Logs; a metric filter can alarm on
         "status":"REJECTED").
The heavy cleaning/loading still happens in the API's ETL pipeline; this function is the cheap,
serverless gatekeeper. Standard library + boto3 only (boto3 is provided by the Lambda runtime).
"""
import csv
import io
import json
import logging
import os
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import boto3

log = logging.getLogger()
log.setLevel(logging.INFO)
s3 = boto3.client("s3")

REQUIRED = {"txn_id", "timestamp", "customer_ref", "account_ref", "type", "amount"}
TYPES = {"DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT", "CREDIT", "DEBIT", "CASH_DEPOSIT", "CASH_WITHDRAWAL"}
MAX_ERRORS_LISTED = 50
REJECT_IF_ERROR_RATE_ABOVE = float(os.getenv("REJECT_IF_ERROR_RATE_ABOVE", "0.2"))


def _parse_ts(v: str) -> bool:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d"):
        try:
            datetime.strptime(v.strip(), fmt)
            return True
        except ValueError:
            continue
    return False


def _amount(v: str) -> float | None:
    try:
        return float(v.replace("₹", "").replace(",", "").replace("INR", "").strip())
    except (ValueError, AttributeError):
        return None


def validate_stream(text_stream) -> dict:
    reader = csv.DictReader(text_stream)
    header = {h.strip().lower() for h in (reader.fieldnames or [])}
    missing = sorted(REQUIRED - header)
    if missing:
        return {"status": "REJECTED", "reason": f"missing columns: {', '.join(missing)}", "rows": 0, "invalid_rows": 0, "errors": []}
    rows = invalid = 0
    errors = []
    for i, row in enumerate(reader, start=2):
        rows += 1
        row = {k.strip().lower(): (v or "") for k, v in row.items() if k}
        problems = []
        if not row["txn_id"].strip():
            problems.append("missing txn_id")
        amt = _amount(row["amount"])
        if amt is None or amt <= 0:
            problems.append("amount not a positive number")
        if row["type"].strip().upper() not in TYPES:
            problems.append(f"unknown type '{row['type']}'")
        if not _parse_ts(row["timestamp"]):
            problems.append("unparseable timestamp")
        if problems:
            invalid += 1
            if len(errors) < MAX_ERRORS_LISTED:
                errors.append({"line": i, "problems": problems})
    rate = invalid / rows if rows else 1.0
    status = "REJECTED" if rows == 0 or rate > REJECT_IF_ERROR_RATE_ABOVE else "ACCEPTED"
    return {"status": status, "rows": rows, "invalid_rows": invalid, "error_rate": round(rate, 4), "errors": errors}


def lambda_handler(event, context):
    results = []
    for rec in event.get("Records", []):
        bucket = rec["s3"]["bucket"]["name"]
        key = unquote_plus(rec["s3"]["object"]["key"])
        obj = s3.get_object(Bucket=bucket, Key=key)
        stream = io.TextIOWrapper(obj["Body"], encoding="utf-8-sig", newline="")
        report = validate_stream(stream)
        report.update({"bucket": bucket, "key": key, "validated_at": datetime.now(timezone.utc).isoformat(),
                       "request_id": getattr(context, "aws_request_id", None)})
        out_key = key.replace("/landing/", "/validation/", 1) + ".json"
        s3.put_object(Bucket=bucket, Key=out_key, Body=json.dumps(report, indent=2).encode(), ContentType="application/json",
                      ServerSideEncryption="AES256")
        log.info(json.dumps({"event": "etl_validation", "status": report["status"], "key": key, "rows": report["rows"],
                             "invalid_rows": report["invalid_rows"]}))
        results.append({"key": key, "status": report["status"], "report": out_key})
    return {"results": results}
