"""Row-level security: the database itself enforces tenant boundaries for the
runtime role, even if application code forgets a filter."""

import uuid

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from app.tests.conftest import Api, SentEmail, new_identity


def _scope(conn: Connection, org_id: uuid.UUID | None, user_id: uuid.UUID | None = None) -> None:
    conn.execute(
        text(
            "SELECT set_config('app.current_org_id', :o, true), "
            "set_config('app.current_user_id', :u, true)"
        ),
        {"o": str(org_id) if org_id else "", "u": str(user_id) if user_id else ""},
    )


@pytest.fixture
def two_orgs(api: Api, outbox: list[SentEmail]) -> tuple[uuid.UUID, uuid.UUID]:
    orgs = []
    for label in ("a", "b"):
        owner = new_identity(label)
        org_id = api.create_org(owner, f"Org {label}")
        api.client.post(
            "/api/v1/organizations/current/departments",
            json={"name": "Finance"},
            headers=api.headers(owner, org_id),
        )
        api.add_member(org_id, owner, new_identity(f"{label}-emp"), "employee", outbox)
        orgs.append(org_id)
    return orgs[0], orgs[1]


TENANT_TABLES = ["memberships", "departments", "invitations", "audit_logs"]


def test_unscoped_runtime_role_sees_no_tenant_rows(
    app_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with app_engine.begin() as conn:
        for table in TENANT_TABLES:
            assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table


def test_unfiltered_queries_return_only_scoped_tenant(
    app_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    org_a, _ = two_orgs
    with app_engine.begin() as conn:
        _scope(conn, org_a)
        for table in TENANT_TABLES:
            orgs = set(conn.scalars(text(f"SELECT DISTINCT organization_id FROM {table}")))
            assert orgs == {org_a}, table


def test_cannot_write_rows_into_another_tenant(
    app_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    org_a, org_b = two_orgs
    with app_engine.connect() as conn, conn.begin():
        _scope(conn, org_a)
        with pytest.raises(DBAPIError, match="row-level security"):
            conn.execute(
                text("INSERT INTO departments (id, organization_id, name) VALUES (:i, :o, 'X')"),
                {"i": uuid.uuid4(), "o": org_b},
            )


def test_cannot_update_or_delete_another_tenant(
    app_engine: Engine, owner_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    org_a, org_b = two_orgs
    with app_engine.begin() as conn:
        _scope(conn, org_a)
        updated = conn.execute(
            text("UPDATE departments SET name = 'Pwned' WHERE organization_id = :o"), {"o": org_b}
        )
        deleted = conn.execute(
            text("DELETE FROM memberships WHERE organization_id = :o"), {"o": org_b}
        )
        assert updated.rowcount == 0
        assert deleted.rowcount == 0
    with owner_engine.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT count(*) FROM memberships WHERE organization_id = :o"), {"o": org_b}
            )
            == 2
        )


def test_user_scope_reveals_only_own_memberships(
    app_engine: Engine, owner_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    org_a, _ = two_orgs
    with owner_engine.connect() as conn:
        user_id = conn.scalar(
            text("SELECT user_id FROM memberships WHERE organization_id = :o AND role = 'owner'"),
            {"o": org_a},
        )
    with app_engine.begin() as conn:
        _scope(conn, None, user_id)
        rows = conn.execute(text("SELECT organization_id, user_id FROM memberships")).all()
        assert rows == [(org_a, user_id)]
        # The read-only widening does not grant writes outside the current org.
        assert (
            conn.execute(
                text("UPDATE memberships SET role = 'admin' WHERE user_id = :u"), {"u": user_id}
            ).rowcount
            == 0
        )


def test_audit_log_is_append_only(
    app_engine: Engine, two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    org_a, _ = two_orgs
    for statement in ("UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs"):
        with app_engine.connect() as conn, conn.begin():
            _scope(conn, org_a)
            with pytest.raises(DBAPIError, match="permission denied"):
                conn.execute(text(statement))


def test_runtime_role_cannot_read_auth_schema_or_alter_tables(app_engine: Engine) -> None:
    for statement in ("SELECT 1 FROM auth.pg_class_does_not_matter", "DROP TABLE organizations"):
        with app_engine.connect() as conn, conn.begin(), pytest.raises(DBAPIError):
            conn.execute(text(statement))
