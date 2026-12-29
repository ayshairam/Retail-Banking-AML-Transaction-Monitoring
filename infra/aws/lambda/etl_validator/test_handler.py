"""Local unit test for the Lambda validation logic (no AWS needed): python -m pytest infra/aws/lambda"""
import io
import sys
import types

sys.modules.setdefault("boto3", types.SimpleNamespace(client=lambda *_a, **_k: None))
from handler import validate_stream  # noqa: E402


def test_accepts_good_file():
    csv = "txn_id,timestamp,customer_ref,account_ref,type,amount\nT1,2026-01-01 10:00:00,C1,A1,DEPOSIT,\"1,000\"\n"
    r = validate_stream(io.StringIO(csv))
    assert r["status"] == "ACCEPTED" and r["rows"] == 1 and r["invalid_rows"] == 0


def test_rejects_missing_columns_and_bad_rows():
    assert validate_stream(io.StringIO("a,b\n1,2\n"))["status"] == "REJECTED"
    csv = "txn_id,timestamp,customer_ref,account_ref,type,amount\nT1,bad,C1,A1,FOO,-1\nT2,2026-01-01,C1,A1,PAYMENT,10\n"
    r = validate_stream(io.StringIO(csv))
    assert r["invalid_rows"] == 1 and r["status"] == "REJECTED" and len(r["errors"][0]["problems"]) == 3
