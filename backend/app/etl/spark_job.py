"""PySpark ETL job for large transaction datasets.

Implements the same cleaning/validation rules as the Pandas pipeline using the Spark
DataFrame API, then produces daily, customer-monthly, country and screening aggregates
as Parquet + CSV. Runs locally (``local[*]``) or on a cluster/EMR unchanged.

    python -m app.etl.spark_job --input ../data/raw/synthetic_transactions_large.csv --output ../data/processed/spark
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, types as T

TYPE_MAP = {"DEP": "DEPOSIT", "CREDIT": "DEPOSIT", "CASH_IN": "DEPOSIT", "WDL": "WITHDRAWAL", "WITHDRAW": "WITHDRAWAL", "ATM": "WITHDRAWAL",
            "CASH_OUT": "WITHDRAWAL", "TRF": "TRANSFER", "XFER": "TRANSFER", "NEFT": "TRANSFER", "IMPS": "TRANSFER", "RTGS": "TRANSFER",
            "PAY": "PAYMENT", "BILL": "PAYMENT", "POS": "PAYMENT", "UPI": "PAYMENT"}
HIGH_RISK = ["KY", "MM", "KP", "IR"]
THRESHOLD = 1_000_000.0


def build_session(app_name: str = "SentinelBankETL") -> SparkSession:
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    return (SparkSession.builder.appName(app_name).master(os.getenv("SPARK_MASTER", "local[*]"))
            .config("spark.sql.session.timeZone", "UTC").config("spark.ui.showConsoleProgress", "false")
            .config("spark.driver.memory", os.getenv("SPARK_DRIVER_MEMORY", "2g")).getOrCreate())


def transform(df):
    type_map = F.create_map(*[F.lit(x) for kv in TYPE_MAP.items() for x in kv])
    t = F.upper(F.trim(F.col("type")))
    df = (df.select([F.trim(F.col(c)).alias(c) for c in df.columns])
            .dropDuplicates()
            .dropDuplicates(["txn_id"])
            .withColumn("type", F.coalesce(type_map[t], t))
            .withColumn("amount", F.regexp_replace(F.col("amount"), r"[₹,\s]|INR", "").try_cast(T.DoubleType()))  # bad values -> NULL (rejected), not a job failure
            .withColumn("ts", F.coalesce(F.try_to_timestamp("timestamp", F.lit("yyyy-MM-dd HH:mm:ss")),
                                         F.try_to_timestamp("timestamp", F.lit("dd/MM/yyyy HH:mm")),
                                         F.try_to_timestamp("timestamp")))  # Spark 4 ANSI mode: try_* returns NULL for unparseable dates
            .withColumn("channel", F.coalesce(F.upper(F.col("channel")), F.lit("UNKNOWN")))
            .withColumn("country", F.upper(F.coalesce(F.col("country"), F.lit("IN"))))
            .withColumn("currency", F.upper(F.coalesce(F.col("currency"), F.lit("INR")))))
    valid_cond = (F.col("txn_id").isNotNull() & F.col("ts").isNotNull() & F.col("amount").isNotNull() & (F.col("amount") > 0)
                  & F.col("type").isin("DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT") & (F.col("currency") == "INR"))
    valid = df.filter(valid_cond)
    rejected = df.filter(~valid_cond)
    valid = (valid.withColumn("date", F.to_date("ts")).withColumn("month", F.date_format("ts", "yyyy-MM")).withColumn("hour", F.hour("ts"))
                  .withColumn("direction", F.when(F.col("type") == "DEPOSIT", "CREDIT").otherwise("DEBIT"))
                  .withColumn("near_threshold", (F.col("amount") >= 0.9 * THRESHOLD) & (F.col("amount") < THRESHOLD))
                  .withColumn("flag_large", F.col("amount") > THRESHOLD)
                  .withColumn("flag_high_risk_country", F.col("country").isin(HIGH_RISK)))
    near = (valid.filter("near_threshold").groupBy("customer_ref", "date").count().filter("count >= 3")
                 .select("customer_ref", "date", F.lit(True).alias("flag_structuring")))
    valid = (valid.join(near, ["customer_ref", "date"], "left").fillna({"flag_structuring": False})
                  .withColumn("is_flagged", F.col("flag_large") | F.col("flag_high_risk_country") | F.col("flag_structuring")))
    return valid, rejected


def aggregates(valid):
    daily = (valid.groupBy("date").agg(F.count("*").alias("transactions"), F.round(F.sum("amount"), 2).alias("volume"),
                                       F.round(F.avg("amount"), 2).alias("avg_amount"), F.sum(F.col("is_flagged").cast("int")).alias("flagged"),
                                       F.countDistinct("customer_ref").alias("customers")).orderBy("date"))
    monthly = (valid.groupBy("customer_ref", "month").agg(
        F.round(F.sum(F.when(F.col("direction") == "CREDIT", F.col("amount")).otherwise(0)), 2).alias("inflow"),
        F.round(F.sum(F.when(F.col("direction") == "DEBIT", F.col("amount")).otherwise(0)), 2).alias("outflow"),
        F.count("*").alias("txn_count")))
    country = (valid.groupBy("country").agg(F.count("*").alias("transactions"), F.round(F.sum("amount"), 2).alias("volume"),
                                            F.sum(F.col("is_flagged").cast("int")).alias("flagged")).orderBy(F.desc("volume")))
    by_type = valid.groupBy("month", "type").agg(F.count("*").alias("transactions"), F.round(F.sum("amount"), 2).alias("volume")).orderBy("month", "type")
    return {"daily": daily, "customer_monthly": monthly, "country": country, "monthly_by_type": by_type}


def run(input_path: str, output: str) -> dict:
    t0 = time.perf_counter()
    spark = build_session()
    try:
        raw = spark.read.option("header", True).option("multiLine", False).csv(input_path)
        n_raw = raw.count()
        valid, rejected = transform(raw)
        valid = valid.cache()
        n_valid, n_rej = valid.count(), rejected.count()
        out = Path(output)
        valid.drop("ts").write.mode("overwrite").partitionBy("month").parquet(str(out / "clean_parquet"))
        summary = {}
        for name, df in aggregates(valid).items():
            df.coalesce(1).write.mode("overwrite").option("header", True).csv(str(out / name))
            summary[name] = df.count()
        report = {"engine": f"PySpark {spark.version}", "master": spark.sparkContext.master, "input": input_path, "rows_raw": n_raw,
                  "rows_valid": n_valid, "rows_rejected_or_duplicate": n_raw - n_valid, "rows_rejected_validation": n_rej,
                  "flagged": valid.filter("is_flagged").count(), "aggregate_rows": summary,
                  "duration_seconds": round(time.perf_counter() - t0, 2)}
        (out / "spark_report.json").write_text(json.dumps(report, indent=2))
        return report
    finally:
        spark.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    print(json.dumps(run(a.input, a.output), indent=2))
