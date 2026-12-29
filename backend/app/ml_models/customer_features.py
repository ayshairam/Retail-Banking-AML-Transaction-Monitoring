"""Customer-level features shared by the ETL/training code and the live API.

Input: a transaction DataFrame with columns
    customer_ref, timestamp (tz-aware UTC), amount, type, direction (CREDIT/DEBIT),
    country, channel
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REG_FEATURES = ["lag1_outflow", "lag2_outflow", "lag3_outflow", "lag1_inflow", "lag1_txn_count",
                "annual_income", "risk_num"]
REG_TARGET = "outflow"

CLUSTER_FEATURES = ["log_avg_amount", "txns_per_month", "international_share", "cash_share", "night_share", "log_income"]


def monthly_aggregates(tx: pd.DataFrame) -> pd.DataFrame:
    """One row per customer per calendar month: inflow, outflow, txn count."""
    if tx.empty:
        return pd.DataFrame(columns=["customer_ref", "month", "inflow", "outflow", "txn_count"])
    t = tx.copy()
    t["month"] = t["timestamp"].dt.tz_convert("UTC").dt.tz_localize(None).dt.to_period("M").astype(str)
    t["inflow"] = np.where(t["direction"] == "CREDIT", t["amount"], 0.0)
    t["outflow"] = np.where(t["direction"] == "DEBIT", t["amount"], 0.0)
    return (t.groupby(["customer_ref", "month"], as_index=False)
             .agg(inflow=("inflow", "sum"), outflow=("outflow", "sum"), txn_count=("amount", "size")))


def add_lags(monthly: pd.DataFrame, profiles: pd.DataFrame) -> pd.DataFrame:
    """Adds lag features; months with no activity are filled with zero so lags are calendar-true."""
    rows = []
    for cref, g in monthly.groupby("customer_ref"):
        idx = pd.period_range(g["month"].min(), g["month"].max(), freq="M").astype(str)
        g = g.drop(columns=["customer_ref"]).set_index("month").reindex(idx, fill_value=0).rename_axis("month").reset_index()
        g["customer_ref"] = cref
        for k in (1, 2, 3):
            g[f"lag{k}_outflow"] = g["outflow"].shift(k)
        g["lag1_inflow"] = g["inflow"].shift(1)
        g["lag1_txn_count"] = g["txn_count"].shift(1)
        rows.append(g)
    out = pd.concat(rows, ignore_index=True) if rows else monthly.copy()
    return out.merge(profiles[["customer_ref", "annual_income", "risk_num"]], on="customer_ref", how="left")


def cluster_features(tx: pd.DataFrame, profiles: pd.DataFrame) -> pd.DataFrame:
    t = tx.copy()
    months = (t.groupby("customer_ref")["timestamp"].agg(lambda s: max(1.0, (s.max() - s.min()).days / 30.0)))
    t["intl"] = (t["country"] != "IN").astype(int)
    t["cash"] = t["type"].isin(["DEPOSIT", "WITHDRAWAL"]).astype(int)
    t["night"] = t["timestamp"].dt.hour.isin([0, 1, 2, 3, 4, 5]).astype(int)
    g = t.groupby("customer_ref").agg(avg_amount=("amount", "mean"), n=("amount", "size"), international_share=("intl", "mean"),
                                      cash_share=("cash", "mean"), night_share=("night", "mean"))
    g["txns_per_month"] = g["n"] / months
    g["log_avg_amount"] = np.log1p(g["avg_amount"])
    g = g.reset_index().merge(profiles[["customer_ref", "annual_income"]], on="customer_ref", how="left")
    g["log_income"] = np.log1p(g["annual_income"].fillna(0))
    return g[["customer_ref", *CLUSTER_FEATURES]]
