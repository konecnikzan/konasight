"""Microsoft Entra connect flow, sync requests and permissions."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from sqlalchemy import Engine, text

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.integrations.base import IntegrationError
from app.services import integrations
from app.tests.conftest import (
    Api,
    FakeEntra,
    Identity,
    SentEmail,
    connect_entra,
    new_identity,
    run_pending_syncs,
)

BASE = "/api/v1/integrations"
ENTRA = f"{BASE}/microsoft-entra"


def _start(api: Api, identity: Identity, org_id: uuid.UUID) -> str:
    response = api.client.post(f"{ENTRA}/connect", headers=api.headers(identity, org_id))
    assert response.status_code == 200, response.text
    url = httpx2.URL(response.json()["url"])
    assert url.params["code_challenge_method"] == "S256"
    return url.params["state"]


def _callback(api: Api, identity: Identity, org_id: uuid.UUID, **body: str) -> httpx2.Response:
    return api.client.post(f"{ENTRA}/callback", json=body, headers=api.headers(identity, org_id))


def test_not_configured_server_cannot_connect(api: Api) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    listed = api.client.get(BASE, headers=api.headers(owner, org_id)).json()
    assert listed[0]["configured"] is False
    assert listed[0]["status"] == "not_connected"
    assert listed[0]["permissions"] == ["Application.Read.All"]
    response = api.client.post(f"{ENTRA}/connect", headers=api.headers(owner, org_id))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "integration_not_configured"


def test_full_connect_flow(api: Api, entra: FakeEntra, owner_engine: Engine) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    integration = connect_entra(api, owner, org_id, entra)
    assert integration["status"] == "connected"
    assert integration["tenant_id"] == entra.tenant_id
    assert integration["connected_by"]["email"] == owner.email
    assert integration["latest_run"]["trigger"] == "initial"
    assert integration["latest_run"]["status"] == "queued"
    assert len(entra.enqueued) == 1

    run_pending_syncs(entra)
    listed = api.client.get(BASE, headers=api.headers(owner, org_id)).json()[0]
    assert listed["latest_run"]["status"] == "succeeded"
    assert listed["last_success_at"] is not None

    with owner_engine.connect() as conn:
        actions = conn.scalars(
            text("SELECT action FROM audit_logs WHERE organization_id = :o"), {"o": org_id}
        ).all()
    assert "integration.connected" in actions


def test_connect_state_is_bound_to_the_user_who_started(
    api: Api, entra: FakeEntra, outbox: list[SentEmail]
) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    admin = new_identity("admin")
    api.add_member(org_id, owner, admin, "admin", outbox)
    state = _start(api, owner, org_id)
    response = _callback(api, admin, org_id, state=state, code="c")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_connect_state"


def test_unknown_or_reused_state_is_rejected(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    state = _start(api, owner, org_id)
    assert _callback(api, owner, org_id, state="x" * 43, code="c").status_code == 400
    next_url = _callback(api, owner, org_id, state=state, code="c").json()["next_url"]
    assert next_url
    # The sign-in state cannot be used again once consent was requested.
    replay = _callback(api, owner, org_id, state=state, code="c")
    assert replay.json()["error"]["code"] == "invalid_connect_state"


def test_expired_state(api: Api, entra: FakeEntra, owner_engine: Engine) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    state = _start(api, owner, org_id)
    with owner_engine.begin() as conn:
        conn.execute(
            text("UPDATE discovery_integrations SET pending_expires_at = :t"),
            {"t": datetime.now(UTC) - timedelta(minutes=1)},
        )
    response = _callback(api, owner, org_id, state=state, code="c")
    assert response.json()["error"]["code"] == "connect_expired"


@pytest.mark.parametrize(
    "error", ["guest_account", "personal_account", "integration_misconfigured"]
)
def test_rejected_sign_in_abandons_the_attempt(api: Api, entra: FakeEntra, error: str) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    entra.sign_in_error = error
    state = _start(api, owner, org_id)
    response = _callback(api, owner, org_id, state=state, code="c")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == error
    status = api.client.get(BASE, headers=api.headers(owner, org_id)).json()[0]["status"]
    assert status == "disconnected"


def test_consent_for_another_tenant_is_refused(api: Api, entra: FakeEntra) -> None:
    """The consent redirect is unsigned: its tenant must equal the verified one."""
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    state = _start(api, owner, org_id)
    consent = httpx2.URL(_callback(api, owner, org_id, state=state, code="c").json()["next_url"])
    assert entra.tenant_id in consent.path
    response = _callback(
        api,
        owner,
        org_id,
        state=consent.params["state"],
        tenant="bbbbbbbb-0000-4000-8000-000000000009",
        admin_consent="True",
    )
    assert response.json()["error"]["code"] == "consent_mismatch"
    assert entra.enqueued == []


def test_declined_consent(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    state = _start(api, owner, org_id)
    consent = httpx2.URL(_callback(api, owner, org_id, state=state, code="c").json()["next_url"])
    response = _callback(api, owner, org_id, state=consent.params["state"], error="access_denied")
    assert response.json()["error"]["code"] == "connect_declined"


def test_consent_not_yet_effective_can_be_retried(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    state = _start(api, owner, org_id)
    consent = httpx2.URL(_callback(api, owner, org_id, state=state, code="c").json()["next_url"])
    body = {"state": consent.params["state"], "tenant": entra.tenant_id, "admin_consent": "True"}
    entra.validate_error = IntegrationError("authorization_failed")
    first = _callback(api, owner, org_id, **body)
    assert first.status_code == 409
    assert first.json()["error"]["code"] == "consent_not_effective"
    entra.validate_error = None
    second = _callback(api, owner, org_id, **body)
    assert second.json()["integration"]["status"] == "connected"


def test_a_tenant_feeds_only_one_organization(api: Api, entra: FakeEntra) -> None:
    first_owner, second_owner = new_identity("first"), new_identity("second")
    first_org = api.create_org(first_owner, "First")
    second_org = api.create_org(second_owner, "Second")
    connect_entra(api, first_owner, first_org, entra)
    state = _start(api, second_owner, second_org)
    response = _callback(api, second_owner, second_org, state=state, code="c")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "tenant_already_connected"


def test_cannot_connect_twice(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    response = api.client.post(f"{ENTRA}/connect", headers=api.headers(owner, org_id))
    assert response.json()["error"]["code"] == "integration_already_connected"


def test_manual_sync_and_in_progress_guard(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    h = api.headers(owner, org_id)
    busy = api.client.post(f"{ENTRA}/sync", headers=h)
    assert busy.json()["error"]["code"] == "sync_in_progress"  # the initial run is queued
    run_pending_syncs(entra)
    accepted = api.client.post(f"{ENTRA}/sync", headers=h)
    assert accepted.status_code == 202
    assert accepted.json()["trigger"] == "manual"
    run_pending_syncs(entra)
    runs = api.client.get(f"{ENTRA}/sync-runs", headers=h).json()
    assert [r["trigger"] for r in runs] == ["manual", "initial"]
    assert all(r["status"] == "succeeded" for r in runs)


def test_queue_outage_is_visible(
    api: Api, entra: FakeEntra, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.workers import dispatch

    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    run_pending_syncs(entra)

    def down(*_: object) -> None:
        raise ConnectionError("redis down")

    monkeypatch.setattr(dispatch, "enqueue_sync", down)
    response = api.client.post(f"{ENTRA}/sync", headers=api.headers(owner, org_id))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "queue_unavailable"
    runs = api.client.get(f"{ENTRA}/sync-runs", headers=api.headers(owner, org_id)).json()
    assert runs[0]["status"] == "failed"
    assert runs[0]["error_code"] == "queue_unavailable"


def test_failed_sync_marks_the_integration(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    entra.list_error = IntegrationError("permission_missing")
    run_pending_syncs(entra)
    listed = api.client.get(BASE, headers=api.headers(owner, org_id)).json()[0]
    assert listed["status"] == "error"
    assert listed["last_error_code"] == "permission_missing"
    assert listed["latest_run"]["error_code"] == "permission_missing"

    entra.list_error = None
    api.client.post(f"{ENTRA}/sync", headers=api.headers(owner, org_id))
    run_pending_syncs(entra)
    listed = api.client.get(BASE, headers=api.headers(owner, org_id)).json()[0]
    assert listed["status"] == "connected"
    assert listed["last_error_code"] is None


def test_transient_failures_are_retried_then_fail(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    entra.list_error = IntegrationError("provider_unavailable", retryable=True)
    (org, run_id) = entra.enqueued[0]
    from app.services import discovery_sync

    outcomes = [discovery_sync.run_sync(org, run_id, make_client=lambda _: entra) for _ in range(3)]
    assert [o.retry_in is not None for o in outcomes] == [True, True, False]
    run = api.client.get(f"{ENTRA}/sync-runs", headers=api.headers(owner, org_id)).json()[0]
    assert run["status"] == "failed"
    assert run["error_code"] == "provider_unavailable"
    # Redelivery of a finished run does nothing.
    assert discovery_sync.run_sync(org, run_id, make_client=lambda _: entra).retry_in is None


def test_disconnect_stops_syncing_and_keeps_evidence(api: Api, entra: FakeEntra) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    connect_entra(api, owner, org_id, entra)
    h = api.headers(owner, org_id)
    response = api.client.delete(ENTRA, headers=h)
    assert response.json()["status"] == "disconnected"
    run_pending_syncs(entra)  # the queued initial run finds the integration disconnected
    run = api.client.get(f"{ENTRA}/sync-runs", headers=h).json()[0]
    assert run["error_code"] == "integration_disconnected"
    assert api.client.post(f"{ENTRA}/sync", headers=h).status_code == 404
    # Reconnecting is possible.
    assert connect_entra(api, owner, org_id, entra)["status"] == "connected"


def test_scheduler_queues_due_integrations_of_every_tenant(
    api: Api, entra: FakeEntra, owner_engine: Engine
) -> None:
    first_owner, second_owner = new_identity("first"), new_identity("second")
    first_org = api.create_org(first_owner, "First")
    second_org = api.create_org(second_owner, "Second")
    connect_entra(api, first_owner, first_org, entra)
    entra.tenant_id = "aaaaaaaa-0000-4000-8000-000000000002"
    connect_entra(api, second_owner, second_org, entra)
    run_pending_syncs(entra)

    db = get_session_factory()()
    try:
        assert integrations.schedule_due_syncs(db, get_settings()) == 0  # just synced
        with owner_engine.begin() as conn:
            conn.execute(
                text("UPDATE discovery_integrations SET last_sync_at = now() - interval '7 hours'")
            )
        assert integrations.schedule_due_syncs(db, get_settings()) == 2
        assert integrations.schedule_due_syncs(db, get_settings()) == 0  # already queued
    finally:
        db.close()
    assert {org for org, _ in entra.enqueued} == {first_org, second_org}


@pytest.mark.parametrize(
    ("role", "read", "manage"),
    [
        ("admin", 200, 200),
        ("security_manager", 200, 200),
        ("auditor", 200, 403),
        ("department_manager", 403, 403),
        ("employee", 403, 403),
    ],
)
def test_permissions(
    api: Api, entra: FakeEntra, outbox: list[SentEmail], role: str, read: int, manage: int
) -> None:
    owner = new_identity("owner")
    org_id = api.create_org(owner)
    member = new_identity(role)
    api.add_member(org_id, owner, member, role, outbox)
    h = api.headers(member, org_id)
    assert api.client.get(BASE, headers=h).status_code == read
    assert api.client.get(f"{ENTRA}/sync-runs", headers=h).status_code == read
    assert api.client.post(f"{ENTRA}/connect", headers=h).status_code == manage
