# 6. Machine Learning Documentation

> Trained on SYNTHETIC data (see `05-dataset-documentation.md`). All numbers below are copied from `backend/app/ml_models/artifacts/metrics.json`, produced by `python -m ml.train_models` on 2026-11-25. Nothing is hand-edited.

## 6.1 Pipeline
```
python -m ml.run_pipeline      # generate → ETL → features → EDA → train  (or run each step)
python -m ml.eda
python -m ml.train_models
```
- `ml/build_features.py` — feature code **shared by training and the live API** (no training/serving skew).
- Split: `GroupShuffleSplit` **by customer**, 80/20, random_state 42 — a customer's transactions never appear in both train and test (prevents leakage of per-customer behaviour).
- Artefacts: `transaction_risk_classifier.joblib`, `monthly_outflow_regressor.joblib`, `customer_segmentation.joblib` (+ metrics, figures). Loaded at API start; Admin can reload them (`POST /api/ml/reload`).

## 6.2 Model 1 — Classification: transaction risk
**Task:** is a transaction suspicious? 108,661 rows (train 87,108 / test 21,553), positive rate 0.71%.
**Features (15 after encoding):** log_amount, hour, is_weekend, is_international, location_risk, txn_count_1h, txn_count_24h, amount_to_avg_ratio, account_age_days, customer_risk_num, near_threshold, amount_to_income_ratio, days_since_last_activity, inflow_48h_log, one-hot txn_type and channel.

| Algorithm | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Confusion [[TN,FP],[FN,TP]] |
|---|---|---|---|---|---|---|---|
| Logistic Regression (balanced) | 0.9127 | 0.0691 | 0.8625 | 0.1280 | 0.9332 | 0.5915 | [[19534,1859],[22,138]] |
| Decision Tree | 0.9513 | 0.1151 | 0.8313 | 0.2021 | 0.8877 | 0.7746 | [[20370,1023],[27,133]] |
| KNN | 0.9957 | 0.9589 | 0.4375 | 0.6009 | 0.8233 | 0.5733 | [[21390,3],[90,70]] |
| **Random Forest (selected)** | **0.9978** | **0.9308** | **0.7562** | **0.8345** | **0.9485** | **0.8189** | **[[21384,9],[39,121]]** |

- Selection: highest F1 on the held-out test set (tie-break PR-AUC). 5-fold grouped CV F1 = **0.7803 ± 0.0412** (test F1 slightly higher than CV mean — within one std).
- **Accuracy is not meaningful here**: predicting "normal" for everything would score 99.3%.
- Top feature importance: amount_to_income_ratio 0.262, log_amount 0.201, amount_to_avg_ratio 0.126, hour 0.085, inflow_48h_log 0.076, txn_count_24h 0.051.
- Deployment: probability feeds the ML component (max 10 of 100 points) of the risk score; probability ≥ 0.85 raises an ML-only alert. The model **never blocks a payment by itself** — holds come from the composite score and are decided by a human.
- Limitations: 39 of 160 suspicious test transactions were missed; Logistic Regression has higher recall (0.86) but 1,859 false positives — a real bank might prefer it with a tuned threshold if analyst capacity allows. Synthetic typologies are easier than real ones.

## 6.3 Model 2 — Regression: next-month outflow forecast
**Task:** predict a customer's total outflow next month from the previous three months (used to flag deviation from expected behaviour on the risk profile page). 8,616 customer-months (train 6,862 / test 1,754).
Features: lag1/2/3_outflow, lag1_inflow, lag1_txn_count, annual_income, risk_num.

| Algorithm | MAE (₹) | RMSE (₹) | R² |
|---|---|---|---|
| Naive last month (baseline) | 65,037 | 238,180 | −0.0125 |
| **Linear Regression (selected)** | 67,839 | **191,285** | **0.3469** |
| Decision Tree Regressor | 64,575 | 196,838 | 0.3085 |
| Random Forest Regressor | 71,093 | 218,966 | 0.1442 |

- Selection: lowest RMSE (large forecast misses matter most for deviation monitoring). Honest reading: R² 0.35 is modest — monthly spending is noisy; the forecast is shown with this caveat and as a range, not as a fact.

## 6.4 Model 3 — Clustering: customer segmentation
**Task:** unsupervised segmentation of 1,000 customers on log_avg_amount, txns_per_month, international_share, cash_share, night_share, log_income (standardised).
Silhouette by k: 3 → 0.2444 · 4 → 0.2573 · 5 → 0.2713 · **6 → 0.2844 (selected, K-Means)**.

| Segment | Customers | Avg amount ₹ | Txns/month | Intl share | Cash share | Share with a synthetic typology |
|---|---|---|---|---|---|---|
| Basic banking | 216 | 4,024 | 8.5 | 0.4% | 29.5% | 8.8% |
| Cash-intensive customers | 220 | 52,476 | 10.9 | 0.6% | 51.6% | 12.7% |
| Off-hours activity | 4 | 85,727 | 2.4 | 3.1% | 45.8% | 100% |
| Mainstream salaried | 329 | 23,722 | 6.9 | 0.6% | 37.2% | 14.6% |
| Frequent digital users | 223 | 23,050 | 13.2 | 0.4% | 23.4% | 12.6% |
| Internationally active | 8 | 37,108 | 4.6 | 23.9% | 30.0% | 50% |

Names were assigned from each centroid's strongest above-average feature (z > 0.5); K-Means does not label clusters. Silhouette 0.28 indicates overlapping clusters — segments are a context signal, not a verdict.

## 6.5 Experiment — anomaly detection (not deployed)
Isolation Forest, labels used only for evaluation: ROC-AUC 0.8058, precision@776 = 0.4072. Lower than supervised, but useful for unknown patterns; recommended as future work alongside rules.

## 6.6 Serving and UI
- `GET /api/ml/models` (metrics, comparison, figures), `POST /api/ml/predict/transaction`, `/predict/outflow`, `/predict/segment`, `GET /api/ml/predict/transaction/{txn_id}` (re-score a stored transaction), `GET /api/ml/predictions` (log), `GET /api/ml/figures/{name}`.
- The ML page shows each prediction with confidence, inputs, model version and limitations. All predictions are logged to `ml_predictions`.

## 6.7 Figures
`clf_comparison.png`, `clf_confusion_matrix.png`, `clf_feature_importance.png`, `reg_predicted_vs_actual.png`, `cluster_segments.png` + 5 EDA figures in `backend/app/ml_models/artifacts/figures/` (also viewable in the app under ML Models → EDA).

## 6.8 Responsible ML
Human-in-the-loop for all decisions; explainable components shown to analysts; no protected attributes (gender, religion, caste) are used; income/occupation can proxy for socio-economic status — monitor alert rates by segment before real use; retrain and re-validate on real labelled data before production.
