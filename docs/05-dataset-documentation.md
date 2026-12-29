# 5. Dataset Documentation

> **All data in this project is SYNTHETIC.** No real customer or bank data is used. Files carry `SYNTHETIC_DATA: true` and the UI labels synthetic data.

## 5.1 Why synthetic
Real labelled AML data is confidential and cannot be shared for an academic project. Public alternatives (e.g. PaySim, IBM AML) are either mobile-money specific or not Indian retail banking. A documented generator gives full control of typologies, labels and data-quality problems and is reproducible (seed 42).

## 5.2 Generator
`backend/ml/generate_dataset.py`
```
python -m ml.generate_dataset --customers 1000 --out ../data/raw            # training set
python -m ml.generate_dataset --customers 10000 --out ../data/raw --large   # PySpark set
```
Simulates salaries, bill payments, transfers, ATM cash, travel, legitimate large purchases per customer profile (occupation, income, risk level, spend propensity), then injects money-laundering typologies with ground-truth labels.

## 5.3 Files
| File | Rows | Description |
|---|---|---|
| `data/raw/synthetic_customers.csv` | 1,000 | customer_ref, account_ref, occupation, annual_income, risk_level, opened_at, spend_propensity, synthetic_typologies |
| `data/raw/synthetic_transactions_raw.csv` | 110,609 | Transactions **with injected data-quality issues** (input to ETL) |
| `data/raw/synthetic_dataset_summary.json` | — | Counts below |
| `data/raw/synthetic_transactions_large.csv` | 1,120,656 (115 MB) | 10,000-customer set for PySpark, labels removed. Not committed (regenerate with the command above) |
| `data/processed/transactions_clean.csv` | 108,661 | ETL output used for ML |
| `data/processed/ml_transaction_features.csv`, `ml_customer_monthly.csv`, `ml_customer_clusters.csv` | — | Feature tables written by the ML pipeline |

## 5.4 Schema (raw transactions)
| Column | Type | Notes |
|---|---|---|
| txn_id | string | `SYN-00000001` … |
| customer_ref, account_ref | string | `CUST-000001`, `ACC-700000` |
| timestamp | string | Mostly `YYYY-MM-DD HH:MM:SS`; ~1% `DD/MM/YYYY HH:MM`; ~0.1% invalid |
| type | string | DEPOSIT/WITHDRAWAL/TRANSFER/PAYMENT; ~25% aliases (`trf`, `dep`, …) |
| amount | number/string | ~2% formatted with thousands separators; ~0.2% missing |
| currency | string | INR |
| channel | string | BRANCH/ATM/WEB/MOBILE; ~1% missing |
| country | string | ISO-2; ~0.5% missing |
| counterparty_ref | string | Empty for cash |
| description | string | Free text |
| label_suspicious | 0/1 | Ground truth (with noise) |
| typology | string | NORMAL or a typology name |
| label_noise | bool | True if the label was deliberately flipped |

## 5.5 Summary statistics (from `synthetic_dataset_summary.json`)
- Customers: **1,000**; clean transactions: **108,974**; raw rows with issues: **110,609**
- Period: 2025-11-01 → 2026-10-31; seed 42
- Suspicious rate: **0.72%**
- Typologies: VELOCITY 296 · PASS_THROUGH 112 · STRUCTURING 105 · NIGHT_CASH 75 · HIGH_RISK_GEO 59 · INCOME_MISMATCH 54 · DORMANT_REACTIVATION 52
- Label noise: 78 rows (3% of typology rows marked normal, 0.05% of normal rows marked suspicious) — so models cannot be trivially perfect.

## 5.6 Injected data-quality problems (for ETL)
Duplicated rows (1.5%), type aliases, formatted amounts, mixed date formats, missing channel/country/amount, invalid timestamps. See `08-data-engineering.md` for how each is handled.

## 5.7 EDA findings (`ml/eda.py`, `eda_summary.json`, figures in `backend/app/ml_models/artifacts/figures/`)
- Cleaned rows: 108,661; no remaining missing values; 0 duplicate IDs.
- Class balance: 107,885 normal / 776 suspicious (≈ 1 : 139) → imbalanced; use F1/PR-AUC, class weights, grouped split.
- Amount: mean ₹32,176, median ₹8,535, max ₹2.48 crore; **14,781 IQR outliers kept** — in AML the extreme values are the signal; models use log(amount) and ratios.
- Strongest correlations with the label: near_threshold 0.356, amount_to_avg_ratio 0.338, amount_to_income_ratio 0.326, location_risk 0.192, log_amount 0.135, days_since_last_activity 0.093.
- Figures: amount histogram (log scale), correlation heatmap, monthly volume and suspicious count (two stacked panels), suspicious rate by type/channel, typology counts.

## 5.8 Ethics and limitations
- No personal data; names in the demo app are fictitious and labelled demo.
- Typologies are simplified textbook patterns; real laundering is more adaptive. Metrics on synthetic data overstate real-world performance.
- Income and occupation are generated, so the model may encode generator assumptions (e.g. students with low income); fairness on real data would need separate review.
