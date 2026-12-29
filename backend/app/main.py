"""CBA – Commonwealth Bank Australia (independent demo) — FastAPI application entry point."""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.database.bootstrap import ensure_reference_data
from app.database.indexes import ensure_schema
from app.database.mongo import close_client, get_db
from app.routers import accounts, admin, aml, analytics, auth, beneficiaries, customers, health, me, transactions
from app.routers import ai, data, intelligence, ml, reports, stream

settings = get_settings()
configure_logging(settings.log_level, settings.log_json)
log = logging.getLogger("sentinelbank")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_runtime()
    db = get_db()
    ensure_schema(db)
    ensure_reference_data(db)
    from app.streaming import processor as stream
    from app.services import spark_service
    spark_service.recover_stale(db)
    if settings.stream_processor_enabled:
        stream.start()
    log.info("CBA demo API started (env=%s, db=%s)", settings.environment, settings.mongodb_db)
    yield
    stream.stop()
    close_client()


app = FastAPI(
    title="CBA Platform API (independent demo)",
    description="CBA – Commonwealth Bank Australia: Banking Smarter. Protecting Better. Independent academic demo — not affiliated with or endorsed by Commonwealth Bank of Australia.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["Content-Disposition", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    start = time.perf_counter()
    response = await call_next(request)
    duration = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if request.url.path.startswith("/api") and not request.url.path.startswith("/api/docs"):
        # JSON/file API: nothing should ever execute or be framed
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api") and request.url.path != "/api/health":
        log.info("%s %s -> %s (%sms)", request.method, request.url.path, response.status_code, duration,
                 extra={"request_id": rid, "path": request.url.path, "method": request.method, "status": response.status_code, "duration_ms": duration})
    return response


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status, content=body)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return _error(exc.status_code, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")), "message": e["msg"].removeprefix("Value error, ")}
               for e in exc.errors()]
    return _error(422, "VALIDATION_ERROR", "Some fields are invalid.", details)


@app.exception_handler(StarletteHTTPException)
async def http_handler(_: Request, exc: StarletteHTTPException):
    return _error(exc.status_code, "HTTP_ERROR", str(exc.detail))


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error(500, "INTERNAL_ERROR", "An unexpected error occurred. It has been logged.")


for r in (health, auth, me, accounts, transactions, beneficiaries, customers, aml, admin, analytics, ml, ai, data, reports, intelligence, stream):
    app.include_router(r.router, prefix=settings.api_prefix)
