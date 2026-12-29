"""Live transaction stream (Server-Sent Events) and stream-processing results."""
from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import Field
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.deps import db_dep, require_permission
from app.core.exceptions import NotFoundError
from app.schemas.common import StrictModel
from app.services import audit_service
from app.streaming import processor
from app.utils.helpers import oid, serialize, utcnow

router = APIRouter(prefix="/stream", tags=["Streaming"])
HEARTBEAT_SECONDS = 15


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(serialize(data), default=str)}\n\n"


@router.get("/events")
async def events(request: Request, user: dict = Depends(require_permission("transactions:read_all"))):
    """Server-Sent Events: `txn` (each new/updated transaction), `window` (closed one-minute window), `signal` (detector hit).
    Authenticate with the normal Bearer header (the web app uses fetch streaming, not EventSource)."""
    sub = processor.broadcaster.subscribe()
    _, queue = sub

    async def gen():
        try:
            yield "retry: 5000\n\n"
            yield _sse("hello", processor.status())
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event, data = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_SECONDS)
                    yield _sse(event, data)
                except asyncio.TimeoutError:
                    yield f": heartbeat {utcnow().isoformat()}\n\n"  # keeps proxies from closing the connection
        finally:
            processor.broadcaster.unsubscribe(sub)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})


@router.get("/status")
def status(user: dict = Depends(require_permission("transactions:read_all"))):
    return serialize(processor.status())


@router.get("/windows")
def windows(minutes: int = Query(60, ge=5, le=1440), user: dict = Depends(require_permission("transactions:read_all")),
            db: Database = Depends(db_dep)):
    from app.database import collections as C
    since = utcnow() - timedelta(minutes=minutes)
    return serialize(list(db[C.STREAM_WINDOWS].find({"window_start": {"$gte": since}}, {"_id": 0}).sort("window_start", 1)))


@router.get("/signals")
def signals(status: str | None = None, limit: int = Query(50, ge=1, le=200), user: dict = Depends(require_permission("transactions:read_all")),
            db: Database = Depends(db_dep)):
    flt = {"status": status} if status else {}
    return serialize(list(db[processor.SIGNALS].find(flt).sort("detected_at", DESCENDING).limit(limit)))


class SignalUpdate(StrictModel):
    status: Literal["REVIEWED", "DISMISSED", "ESCALATED"]
    note: str = Field(min_length=3, max_length=1000)


@router.put("/signals/{signal_id}")
def update_signal(signal_id: str, body: SignalUpdate, user: dict = Depends(require_permission("alerts:comment")), db: Database = Depends(db_dep)):
    sig = db[processor.SIGNALS].find_one({"_id": oid(signal_id, "Signal")})
    if not sig:
        raise NotFoundError("Signal not found.")
    db[processor.SIGNALS].update_one({"_id": sig["_id"]}, {"$set": {"status": body.status, "reviewed_by": user["email"], "reviewed_at": utcnow(),
                                                                    "review_note": body.note}})
    audit_service.record(db, action=f"STREAM_SIGNAL_{body.status}", actor=user, entity_type="stream_signal", entity_id=sig["_id"],
                         details={"kind": sig["kind"], "account": sig["account_number"], "note": body.note})
    return serialize(db[processor.SIGNALS].find_one({"_id": sig["_id"]}))
