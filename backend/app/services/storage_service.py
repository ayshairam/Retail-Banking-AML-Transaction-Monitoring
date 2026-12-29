"""File storage: Amazon S3 when ``S3_BUCKET`` is configured, otherwise the local filesystem.

The active backend is always reported truthfully (``storage_status``) so the UI never
claims a file is in S3 when it is not.
"""
from __future__ import annotations

import logging
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError

log = logging.getLogger(__name__)
_s3 = None


def _client():
    global _s3
    if _s3 is None:
        import boto3  # credentials come from the EC2 instance role / env, never from code
        _s3 = boto3.client("s3", region_name=get_settings().aws_region)
    return _s3


def storage_status() -> dict:
    s = get_settings()
    if s.s3_enabled:
        return {"backend": "s3", "bucket": s.s3_bucket, "prefix": s.s3_prefix, "region": s.aws_region}
    return {"backend": "local", "path": str(s.local_storage_dir),
            "note": "S3_BUCKET is not configured; files are stored on the server's local disk."}


def save_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> dict:
    s = get_settings()
    key = key.lstrip("/")
    if s.s3_enabled:
        full = f"{s.s3_prefix.strip('/')}/{key}" if s.s3_prefix else key
        try:
            _client().put_object(Bucket=s.s3_bucket, Key=full, Body=data, ContentType=content_type, ServerSideEncryption="AES256")
        except Exception as exc:
            log.error("S3 upload failed for %s: %s", full, exc)
            raise ServiceUnavailableError(f"Upload to S3 failed: {exc.__class__.__name__}", code="S3_UPLOAD_FAILED") from exc
        return {"backend": "s3", "uri": f"s3://{s.s3_bucket}/{full}", "key": full, "size": len(data)}
    path = Path(s.local_storage_dir) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"backend": "local", "uri": f"file://{path}", "key": key, "size": len(data)}


def read_bytes(stored: dict) -> bytes:
    if stored["backend"] == "s3":
        s = get_settings()
        return _client().get_object(Bucket=s.s3_bucket, Key=stored["key"])["Body"].read()
    return (Path(get_settings().local_storage_dir) / stored["key"]).read_bytes()
