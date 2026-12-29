"""Streaming transaction processing on MongoDB change streams.

Every transaction the core banking service writes is pushed to this processor by the database
(change stream on ``transactions``; needs the replica set the platform already requires).
The processor:

1. publishes each new or status-changed transaction to live subscribers (Server-Sent Events);
2. aggregates one-minute tumbling windows (processing time): count, volume, flagged, held,
   risk mix, types, and persists closed windows in ``stream_windows``;
3. runs stateful sliding-window detectors that look ACROSS customers, which the per-transaction
   AML rules cannot see:
     - FAN_IN: one account receives transfers from >= N distinct senders within W minutes
     - BURST:  one account makes >= N outgoing transactions within W minutes
   Signals are stored in ``stream_signals`` (deduplicated) and pushed to subscribers. They are
   leads for an analyst, not alerts: nothing is blocked automatically.

The resume token is persisted, so after a restart the processor continues where it stopped
(within the oplog window) instead of missing or replaying events.
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from pymongo.errors import PyMongoError

from app.database import collections as C
from app.database.mongo import get_db

log = logging.getLogger("stream")

SIGNALS = "stream_signals"
STATE = "stream_state"
FAN_IN_SENDERS, FAN_IN_MINUTES = 4, 30
BURST_TXNS, BURST_MINUTES = 6, 10


def _now() -> datetime:
    return datetime.now(timezone.utc)


def summarize(t: dict) -> dict:
    """The fields pushed to live subscribers (no personal data beyond what the monitoring page already shows)."""
    risk = t.get("risk") or {}
    return {"id": str(t["_id"]), "reference": t.get("reference"), "type": t.get("type"), "amount": t.get("amount"),
            "channel": t.get("channel"), "status": t.get("status"), "account_number": t.get("account_number"),
            "counterparty_account_number": t.get("counterparty_account_number"), "payee": (t.get("payee") or {}).get("name") if isinstance(t.get("payee"), dict) else t.get("payee"),
            "risk_score": risk.get("score"), "risk_level": risk.get("level"), "is_flagged": bool(t.get("is_flagged")),
            "triggered_rules": [r.get("name") or r.get("code") for r in risk.get("triggered_rules", []) if isinstance(r, dict)],
            "ml_probability": (risk.get("ml") or {}).get("probability_suspicious"), "created_at": t.get("created_at"),
            "processed_at": _now()}


class Window:
    def __init__(self, start: datetime):
        self.start = start
        self.count = self.flagged = self.held = 0
        self.volume = 0.0
        self.by_level: dict[str, int] = defaultdict(int)
        self.by_type: dict[str, int] = defaultdict(int)
        self.max_risk = 0

    def add(self, s: dict) -> None:
        self.count += 1
        self.volume += float(s.get("amount") or 0)
        self.flagged += int(s.get("is_flagged") or 0)
        self.held += int(s.get("status") == "ON_HOLD")
        self.by_level[s.get("risk_level") or "UNSCORED"] += 1
        self.by_type[s.get("type") or "OTHER"] += 1
        self.max_risk = max(self.max_risk, s.get("risk_score") or 0)

    def doc(self) -> dict:
        return {"window_start": self.start, "window_end": self.start + timedelta(minutes=1), "transactions": self.count,
                "volume": round(self.volume, 2), "flagged": self.flagged, "held": self.held, "by_level": dict(self.by_level),
                "by_type": dict(self.by_type), "max_risk": self.max_risk, "created_at": _now()}


class Detectors:
    """Sliding-window state keyed by account. Pure logic, unit-testable without a database."""

    def __init__(self):
        self.inbound: dict[str, deque] = defaultdict(deque)   # account -> (time, sender, amount, ref)
        self.outbound: dict[str, deque] = defaultdict(deque)  # account -> (time, amount, ref)

    @staticmethod
    def _trim(q: deque, cutoff: datetime) -> None:
        while q and q[0][0] < cutoff:
            q.popleft()

    def observe(self, s: dict, at: datetime) -> list[dict]:
        out = []
        acct, cp = s.get("account_number"), s.get("counterparty_account_number")
        if s.get("type") in ("TRANSFER", "PAYMENT", "WITHDRAWAL") and acct:
            q = self.outbound[acct]
            q.append((at, float(s.get("amount") or 0), s.get("reference")))
            self._trim(q, at - timedelta(minutes=BURST_MINUTES))
            if len(q) >= BURST_TXNS:
                out.append({"kind": "BURST", "account_number": acct, "window_minutes": BURST_MINUTES, "transactions": len(q),
                            "volume": round(sum(x[1] for x in q), 2), "references": [x[2] for x in q][-10:],
                            "message": f"{len(q)} outgoing transactions from {acct} in {BURST_MINUTES} minutes"})
        if s.get("type") == "TRANSFER" and cp and acct:
            q = self.inbound[cp]
            q.append((at, acct, float(s.get("amount") or 0), s.get("reference")))
            self._trim(q, at - timedelta(minutes=FAN_IN_MINUTES))
            senders = {x[1] for x in q}
            if len(senders) >= FAN_IN_SENDERS:
                out.append({"kind": "FAN_IN", "account_number": cp, "window_minutes": FAN_IN_MINUTES, "senders": sorted(senders),
                            "transactions": len(q), "volume": round(sum(x[2] for x in q), 2), "references": [x[3] for x in q][-10:],
                            "message": f"{cp} received transfers from {len(senders)} different accounts in {FAN_IN_MINUTES} minutes"})
        return out


class Broadcaster:
    """Fan-out from the processor thread to asyncio subscribers (one queue per SSE connection)."""

    def __init__(self):
        self._subs: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self._lock = threading.Lock()

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue]:
        sub = (asyncio.get_running_loop(), asyncio.Queue(maxsize=500))
        with self._lock:
            self._subs.add(sub)
        return sub

    def unsubscribe(self, sub) -> None:
        with self._lock:
            self._subs.discard(sub)

    @property
    def subscribers(self) -> int:
        return len(self._subs)

    def publish(self, event: str, data: dict) -> None:
        with self._lock:
            subs = list(self._subs)
        for loop, q in subs:
            def put(q=q):
                if q.full():  # slow consumer: drop the oldest event rather than block the stream
                    q.get_nowait()
                q.put_nowait((event, data))
            try:
                loop.call_soon_threadsafe(put)
            except RuntimeError:
                self.unsubscribe((loop, q))


broadcaster = Broadcaster()


class StreamProcessor(threading.Thread):
    def __init__(self):
        super().__init__(name="txn-stream-processor", daemon=True)
        self._stop = threading.Event()
        self.window: Window | None = None
        self.detectors = Detectors()
        self.processed = 0
        self.started_at = _now()
        self.last_event_at: datetime | None = None
        self.error: str | None = None
        self.connected = False

    def stop(self) -> None:
        self._stop.set()

    # ---------------------------------------------------------------- window handling
    def _flush(self, db, force: bool = False) -> None:
        now = _now()
        if self.window and (force or now >= self.window.start + timedelta(minutes=1)):
            if self.window.count:
                doc = self.window.doc()
                db[C.STREAM_WINDOWS].update_one({"window_start": doc["window_start"]}, {"$set": doc}, upsert=True)
                broadcaster.publish("window", doc)
            self.window = None

    def _signal(self, db, sig: dict) -> None:
        bucket = _now().replace(second=0, microsecond=0)
        key = f"{sig['kind']}:{sig['account_number']}:{bucket - timedelta(minutes=bucket.minute % sig['window_minutes'])}"
        doc = {**sig, "key": key, "detected_at": _now(), "status": "NEW"}
        res = db[SIGNALS].update_one({"key": key}, {"$setOnInsert": doc}, upsert=True)
        if res.upserted_id is not None:
            doc["id"] = str(res.upserted_id)
            broadcaster.publish("signal", doc)
            log.info("stream signal %s on %s", sig["kind"], sig["account_number"])

    def handle(self, db, change: dict) -> None:
        t = change.get("fullDocument")
        if not t:
            return
        s = summarize(t)
        s["operation"] = change.get("operationType")
        broadcaster.publish("txn", s)
        if change.get("operationType") != "insert":
            return  # status changes (e.g. hold released) are pushed but not counted twice
        now = _now()
        self._flush(db)
        if self.window is None:
            self.window = Window(now.replace(second=0, microsecond=0))
        self.window.add(s)
        for sig in self.detectors.observe(s, now):
            self._signal(db, sig)
        self.processed += 1
        self.last_event_at = now

    def run(self) -> None:
        db = get_db()
        backoff = 1
        while not self._stop.is_set():
            try:
                state = db[STATE].find_one({"_id": "transactions"}) or {}
                kwargs = {"full_document": "updateLookup", "max_await_time_ms": 1000}
                if state.get("resume_token"):
                    kwargs["resume_after"] = state["resume_token"]
                pipeline = [{"$match": {"$or": [{"operationType": "insert"},
                                                {"operationType": "update", "updateDescription.updatedFields.status": {"$exists": True}}]}}]
                with db[C.TRANSACTIONS].watch(pipeline, **kwargs) as stream:
                    self.connected, self.error, backoff = True, None, 1
                    last_saved = _now()
                    while not self._stop.is_set():
                        if not stream.alive:
                            # the collection or database was dropped (e.g. seed_demo --reset): the stream is
                            # invalidated and can't be resumed, so start a fresh one from now
                            log.info("change stream invalidated (collection dropped); reopening")
                            db[STATE].delete_one({"_id": "transactions"})
                            break
                        change = stream.try_next()
                        if change is not None:
                            if change.get("operationType") in ("invalidate", "drop", "dropDatabase", "rename"):
                                continue
                            self.handle(db, change)
                        self._flush(db)
                        if stream.alive and stream.resume_token and (_now() - last_saved).total_seconds() > 2:
                            db[STATE].update_one({"_id": "transactions"}, {"$set": {"resume_token": stream.resume_token, "updated_at": _now()}}, upsert=True)
                            last_saved = _now()
            except PyMongoError as exc:
                self.connected = False
                self.error = f"{exc.__class__.__name__}: {str(exc)[:200]}"
                if "resume" in str(exc).lower() or "ChangeStreamHistoryLost" in str(exc):
                    db[STATE].delete_one({"_id": "transactions"})  # token too old: start from now
                log.warning("change stream error (%s); retrying in %ss", self.error, backoff)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 30)
        self._flush(db, force=True)

    def status(self) -> dict:
        return {"running": self.is_alive(), "connected": self.connected, "processed_since_start": self.processed, "started_at": self.started_at,
                "last_event_at": self.last_event_at, "subscribers": broadcaster.subscribers, "error": self.error,
                "detectors": {"fan_in": {"senders": FAN_IN_SENDERS, "minutes": FAN_IN_MINUTES}, "burst": {"transactions": BURST_TXNS, "minutes": BURST_MINUTES}}}


_processor: StreamProcessor | None = None


def start() -> StreamProcessor:
    global _processor
    if _processor is None or not _processor.is_alive():
        _processor = StreamProcessor()
        _processor.start()
        log.info("Transaction stream processor started")
    return _processor


def stop() -> None:
    if _processor:
        _processor.stop()


def status() -> dict:
    return _processor.status() if _processor else {"running": False, "connected": False, "error": "Stream processor is disabled (STREAM_PROCESSOR_ENABLED=false)."}
