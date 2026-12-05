"""Cross-tenant isolation at the API layer.

Two organizations, each with an owner. Every attempt by org A's owner to reach
org B's data must fail with 404, whether by selecting org B in the header or by
using org B resource ids while scoped to org A.
"""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import Engine, text

from app.tests.conftest import Api, Identity, SentEmail, new_identity


@dataclass
class Tenant:
    owner: Identity
    org_id: uuid.UUID
    member_id: uuid.UUID
    department_id: uuid.UUID
    invitation_id: uuid.UUID


def _tenant(api: Api, outbox: list[SentEmail], label: str) -> Tenant:
    owner = new_identity(f"{label}-owner")
    org_id = api.create_org(owner, f"Org {label}")
    h = api.headers(owner, org_id)
    member_id = api.add_member(org_id, owner, new_identity(f"{label}-emp"), "employee", outbox)
    department_id = api.client.post(
        "/api/v1/organizations/current/departments", json={"name": "Finance"}, headers=h
    ).json()["id"]
    invitation_id = api.client.post(
        "/api/v1/members/invitations",
        json={"email": f"pending-{label}@example.com", "role": "employee"},
        headers=h,
    ).json()["id"]
    return Tenant(owner, org_id, member_id, uuid.UUID(department_id), uuid.UUID(invitation_id))


@pytest.fixture
def tenants(api: Api, outbox: list[SentEmail]) -> tuple[Tenant, Tenant]:
    return _tenant(api, outbox, "a"), _tenant(api, outbox, "b")


def test_cannot_select_foreign_organization(api: Api, tenants: tuple[Tenant, Tenant]) -> None:
    a, b = tenants
    spoofed = api.headers(a.owner, b.org_id)
    for path in (
        "/api/v1/organizations/current",
        "/api/v1/members",
        "/api/v1/members/invitations",
        "/api/v1/organizations/current/departments",
    ):
        response = api.client.get(path, headers=spoofed)
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "organization_not_found"


def test_nonexistent_and_malformed_org_ids_look_identical(
    api: Api, tenants: tuple[Tenant, Tenant]
) -> None:
    a, b = tenants
    responses = [
        api.client.get("/api/v1/members", headers=api.headers(a.owner, org))
        for org in (b.org_id, uuid.uuid4(), "not-a-uuid")
    ]
    assert {r.status_code for r in responses} == {404}
    assert len({r.json()["error"]["code"] for r in responses}) == 1


def test_cannot_mutate_foreign_resources_from_own_scope(
    api: Api, tenants: tuple[Tenant, Tenant], owner_engine: Engine
) -> None:
    a, b = tenants
    h = api.headers(a.owner, a.org_id)
    attempts = [
        api.client.patch(f"/api/v1/members/{b.member_id}", json={"role": "admin"}, headers=h),
        api.client.delete(f"/api/v1/members/{b.member_id}", headers=h),
        api.client.patch(
            f"/api/v1/organizations/current/departments/{b.department_id}",
            json={"name": "Pwned"},
            headers=h,
        ),
        api.client.delete(
            f"/api/v1/organizations/current/departments/{b.department_id}", headers=h
        ),
        api.client.delete(f"/api/v1/members/invitations/{b.invitation_id}", headers=h),
    ]
    assert [r.status_code for r in attempts] == [404] * len(attempts)

    with owner_engine.connect() as conn:
        assert (
            conn.scalar(text("SELECT role FROM memberships WHERE id = :id"), {"id": b.member_id})
            == "employee"
        )
        assert (
            conn.scalar(
                text("SELECT name FROM departments WHERE id = :id"), {"id": b.department_id}
            )
            == "Finance"
        )
        assert (
            conn.scalar(
                text("SELECT revoked_at FROM invitations WHERE id = :id"), {"id": b.invitation_id}
            )
            is None
        )


def test_cannot_assign_foreign_department(api: Api, tenants: tuple[Tenant, Tenant]) -> None:
    a, b = tenants
    h = api.headers(a.owner, a.org_id)
    response = api.client.patch(
        f"/api/v1/members/{a.member_id}", json={"department_id": str(b.department_id)}, headers=h
    )
    assert response.status_code == 404
    invite = api.client.post(
        "/api/v1/members/invitations",
        json={"email": "z@example.com", "role": "employee", "department_id": str(b.department_id)},
        headers=h,
    )
    assert invite.status_code == 404


def test_listings_contain_only_own_tenant(api: Api, tenants: tuple[Tenant, Tenant]) -> None:
    a, _ = tenants
    h = api.headers(a.owner, a.org_id)
    members = api.client.get("/api/v1/members", headers=h).json()["items"]
    assert {m["user"]["email"].split("-")[0] for m in members} == {"a"}
    invitations = api.client.get("/api/v1/members/invitations", headers=h).json()["items"]
    assert [i["email"] for i in invitations] == ["pending-a@example.com"]
    me = api.client.get("/api/v1/me", headers=api.headers(a.owner)).json()
    assert [m["organization_id"] for m in me["memberships"]] == [str(a.org_id)]
