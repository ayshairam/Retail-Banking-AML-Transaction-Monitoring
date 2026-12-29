from fastapi import APIRouter

from app.core.config import get_settings
from app.database.mongo import ping, supports_transactions
from app.services import ml_service
from app.services.ai import ollama_client
from app.services.storage_service import storage_status

router = APIRouter(tags=["Health"])


@router.get("/health")
def health():
    s = get_settings()
    db_ok = ping()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": s.app_name,
        "environment": s.environment,
        "database": {"connected": db_ok, "transactions_supported": supports_transactions() if db_ok else None},
        "ml_models": ml_service.status(),
        "ai": ollama_client.status(quick=True),
        "storage": storage_status(),
    }
