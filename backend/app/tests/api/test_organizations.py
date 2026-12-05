import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.tests.conftest import Api, SentEmail, new_identity


def test_health(client: TestClient) -> None:
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/health/ready").json() == {"status": "ready"}


def test_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert "X-Request-Id" in response.headers


def test_requests_without_token_are_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_first_request_provisions_user(api: Api, owner_engine: Engine) -> None:
    ana = new_identity("ana")
    response = api.client.get("/api/v1/me", headers=api.headers(ana))
    assert response.status_code == 200
    assert response.json()["email"] == ana.email
    assert response.json()["memberships"] == []
    # A second request does not create a duplicate.
    api.client.get("/api/v1/me", headers=api.headers(ana))
    with owner_engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM users")) == 1


def test_update_profile(api: Api) -> None:
    ana = new_identity("ana")
    response = api.client.patch(
        "/api/v1/me", json={"display_name": "Ana N.", "locale": "en"}, headers=api.headers(ana)
    )
    assert response.status_code == 200
    assert response.json()["display_name"] == "Ana N."
    assert response.json()["locale"] == "en"


@pytest.mark.parametrize("locale", ["sl", "de", "xx-YY", ""])
def test_unsupported_locales_are_rejected(api: Api, locale: str) -> None:
    ana = new_identity("ana")
    response = api.client.patch("/api/v1/me", json={"locale": locale}, headers=api.headers(ana))
    assert response.status_code == 422
    org = api.client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "default_locale": locale},
        headers=api.headers(ana),
    )
    assert org.status_code == 422


def test_create_organization_makes_creator_owner(api: Api, owner_engine: Engine) -> None:
    ana = new_identity("ana")
    org_id = api.create_org(ana, "Čebelarstvo Žužek")

    me = api.client.get("/api/v1/me", headers=api.headers(ana)).json()
    assert [(m["organization_id"], m["role"]) for m in me["memberships"]] == [
        (str(org_id), "owner")
    ]
    current = api.client.get("/api/v1/organizations/current", headers=api.headers(ana, org_id))
    assert current.status_code == 200
    assert current.json()["slug"] == "cebelarstvo-zuzek"
    assert current.json()["role"] == "owner"
    assert "members:invite" in current.json()["permissions"]

    with owner_engine.connect() as conn:
        actions = conn.scalars(text("SELECT action FROM audit_logs")).all()
    assert actions == ["organization.created"]


def test_duplicate_names_get_unique_slugs(api: Api) -> None:
    ana = new_identity("ana")
    a = api.create_org(ana, "Acme")
    b = api.create_org(ana, "Acme")
    slug_a = api.client.get("/api/v1/organizations/current", headers=api.headers(ana, a)).json()
    slug_b = api.client.get("/api/v1/organizations/current", headers=api.headers(ana, b)).json()
    assert slug_a["slug"] != slug_b["slug"]


def test_validation_errors_use_envelope_without_echoing_input(api: Api) -> None:
    response = api.client.post(
        "/api/v1/organizations", json={"name": "x"}, headers=api.headers(new_identity())
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "input" not in str(error["details"])


def test_organization_header_required(api: Api) -> None:
    response = api.client.get("/api/v1/organizations/current", headers=api.headers(new_identity()))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "organization_required"


def test_update_organization_by_role(api: Api, outbox: list[SentEmail]) -> None:
    owner, admin, employee = new_identity("owner"), new_identity("admin"), new_identity("emp")
    org_id = api.create_org(owner)
    api.add_member(org_id, owner, admin, "admin", outbox)
    api.add_member(org_id, owner, employee, "employee", outbox)

    ok = api.client.patch(
        "/api/v1/organizations/current",
        json={"name": "Renamed", "default_locale": "en"},
        headers=api.headers(admin, org_id),
    )
    assert ok.status_code == 200
    assert ok.json()["name"] == "Renamed"
    assert ok.json()["default_locale"] == "en"

    denied = api.client.patch(
        "/api/v1/organizations/current",
        json={"name": "Nope"},
        headers=api.headers(employee, org_id),
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"


def test_departments_crud(api: Api, outbox: list[SentEmail], owner_engine: Engine) -> None:
    owner, employee = new_identity("owner"), new_identity("emp")
    org_id = api.create_org(owner)
    api.add_member(org_id, owner, employee, "employee", outbox)
    h = api.headers(owner, org_id)

    created = api.client.post(
        "/api/v1/organizations/current/departments", json={"name": "Finance"}, headers=h
    )
    assert created.status_code == 201
    dept_id = created.json()["id"]

    duplicate = api.client.post(
        "/api/v1/organizations/current/departments", json={"name": "finance"}, headers=h
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "department_name_taken"

    renamed = api.client.patch(
        f"/api/v1/organizations/current/departments/{dept_id}",
        json={"name": "Finance & Legal"},
        headers=h,
    )
    assert renamed.json()["name"] == "Finance & Legal"

    # Employees can read but not manage departments.
    eh = api.headers(employee, org_id)
    assert (
        api.client.get("/api/v1/organizations/current/departments", headers=eh).json()["total"] == 1
    )
    assert (
        api.client.post(
            "/api/v1/organizations/current/departments", json={"name": "IT"}, headers=eh
        ).status_code
        == 403
    )

    assert (
        api.client.delete(
            f"/api/v1/organizations/current/departments/{dept_id}", headers=h
        ).status_code
        == 204
    )
    with owner_engine.connect() as conn:
        actions = conn.scalars(
            text(
                "SELECT action FROM audit_logs WHERE action LIKE 'department.%' ORDER BY created_at"
            )
        ).all()
    assert actions == ["department.created", "department.renamed", "department.deleted"]
