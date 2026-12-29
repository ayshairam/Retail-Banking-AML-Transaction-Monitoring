"""MongoDB connection management (PyMongo, the officially maintained driver).

FastAPI runs our synchronous route handlers in a worker thread pool, so the synchronous
PyMongo client is safe and keeps multi-document transactions straightforward.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

from pymongo import MongoClient
from pymongo.client_session import ClientSession
from pymongo.database import Database
from pymongo.errors import OperationFailure

from app.core.config import get_settings

log = logging.getLogger(__name__)

_client: MongoClient | None = None
_supports_transactions: bool | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        s = get_settings()
        _client = MongoClient(s.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=5000, appname="sentinelbank-ai")
    return _client


def get_db() -> Database:
    return get_client()[get_settings().mongodb_db]


def close_client() -> None:
    global _client, _supports_transactions
    if _client is not None:
        _client.close()
    _client = None
    _supports_transactions = None


def supports_transactions() -> bool:
    """Multi-document transactions need a replica set or sharded cluster (e.g. Atlas)."""
    global _supports_transactions
    if _supports_transactions is None:
        try:
            hello = get_client().admin.command("hello")
            _supports_transactions = bool(hello.get("setName")) or hello.get("msg") == "isdbgrid"
        except Exception:  # pragma: no cover - server unreachable
            _supports_transactions = False
        log.info("MongoDB multi-document transactions supported: %s", _supports_transactions)
    return _supports_transactions


@contextmanager
def transaction_session() -> Iterator[ClientSession | None]:
    """Yields a session inside a transaction when supported, otherwise ``None``.

    Callers pass ``session=`` to every write. On a standalone server the writes still use
    atomic single-document operations with guarded conditions (see transaction_service).
    """
    if not supports_transactions():
        yield None
        return
    with get_client().start_session() as session:
        with session.start_transaction():
            yield session


def ping() -> bool:
    try:
        get_client().admin.command("ping")
        return True
    except OperationFailure:
        return False
    except Exception:
        return False
