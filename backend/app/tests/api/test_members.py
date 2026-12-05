import uuid

import pytest
from sqlalchemy import Engine, text

from app.tests.conftest import Api, Identity, SentEmail, new_identity

ROLES = ["owner", "admin", "security_manager", "department_manager", "employee", "auditor"]


@pytest.fixture
def org(
    api: Api, outbox: list[SentEmail]
) -> tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]:
    """An organization with one member per role. Returns (org_id, identities, membership ids)."""
    identities = {role: new_identity(role) for role in ROLES}
    org_id = api.create_org(identities["owner"])
    memberships = {}
    for role in ROLES[1:]:
        memberships[role] = api.add_member(
            org_id, identities["owner"], identities[role], role, outbox
        )
    members = api.client.get("/api/v1/members", headers=api.headers(identities["owner"], org_id))
    memberships["owner"] = next(
        uuid.UUID(m["id"]) for m in members.json()["items"] if m["role"] == "owner"
    )
    return org_id, identities, memberships


# (endpoint, method, allowed roles) — the authorization matrix.
MATRIX = [
    ("GET", "/api/v1/organizations/current", set(ROLES)),
    ("GET", "/api/v1/members", {"owner", "admin", "security_manager", "auditor"}),
    ("GET", "/api/v1/members/invitations", {"owner", "admin"}),
    ("PATCH", "/api/v1/organizations/current", {"owner", "admin"}),
    ("POST", "/api/v1/organizations/current/departments", {"owner", "admin"}),
]


@pytest.mark.parametrize(("method", "path", "allowed"), MATRIX)
def test_authorization_matrix(
    api: Api,
    org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]],
    method: str,
    path: str,
    allowed: set[str],
) -> None:
    org_id, identities, _ = org
    for role, identity in identities.items():
        body = {"PATCH": {}, "POST": {"name": f"Dept {role}"}}.get(method)
        response = api.client.request(
            method, path, json=body, headers=api.headers(identity, org_id)
        )
        expected_ok = role in allowed
        assert (response.status_code < 400) is expected_ok, (
            role,
            response.status_code,
            response.text,
        )
        if not expected_ok:
            assert response.status_code == 403


def test_member_mutations_forbidden_for_non_admins(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, memberships = org
    target = memberships["employee"]
    for role in ("security_manager", "department_manager", "employee", "auditor"):
        h = api.headers(identities[role], org_id)
        assert (
            api.client.patch(
                f"/api/v1/members/{target}", json={"role": "admin"}, headers=h
            ).status_code
            == 403
        )
        assert api.client.delete(f"/api/v1/members/{target}", headers=h).status_code == 403


def test_admin_changes_role_and_it_is_audited(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]], owner_engine: Engine
) -> None:
    org_id, identities, memberships = org
    response = api.client.patch(
        f"/api/v1/members/{memberships['employee']}",
        json={"role": "security_manager"},
        headers=api.headers(identities["admin"], org_id),
    )
    assert response.status_code == 200
    assert response.json()["role"] == "security_manager"
    with owner_engine.connect() as conn:
        meta = conn.scalar(
            text("SELECT metadata FROM audit_logs WHERE action = 'member.role_changed'")
        )
    assert meta == {"from": "employee", "to": "security_manager"}


def test_only_owner_can_grant_or_touch_owner_role(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, memberships = org
    admin = api.headers(identities["admin"], org_id)

    grant = api.client.patch(
        f"/api/v1/members/{memberships['employee']}", json={"role": "owner"}, headers=admin
    )
    assert grant.status_code == 403
    assert grant.json()["error"]["code"] == "owner_required"

    demote = api.client.patch(
        f"/api/v1/members/{memberships['owner']}", json={"role": "employee"}, headers=admin
    )
    assert demote.status_code == 403
    assert (
        api.client.delete(f"/api/v1/members/{memberships['owner']}", headers=admin).status_code
        == 403
    )

    invite_owner = api.client.post(
        "/api/v1/members/invitations",
        json={"email": "x@example.com", "role": "owner"},
        headers=admin,
    )
    assert invite_owner.status_code == 403

    owner = api.headers(identities["owner"], org_id)
    promote = api.client.patch(
        f"/api/v1/members/{memberships['admin']}", json={"role": "owner"}, headers=owner
    )
    assert promote.status_code == 200


def test_last_owner_cannot_be_demoted_or_removed(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, memberships = org
    owner = api.headers(identities["owner"], org_id)
    for response in (
        api.client.patch(
            f"/api/v1/members/{memberships['owner']}", json={"role": "admin"}, headers=owner
        ),
        api.client.delete(f"/api/v1/members/{memberships['owner']}", headers=owner),
    ):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "last_owner"

    # With a second owner, the first may step down.
    api.client.patch(
        f"/api/v1/members/{memberships['admin']}", json={"role": "owner"}, headers=owner
    )
    step_down = api.client.patch(
        f"/api/v1/members/{memberships['owner']}", json={"role": "admin"}, headers=owner
    )
    assert step_down.status_code == 200


def test_remove_member(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, memberships = org
    admin = api.headers(identities["admin"], org_id)
    assert (
        api.client.delete(f"/api/v1/members/{memberships['employee']}", headers=admin).status_code
        == 204
    )
    # The removed user loses access immediately.
    removed = api.client.get(
        "/api/v1/organizations/current", headers=api.headers(identities["employee"], org_id)
    )
    assert removed.status_code == 404


def test_assign_department_and_clear_it(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, memberships = org
    owner = api.headers(identities["owner"], org_id)
    dept = api.client.post(
        "/api/v1/organizations/current/departments", json={"name": "Sales"}, headers=owner
    ).json()
    target = f"/api/v1/members/{memberships['employee']}"

    assigned = api.client.patch(target, json={"department_id": dept["id"]}, headers=owner)
    assert assigned.json()["department"]["name"] == "Sales"
    # Omitting department_id leaves it unchanged; explicit null clears it.
    assert (
        api.client.patch(target, json={"role": "auditor"}, headers=owner).json()["department"]
        is not None
    )
    assert (
        api.client.patch(target, json={"department_id": None}, headers=owner).json()["department"]
        is None
    )

    unknown = api.client.patch(target, json={"department_id": str(uuid.uuid4())}, headers=owner)
    assert unknown.status_code == 404


def test_members_list_is_paginated(
    api: Api, org: tuple[uuid.UUID, dict[str, Identity], dict[str, uuid.UUID]]
) -> None:
    org_id, identities, _ = org
    page = api.client.get(
        "/api/v1/members?limit=2&offset=1", headers=api.headers(identities["owner"], org_id)
    ).json()
    assert page["total"] == len(ROLES)
    assert len(page["items"]) == 2
    assert (page["limit"], page["offset"]) == (2, 1)
