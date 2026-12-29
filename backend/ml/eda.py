"""Exploratory data analysis on the cleaned SYNTHETIC dataset. Writes PNG charts and a JSON summary."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

from app.core.config import get_settings  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data" / "processed"
NAVY, TEAL, RED, AMBER, GREY = "#101C2C", "#12B8A6", "#E45858", "#E8A23A", "#738094"


def fig_dir() -> Path:
    p = Path(get_settings().ml_artifacts_dir) / "figures"
    p.mkdir(parents=True, exist_ok=True)
    return p


def style():
    sns.set_theme(style="whitegrid", rc={"axes.edgecolor": "#D9DEE5", "grid.color": "#EEF1F5", "axes.titleweight": "bold", "font.size": 10})


def main() -> dict:
    style()
    out = fig_dir()
    tf = pd.read_csv(DATA / "ml_transaction_features.csv", parse_dates=["timestamp"])
    clean = pd.read_csv(DATA / "transactions_clean.csv", parse_dates=["timestamp"])
    summary = {"SYNTHETIC_DATA": True, "rows": len(tf), "columns": list(tf.columns),
               "missing_values": tf.isnull().sum()[lambda s: s > 0].to_dict(), "duplicate_txn_ids": int(tf["txn_id"].duplicated().sum()),
               "class_balance": tf["label_suspicious"].value_counts().to_dict(),
               "amount_describe": clean["amount"].describe().round(2).to_dict()}
    q1, q3 = clean["amount"].quantile([0.25, 0.75])
    iqr = q3 - q1
    summary["amount_outliers_iqr"] = int(((clean["amount"] < q1 - 1.5 * iqr) | (clean["amount"] > q3 + 1.5 * iqr)).sum())
    summary["outlier_treatment"] = "Kept: in AML the extreme values are the signal. Models use log(amount) and ratios instead of raw amounts."

    # 1. bar: class balance by typology
    fig, ax = plt.subplots(figsize=(8, 4))
    counts = tf[tf.label_suspicious == 1]["typology"].value_counts()
    ax.barh(counts.index, counts.values, color=TEAL)
    ax.set_title("Suspicious transactions by injected typology (synthetic)")
    ax.set_xlabel("Transactions")
    fig.tight_layout(); fig.savefig(out / "eda_typologies_bar.png", dpi=130); plt.close(fig)

    # 2. histogram: log amount by class
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(tf[tf.label_suspicious == 0]["log_amount"], bins=60, alpha=0.75, color=GREY, label="Normal", density=True)
    ax.hist(tf[tf.label_suspicious == 1]["log_amount"], bins=40, alpha=0.75, color=RED, label="Suspicious", density=True)
    ax.set_title("Distribution of log(amount + 1) by class"); ax.set_xlabel("log(amount + 1)"); ax.legend()
    fig.tight_layout(); fig.savefig(out / "eda_amount_histogram.png", dpi=130); plt.close(fig)

    # 3. line: monthly volume and suspicious count
    m = tf.assign(month=tf["timestamp"].dt.strftime("%Y-%m")).merge(clean[["txn_id", "amount"]], on="txn_id")
    monthly = m.groupby("month").agg(volume=("amount", "sum"), suspicious=("label_suspicious", "sum")).reset_index()
    # Two measures on different scales -> two stacked panels sharing the x axis (no dual y-axis).
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True)
    ax.plot(monthly["month"], monthly["volume"] / 1e7, color=NAVY, marker="o")
    ax.set_title("Monthly transaction volume (₹ crore)"); ax.set_ylabel("₹ crore")
    ax2.plot(monthly["month"], monthly["suspicious"], color=RED, marker="s")
    ax2.set_title("Monthly suspicious transactions (labelled, synthetic)"); ax2.set_ylabel("Transactions")
    ax2.tick_params(axis="x", rotation=45)
    fig.tight_layout(); fig.savefig(out / "eda_monthly_line.png", dpi=130); plt.close(fig)

    # 4. correlation heatmap
    num = tf.select_dtypes(include=[np.number]).drop(columns=["customer_risk_num"], errors="ignore")
    corr = num.corr()
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(corr, cmap=sns.diverging_palette(220, 10, as_cmap=True), center=0, ax=ax, annot=True, fmt=".2f", annot_kws={"size": 7})
    ax.set_title("Feature correlation (Pearson)")
    fig.tight_layout(); fig.savefig(out / "eda_correlation_heatmap.png", dpi=130); plt.close(fig)
    summary["top_label_correlations"] = corr["label_suspicious"].drop("label_suspicious").abs().sort_values(ascending=False).head(6).round(3).to_dict()

    # 5. bar: suspicious rate by type and hour
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    rate_t = tf.groupby("txn_type")["label_suspicious"].mean() * 100
    axes[0].bar(rate_t.index, rate_t.values, color=AMBER); axes[0].set_title("Suspicious rate by type (%)")
    rate_h = tf.groupby("hour")["label_suspicious"].mean() * 100
    axes[1].bar(rate_h.index, rate_h.values, color=NAVY); axes[1].set_title("Suspicious rate by hour of day (%)")
    fig.tight_layout(); fig.savefig(out / "eda_rates_bar.png", dpi=130); plt.close(fig)

    summary["figures"] = sorted(p.name for p in out.glob("eda_*.png"))
    (Path(get_settings().ml_artifacts_dir) / "eda_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, default=str)[:2000])
