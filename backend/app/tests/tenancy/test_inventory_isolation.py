"""Tenant isolation for the AI inventory, at the API layer and in the database."""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from app.tests.conftest import Api, Identity, SentEmail, new_identity

BASE = "/api/v1/ai-tools"
INVENTORY_TABLES = ["ai_tools", "ai_tool_aliases", "discovery_observations"]


@dataclass
class Tenant:
    owner: Identity
    org_id: uuid.UUID
    user_id: uuid.UUID
    tool_id: str
    alias_id: str
    department_id: str

    def headers(self, api: Api) -> dict[str, str]:
        return api.headers(self.owner, self.org_id)


def _tenant(api: Api, label: str) -> Tenant:
    owner = new_identity(f"{label}-owner")
    org_id = api.create_org(owner, f"Org {label}")
    h = api.headers(owner, org_id)
    department_id = api.client.post(
        "/api/v1/organizations/current/departments", json={"name": "Finance"}, headers=h
    ).json()["id"]
    # Both tenants use the same name and domain: aliases are unique per tenant only.
    tool = api.client.post(
        BASE,
        json={"name": "Shared Name", "category": "other", "website": "https://shared.example"},
        headers=h,
    ).json()
    alias = api.client.post(
        f"{BASE}/{tool['id']}/aliases", json={"kind": "name", "value": "Extra"}, headers=h
    ).json()
    user_id = api.client.get("/api/v1/me", headers=api.headers(owner)).json()["id"]
    return Tenant(owner, org_id, uuid.UUID(user_id), tool["id"], alias["id"], department_id)


@pytest.fixture
def tenants(api: Api, outbox: list[SentEmail]) -> tuple[Tenant, Tenant]:
    return _tenant(api, "a"), _tenant(api, "b")


def test_same_name_and_domain_are_allowed_in_different_tenants(
    tenants: tuple[Tenant, Tenant],
) -> None:
    a, b = tenants
    assert a.tool_id != b.tool_id


def test_other_tenant_tools_are_invisible(api: Api, tenants: tuple[Tenant, Tenant]) -> None:
    a, b = tenants
    h = a.headers(api)
    listed = api.client.get(BASE, headers=h).json()
    assert [t["id"] for t in listed["items"]] == [a.tool_id]
    for method, path, body in [
        ("GET", f"{BASE}/{b.tool_id}", None),
        ("GET", f"{BASE}/{b.tool_id}/observations", None),
        ("PATCH", f"{BASE}/{b.tool_id}", {"notes": "x"}),
        ("POST", f"{BASE}/{b.tool_id}/archive", None),
        ("POST", f"{BASE}/{b.tool_id}/aliases", {"kind": "name", "value": "Pwn"}),
        ("DELETE", f"{BASE}/{b.tool_id}/aliases/{b.alias_id}", None),
        ("DELETE", f"{BASE}/{a.tool_id}/aliases/{b.alias_id}", None),
    ]:
        response = api.client.request(method, path, json=body, headers=h)
        assert response.status_code == 404, (method, path, response.text)


def test_cannot_reference_other_tenant_department_or_user(
    api: Api, tenants: tuple[Tenant, Tenant]
) -> None:
    a, b = tenants
    h = a.headers(api)
    department = api.client.patch(
        f"{BASE}/{a.tool_id}", json={"department_id": b.department_id}, headers=h
    )
    assert department.json()["error"]["code"] == "department_not_found"
    owner = api.client.patch(
        f"{BASE}/{a.tool_id}", json={"owner_user_id": str(b.user_id)}, headers=h
    )
    assert owner.json()["error"]["code"] == "owner_not_member"


def test_summary_is_tenant_scoped(api: Api, tenants: tuple[Tenant, Tenant]) -> None:
    a, _ = tenants
    summary = api.client.get("/api/v1/dashboard/summary", headers=a.headers(api)).json()
    assert summary["total"] == 1


# --- Database layer ---------------------------------------------------------------------


def _scope(conn: Connection, org_id: uuid.UUID) -> None:
    conn.execute(text("SELECT set_config('app.current_org_id', :o, true)"), {"o": str(org_id)})


def test_rls_hides_other_tenants_inventory(
    app_engine: Engine, tenants: tuple[Tenant, Tenant]
) -> None:
    a, _ = tenants
    with app_engine.begin() as conn:
        for table in INVENTORY_TABLES:
            assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
        _scope(conn, a.org_id)
        for table in INVENTORY_TABLES:
            orgs = set(conn.scalars(text(f"SELECT DISTINCT organization_id FROM {table}")))
            assert orgs == {a.org_id}, table


def test_observations_are_append_only_and_tools_cannot_be_deleted(
    app_engine: Engine, tenants: tuple[Tenant, Tenant]
) -> None:
    a, _ = tenants
    for statement in (
        "UPDATE discovery_observations SET confidence = 'low'",
        "DELETE FROM discovery_observations",
        "DELETE FROM ai_tools",
    ):
        with app_engine.connect() as conn, conn.begin():
            _scope(conn, a.org_id)
            with pytest.raises(DBAPIError, match="permission denied"):
                conn.execute(text(statement))


def test_cannot_insert_inventory_rows_into_another_tenant(
    app_engine: Engine, tenants: tuple[Tenant, Tenant]
) -> None:
    a, b = tenants
    with app_engine.connect() as conn, conn.begin():
        _scope(conn, a.org_id)
        with pytest.raises(DBAPIError, match="row-level security"):
            conn.execute(
                text(
                    "INSERT INTO ai_tool_aliases "
                    "(id, organization_id, ai_tool_id, kind, value, display_value, source) "
                    "VALUES (:i, :o, :t, 'name', 'pwn', 'pwn', 'manual')"
                ),
                {"i": uuid.uuid4(), "o": b.org_id, "t": b.tool_id},
            )
