"""Generate SYNTHETIC customer activity through the real API so the live stream has traffic.

Signs in as seeded demo customers and posts deposits, payments and transfers at a steady
rate. Every transaction goes through the normal banking + AML pipeline (validation, rules,
risk score, ML, holds, audit), so what the monitoring page shows is genuine engine output on
synthetic data. Descriptions are prefixed "[SIM]" so the activity is recognisable.

Optional scenarios exercise the stream detectors:
  --fan-in   several customers transfer to one account within minutes (FAN_IN signal)
  --burst    one customer makes many payments in quick succession (BURST signal)

    SEED_DEMO_PASSWORD='...' python -m scripts.simulate_activity --api http://localhost:8000 --minutes 5 --rate 12 --fan-in
Refuses to run when ENVIRONMENT=production.
"""
from __future__ import annotations

import argparse
import os
import random
import sys
import time

import httpx

from app.core.config import get_settings
from app.database import collections as C
from app.database.mongo import get_db

rnd = random.Random()


class Client:
    def __init__(self, api: str, email: str, password: str):
        self.http = httpx.Client(base_url=api.rstrip("/") + "/api", timeout=30)
        r = self.http.post("/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        self.http.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        accts = self.http.get("/accounts").json()
        accts = accts.get("items", accts) if isinstance(accts, dict) else accts
        self.account = next(a for a in accts if a.get("status", "ACTIVE") == "ACTIVE")
        self.email = email

    def post(self, path: str, body: dict) -> str:
        r = self.http.post(path, json={"account_id": self.account["id"], "channel": rnd.choice(["WEB", "MOBILE"]), **body})
        if r.status_code >= 400:
            return f"refused ({r.json().get('error', {}).get('code', r.status_code)})"
        t = r.json()
        return str(t.get("status"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--rate", type=float, default=10, help="transactions per minute")
    ap.add_argument("--customers", type=int, default=8)
    ap.add_argument("--fan-in", action="store_true")
    ap.add_argument("--burst", action="store_true")
    a = ap.parse_args()
    if get_settings().is_production:
        sys.exit("Refusing to generate synthetic activity in production.")
    pw = os.environ.get("SEED_DEMO_PASSWORD")
    if not pw:
        sys.exit("Set SEED_DEMO_PASSWORD (the password used when seeding the demo).")
    db = get_db()
    emails = [u["email"] for u in db[C.USERS].find({"role": "CUSTOMER", "is_synthetic": True}, {"email": 1}).limit(a.customers)]
    if len(emails) < 2:
        sys.exit("Seed the demo first: python -m scripts.seed_demo --reset")
    clients = []
    for e in emails:
        try:
            clients.append(Client(a.api, e, pw))
        except Exception as exc:  # noqa: BLE001
            print(f"skip {e}: {exc}")
    print(f"Signed in {len(clients)} synthetic customers. Generating ~{a.rate}/min for {a.minutes} min. Ctrl+C to stop.")

    if a.fan_in and len(clients) >= 5:
        target, senders = clients[0], clients[1:6]
        print(f"[scenario] fan-in: {len(senders)} customers transfer to {target.account['account_number']}")
        for c in senders:
            print(" ", c.email, c.post("/transactions/transfer", {"amount": round(rnd.uniform(40_000, 90_000), 2),
                                                                   "to_account_number": target.account["account_number"], "description": "[SIM] fan-in scenario"}))
            time.sleep(1.5)
    if a.burst:
        c = clients[-1]
        print(f"[scenario] burst: {c.email} makes 7 quick payments")
        for i in range(7):
            print(" ", c.post("/transactions/payment", {"amount": round(rnd.uniform(500, 4_000), 2), "payee_name": "Swiggy", "payee_category": "MERCHANT",
                                                         "payee_reference": f"SIM{i:04d}", "description": "[SIM] burst scenario"}))
            time.sleep(1)

    end = time.time() + a.minutes * 60
    n = 0
    while time.time() < end:
        c = rnd.choice(clients)
        kind = rnd.choices(["payment", "transfer", "deposit"], [5, 3, 2])[0]
        if kind == "payment":
            res = c.post("/transactions/payment", {"amount": round(rnd.uniform(150, 6_000), 2), "payee_name": rnd.choice(["Airtel Postpaid", "BESCOM Electricity", "Amazon Pay"]),
                                                   "payee_category": rnd.choice(["TELECOM", "UTILITIES", "MERCHANT"]), "payee_reference": f"SIM{rnd.randint(1000, 9999)}",
                                                   "description": "[SIM] bill payment"})
        elif kind == "transfer":
            to = rnd.choice([x for x in clients if x is not c])
            res = c.post("/transactions/transfer", {"amount": round(rnd.uniform(500, 15_000), 2), "to_account_number": to.account["account_number"],
                                                    "description": "[SIM] transfer"})
        else:
            res = c.post("/transactions/deposit", {"amount": round(rnd.uniform(1_000, 25_000), 2), "description": "[SIM] deposit"})
        n += 1
        print(f"{n:4d} {kind:8s} {c.email:32s} {res}")
        time.sleep(max(0.2, rnd.expovariate(a.rate / 60)))


if __name__ == "__main__":
    main()
