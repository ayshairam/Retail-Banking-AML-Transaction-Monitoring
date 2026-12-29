"""In-app notifications for customers and staff."""
from __future__ import annotations

from typing import Iterable

from bson import ObjectId
from pymongo.database import Database

from app.database import collections as C
from app.utils.helpers import utcnow


def notify(db: Database, user_id: ObjectId, *, title: str, body: str, category: str, link: str | None = None, session=None) -> None:
    db[C.NOTIFICATIONS].insert_one(
        {"user_id": user_id, "title": title, "body": body, "category": category, "link": link, "read": False, "created_at": utcnow()},
        session=session,
    )


def notify_roles(db: Database, roles: Iterable[str], *, title: str, body: str, category: str, link: str | None = None, session=None) -> None:
    users = db[C.USERS].find({"role": {"$in": list(roles)}, "is_active": True}, {"_id": 1}, session=session)
    docs = [
        {"user_id": u["_id"], "title": title, "body": body, "category": category, "link": link, "read": False, "created_at": utcnow()}
        for u in users
    ]
    if docs:
        db[C.NOTIFICATIONS].insert_many(docs, session=session)
