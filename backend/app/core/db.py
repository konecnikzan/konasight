"""Database engine, sessions and the row-level-security scope hook.

Every transaction applies the request's tenant scope to Postgres using
transaction-local settings (``set_config(..., is_local => true)``). Row-level
security policies (see ``alembic/rls.py``) read these settings. This is a second
line of defence: application code must still scope every query explicitly.
"""

from collections.abc import Iterator
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import Session, SessionTransaction, sessionmaker

from app.core.config import get_settings

_ORG_KEY = "rls_org_id"
_USER_KEY = "rls_user_id"

_SET_SCOPE_SQL = text(
    "SELECT set_config('app.current_org_id', :org_id, true), "
    "set_config('app.current_user_id', :user_id, true)"
)


def create_db_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=10)


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings().database_url.get_secret_value())


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=True)
    event.listen(factory, "after_begin", _apply_scope_on_begin)
    return factory


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return make_session_factory(get_engine())


def _scope_params(session: Session) -> dict[str, str]:
    org_id: UUID | None = session.info.get(_ORG_KEY)
    user_id: UUID | None = session.info.get(_USER_KEY)
    return {
        "org_id": str(org_id) if org_id else "",
        "user_id": str(user_id) if user_id else "",
    }


def _apply_scope_on_begin(
    session: Session, _transaction: SessionTransaction, connection: Connection
) -> None:
    connection.execute(_SET_SCOPE_SQL, _scope_params(session))


def set_rls_scope(
    session: Session, *, organization_id: UUID | None = None, user_id: UUID | None = None
) -> None:
    """Set the tenant/user scope for this session's current and future transactions."""
    session.info[_ORG_KEY] = organization_id
    session.info[_USER_KEY] = user_id
    if session.in_transaction():
        session.execute(_SET_SCOPE_SQL, _scope_params(session))


def get_db() -> Iterator[Session]:
    """FastAPI dependency. Services commit explicitly; anything uncommitted is rolled back."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def ping(session: Session) -> Any:
    return session.execute(text("SELECT 1")).scalar_one()
