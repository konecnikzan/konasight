"""Tenant isolation for integrations, sync runs and discovered applications."""

import uuid
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from app.integrations.base import SourceApplication
from app.services import discovery_sync
from app.tests.conftest import Api, FakeEntra, connect_entra, new_identity, run_pending_syncs

APPS = "/api/v1/discovery/applications"
TABLES = ["discovery_integrations", "integration_sync_runs", "discovered_applications"]


def _scope(conn: Connection, org_id: uuid.UUID) -> None:
    conn.execute(text("SELECT set_config('app.current_org_id', :o, true)"), {"o": str(org_id)})


@pytest.fixture
def two_orgs(api: Api, entra: FakeEntra) -> list[dict[str, Any]]:
    orgs = []
    for index, label in enumerate(["a", "b"]):
        owner = new_identity(label)
        org_id = api.create_org(owner, f"Org {label}")
        entra.tenant_id = f"aaaaaaaa-0000-4000-8000-00000000000{index}"
        entra.apps = [SourceApplication(external_id=f"sp-{label}", name=f"{label} GPT Tool")]
        connect_entra(api, owner, org_id, entra)
        run_pending_syncs(entra)
        h = api.headers(owner, org_id)
        tool = api.client.post(
            "/api/v1/ai-tools", json={"name": f"Tool {label}", "category": "other"}, headers=h
        ).json()
        [app] = api.client.get(APPS, headers=h).json()["items"]
        orgs.append({"org_id": org_id, "h": h, "app_id": app["id"], "tool_id": tool["id"]})
    return orgs


def test_discovered_applications_are_tenant_scoped(
    api: Api, two_orgs: list[dict[str, Any]]
) -> None:
    a, b = two_orgs
    listed = api.client.get(APPS, headers=a["h"]).json()["items"]
    assert [x["id"] for x in listed] == [a["app_id"]]
    for path, body in [
        (f"{APPS}/{b['app_id']}/link", {"ai_tool_id": a["tool_id"]}),
        (f"{APPS}/{b['app_id']}/create-tool", {}),
        (f"{APPS}/{b['app_id']}/ignore", None),
        (f"{APPS}/{b['app_id']}/reopen", None),
        # Own application, other tenant's tool.
        (f"{APPS}/{a['app_id']}/link", {"ai_tool_id": b["tool_id"]}),
    ]:
        response = api.client.post(path, json=body, headers=a["h"])
        assert response.status_code == 404, (path, response.text)


def test_sync_runs_cannot_be_executed_in_another_tenant(
    api: Api, entra: FakeEntra, two_orgs: list[dict[str, Any]]
) -> None:
    a, b = two_orgs
    response = api.client.post("/api/v1/integrations/microsoft-entra/sync", headers=b["h"])
    run_id = uuid.UUID(response.json()["id"])
    entra.enqueued.clear()
    # The worker is told org A: the run (org B's) is invisible, so nothing happens.
    outcome = discovery_sync.run_sync(a["org_id"], run_id, make_client=lambda _: entra)
    assert outcome.retry_in is None
    runs = api.client.get("/api/v1/integrations/microsoft-entra/sync-runs", headers=b["h"]).json()
    assert runs[0]["status"] == "queued"


def test_rls_hides_other_tenants_integration_data(
    app_engine: Engine, two_orgs: list[dict[str, Any]]
) -> None:
    a, _ = two_orgs
    with app_engine.begin() as conn:
        for table in TABLES:
            assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
        _scope(conn, a["org_id"])
        for table in TABLES:
            orgs = set(conn.scalars(text(f"SELECT DISTINCT organization_id FROM {table}")))
            assert orgs == {a["org_id"]}, table


@pytest.mark.parametrize("table", TABLES)
def test_integration_history_cannot_be_deleted(
    app_engine: Engine, two_orgs: list[dict[str, Any]], table: str
) -> None:
    a, _ = two_orgs
    with app_engine.connect() as conn, conn.begin():
        _scope(conn, a["org_id"])
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text(f"DELETE FROM {table}"))


def test_cross_tenant_helpers_reveal_no_data(
    app_engine: Engine, two_orgs: list[dict[str, Any]]
) -> None:
    a, b = two_orgs
    with app_engine.begin() as conn:
        _scope(conn, a["org_id"])
        # B's tenant is in use (by B), as seen from A: a yes/no answer only.
        in_use = conn.scalar(
            text("SELECT konasight_tenant_in_use('microsoft_entra', :t, :o)"),
            {"t": "aaaaaaaa-0000-4000-8000-000000000001", "o": a["org_id"]},
        )
        assert in_use is True
        own = conn.scalar(
            text("SELECT konasight_tenant_in_use('microsoft_entra', :t, :o)"),
            {"t": "aaaaaaaa-0000-4000-8000-000000000000", "o": a["org_id"]},
        )
        assert own is False
        columns = conn.execute(
            text("SELECT * FROM konasight_due_integrations(interval '0 seconds')")
        ).keys()
        assert list(columns) == ["organization_id", "integration_id"]
    assert b  # both tenants exist
