"""Train, evaluate, compare and save the three SentinelBank AI models.

  1. Classification — transaction suspicious-activity classifier
     (Logistic Regression vs Decision Tree vs KNN vs Random Forest)
  2. Regression     — next-month customer outflow forecast
     (naive baseline vs Linear Regression vs Decision Tree vs Random Forest)
  3. Clustering     — customer behavioural segmentation (K-Means, k chosen by silhouette)
  +  Experiment     — Isolation Forest anomaly detection (unsupervised, compared to labels)

Splits are grouped by customer so that no customer appears in both train and test
(avoids leakage from repeated behaviour). All numbers written to metrics.json are the real
results of this run on the SYNTHETIC dataset.

    python -m ml.generate_dataset && python -m app.etl.pipeline --input ../data/raw/synthetic_transactions_raw.csv --output ../data/processed
    python -m ml.build_features && python -m ml.eda && python -m ml.train_models
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.ensemble import IsolationForest, RandomForestClassifier, RandomForestRegressor  # noqa: E402
from sklearn.linear_model import LinearRegression, LogisticRegression  # noqa: E402
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score, mean_absolute_error,  # noqa: E402
                             mean_squared_error, precision_score, r2_score, recall_score, roc_auc_score, silhouette_score)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, StandardScaler  # noqa: E402
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.ml_models.customer_features import CLUSTER_FEATURES, REG_FEATURES, REG_TARGET  # noqa: E402
from app.ml_models.features import CATEGORICAL_FEATURES, FEATURES, NUMERIC_FEATURES  # noqa: E402
from ml.eda import AMBER, NAVY, RED, TEAL, fig_dir, style  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data" / "processed"
SEED = 42
VERSION = datetime.now(timezone.utc).strftime("%Y.%m.%d")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def r(x, n=4):
    return None if x is None else round(float(x), n)


# =========================================================================== classification
def train_classifier(figs: Path) -> dict:
    df = pd.read_csv(DATA / "ml_transaction_features.csv")
    X, y, groups = df[FEATURES], df["label_suspicious"].to_numpy(), df["customer_ref"].to_numpy()
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(X, y, groups))
    Xtr, Xte, ytr, yte = X.iloc[tr], X.iloc[te], y[tr], y[te]
    pre = ColumnTransformer([("num", StandardScaler(), NUMERIC_FEATURES),
                             ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES)])
    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "DecisionTree": DecisionTreeClassifier(max_depth=8, min_samples_leaf=5, class_weight="balanced", random_state=SEED),
        "KNN": KNeighborsClassifier(n_neighbors=15, weights="distance", n_jobs=-1),
        "RandomForest": RandomForestClassifier(n_estimators=300, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample",
                                               n_jobs=-1, random_state=SEED),
    }
    results, fitted = {}, {}
    for name, est in candidates.items():
        t0 = time.perf_counter()
        pipe = Pipeline([("pre", pre), ("model", est)]).fit(Xtr, ytr)
        proba = pipe.predict_proba(Xte)[:, 1]
        pred = (proba >= 0.5).astype(int)
        cm = confusion_matrix(yte, pred)
        results[name] = {"accuracy": r(accuracy_score(yte, pred)), "precision": r(precision_score(yte, pred, zero_division=0)),
                         "recall": r(recall_score(yte, pred)), "f1": r(f1_score(yte, pred)), "roc_auc": r(roc_auc_score(yte, proba)),
                         "pr_auc": r(average_precision_score(yte, proba)), "confusion_matrix": cm.tolist(),
                         "train_seconds": r(time.perf_counter() - t0, 2)}
        fitted[name] = pipe
        print(f"  {name:20s} F1={results[name]['f1']} P={results[name]['precision']} R={results[name]['recall']} AUC={results[name]['roc_auc']}")
    best = max(results, key=lambda k: (results[k]["f1"], results[k]["pr_auc"]))
    # 5-fold grouped CV of the selected algorithm on the training portion (stability check)
    cv = cross_val_score(Pipeline([("pre", pre), ("model", candidates[best])]), Xtr, ytr, groups=groups[tr],
                         cv=GroupKFold(n_splits=5), scoring="f1", n_jobs=1)
    model = fitted[best]

    # figures: confusion matrix + feature importance / comparison
    cm = np.array(results[best]["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(4.6, 4))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax, xticklabels=["Normal", "Suspicious"], yticklabels=["Normal", "Suspicious"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.set_title(f"Confusion matrix — {best}")
    fig.tight_layout(); fig.savefig(figs / "clf_confusion_matrix.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    names = list(results)
    w = 0.2
    for i, metric in enumerate(["precision", "recall", "f1", "pr_auc"]):
        ax.bar(np.arange(len(names)) + i * w, [results[n][metric] for n in names], w, label=metric.upper(), color=["#0E9A8B", "#3B6FB6", "#D08A1E", "#8B6FD6"][i])  # validated categorical order
    ax.set_xticks(np.arange(len(names)) + 1.5 * w, names); ax.set_ylim(0, 1); ax.legend(ncol=4, loc="lower right"); ax.set_title("Classifier comparison (test set)")
    fig.tight_layout(); fig.savefig(figs / "clf_comparison.png", dpi=130); plt.close(fig)
    importances = None
    inner = model.named_steps["model"]
    feat_names = list(model.named_steps["pre"].get_feature_names_out())
    if hasattr(inner, "feature_importances_"):
        importances = sorted(zip(feat_names, inner.feature_importances_), key=lambda t: -t[1])[:15]
    elif hasattr(inner, "coef_"):
        importances = sorted(zip(feat_names, np.abs(inner.coef_[0])), key=lambda t: -t[1])[:15]
    if importances:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh([n.split("__")[-1] for n, _ in importances][::-1], [v for _, v in importances][::-1], color=TEAL)
        ax.set_title(f"Top features — {best}"); fig.tight_layout(); fig.savefig(figs / "clf_feature_importance.png", dpi=130); plt.close(fig)

    bundle = {"pipeline": model, "algorithm": best, "version": VERSION, "features": FEATURES, "trained_at": now()}
    joblib.dump(bundle, Path(get_settings().ml_artifacts_dir) / "transaction_risk_classifier.joblib", compress=3)
    return {"task": "Binary classification: is a transaction suspicious?", "dataset_rows": len(df), "train_rows": len(tr), "test_rows": len(te),
            "positive_rate": r(y.mean()), "split": "GroupShuffleSplit by customer, 80/20, random_state=42",
            "candidates": results, "selected_algorithm": best, "selection_criterion": "highest F1 on the held-out test set (tie-break PR-AUC)",
            "cv_f1_mean": r(cv.mean()), "cv_f1_std": r(cv.std()), "decision_threshold": 0.5,
            "feature_importance": [[n.split("__")[-1], r(v)] for n, v in importances] if importances else None,
            "version": VERSION, "trained_at": bundle["trained_at"]}


# =========================================================================== regression
def train_regressor(figs: Path) -> dict:
    df = pd.read_csv(DATA / "ml_customer_monthly.csv")
    X, y, groups = df[REG_FEATURES], df[REG_TARGET].to_numpy(), df["customer_ref"].to_numpy()
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(X, y, groups))
    Xtr, Xte, ytr, yte = X.iloc[tr], X.iloc[te], y[tr], y[te]

    def metrics(pred):
        mse = mean_squared_error(yte, pred)
        return {"MAE": r(mean_absolute_error(yte, pred), 2), "MSE": r(mse, 2), "RMSE": r(np.sqrt(mse), 2), "R2": r(r2_score(yte, pred))}

    results = {"NaiveLastMonth (baseline)": metrics(Xte["lag1_outflow"].to_numpy())}
    candidates = {
        "LinearRegression": Pipeline([("sc", StandardScaler()), ("m", LinearRegression())]),
        "DecisionTreeRegressor": Pipeline([("m", DecisionTreeRegressor(max_depth=8, min_samples_leaf=10, random_state=SEED))]),
        "RandomForestRegressor": Pipeline([("m", RandomForestRegressor(n_estimators=300, max_depth=12, min_samples_leaf=5, n_jobs=-1, random_state=SEED))]),
    }
    fitted = {}
    for name, pipe in candidates.items():
        pipe.fit(Xtr, ytr)
        results[name] = metrics(pipe.predict(Xte))
        fitted[name] = pipe
        print(f"  {name:25s} MAE={results[name]['MAE']:,} R2={results[name]['R2']}")
    best = min(fitted, key=lambda k: results[k]["RMSE"])
    pred = fitted[best].predict(Xte)
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.scatter(yte / 1e5, pred / 1e5, s=8, alpha=0.4, color=NAVY)
    lim = np.percentile(np.concatenate([yte, pred]) / 1e5, 99)
    ax.plot([0, lim], [0, lim], color=RED, lw=1); ax.set_xlim(0, lim); ax.set_ylim(0, lim)
    ax.set_xlabel("Actual outflow (₹ lakh)"); ax.set_ylabel("Predicted (₹ lakh)"); ax.set_title(f"Predicted vs actual — {best}")
    fig.tight_layout(); fig.savefig(figs / "reg_predicted_vs_actual.png", dpi=130); plt.close(fig)
    bundle = {"pipeline": fitted[best], "algorithm": best, "version": VERSION, "features": REG_FEATURES, "metrics": results[best], "trained_at": now()}
    joblib.dump(bundle, Path(get_settings().ml_artifacts_dir) / "monthly_outflow_regressor.joblib", compress=3)
    return {"task": "Regression: forecast a customer's total outflow next month from the previous three months", "dataset_rows": len(df),
            "train_rows": len(tr), "test_rows": len(te), "target": "monthly outflow (INR)", "features": REG_FEATURES,
            "split": "GroupShuffleSplit by customer, 80/20, random_state=42", "candidates": results, "selected_algorithm": best,
            "selection_criterion": "lowest RMSE on the held-out test set (large forecast misses matter most for deviation monitoring)", "version": VERSION, "trained_at": bundle["trained_at"]}


# =========================================================================== clustering
NAMES = {  # assigned after inspecting centroids (see ML documentation)
    "cash_share": ("Cash-intensive customers", "High share of cash deposits/withdrawals; monitor for placement-stage activity."),
    "international_share": ("Internationally active", "A noticeable share of activity outside India; geography rules matter most."),
    "log_avg_amount": ("High-value customers", "Large average ticket size and higher declared income."),
    "txns_per_month": ("Frequent digital users", "Many small mobile/web payments per month; mainstream retail behaviour."),
    "night_share": ("Off-hours activity", "Unusually high share of activity between midnight and 6 AM."),
}


def train_clusters(figs: Path) -> dict:
    df = pd.read_csv(DATA / "ml_customer_clusters.csv")
    X = df[CLUSTER_FEATURES]
    sil = {}
    models = {}
    for k in range(3, 7):  # capped at 6 segments so each can be interpreted and named
        p = Pipeline([("sc", StandardScaler()), ("km", KMeans(n_clusters=k, n_init=20, random_state=SEED))]).fit(X)
        sil[k] = r(silhouette_score(p.named_steps["sc"].transform(X), p.named_steps["km"].labels_))
        models[k] = p
    best_k = max(sil, key=sil.get)
    pipe = models[best_k]
    labels = pipe.named_steps["km"].labels_
    df["cluster"] = labels
    df["has_typology"] = df["synthetic_typologies"].fillna("").astype(str).str.len() > 0
    prof = df.groupby("cluster")[CLUSTER_FEATURES + ["has_typology"]].mean()
    z = (prof[CLUSTER_FEATURES] - X.mean()) / X.std()
    names, descs, used = {}, {}, set()
    for c in z.index:
        order = z.loc[c].sort_values(ascending=False)
        key = next((k for k in order.index if k in NAMES and k not in used and order[k] > 0.5), None)
        if key:
            used.add(key)
            names[str(c)], descs[str(c)] = NAMES[key]
        elif z.loc[c, "log_income"] < 0:
            names[str(c)], descs[str(c)] = ("Basic banking", "Lower declared income and small everyday transactions.")
        else:
            names[str(c)], descs[str(c)] = ("Mainstream salaried", "Typical salary-and-bills behaviour close to the overall average.")
    # make names unique
    seen = {}
    for c, n in list(names.items()):
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} ({seen[n]})"
    pts = PCA(n_components=2, random_state=SEED).fit_transform(pipe.named_steps["sc"].transform(X))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for c in sorted(set(labels)):
        m = labels == c
        axes[0].scatter(pts[m, 0], pts[m, 1], s=10, alpha=0.6, label=names[str(c)])
    axes[0].legend(fontsize=7); axes[0].set_title(f"K-Means customer segments (k={best_k}, PCA projection)")
    axes[1].plot(list(sil), list(sil.values()), marker="o", color=NAVY); axes[1].set_title("Silhouette score by k"); axes[1].set_xlabel("k")
    fig.tight_layout(); fig.savefig(figs / "cluster_segments.png", dpi=130); plt.close(fig)
    profile = []
    for c in prof.index:
        row = prof.loc[c]
        profile.append({"cluster": int(c), "name": names[str(c)], "customers": int((labels == c).sum()),
                        "avg_amount": r(np.expm1(row["log_avg_amount"]), 0), "txns_per_month": r(row["txns_per_month"], 1),
                        "international_share": r(row["international_share"], 3), "cash_share": r(row["cash_share"], 3),
                        "night_share": r(row["night_share"], 3), "avg_income": r(np.expm1(row["log_income"]), 0),
                        "share_with_synthetic_typology": r(row["has_typology"], 3)})
    bundle = {"pipeline": pipe, "algorithm": "KMeans", "version": VERSION, "features": CLUSTER_FEATURES, "cluster_names": names,
              "cluster_descriptions": descs, "trained_at": now()}
    joblib.dump(bundle, Path(get_settings().ml_artifacts_dir) / "customer_segmentation.joblib", compress=3)
    return {"task": "Unsupervised customer segmentation", "customers": len(df), "features": CLUSTER_FEATURES, "silhouette_by_k": sil,
            "selected_k": best_k, "selected_algorithm": "KMeans", "profiles": profile,
            "interpretation_note": "Names were assigned from each centroid's strongest above-average feature (z > 0.5); K-Means does not label clusters itself.",
            "version": VERSION, "trained_at": bundle["trained_at"]}


# =========================================================================== anomaly experiment
def anomaly_experiment() -> dict:
    df = pd.read_csv(DATA / "ml_transaction_features.csv")
    X = StandardScaler().fit_transform(df[NUMERIC_FEATURES])
    iso = IsolationForest(n_estimators=300, contamination="auto", random_state=SEED, n_jobs=-1).fit(X)
    score = -iso.score_samples(X)
    y = df["label_suspicious"].to_numpy()
    k = int(y.sum())
    top = np.argsort(-score)[:k]
    return {"task": "Unsupervised anomaly detection (experiment, not deployed)", "algorithm": "IsolationForest",
            "roc_auc_vs_labels": r(roc_auc_score(y, score)), "precision_at_k": r(y[top].mean()), "k": k,
            "note": "Labels are used only for evaluation. Lower precision than the supervised model is expected; useful for unknown patterns."}


def main():
    style()
    figs = fig_dir()
    out = Path(get_settings().ml_artifacts_dir)
    print("Classification:"); clf = train_classifier(figs)
    print("Regression:"); reg = train_regressor(figs)
    print("Clustering:"); clu = train_clusters(figs); print(f"  k={clu['selected_k']} silhouette={clu['silhouette_by_k']}")
    print("Anomaly experiment:"); ano = anomaly_experiment(); print(f"  {ano}")
    metrics = {"SYNTHETIC_DATA": True, "generated_at": now(), "transaction_risk_classifier": clf, "monthly_outflow_regressor": reg,
               "customer_segmentation": clu, "anomaly_detection_experiment": ano,
               "figures": sorted(p.name for p in figs.glob("*.png"))}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"Saved artifacts to {out}")


if __name__ == "__main__":
    main()
