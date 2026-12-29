"""Synthetic retail-banking transaction generator (SYNTHETIC DATA — clearly labelled).

Why synthetic? Real bank transaction data with AML labels is confidential and cannot be
shared for an academic project. This generator simulates realistic customer behaviour
(salaries, bill payments, transfers, ATM use, travel, legitimate large purchases) and injects
documented money-laundering typologies with ground-truth labels:

  STRUCTURING, VELOCITY, PASS_THROUGH, HIGH_RISK_GEO, DORMANT_REACTIVATION,
  INCOME_MISMATCH, NIGHT_CASH

It also injects realistic data-quality problems (duplicates, missing values, formatted
amounts, mixed type codes and date formats) so that the ETL pipeline has real work to do,
plus label noise (3% missed, 0.05% false reports) so model metrics are not trivially perfect.

    python -m ml.generate_dataset --customers 1000 --out ../data/raw            # training set
    python -m ml.generate_dataset --customers 10000 --out ../data/raw --large   # PySpark set
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

START = datetime(2025, 11, 1, tzinfo=timezone.utc)
END = datetime(2026, 10, 31, 23, 59, tzinfo=timezone.utc)
SPAN_DAYS = (END - START).days

OCCUPATIONS = {  # name: (share, income_low, income_high)
    "Salaried": (0.45, 400_000, 2_500_000), "Business owner": (0.15, 800_000, 8_000_000), "Self-employed": (0.12, 500_000, 4_000_000),
    "Student": (0.10, 50_000, 300_000), "Retired": (0.10, 200_000, 1_000_000), "Homemaker": (0.08, 0, 300_000),
}
RISK_LEVELS = (["LOW", "MEDIUM", "HIGH", "CRITICAL"], [0.82, 0.12, 0.05, 0.01])
HIGH_RISK = ["KY", "MM", "IR", "PA"]
TRAVEL = ["GB", "US", "AE", "SG"]
PAYEE_DESC = ["Electricity bill", "Mobile recharge", "Groceries", "Insurance premium", "Credit card bill", "School fees", "Online shopping",
              "Restaurant", "Fuel", "Broadband"]
TYPE_ALIASES = {"DEPOSIT": ["DEPOSIT", "DEP", "deposit", "CASH_IN"], "WITHDRAWAL": ["WITHDRAWAL", "ATM", "WDL"],
                "TRANSFER": ["TRANSFER", "NEFT", "IMPS", "trf"], "PAYMENT": ["PAYMENT", "UPI", "POS", "BILL"]}


class Gen:
    def __init__(self, n_customers: int, seed: int):
        self.rng = np.random.default_rng(seed)
        self.n = n_customers
        self.rows: list[tuple] = []
        self.customers: list[dict] = []

    def ts(self, base: datetime, hour_lo=7, hour_hi=23) -> datetime:
        h = int(self.rng.integers(hour_lo, hour_hi))
        return base.replace(hour=h, minute=int(self.rng.integers(0, 60)), second=int(self.rng.integers(0, 60)))

    def add(self, c, t, typ, amount, channel, country="IN", cp="", desc="", label=0, typology="NORMAL"):
        if START <= t <= END:
            self.rows.append((c["customer_ref"], c["account_ref"], t, typ, round(float(amount), 2), channel, country, cp, desc, label, typology))

    # ------------------------------------------------------------ normal behaviour
    def normal(self, c, active_until: datetime | None = None, active_from: datetime | None = None):
        r = self.rng
        monthly = max(c["annual_income"] / 12, 8_000)
        spend = c["spend_propensity"]  # persistent personal habit: some customers spend much more than others
        lo = max(START, c["opened_at"], active_from or START)
        hi = min(END, active_until or END)
        month = lo.replace(day=1)
        while month <= hi:
            def day(d):
                return month + timedelta(days=int(min(d, 27)))
            if c["occupation"] in ("Salaried", "Retired"):
                self.add_bounded(c, self.ts(day(r.integers(0, 3)), 9, 12), "DEPOSIT", monthly * r.uniform(0.95, 1.05), "WEB", desc="Salary credit",
                                 lo=lo, hi=hi)
            elif c["occupation"] in ("Business owner", "Self-employed"):
                for _ in range(r.integers(2, 7)):
                    self.add_bounded(c, self.ts(day(r.integers(0, 28)), 10, 19), "DEPOSIT", monthly * r.uniform(0.15, 0.6),
                                     r.choice(["BRANCH", "WEB"]), desc="Business receipts", lo=lo, hi=hi)
            else:
                if r.random() < 0.8:
                    self.add_bounded(c, self.ts(day(r.integers(0, 10)), 9, 20), "DEPOSIT", max(monthly, 5000) * r.uniform(0.6, 1.1), "WEB",
                                     desc="Family support", lo=lo, hi=hi)
            season = {10: 1.3, 11: 1.25, 12: 1.15}.get(month.month, 1.0)  # festive season (Diwali / year end)
            for _ in range(r.poisson(4 * spend * season)):
                amt = min(monthly * spend * r.lognormal(np.log(0.04), 0.6), monthly * 0.6)
                self.add_bounded(c, self.ts(day(r.integers(0, 28)), 7, 23), "PAYMENT", max(amt, 99), r.choice(["MOBILE", "WEB"], p=[0.7, 0.3]),
                                 cp=f"MER{r.integers(1000, 9999)}", desc=str(r.choice(PAYEE_DESC)), lo=lo, hi=hi)
            for _ in range(r.poisson(1.5 * spend)):
                self.add_bounded(c, self.ts(day(r.integers(0, 28)), 8, 22), "TRANSFER", monthly * spend * r.uniform(0.05, 0.25), r.choice(["MOBILE", "WEB"]),
                                 cp=f"CUST-{r.integers(1, 99999):05d}", desc="Transfer", lo=lo, hi=hi)
            for _ in range(r.poisson(1.5)):
                self.add_bounded(c, self.ts(day(r.integers(0, 28)), 8, 22), "WITHDRAWAL", float(r.choice([500, 1000, 2000, 5000, 10000, 20000])),
                                 "ATM", desc="ATM cash", lo=lo, hi=hi)
            month = (month + timedelta(days=32)).replace(day=1)
        # occasional legitimate behaviour that *looks* unusual (hard negatives)
        if r.random() < 0.10:  # foreign trip
            base = lo + timedelta(days=int(r.integers(0, max(1, (hi - lo).days))))
            ctry = str(r.choice(TRAVEL))
            for k in range(r.integers(3, 9)):
                self.add_bounded(c, self.ts(base + timedelta(days=int(k // 2)), 8, 23), "PAYMENT", monthly * r.uniform(0.01, 0.12), "MOBILE",
                                 country=ctry, desc="Card spend abroad", lo=lo, hi=hi)
        if r.random() < 0.04:  # property / vehicle purchase
            base = lo + timedelta(days=int(r.integers(0, max(1, (hi - lo).days))))
            self.add_bounded(c, self.ts(base, 10, 17), "TRANSFER", monthly * r.uniform(3, 12), "BRANCH", cp="BUILDER-PAYMENT",
                             desc="Property booking amount", lo=lo, hi=hi)

    def add_bounded(self, c, t, *a, lo, hi, **k):
        if lo <= t <= hi:
            self.add(c, t, *a, **k)

    # ------------------------------------------------------------ typologies (label = 1)
    def typology(self, c, kind: str):
        r = self.rng
        monthly = max(c["annual_income"] / 12, 8_000)
        base = max(START, c["opened_at"]) + timedelta(days=int(r.integers(5, max(6, (END - max(START, c["opened_at"])).days - 3))))
        L = dict(label=1, typology=kind)
        if kind == "STRUCTURING":
            t = self.ts(base, 9, 14)
            for _ in range(r.integers(3, 6)):
                self.add(c, t, "DEPOSIT", r.uniform(900_000, 999_000), r.choice(["BRANCH", "ATM"]), desc="Cash deposit", **L)
                t += timedelta(minutes=int(r.integers(30, 300)))
        elif kind == "VELOCITY":
            t = self.ts(base, 0, 23)
            self.add(c, t - timedelta(hours=2), "DEPOSIT", r.uniform(200_000, 600_000), "WEB", desc="Incoming funds", **L)
            for _ in range(r.integers(6, 15)):
                self.add(c, t, r.choice(["TRANSFER", "PAYMENT"]), r.uniform(5_000, 80_000), r.choice(["MOBILE", "WEB"]),
                         cp=f"CUST-{r.integers(1, 99999):05d}", desc="Transfer", **L)
                t += timedelta(minutes=int(r.integers(1, 4)))
        elif kind == "PASS_THROUGH":
            amt = max(monthly * r.uniform(3, 15), 250_000)
            t = self.ts(base, 9, 18)
            self.add(c, t, "DEPOSIT", amt, r.choice(["WEB", "BRANCH"]), desc="Incoming funds", **L)
            parts = r.dirichlet(np.ones(r.integers(2, 5))) * amt * r.uniform(0.85, 1.0)
            for p in parts:
                t += timedelta(hours=float(r.uniform(1, 12)))
                self.add(c, t, "TRANSFER", p, "WEB", cp=f"CUST-{r.integers(1, 99999):05d}", desc="Transfer", **L)
        elif kind == "HIGH_RISK_GEO":
            t = self.ts(base, 0, 23)
            ctry = str(r.choice(HIGH_RISK))
            for _ in range(r.integers(1, 4)):
                self.add(c, t, r.choice(["TRANSFER", "WITHDRAWAL", "PAYMENT"]), r.uniform(50_000, 800_000), r.choice(["WEB", "ATM"]), country=ctry,
                         desc="Overseas transaction", **L)
                t += timedelta(hours=float(r.uniform(1, 30)))
        elif kind == "DORMANT_REACTIVATION":
            t = self.ts(END - timedelta(days=int(r.integers(5, 40))), 8, 20)
            self.add(c, t, r.choice(["WITHDRAWAL", "TRANSFER"]), r.uniform(100_000, 500_000), r.choice(["BRANCH", "WEB"]), desc="Withdrawal", **L)
            self.add(c, t + timedelta(hours=3), "TRANSFER", r.uniform(50_000, 300_000), "WEB", cp=f"CUST-{r.integers(1, 99999):05d}", **L)
        elif kind == "INCOME_MISMATCH":
            t = self.ts(base, 10, 18)
            self.add(c, t, "DEPOSIT", monthly * r.uniform(12, 40) + 150_000, r.choice(["BRANCH", "WEB"]), desc="Deposit", **L)
            self.add(c, t + timedelta(days=int(r.integers(1, 5))), "TRANSFER", monthly * r.uniform(8, 25) + 100_000, "WEB",
                     cp=f"CUST-{r.integers(1, 99999):05d}", **L)
        elif kind == "NIGHT_CASH":
            for k in range(r.integers(2, 5)):
                t = self.ts(base + timedelta(days=k), 0, 4)
                self.add(c, t, r.choice(["WITHDRAWAL", "DEPOSIT"]), r.uniform(100_000, 450_000), "ATM", desc="Cash", **L)

    def build(self):
        r = self.rng
        occ_names = list(OCCUPATIONS)
        occ_p = [OCCUPATIONS[o][0] for o in occ_names]
        typologies = ["STRUCTURING", "VELOCITY", "PASS_THROUGH", "HIGH_RISK_GEO", "DORMANT_REACTIVATION", "INCOME_MISMATCH", "NIGHT_CASH"]
        for i in range(self.n):
            occ = str(r.choice(occ_names, p=occ_p))
            lo_i, hi_i = OCCUPATIONS[occ][1:]
            new_acct = r.random() < 0.07
            opened = (START + timedelta(days=int(r.integers(0, SPAN_DAYS - 30)))) if new_acct else (START - timedelta(days=int(r.integers(30, 1500))))
            c = {"customer_ref": f"CUST-{i + 1:06d}", "account_ref": f"ACC-{700000 + i}", "occupation": occ,
                 "annual_income": round(float(r.uniform(lo_i, hi_i)), -3), "risk_level": str(r.choice(RISK_LEVELS[0], p=RISK_LEVELS[1])),
                 "opened_at": opened, "spend_propensity": round(float(np.clip(r.lognormal(0, 0.45), 0.3, 3.0)), 3)}
            suspicious = r.random() < (0.10 if c["risk_level"] == "LOW" else 0.22)
            kinds = list(r.choice(typologies, size=int(r.integers(1, 3)), replace=False)) if suspicious else []
            if "DORMANT_REACTIVATION" in kinds:
                self.normal(c, active_until=END - timedelta(days=int(r.integers(230, 330))))
            else:
                self.normal(c)
            for k in kinds:
                self.typology(c, k)
            c["synthetic_typologies"] = ",".join(kinds)
            self.customers.append(c)
        cols = ["customer_ref", "account_ref", "timestamp", "type", "amount", "channel", "country", "counterparty_ref", "description",
                "label_suspicious", "typology"]
        df = pd.DataFrame(self.rows, columns=cols).sort_values("timestamp").reset_index(drop=True)
        df.insert(0, "txn_id", [f"SYN-{i:08d}" for i in range(1, len(df) + 1)])
        df.insert(df.columns.get_loc("amount") + 1, "currency", "INR")
        # label noise: 3% of typology transactions missed, 0.05% of normal ones reported
        noise_pos = (df["label_suspicious"] == 1) & (r.random(len(df)) < 0.03)
        noise_neg = (df["label_suspicious"] == 0) & (r.random(len(df)) < 0.0005)
        df.loc[noise_pos, "label_suspicious"] = 0
        df.loc[noise_neg, "label_suspicious"] = 1
        df["label_noise"] = noise_pos | noise_neg
        return df, pd.DataFrame(self.customers)


def dirty(df: pd.DataFrame, rng) -> pd.DataFrame:
    """Inject realistic data-quality problems for the ETL stage."""
    d = df.copy()
    d["timestamp"] = d["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    n = len(d)
    idx = rng.random(n)
    d["type"] = [str(rng.choice(TYPE_ALIASES[t])) if rng.random() < 0.25 else t for t in d["type"]]
    m = idx < 0.02
    d["amount"] = d["amount"].astype(object)
    d.loc[m, "amount"] = d.loc[m, "amount"].map(lambda v: f"{v:,.2f}")
    m2 = (idx >= 0.02) & (idx < 0.03)
    d.loc[m2, "timestamp"] = pd.to_datetime(d.loc[m2, "timestamp"]).dt.strftime("%d/%m/%Y %H:%M")
    d.loc[rng.random(n) < 0.01, "channel"] = None
    d.loc[rng.random(n) < 0.005, "country"] = None
    d.loc[rng.random(n) < 0.002, "amount"] = None
    d.loc[rng.random(n) < 0.001, "timestamp"] = "not-a-date"
    dups = d.sample(frac=0.015, random_state=7)
    return pd.concat([d, dups]).sample(frac=1.0, random_state=11).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customers", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "data" / "raw"))
    ap.add_argument("--large", action="store_true", help="write the PySpark-scale file (no customer profile/label files)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    g = Gen(a.customers, a.seed)
    df, customers = g.build()
    raw = dirty(df, g.rng)
    if a.large:
        raw.drop(columns=["label_suspicious", "typology", "label_noise"]).to_csv(out / "synthetic_transactions_large.csv", index=False)
        print(json.dumps({"rows": len(raw), "file": str(out / "synthetic_transactions_large.csv")}))
        return
    raw.to_csv(out / "synthetic_transactions_raw.csv", index=False)
    customers.assign(opened_at=customers["opened_at"].map(lambda d: d.isoformat())).to_csv(out / "synthetic_customers.csv", index=False)
    summary = {"SYNTHETIC_DATA": True, "customers": len(customers), "transactions_clean": len(df), "rows_with_injected_issues": len(raw),
               "suspicious_rate": round(float(df["label_suspicious"].mean()), 4), "typology_counts": df["typology"].value_counts().to_dict(),
               "label_noise_rows": int(df["label_noise"].sum()), "period": [START.isoformat(), END.isoformat()], "seed": a.seed}
    (out / "synthetic_dataset_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
