"""Feature engineering for the three ML tasks, computed from the ETL output.

Transaction features replicate exactly what the live AML engine computes from MongoDB
(app/ml_models/features.py), including rolling windows that count only *prior* activity
plus the transaction itself, so training and serving see the same definitions.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from app.ml_models.customer_features import add_lags, cluster_features, monthly_aggregates
from app.ml_models.features import FEATURES, RISK_LEVEL_NUM
from app.services.aml.rules import DEFAULT_LOCATIONS

DATA = Path(__file__).resolve().parents[2] / "data"
LOC_RISK = {l["country"]: l["risk_score"] for l in DEFAULT_LOCATIONS}
NS_H = 3_600 * 10**9
NS_D = 24 * NS_H


def load_clean() -> tuple[pd.DataFrame, pd.DataFrame]:
    clean = pd.read_csv(DATA / "processed" / "transactions_clean.csv", parse_dates=["timestamp"])
    raw = pd.read_csv(DATA / "raw" / "synthetic_transactions_raw.csv", usecols=["txn_id", "label_suspicious", "typology"]).drop_duplicates("txn_id")
    cust = pd.read_csv(DATA / "raw" / "synthetic_customers.csv", parse_dates=["opened_at"])
    df = clean.merge(raw, on="txn_id", how="left")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    cust["opened_at"] = pd.to_datetime(cust["opened_at"], utc=True)
    return df, cust


def transaction_features(df: pd.DataFrame, cust: pd.DataFrame) -> pd.DataFrame:
    df = df.merge(cust[["customer_ref", "annual_income", "risk_level", "opened_at"]], on="customer_ref", how="left")
    df = df.sort_values(["customer_ref", "timestamp"]).reset_index(drop=True)
    out = []
    for _, g in df.groupby("customer_ref", sort=False):
        t = g["timestamp"].astype("int64").to_numpy()
        amt = g["amount"].to_numpy(dtype=float)
        credit = np.where(g["type"].to_numpy() == "DEPOSIT", amt, 0.0)
        cs_amt = np.concatenate([[0.0], np.cumsum(amt)])
        cs_cr = np.concatenate([[0.0], np.cumsum(credit)])
        idx = np.arange(len(t))
        # prior rows in (t - w, t]; the row itself counts as +1 (matches the live engine)
        lo1 = np.searchsorted(t, t - NS_H, side="right")
        lo24 = np.searchsorted(t, t - 24 * NS_H, side="right")
        lo90 = np.searchsorted(t, t - 90 * NS_D, side="right")
        lo48 = np.searchsorted(t, t - 48 * NS_H, side="right")
        n90 = idx - lo90
        avg90 = np.where(n90 >= 3, (cs_amt[idx] - cs_amt[lo90]) / np.maximum(n90, 1), np.nan)
        prev_t = np.concatenate([[np.nan], t[:-1].astype(float)])
        opened = g["opened_at"].iloc[0].value
        since_last = np.where(np.isnan(prev_t), (t - opened) / NS_D, (t - prev_t) / NS_D)
        monthly_income = g["annual_income"].iloc[0] / 12
        f = pd.DataFrame({
            "txn_id": g["txn_id"].to_numpy(),
            "customer_ref": g["customer_ref"].to_numpy(),
            "timestamp": g["timestamp"].to_numpy(),
            "log_amount": np.log1p(amt),
            "hour": g["timestamp"].dt.hour.to_numpy(),
            "is_weekend": (g["timestamp"].dt.day_of_week >= 5).astype(int).to_numpy(),
            "is_international": (g["country"] != "IN").astype(int).to_numpy(),
            "location_risk": g["country"].map(LOC_RISK).fillna(0).astype(float).to_numpy(),
            "txn_count_1h": idx - lo1 + 1,
            "txn_count_24h": idx - lo24 + 1,
            "amount_to_avg_ratio": np.where(np.isnan(avg90), 1.0, amt / np.where(np.isnan(avg90), 1, avg90)).round(4),
            "account_age_days": np.maximum(0, (t - opened) / NS_D).round(2),
            "customer_risk_num": RISK_LEVEL_NUM.get(g["risk_level"].iloc[0], 0),
            "near_threshold": ((amt >= 900_000) & (amt < 1_000_000)).astype(int),
            "amount_to_income_ratio": (amt / monthly_income if monthly_income > 0 else np.zeros_like(amt)).round(4),
            "days_since_last_activity": np.maximum(0, since_last).round(2),
            "inflow_48h_log": np.log1p(cs_cr[idx] - cs_cr[lo48]),
            "txn_type": g["type"].to_numpy(),
            "channel": g["channel"].replace({"UNKNOWN": "WEB"}).to_numpy(),
            "label_suspicious": g["label_suspicious"].fillna(0).astype(int).to_numpy(),
            "typology": g["typology"].fillna("NORMAL").to_numpy(),
        })
        out.append(f)
    res = pd.concat(out, ignore_index=True)
    assert all(c in res.columns for c in FEATURES)
    return res


def customer_datasets(df: pd.DataFrame, cust: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    tx = df.rename(columns={"country": "country"})[["customer_ref", "timestamp", "amount", "type", "direction", "country", "channel"]]
    profiles = cust.assign(risk_num=cust["risk_level"].map(RISK_LEVEL_NUM))[["customer_ref", "annual_income", "risk_num", "synthetic_typologies"]]
    monthly = add_lags(monthly_aggregates(tx), profiles)
    monthly = monthly.dropna(subset=["lag3_outflow"])  # need 3 months of history
    clusters = cluster_features(tx, profiles).merge(profiles[["customer_ref", "synthetic_typologies"]], on="customer_ref")
    return monthly, clusters


def main():
    df, cust = load_clean()
    tf = transaction_features(df, cust)
    monthly, clusters = customer_datasets(df, cust)
    out = DATA / "processed"
    tf.to_csv(out / "ml_transaction_features.csv", index=False)
    monthly.to_csv(out / "ml_customer_monthly.csv", index=False)
    clusters.to_csv(out / "ml_customer_clusters.csv", index=False)
    print({"transaction_rows": len(tf), "positives": int(tf.label_suspicious.sum()), "monthly_rows": len(monthly), "customers": len(clusters)})


if __name__ == "__main__":
    main()
