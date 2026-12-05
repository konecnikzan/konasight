"""What an Entra sync puts into the inventory, and the review queue."""

import uuid
from typing import Any

import pytest

from app.integrations.base import ApplicationSignals, SourceApplication
from app.tests.conftest import (
    Api,
    FakeEntra,
    Identity,
    connect_entra,
    new_identity,
    run_pending_syncs,
)

TOOLS = "/api/v1/ai-tools"
APPS = "/api/v1/discovery/applications"
ENTRA = "/api/v1/integrations/microsoft-entra"

CHATGPT = SourceApplication(
    external_id="sp-chatgpt",
    name="ChatGPT Enterprise",
    app_id="app-chatgpt",
    publisher="OpenAI",
    domains=("chatgpt.com",),
    assignment_required=True,
)
CLAUDE = SourceApplication(external_id="sp-claude", name="Claude", domains=("claude.ai",))
HR = SourceApplication(external_id="sp-hr", name="Contoso HR", domains=("hr.contoso.com",))
HELPER = SourceApplication(external_id="sp-helper", name="Contoso GPT Helper")
CLAUDE_LIKE = SourceApplication(external_id="sp-claudish", name="Claude Connector Pro")


class Org:
    def __init__(self, api: Api, entra: FakeEntra) -> None:
        self.api = api
        self.entra = entra
        self.owner: Identity = new_identity("owner")
        self.org_id: uuid.UUID = api.create_org(self.owner)
        self.h = api.headers(self.owner, self.org_id)

    def connect(self) -> None:
        connect_entra(self.api, self.owner, self.org_id, self.entra)

    def sync(self) -> dict[str, Any]:
        if not self.entra.enqueued:
            assert self.api.client.post(f"{ENTRA}/sync", headers=self.h).status_code == 202
        run_pending_syncs(self.entra)
        run: dict[str, Any] = self.api.client.get(f"{ENTRA}/sync-runs", headers=self.h).json()[0]
        assert run["status"] == "succeeded", run
        return run

    def tools(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = self.api.client.get(TOOLS, headers=self.h).json()["items"]
        return items

    def apps(self, status: str | None = None) -> list[dict[str, Any]]:
        params = {"status": status} if status else {}
        items: list[dict[str, Any]] = self.api.client.get(
            APPS, params=params, headers=self.h
        ).json()["items"]
        return items

    def observations(self, tool_id: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = self.api.client.get(
            f"{TOOLS}/{tool_id}/observations", headers=self.h
        ).json()["items"]
        return items


@pytest.fixture
def org(api: Api, entra: FakeEntra) -> Org:
    return Org(api, entra)


def test_catalog_match_creates_an_unreviewed_tool_with_evidence(org: Org) -> None:
    org.entra.apps = [CHATGPT, HR]
    org.entra.signals = {
        "sp-chatgpt": ApplicationSignals(
            assigned_users=12,
            assigned_groups=1,
            application_permissions=("Microsoft Graph: Files.Read.All",),
        )
    }
    org.connect()
    run = org.sync()
    assert run["stats"] == {
        "applications_scanned": 2,
        "ai_applications": 1,
        "tools_created": 1,
        "observations_recorded": 3,
        "pending_review": 0,
    }
    [tool] = org.tools()
    assert tool["name"] == "ChatGPT"  # the catalog name
    assert tool["approval_status"] == "discovered"
    assert tool["sources"] == ["microsoft_entra"]

    observations = {o["observation_type"]: o for o in org.observations(tool["id"])}
    assert set(observations) == {
        "application_discovered",
        "application_authorized",
        "application_assigned",
    }
    assert all(o["confidence"] == "high" for o in observations.values())  # domain match
    assigned = observations["application_assigned"]["evidence"]
    assert (assigned["assigned_users"], assigned["assigned_groups"]) == (12, 1)
    assert assigned["assignment_required"] is True
    authorized = observations["application_authorized"]["evidence"]
    assert authorized["application_permissions"] == ["Microsoft Graph: Files.Read.All"]
    # Nothing claims usage.
    assert "activity_observed" not in observations

    # Non-AI applications are not stored at all.
    assert [a["name"] for a in org.apps()] == ["ChatGPT Enterprise"]


def test_repeated_syncs_record_nothing_new_until_something_changes(org: Org) -> None:
    org.entra.apps = [CHATGPT]
    org.entra.signals = {"sp-chatgpt": ApplicationSignals(assigned_users=5)}
    org.connect()
    org.sync()
    again = org.sync()
    assert again["stats"]["observations_recorded"] == 0
    assert again["stats"]["tools_created"] == 0

    org.entra.signals = {"sp-chatgpt": ApplicationSignals(assigned_users=9)}
    changed = org.sync()
    assert changed["stats"]["observations_recorded"] == 1
    [tool] = org.tools()
    counts = sorted(
        o["evidence"]["assigned_users"]
        for o in org.observations(tool["id"])
        if o["observation_type"] == "application_assigned"
    )
    assert counts == [5, 9]  # history is kept


def test_existing_tool_is_matched_not_duplicated(org: Org) -> None:
    created = org.api.client.post(
        TOOLS,
        json={"name": "Claude", "catalog_key": "claude", "category": "general_assistant"},
        headers=org.h,
    ).json()
    org.entra.apps = [CLAUDE]
    org.connect()
    run = org.sync()
    assert run["stats"]["tools_created"] == 0
    [tool] = org.tools()
    assert tool["id"] == created["id"]
    assert sorted(tool["sources"]) == ["manual", "microsoft_entra"]
    [app] = org.apps()
    assert app["status"] == "matched"
    assert app["tool"]["id"] == created["id"]


def test_uncertain_applications_wait_for_review(org: Org) -> None:
    org.api.client.post(
        TOOLS,
        json={"name": "Claude", "catalog_key": "claude", "category": "general_assistant"},
        headers=org.h,
    )
    org.entra.apps = [HELPER, CLAUDE_LIKE]
    org.connect()
    run = org.sync()
    assert run["stats"]["pending_review"] == 2
    assert run["stats"]["observations_recorded"] == 0
    pending = {a["name"]: a for a in org.apps("pending_review")}
    assert pending["Contoso GPT Helper"]["reason"] == "ai_keyword"
    similar = pending["Claude Connector Pro"]
    assert similar["reason"] == "similar_name"
    assert [t["name"] for t in similar["suggested_tools"]] == ["Claude"]
    assert len(org.tools()) == 1  # nothing created automatically


def test_linking_a_pending_application_records_evidence(org: Org) -> None:
    tool = org.api.client.post(
        TOOLS,
        json={"name": "Claude", "catalog_key": "claude", "category": "general_assistant"},
        headers=org.h,
    ).json()
    org.entra.apps = [CLAUDE_LIKE]
    org.entra.signals = {"sp-claudish": ApplicationSignals(assigned_users=3)}
    org.connect()
    org.sync()
    [app] = org.apps("pending_review")
    linked = org.api.client.post(
        f"{APPS}/{app['id']}/link", json={"ai_tool_id": tool["id"]}, headers=org.h
    ).json()
    assert linked["status"] == "linked"
    types = {o["observation_type"]: o for o in org.observations(tool["id"])}
    assert types["application_assigned"]["confidence"] == "high"  # confirmed by a person
    assert types["application_assigned"]["recorded_by"]["email"] == org.owner.email
    # Later syncs keep recording evidence for the linked application.
    org.entra.signals = {"sp-claudish": ApplicationSignals(assigned_users=4)}
    assert org.sync()["stats"]["observations_recorded"] == 1


def test_adding_a_pending_application_as_a_new_tool(org: Org) -> None:
    org.entra.apps = [HELPER]
    org.connect()
    org.sync()
    [app] = org.apps("pending_review")
    added = org.api.client.post(f"{APPS}/{app['id']}/create-tool", json={}, headers=org.h).json()
    assert added["status"] == "linked"
    [tool] = org.tools()
    assert tool["name"] == "Contoso GPT Helper"
    assert tool["approval_status"] == "needs_review"
    assert tool["category"] == "other"


def test_adding_a_tool_that_already_exists_is_refused(org: Org) -> None:
    org.api.client.post(
        TOOLS, json={"name": "Contoso GPT Helper", "category": "other"}, headers=org.h
    )
    # Similar, not equal, so the sync puts it in review rather than linking.
    app = SourceApplication(external_id="sp-x", name="Contoso GPT Helpers")
    org.entra.apps = [app]
    org.connect()
    org.sync()
    [pending] = org.apps("pending_review")
    response = org.api.client.post(f"{APPS}/{pending['id']}/create-tool", json={}, headers=org.h)
    assert response.json()["error"]["code"] == "possible_duplicate"
    forced = org.api.client.post(
        f"{APPS}/{pending['id']}/create-tool", json={"allow_similar": True}, headers=org.h
    )
    assert forced.status_code == 200
    assert len(org.tools()) == 2


def test_ignored_applications_stay_ignored(org: Org) -> None:
    org.entra.apps = [HELPER]
    org.connect()
    org.sync()
    [app] = org.apps("pending_review")
    ignored = org.api.client.post(f"{APPS}/{app['id']}/ignore", headers=org.h).json()
    assert ignored["status"] == "ignored"
    run = org.sync()
    assert run["stats"]["pending_review"] == 0
    assert org.apps("ignored")[0]["id"] == app["id"]
    reopened = org.api.client.post(f"{APPS}/{app['id']}/reopen", headers=org.h).json()
    assert reopened["status"] == "pending_review"


def test_removed_applications_are_marked_not_deleted(org: Org) -> None:
    org.entra.apps = [CHATGPT]
    org.connect()
    org.sync()
    org.entra.apps = []
    org.sync()
    [app] = org.apps()
    assert app["removed_at"] is not None
    [tool] = org.tools()
    assert len(org.observations(tool["id"])) >= 1  # evidence kept
    org.entra.apps = [CHATGPT]
    org.sync()
    assert org.apps()[0]["removed_at"] is None


def test_review_requires_inventory_manage(org: Org, outbox: Any) -> None:
    org.entra.apps = [HELPER]
    org.connect()
    org.sync()
    [app] = org.apps("pending_review")
    auditor = new_identity("auditor")
    org.api.add_member(org.org_id, org.owner, auditor, "auditor", outbox)
    h = org.api.headers(auditor, org.org_id)
    assert org.api.client.get(APPS, headers=h).status_code == 200
    assert org.api.client.post(f"{APPS}/{app['id']}/ignore", headers=h).status_code == 403
