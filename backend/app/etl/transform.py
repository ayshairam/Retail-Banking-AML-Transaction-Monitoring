"""Transform: standardise, clean, validate, enrich and screen transaction records with Pandas.

Every step records what it changed in ``stats`` so the ETL run report shows exactly what
happened to the data (rows dropped, values imputed, rows rejected and why).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.exceptions import BusinessRuleError

REQUIRED = ["txn_id", "timestamp", "customer_ref", "account_ref", "type", "amount"]
OPTIONAL = {"currency": "INR", "channel": "UNKNOWN", "country": "IN", "counterparty_ref": "", "description": ""}

COLUMN_SYNONYMS = {
    "transaction_id": "txn_id", "txnid": "txn_id", "id": "txn_id", "reference": "txn_id",
    "date": "timestamp", "datetime": "timestamp", "txn_date": "timestamp", "transaction_date": "timestamp", "created_at": "timestamp",
    "customer_id": "customer_ref", "cust_id": "customer_ref", "customer": "customer_ref",
    "account_id": "account_ref", "account": "account_ref", "account_number": "account_ref",
    "txn_type": "type", "transaction_type": "type",
    "amt": "amount", "value": "amount",
    "country_code": "country", "location_country": "country",
    "counterparty": "counterparty_ref", "beneficiary": "counterparty_ref",
}

TYPE_MAP = {
    "DEPOSIT": "DEPOSIT", "DEP": "DEPOSIT", "CREDIT": "DEPOSIT", "CASH_IN": "DEPOSIT", "CASH DEPOSIT": "DEPOSIT",
    "WITHDRAWAL": "WITHDRAWAL", "WITHDRAW": "WITHDRAWAL", "WDL": "WITHDRAWAL", "ATM": "WITHDRAWAL", "CASH_OUT": "WITHDRAWAL",
    "TRANSFER": "TRANSFER", "TRF": "TRANSFER", "XFER": "TRANSFER", "NEFT": "TRANSFER", "IMPS": "TRANSFER", "RTGS": "TRANSFER",
    "PAYMENT": "PAYMENT", "PAY": "PAYMENT", "BILL": "PAYMENT", "POS": "PAYMENT", "UPI": "PAYMENT",
}
CHANNELS = {"WEB", "MOBILE", "BRANCH", "ATM", "UNKNOWN"}
REPORTING_THRESHOLD = 1_000_000


def standardise_columns(df: pd.DataFrame, stats: dict) -> pd.DataFrame:
    renamed = {}
    cols = {}
    for c in df.columns:
        key = str(c).strip().lower().replace(" ", "_")
        target = COLUMN_SYNONYMS.get(key, key)
        if target != key:
            renamed[str(c)] = target
        cols[c] = target
    df = df.rename(columns=cols)
    df = df.loc[:, ~df.columns.duplicated()]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise BusinessRuleError(f"Missing required column(s): {', '.join(missing)}. Required: {', '.join(REQUIRED)}.", code="MISSING_COLUMNS")
    for c, default in OPTIONAL.items():
        if c not in df.columns:
            df[c] = np.nan
    stats["columns_renamed"] = renamed
    return df[REQUIRED + list(OPTIONAL)]


def parse_timestamps(s: pd.Series) -> pd.Series:
    """ISO 8601 first (unambiguous); remaining values as day-first (Indian convention, e.g. 02/10/2026 = 2 Oct)."""
    iso = pd.to_datetime(s, errors="coerce", utc=True, format="ISO8601")
    rest = iso.isna() & s.notna()
    if rest.any():
        iso.loc[rest] = pd.to_datetime(s[rest], errors="coerce", utc=True, format="mixed", dayfirst=True)
    return iso


def clean(df: pd.DataFrame, stats: dict) -> pd.DataFrame:
    df = df.copy()
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip()
        df.loc[df[c] == "", c] = pd.NA
    n0 = len(df)
    df = df.drop_duplicates()
    stats["exact_duplicates_removed"] = n0 - len(df)
    n1 = len(df)
    df = df.drop_duplicates(subset=["txn_id"], keep="first")
    stats["duplicate_ids_removed"] = n1 - len(df)

    df["type"] = df["type"].str.upper().str.replace("-", "_").map(lambda v: TYPE_MAP.get(v, v) if isinstance(v, str) else v)
    raw_amount = df["amount"]
    df["amount"] = pd.to_numeric(raw_amount.str.replace(r"[₹,\s]|INR|Rs\.?", "", regex=True), errors="coerce")
    stats["amounts_reformatted"] = int((raw_amount.notna() & raw_amount.str.contains(r"[₹,]|INR|Rs", regex=True, na=False)).sum())
    df["timestamp"] = parse_timestamps(df["timestamp"])

    imputed = {}
    for c, default in OPTIONAL.items():
        n = int(df[c].isna().sum())
        if n:
            imputed[c] = n
        df[c] = df[c].fillna(default)
    df["currency"] = df["currency"].str.upper()
    df["country"] = df["country"].str.upper()
    df["channel"] = df["channel"].str.upper().where(df["channel"].str.upper().isin(CHANNELS), "UNKNOWN")
    stats["nulls_imputed"] = imputed
    return df


def validate(df: pd.DataFrame, stats: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    now = pd.Timestamp.now(tz="UTC")
    reasons = pd.Series("", index=df.index, dtype="string")

    def flag(mask, reason):
        nonlocal reasons
        reasons = reasons.where(~mask | (reasons != ""), reason)

    flag(df["txn_id"].isna(), "missing txn_id")
    flag(df["timestamp"].isna(), "invalid or missing timestamp")
    flag(df["timestamp"] > now + pd.Timedelta(minutes=5), "timestamp in the future")
    flag(df["amount"].isna(), "invalid or missing amount")
    flag(df["amount"] <= 0, "amount must be positive")
    flag(~df["type"].isin(["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"]), "unknown transaction type")
    flag(df["currency"] != "INR", "unsupported currency (only INR)")
    flag(df["customer_ref"].isna() | df["account_ref"].isna(), "missing customer or account reference")
    flag(~df["country"].str.fullmatch(r"[A-Z]{2}", na=False), "invalid country code")
    bad = reasons != ""
    rejected = df[bad].copy()
    rejected["rejection_reason"] = reasons[bad]
    stats["rows_rejected"] = int(bad.sum())
    stats["rejection_reasons"] = rejected["rejection_reason"].value_counts().to_dict()
    return df[~bad].copy(), rejected


def enrich(df: pd.DataFrame, high_risk_countries: set[str]) -> pd.DataFrame:
    df = df.copy()
    df["amount"] = df["amount"].round(2)
    ts = df["timestamp"]
    df["date"] = ts.dt.strftime("%Y-%m-%d")
    df["month"] = ts.dt.strftime("%Y-%m")
    df["hour"] = ts.dt.hour
    df["day_of_week"] = ts.dt.day_name()
    df["is_weekend"] = ts.dt.day_of_week >= 5
    df["is_international"] = df["country"] != "IN"
    df["is_cash"] = df["type"].isin(["DEPOSIT", "WITHDRAWAL"])
    df["direction"] = np.where(df["type"] == "DEPOSIT", "CREDIT", "DEBIT")
    df["amount_band"] = pd.cut(df["amount"], bins=[0, 10_000, 100_000, 500_000, REPORTING_THRESHOLD, np.inf],
                               labels=["<10K", "10K-1L", "1L-5L", "5L-10L", ">10L"], right=False).astype(str)
    df["near_threshold"] = (df["amount"] >= 0.9 * REPORTING_THRESHOLD) & (df["amount"] < REPORTING_THRESHOLD)

    # Batch AML screening (vectorised, rule-based; the live engine adds behavioural context).
    df["flag_large"] = df["amount"] > REPORTING_THRESHOLD
    near_per_day = df[df["near_threshold"]].groupby(["customer_ref", "date"])["txn_id"].transform("count")
    df["flag_structuring"] = False
    df.loc[near_per_day.index, "flag_structuring"] = near_per_day >= 3
    df["flag_high_risk_country"] = df["country"].isin(high_risk_countries)
    df["flag_night_cash"] = df["is_cash"] & df["hour"].isin([0, 1, 2, 3, 4]) & (df["amount"] >= 200_000)
    flags = ["flag_large", "flag_structuring", "flag_high_risk_country", "flag_night_cash"]
    df["screening_flags"] = df[flags].apply(lambda r: [f.removeprefix("flag_").upper() for f in flags if r[f]], axis=1)
    df["is_flagged"] = df[flags].any(axis=1)
    return df


def daily_aggregates(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("date")
    out = g.agg(transactions=("txn_id", "count"), volume=("amount", "sum"), avg_amount=("amount", "mean"),
                flagged=("is_flagged", "sum"), international=("is_international", "sum"), customers=("customer_ref", "nunique")).reset_index()
    by_type = df.pivot_table(index="date", columns="type", values="amount", aggfunc="sum", fill_value=0).add_prefix("volume_").reset_index()
    return out.merge(by_type, on="date", how="left").round(2)


def customer_monthly(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(inflow=np.where(df["direction"] == "CREDIT", df["amount"], 0.0), outflow=np.where(df["direction"] == "DEBIT", df["amount"], 0.0))
    return (df.groupby(["customer_ref", "month"]).agg(inflow=("inflow", "sum"), outflow=("outflow", "sum"), txn_count=("txn_id", "count"),
                                                      flagged=("is_flagged", "sum")).reset_index().round(2))


def run(df: pd.DataFrame, high_risk_countries: set[str]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    stats: dict = {"rows_extracted": int(len(df))}
    df = standardise_columns(df, stats)
    df = clean(df, stats)
    valid, rejected = validate(df, stats)
    enriched = enrich(valid, high_risk_countries) if len(valid) else valid
    stats["rows_valid"] = int(len(enriched))
    stats["rows_flagged"] = int(enriched["is_flagged"].sum()) if len(enriched) else 0
    stats["flags"] = {f: int(enriched[f"flag_{f}"].sum()) for f in ("large", "structuring", "high_risk_country", "night_cash")} if len(enriched) else {}
    stats["total_volume"] = round(float(enriched["amount"].sum()), 2) if len(enriched) else 0.0
    stats["date_range"] = [enriched["date"].min(), enriched["date"].max()] if len(enriched) else None
    return enriched, rejected, stats
