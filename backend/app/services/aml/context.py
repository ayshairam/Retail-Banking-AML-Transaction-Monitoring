"""Builds the behavioural context used by AML rules, risk scoring and the ML model.

All values are computed from persisted MongoDB data at evaluation time — nothing is
hard-coded or random. The candidate transaction is evaluated *before* funds move so
that high-risk transactions can be held for review.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from pymongo.database import Database

from app.database import collections as C

COUNTED_STATUSES = ["COMPLETED", "ON_HOLD"]
DEBIT_TYPES = ["WITHDRAWAL", "TRANSFER", "PAYMENT"]


@dataclass
class TxnContext:
    txn: dict  # candidate: type, amount, channel, location_country, created_at, customer_id, account_id
    customer: dict
    account: dict
    location: dict | None
    rule_params: dict = field(default_factory=dict)  # rule_type -> parameters (from DB)
    _cache: dict = field(default_factory=dict)
    db: Database | None = None

    @property
    def now(self) -> datetime:
        return self.txn["created_at"]

    @property
    def is_debit(self) -> bool:
        return self.txn["type"] in DEBIT_TYPES

    def _base_filter(self, since: datetime) -> dict:
        return {"customer_id": self.customer["_id"], "status": {"$in": COUNTED_STATUSES},
                "created_at": {"$gt": since, "$lte": self.now}}

    def count_in_window(self, minutes: int) -> int:
        """Prior transactions in the rolling window plus the candidate itself."""
        key = ("count", minutes)
        if key not in self._cache:
            since = self.now - timedelta(minutes=minutes)
            self._cache[key] = self.db[C.TRANSACTIONS].count_documents(self._base_filter(since)) + 1
        return self._cache[key]

    def count_in_band(self, minutes: int, low: float, high: float) -> int:
        since = self.now - timedelta(minutes=minutes)
        q = self._base_filter(since) | {"amount": {"$gte": low, "$lt": high}}
        n = self.db[C.TRANSACTIONS].count_documents(q)
        return n + (1 if low <= self.txn["amount"] < high else 0)

    def flows_in_window(self, hours: int) -> tuple[float, float]:
        """(credits_in, debits_out) for the account over the window, excluding the candidate."""
        key = ("flows", hours)
        if key not in self._cache:
            since = self.now - timedelta(hours=hours)
            acc_id = self.account["_id"]
            pipeline = [
                {"$match": {"status": {"$in": COUNTED_STATUSES}, "created_at": {"$gt": since, "$lte": self.now},
                            "$or": [{"account_id": acc_id}, {"counterparty_account_id": acc_id}]}},
                {"$project": {"amount": 1, "credit": {"$or": [
                    {"$eq": ["$type", "DEPOSIT"]},
                    {"$and": [{"$eq": ["$type", "TRANSFER"]}, {"$eq": ["$counterparty_account_id", acc_id]}]}]}}},
                {"$group": {"_id": "$credit", "total": {"$sum": "$amount"}}},
            ]
            totals = {r["_id"]: r["total"] for r in self.db[C.TRANSACTIONS].aggregate(pipeline)}
            self._cache[key] = (float(totals.get(True, 0.0)), float(totals.get(False, 0.0)))
        return self._cache[key]

    def avg_amount_90d(self) -> float | None:
        if "avg90" not in self._cache:
            since = self.now - timedelta(days=90)
            res = list(self.db[C.TRANSACTIONS].aggregate([
                {"$match": self._base_filter(since)},
                {"$group": {"_id": None, "avg": {"$avg": "$amount"}, "n": {"$sum": 1}}},
            ]))
            self._cache["avg90"] = float(res[0]["avg"]) if res and res[0]["n"] >= 3 else None
        return self._cache["avg90"]

    def prior_confirmed_alerts(self) -> int:
        if "confirmed" not in self._cache:
            self._cache["confirmed"] = self.db[C.AML_ALERTS].count_documents(
                {"customer_id": self.customer["_id"], "status": "CONFIRMED_SUSPICIOUS"})
        return self._cache["confirmed"]

    def account_age_days(self) -> float:
        return max(0.0, (self.now - self.account["created_at"]).total_seconds() / 86400)

    def days_since_last_activity(self) -> float:
        last = self.account.get("last_activity_at") or self.account["created_at"]
        return max(0.0, (self.now - last).total_seconds() / 86400)

    def monthly_income(self) -> float:
        return float(self.customer.get("annual_income") or 0) / 12.0
