"""Seed SYNTHETIC demo data by driving the real banking + AML pipeline.

Every demo transaction goes through ``transaction_service.execute`` (validation, AML rules,
risk scoring, ML inference, alerting, audit) with a back-dated timestamp, so alerts and
dashboards reflect genuine engine output rather than hand-written values. All seeded
documents carry ``is_synthetic: true`` and the UI labels them as demo data.

    SEED_DEMO_PASSWORD='...' python -m scripts.seed_demo --reset
"""
from __future__ import annotations

import argparse
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import hash_password
from app.database import collections as C
from app.database.bootstrap import ensure_reference_data
from app.database.indexes import ensure_schema
from app.database.mongo import get_client, get_db
from app.schemas.auth import RegisterRequest, validate_password_strength
from app.services import alert_service, auth_service, transaction_service
from app.utils.helpers import utcnow

FIRST = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Isha", "Karan", "Meera", "Arjun", "Diya", "Kabir", "Sneha", "Rahul", "Nisha", "Aditya",
         "Pooja", "Siddharth", "Kavya", "Manish", "Riya", "Farhan", "Lakshmi", "Harish", "Zoya", "Deepak", "Tanvi", "Imran", "Gauri", "Nikhil", "Shreya",
         "Varun", "Aisha", "Suresh", "Neha", "Rajat", "Fatima", "Yash", "Pallavi", "Omkar", "Simran"]
LAST = ["Sharma", "Iyer", "Patel", "Reddy", "Nair", "Gupta", "Khan", "Das", "Menon", "Singh", "Joshi", "Bose", "Kulkarni", "Chopra", "Rao", "Mehta"]
CITIES = ["Mumbai", "Bengaluru", "Delhi", "Chennai", "Hyderabad", "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Kochi"]
OCCUPATIONS = [("Software engineer", 1_800_000), ("Teacher", 600_000), ("Business owner", 4_500_000), ("Doctor", 2_400_000), ("Student", 120_000),
               ("Retired", 500_000), ("Shop owner", 1_200_000), ("Consultant", 2_000_000), ("Homemaker", 0), ("Accountant", 900_000)]
BILLERS = [("BESCOM Electricity", "UTILITIES"), ("Airtel Postpaid", "TELECOM"), ("LIC Premium", "INSURANCE"), ("HDFC Credit Card", "CREDIT_CARD"),
           ("Delhi Public School", "EDUCATION"), ("Amazon Pay", "MERCHANT"), ("Swiggy", "MERCHANT"), ("Income Tax Dept", "GOVERNMENT")]

rnd = random.Random(2026)
DAYS = 120


def at(day_offset: float, hour: int | None = None) -> datetime:
    base = utcnow() - timedelta(days=day_offset)
    if hour is not None:
        base = base.replace(hour=hour, minute=rnd.randint(0, 59), second=rnd.randint(0, 59))
    return min(base, utcnow() - timedelta(minutes=1))


class Seeder:
    def __init__(self, db, password: str):
        self.db, self.password = db, password
        self.customers: list[dict] = []
        self.events: list[tuple] = []  # (when, fn)
        self.ok = self.rejected = 0

    def staff(self):
        for email, name, role in (("admin@cba.demo", "Dinesh Gupta", "ADMIN"),
                                  ("compliance@cba.demo", "Vilas Sangre", "COMPLIANCE_OFFICER"),
                                  ("analyst@cba.demo", "Pooja Agarwal", "EMPLOYEE"),
                                  ("analyst2@cba.demo", "Rumee", "EMPLOYEE")):
            self.db[C.USERS].update_one({"email": email}, {"$setOnInsert": {
                "email": email, "full_name": name, "role": role, "password_hash": hash_password(self.password), "is_active": True,
                "failed_logins": 0, "created_at": utcnow() - timedelta(days=400), "password_changed_at": utcnow() - timedelta(days=1),
                "is_synthetic": True}}, upsert=True)

    def customer(self, i: int, *, email=None, name=None, occupation=None, income=None, age_days=None, risk="LOW", pep=False):
        occ, inc = (occupation, income) if occupation else rnd.choice(OCCUPATIONS)
        name = name or f"{FIRST[i % len(FIRST)]} {rnd.choice(LAST)}"
        email = email or f"{name.lower().replace(' ', '.')}{i}@demo.cba"
        req = RegisterRequest(full_name=name, email=email, phone=f"9{rnd.randint(100000000, 999999999)}", date_of_birth=date(rnd.randint(1960, 2003), rnd.randint(1, 12), rnd.randint(1, 28)),
                              address=f"{rnd.randint(1, 300)}, {rnd.choice(['MG Road', 'Park Street', 'Linking Road', 'Anna Salai', 'Residency Road'])}",
                              city=rnd.choice(CITIES), country="IN", occupation=occ, annual_income=float(income if income is not None else inc),
                              account_type="SAVINGS", password=self.password)
        auth_service.register_customer(self.db, req, is_synthetic=True)
        cust = self.db[C.CUSTOMERS].find_one({"email": email})
        opened = utcnow() - timedelta(days=age_days if age_days is not None else rnd.randint(150, 1500))
        self.db[C.CUSTOMERS].update_one({"_id": cust["_id"]}, {"$set": {"created_at": opened, "risk_level": risk, "pep": pep,
                                                                         "risk_level_reason": "Demo profile" if risk != "LOW" else "Default at onboarding"}})
        self.db[C.ACCOUNTS].update_many({"customer_id": cust["_id"]}, {"$set": {"created_at": opened, "updated_at": opened}})
        self.db[C.USERS].update_one({"_id": cust["user_id"]}, {"$set": {"created_at": opened}})
        cust = self.db[C.CUSTOMERS].find_one({"_id": cust["_id"]})
        cust["account"] = self.db[C.ACCOUNTS].find_one({"customer_id": cust["_id"]})
        cust["user"] = self.db[C.USERS].find_one({"_id": cust["user_id"]})
        cust["opened"] = opened
        self.customers.append(cust)
        return cust

    def txn(self, when: datetime, cust: dict, kind: str, amount: float, **kw):
        self.events.append((when, cust, kind, round(amount, 2), kw))

    def normal_activity(self, c: dict, start_days: int = DAYS, until_days: int = 0):
        monthly = max(c["annual_income"] / 12, 15_000)
        d = start_days
        while d > until_days:
            if d % 30 == 0 or d == start_days:
                self.txn(at(d, 10), c, "DEPOSIT", monthly * rnd.uniform(0.95, 1.05), description="Salary credit", channel="WEB")
            if rnd.random() < 0.35:
                payee, cat = rnd.choice(BILLERS)
                self.txn(at(d, rnd.randint(8, 22)), c, "PAYMENT", min(monthly * rnd.uniform(0.01, 0.08), 60_000), channel=rnd.choice(["MOBILE", "WEB"]),
                         payee={"name": payee, "category": cat, "reference": f"REF{rnd.randint(10000, 99999)}"}, description=payee)
            if rnd.random() < 0.08:
                self.txn(at(d, rnd.randint(9, 21)), c, "WITHDRAWAL", rnd.choice([2000, 5000, 10000, 20000]), channel="ATM", description="ATM withdrawal")
            if rnd.random() < 0.06:
                self.txn(at(d, rnd.randint(9, 21)), c, "TRANSFER", monthly * rnd.uniform(0.02, 0.15), to="random", channel="MOBILE", description="Transfer")
            d -= rnd.choice([1, 1, 2])

    def run_events(self):
        self.events.sort(key=lambda e: e[0])
        for when, c, kind, amount, kw in self.events:
            kw = dict(kw)
            to = kw.pop("to", None)
            if to == "random":
                others = [o for o in self.customers if o["_id"] != c["_id"] and o["opened"] < when]
                to = rnd.choice(others)["account"]["account_number"] if others else None
                if not to:
                    continue
            try:
                transaction_service.execute(self.db, customer=c, actor=c["user"], kind=kind, account_id=c["account"]["_id"], amount=amount,
                                            to_account_number=to, occurred_at=when, is_synthetic=True,
                                            location_country=kw.pop("country", "IN"), **kw)
                self.ok += 1
            except AppError:
                self.rejected += 1  # e.g. insufficient funds / limits: realistic and expected
            if (self.ok + self.rejected) % 500 == 0:
                print(f"  processed {self.ok + self.rejected} transactions...", flush=True)


def typologies(s: Seeder):
    cs = s.customers
    # Structuring: three near-threshold cash deposits within a day
    c = cs[3]
    for h in (10, 12, 15):
        s.txn(at(40, h), c, "DEPOSIT", rnd.uniform(920_000, 990_000), channel="BRANCH", description="Cash deposit")
    # Velocity: rapid burst of small transfers
    c = cs[5]
    s.txn(at(25, 13), c, "DEPOSIT", 300_000, description="Incoming funds")
    base = at(25, 15)
    for k in range(8):
        s.txn(base + timedelta(minutes=k), c, "TRANSFER", rnd.uniform(8_000, 30_000), to="random", channel="MOBILE", description="Transfer")
    # Pass-through: large deposit moved out within a day
    c = cs[7]
    s.txn(at(18, 10), c, "DEPOSIT", 1_250_000, description="Incoming funds", channel="WEB")
    s.txn(at(18, 16), c, "TRANSFER", 600_000, to="random", description="Transfer")
    s.txn(at(17.6, 11), c, "TRANSFER", 520_000, to="random", description="Transfer")
    # High-risk geography
    c = cs[9]
    s.txn(at(12, 2), c, "PAYMENT", 180_000, country="KY", payee={"name": "Offshore Holdings Ltd", "category": "OTHER", "reference": "KY-88231"},
          description="Overseas payment", channel="WEB")
    s.txn(at(6, 23), c, "WITHDRAWAL", 150_000, country="MM", channel="ATM", description="ATM withdrawal")
    # Income mismatch: student moving large sums
    c = cs[11]
    s.txn(at(9, 11), c, "DEPOSIT", 800_000, description="Deposit", channel="BRANCH")
    s.txn(at(8, 15), c, "TRANSFER", 650_000, to="random", description="Transfer")
    # Dormant reactivation
    c = cs[15]
    s.txn(at(10, 11), c, "WITHDRAWAL", 300_000, channel="BRANCH", description="Cash withdrawal")
    # Large transaction above reporting threshold
    c = cs[2]
    s.txn(at(4, 12), c, "DEPOSIT", 1_600_000, description="Property sale proceeds", channel="BRANCH")
    s.txn(at(3, 12), c, "TRANSFER", 1_450_000, to="random", description="Investment transfer")
    # Recent high-risk activity likely to be held for review
    c = cs[13]
    s.txn(at(1, 3), c, "DEPOSIT", 990_000, channel="ATM", description="Cash deposit")
    s.txn(at(0.9, 4), c, "DEPOSIT", 970_000, channel="ATM", description="Cash deposit")
    s.txn(at(0.8, 5), c, "DEPOSIT", 985_000, channel="ATM", description="Cash deposit")
    s.txn(at(0.5, 2), c, "TRANSFER", 1_900_000, to="random", country="IR", description="Transfer")


def workflow(db):
    """Drive part of the alert queue through the real investigation workflow."""
    analyst = db[C.USERS].find_one({"email": "analyst@cba.demo"})
    officer = db[C.USERS].find_one({"email": "compliance@cba.demo"})
    alerts = list(db[C.AML_ALERTS].find({"status": "OPEN", "transaction_on_hold": False}).sort("created_at", 1))
    old = [a for a in alerts if a["created_at"] < utcnow() - timedelta(days=10)]
    for i, a in enumerate(old):
        aid = str(a["_id"])
        alert_service.assign(db, aid, None, analyst)
        alert_service.comment(db, aid, "Reviewed customer profile and 90-day history; source of funds documented in KYC file.", analyst)
        if i % 3 == 0:
            alert_service.change_status(db, aid, "ESCALATED", "Pattern needs compliance officer review.", analyst)
            alert_service.change_status(db, aid, "CONFIRMED_SUSPICIOUS", "Activity inconsistent with profile; STR to be filed.", officer)
        elif i % 3 == 1:
            alert_service.change_status(db, aid, "CLEARED", "Legitimate activity consistent with salary and documented purchases.", officer)
        else:
            alert_service.change_status(db, aid, "UNDER_REVIEW", "Awaiting customer response to information request.", analyst)
        cur = db[C.AML_ALERTS].find_one({"_id": a["_id"]})
        if cur.get("closed_at"):  # realistic back-dated handling time for demo analytics
            db[C.AML_ALERTS].update_one({"_id": a["_id"]}, {"$set": {"closed_at": a["created_at"] + timedelta(hours=rnd.uniform(3, 60))}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="drop the database first (refused in production)")
    ap.add_argument("--customers", type=int, default=40)
    a = ap.parse_args()
    s = get_settings()
    pw = os.environ.get("SEED_DEMO_PASSWORD", "")
    try:
        validate_password_strength(pw)
    except ValueError:
        sys.exit("Set SEED_DEMO_PASSWORD to a strong password (10+ chars, upper, lower, digit, symbol). It is used for all demo users.")
    if a.reset:
        if s.is_production:
            sys.exit("Refusing to reset a production database.")
        get_client().drop_database(s.mongodb_db)
    db = get_db()
    ensure_schema(db)
    ensure_reference_data(db)
    if db[C.CUSTOMERS].count_documents({}):
        sys.exit("Database already has customers. Use --reset to reseed.")
    seeder = Seeder(db, pw)
    seeder.staff()
    seeder.customer(0, email="aysha.demo@cba.demo", name="Aysha Iram", occupation="Software engineer", income=1_800_000, age_days=900)
    seeder.customer(1, email="monika.demo@cba.demo", name="Monika M", occupation="Business owner", income=4_500_000, age_days=700)
    for i in range(2, a.customers):
        kw = {}
        if i == 11:
            kw = {"occupation": "Student", "income": 120_000}
        if i == 13:
            kw = {"age_days": 20, "risk": "MEDIUM"}
        if i == 9:
            kw = {"risk": "HIGH", "pep": True}
        if i == 15:
            kw = {"age_days": 900}
        seeder.customer(i, **kw)
    print(f"Created {len(seeder.customers)} synthetic customers and 4 staff users")
    for idx, c in enumerate(seeder.customers):
        window = min(DAYS, int((utcnow() - c["opened"]).days))
        if idx == 15:  # genuinely dormant account: last used ~11 months ago, reactivated recently (see typologies)
            db[C.ACCOUNTS].update_one({"_id": c["account"]["_id"]}, {"$set": {"last_activity_at": utcnow() - timedelta(days=330), "balance": 420_000.0, "opening_balance": 420_000.0, "is_migrated_balance": True}})
            continue
        if window >= DAYS:  # established customers were active before the demo window starts
            db[C.ACCOUNTS].update_one({"_id": c["account"]["_id"]}, {"$set": {"last_activity_at": at(DAYS + rnd.randint(1, 5)),
                                                                              "balance": (ob := round(c["annual_income"] / 12 * rnd.uniform(0.5, 2.0), 2)),
                                                                              "opening_balance": ob, "is_migrated_balance": True}})
        seeder.normal_activity(c, start_days=window)
    typologies(seeder)
    print(f"Running {len(seeder.events)} synthetic transactions through the live AML pipeline...")
    seeder.run_events()
    workflow(db)
    alerts = db[C.AML_ALERTS].count_documents({})
    held = db[C.TRANSACTIONS].count_documents({"status": "ON_HOLD"})
    print(f"Done: {seeder.ok} transactions posted, {seeder.rejected} rejected by banking rules, {alerts} alerts, {held} held.")
    print("Demo logins (password = SEED_DEMO_PASSWORD): admin@cba.demo, compliance@cba.demo, analyst@cba.demo, analyst2@cba.demo, "
          "aysha.demo@cba.demo, monika.demo@cba.demo")


if __name__ == "__main__":
    main()
