"""Extract: read CSV / Excel files (or bytes from an upload / S3 object) into a DataFrame."""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from app.core.exceptions import BusinessRuleError

MAX_ROWS = 2_000_000


def read_bytes(data: bytes, filename: str) -> pd.DataFrame:
    name = filename.lower()
    try:
        if name.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, na_values=["", "NA", "N/A", "null", "NULL", "None", "nan"])
        elif name.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(data), dtype=str)
        else:
            raise BusinessRuleError("Only .csv, .xlsx and .xls files are supported.", code="UNSUPPORTED_FILE")
    except BusinessRuleError:
        raise
    except Exception as exc:
        raise BusinessRuleError(f"The file could not be read: {exc.__class__.__name__}: {str(exc)[:150]}", code="UNREADABLE_FILE") from exc
    if len(df) > MAX_ROWS:
        raise BusinessRuleError(f"Files are limited to {MAX_ROWS:,} rows. Use the PySpark job for larger datasets.", code="FILE_TOO_LARGE")
    return df


def read_path(path: str | Path) -> pd.DataFrame:
    p = Path(path)
    return read_bytes(p.read_bytes(), p.name)
