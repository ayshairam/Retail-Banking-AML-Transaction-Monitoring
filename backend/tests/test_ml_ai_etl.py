import io

import pandas as pd

from app.etl import transform


def test_ml_models_report_real_metrics(client, officer):
    m = client.get("/api/ml/models", headers=officer).json()
    assert all(s["available"] for s in m["status"].values())
    clf = m["metrics"]["transaction_risk_classifier"]
    assert m["metrics"]["SYNTHETIC_DATA"] is True
    assert len(clf["candidates"]) >= 2 and clf["selected_algorithm"] in clf["candidates"]


def test_ml_predictions(client, officer):
    base = {"amount": 950_000, "txn_type": "DEPOSIT", "channel": "BRANCH", "hour": 14}
    p = client.post("/api/ml/predict/transaction", headers=officer, json=base).json()
    assert 0 <= p["probability_suspicious"] <= 1 and p["predicted_label"] in ("NORMAL", "SUSPICIOUS") and p["limitations"]
    o = client.post("/api/ml/predict/outflow", headers=officer, json={"lag1_outflow": 40000, "lag2_outflow": 42000, "lag3_outflow": 39000,
                                                                       "lag1_inflow": 80000, "lag1_txn_count": 12, "annual_income": 900000}).json()
    assert o["predicted_monthly_outflow"] >= 0
    s = client.post("/api/ml/predict/segment", headers=officer, json={"avg_amount": 20000, "txns_per_month": 10, "international_share": 0,
                                                                       "cash_share": 0.3, "night_share": 0, "annual_income": 800000}).json()
    assert s["segment"]
    assert client.post("/api/ml/predict/transaction", headers=officer, json={**base, "hour": 30}).status_code == 422


def test_ai_unavailable_is_reported_honestly(client, customer):
    st = client.get("/api/ai/status", headers=customer["h"]).json()
    assert st["reachable"] is False and st["action_required"]
    r = client.post("/api/ai/chat", headers=customer["h"], json={"message": "What is my balance?"})
    assert r.status_code == 503
    err = r.json()["error"]
    assert err["code"] == "AI_UNAVAILABLE"
    assert err["details"]["retrieved_sources"]  # retrieval still ran and is shown
    assert client.get("/api/ai/chat/history", headers=customer["h"]).json() == []  # nothing fabricated or stored


def test_ai_prompt_lab_preview_works_without_model(client, officer, db):
    alert = db.aml_alerts.find_one()
    if alert is None:
        return
    p = client.get(f"/api/ai/prompt-lab/{alert['_id']}", headers=officer).json()
    assert set(p) == {"zero_shot", "few_shot", "role_based", "context_based"}
    assert p["role_based"][0]["role"] == "system"


def test_transform_cleans_and_rejects():
    raw = pd.DataFrame({
        "Transaction ID": ["T1", "T2", "T2", "T3", "T4"],
        "Date": ["2026-01-05 10:00:00", "05/01/2026 11:30", "05/01/2026 11:30", "not a date", "2026-01-06 02:00:00"],
        "Customer": ["C1", "C1", "C1", "C2", "C3"], "Account": ["A1", "A1", "A1", "A2", "A3"],
        "Type": ["deposit", "WITHDRAWAL", "WITHDRAWAL", "DEPOSIT", "WITHDRAWAL"],
        "Amount": ["₹1,20,000.50", "5000", "5000", "100", "-20"], "Channel": ["WEB", None, None, "ATM", "ATM"], "Country": ["IN", "IN", "IN", "IN", None],
    })
    clean, rejected, stats = transform.run(raw, {"IR", "KP"})
    assert stats["rows_extracted"] == 5
    assert set(clean["txn_id"]) == {"T1", "T2"}
    assert clean.loc[clean.txn_id == "T1", "amount"].iloc[0] == 120000.5
    assert clean.loc[clean.txn_id == "T1", "type"].iloc[0] == "DEPOSIT"
    assert len(rejected) == 2 and stats["rows_rejected"] == 2


def test_etl_upload_endpoint(client, officer, db):
    csv = ("txn_id,timestamp,customer_ref,account_ref,type,amount,currency,channel,country\n"
           "E1,2026-02-01 09:00:00,C9,A9,DEPOSIT,990000,INR,BRANCH,IN\n"
           "E2,2026-02-01 10:00:00,C9,A9,TRANSFER,5000,INR,WEB,IR\n"
           "E3,bad,C9,A9,DEPOSIT,10,INR,WEB,IN\n")
    r = client.post("/api/data/upload", headers=officer, files={"file": ("t.csv", io.BytesIO(csv.encode()), "text/csv")})
    assert r.status_code == 201, r.text
    run = r.json()
    assert run["status"] == "COMPLETED" and run["stats"]["rows_valid"] == 2 and run["stats"]["rows_rejected"] == 1
    assert db.imported_transactions.count_documents({"etl_run_id": db.etl_runs.find_one({"filename": "t.csv"})["_id"]}) == 2
    assert run["storage_backend"] == "local"  # S3 not configured in tests: reported truthfully
    bad = client.post("/api/data/upload", headers=officer, files={"file": ("x.exe", b"abc", "application/octet-stream")})
    assert bad.status_code == 422
