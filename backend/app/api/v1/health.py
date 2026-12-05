from fastapi import APIRouter

from app.core.db import ping
from app.core.errors import ServiceUnavailableError
from app.security.deps import DbSession

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(db: DbSession) -> dict[str, str]:
    try:
        ping(db)
    except Exception as exc:
        raise ServiceUnavailableError(code="database_unavailable") from exc
    return {"status": "ready"}
