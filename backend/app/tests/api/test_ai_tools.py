import uuid
from typing import Any

import pytest
from sqlalchemy import Engine, text

from app.tests.conftest import Api, Identity, SentEmail, new_identity

ROLES = ["owner", "admin", "security_manager", "department_manager", "employee", "auditor"]
BASE = "/api/v1/ai-tools"


@pytest.fixture
def owner_org(api: Api) -> tuple[Identity, uuid.UUID]:
    owner = new_identity("owner")
    return owner, api.create_org(owner)


def create(
    api: Api, owner_org: tuple[Identity, uuid.UUID], expected: int = 201, **body: Any
) -> dict[str, Any]:
    owner, org_id = owner_org
    payload = {"name": "Internal Assistant", "category": "general_assistant", **body}
    response = api.client.post(BASE, json=payload, headers=api.headers(owner, org_id))
    assert response.status_code == expected, response.text
    result: dict[str, Any] = response.json()
    return result


def get(api: Api, owner_org: tuple[Identity, uuid.UUID], path: str = "", **params: Any) -> Any:
    owner, org_id = owner_org
    response = api.client.get(f"{BASE}{path}", params=params, headers=api.headers(owner, org_id))
    assert response.status_code == 200, response.text
    return response.json()


def patch(api: Api, owner_org: tuple[Identity, uuid.UUID], tool_id: str, **body: Any) -> Any:
    owner, org_id = owner_org
    return api.client.patch(f"{BASE}/{tool_id}", json=body, headers=api.headers(owner, org_id))


# --- Creating ------------------------------------------------------------------------


def test_manual_tool_is_stored_with_evidence_and_aliases(
    api: Api, owner_org: tuple[Identity, uuid.UUID], owner_engine: Engine
) -> None:
    tool = create(
        api,
        owner_org,
        name="Contract Summarizer",
        vendor="Example Ltd",
        website="https://www.summarizer.example/app",
        approval_status="approved_with_restrictions",
        business_purpose="Summarize supplier contracts",
    )
    assert tool["approval_status"] == "approved_with_restrictions"
    assert tool["sources"] == ["manual"]
    assert tool["observation_count"] == 1
    assert tool["catalog_key"] is None
    assert tool["first_observed_at"] == tool["last_observed_at"]
    aliases = {(a["kind"], a["value"], a["source"]) for a in tool["aliases"]}
    assert aliases == {
        ("name", "contractsummarizer", "tool"),
        ("domain", "summarizer.example", "tool"),
    }

    observations = get(api, owner_org, f"/{tool['id']}/observations")
    assert observations["total"] == 1
    observation = observations["items"][0]
    assert observation["source"] == "manual"
    assert observation["observation_type"] == "manual_entry"  # not presented as usage
    assert observation["confidence"] == "high"
    assert observation["recorded_by"]["email"] == owner_org[0].email
    assert observation["subject_user"] is None

    with owner_engine.connect() as conn:
        actions = conn.scalars(
            text("SELECT action FROM audit_logs WHERE target_id = :t"), {"t": tool["id"]}
        ).all()
    assert actions == ["ai_tool.created"]


def test_defaults_to_needs_review(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    assert create(api, owner_org)["approval_status"] == "needs_review"


def test_create_from_catalog_fills_identity(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    catalog = get(api, owner_org, "/catalog", q="chat")
    assert "chatgpt" in [e["key"] for e in catalog]
    tool = create(api, owner_org, name="ChatGPT", catalog_key="chatgpt")
    assert tool["catalog_key"] == "chatgpt"
    assert tool["vendor"] == "OpenAI"
    assert tool["website"] == "https://chatgpt.com"
    domains = {a["value"] for a in tool["aliases"] if a["kind"] == "domain"}
    assert domains == {"chatgpt.com", "chat.openai.com"}


def test_catalog_entry_is_recognized_without_a_key(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    tool = create(api, owner_org, name="Chat GPT", vendor="OpenAI, Inc.")
    assert tool["catalog_key"] == "chatgpt"
    assert tool["vendor"] == "OpenAI, Inc."  # the user's own value is kept


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"catalog_key": "does-not-exist"}, "catalog_entry_not_found"),
        ({"website": "not a website"}, "invalid_website"),
        ({"name": "!!!"}, "invalid_tool_name"),
        ({"department_id": str(uuid.uuid4())}, "department_not_found"),
        ({"owner_user_id": str(uuid.uuid4())}, "owner_not_member"),
    ],
)
def test_create_validation(
    api: Api, owner_org: tuple[Identity, uuid.UUID], body: dict[str, Any], code: str
) -> None:
    owner, org_id = owner_org
    payload = {"name": "Tool", "category": "other", **body}
    response = api.client.post(BASE, json=payload, headers=api.headers(owner, org_id))
    assert response.status_code in (404, 422)
    assert response.json()["error"]["code"] == code


# --- Duplicate detection -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "second", "reason"),
    [
        ({"name": "ChatGPT"}, {"name": "chat-gpt"}, "name"),
        (
            {"name": "Writer A", "website": "https://writer.example"},
            {"name": "Writer B", "website": "http://www.writer.example/x"},
            "domain",
        ),
        # A catalog alias claimed by an existing tool ("Bard") blocks the catalog entry.
        ({"name": "Bard"}, {"name": "Google Gemini", "catalog_key": "google-gemini"}, "name"),
    ],
)
def test_exact_duplicates_are_rejected_with_the_existing_tool(
    api: Api,
    owner_org: tuple[Identity, uuid.UUID],
    first: dict[str, Any],
    second: dict[str, Any],
    reason: str,
) -> None:
    existing = create(api, owner_org, **first)
    response = create(api, owner_org, expected=409, **second)
    assert response["error"]["code"] == "duplicate_tool"
    assert response["error"]["details"]["matches"] == [
        {"id": existing["id"], "name": existing["name"], "reason": reason, "archived": False}
    ]
    # allow_similar never overrides an exact duplicate.
    again = create(api, owner_org, expected=409, allow_similar=True, **second)
    assert again["error"]["code"] == "duplicate_tool"


def test_similar_names_need_confirmation(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    existing = create(api, owner_org, name="Midjourney")
    response = create(api, owner_org, expected=409, name="Midjourny")
    assert response["error"]["code"] == "possible_duplicate"
    assert response["error"]["details"]["matches"][0]["id"] == existing["id"]
    assert response["error"]["details"]["matches"][0]["reason"] == "similar_name"
    confirmed = create(api, owner_org, name="Midjourny", allow_similar=True)
    assert confirmed["id"] != existing["id"]


def test_archived_tools_still_count_as_duplicates(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    owner, org_id = owner_org
    tool = create(api, owner_org, name="Perplexity")
    api.client.post(f"{BASE}/{tool['id']}/archive", headers=api.headers(owner, org_id))
    response = create(api, owner_org, expected=409, name="Perplexity")
    assert response["error"]["details"]["matches"][0]["archived"] is True


# --- Listing ----------------------------------------------------------------------------


def test_list_filters_and_sorting(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    owner, org_id = owner_org
    department = api.client.post(
        "/api/v1/organizations/current/departments",
        json={"name": "Engineering"},
        headers=api.headers(owner, org_id),
    ).json()
    create(api, owner_org, name="Cursor", category="coding_assistant", approval_status="approved",
           department_id=department["id"])  # fmt: skip
    create(api, owner_org, name="Midjourney", category="image_video_generation",
           approval_status="blocked", vendor="Midjourney Inc")  # fmt: skip
    create(api, owner_org, name="Zeta Notes", category="writing_productivity")

    def names(**params: Any) -> list[str]:
        return [t["name"] for t in get(api, owner_org, **params)["items"]]

    assert names() == ["Cursor", "Midjourney", "Zeta Notes"]
    assert names(q="midj") == ["Midjourney"]
    assert names(q="midjourney inc") == ["Midjourney"]  # vendor search
    assert names(q="%") == []  # LIKE wildcards are literal
    assert names(category=["coding_assistant", "writing_productivity"]) == ["Cursor", "Zeta Notes"]
    assert names(approval_status=["approved", "blocked"]) == ["Cursor", "Midjourney"]
    assert names(department_id=department["id"]) == ["Cursor"]
    assert names(source="manual") == ["Cursor", "Midjourney", "Zeta Notes"]
    assert names(sort="created") == ["Zeta Notes", "Midjourney", "Cursor"]
    page = get(api, owner_org, limit=2, offset=2)
    assert (page["total"], [t["name"] for t in page["items"]]) == (3, ["Zeta Notes"])


def test_invalid_filter_values_are_rejected(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    owner, org_id = owner_org
    response = api.client.get(
        BASE, params={"approval_status": "maybe"}, headers=api.headers(owner, org_id)
    )
    assert response.status_code == 422


# --- Updating ---------------------------------------------------------------------------


def test_rename_moves_the_name_key(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    tool = create(api, owner_org, name="Old Name")
    response = patch(api, owner_org, tool["id"], name="New Name")
    assert response.status_code == 200
    names = {a["value"] for a in response.json()["aliases"] if a["kind"] == "name"}
    assert names == {"newname"}
    create(api, owner_org, name="Old Name")  # the old name is free again


def test_rename_into_an_existing_name_is_rejected(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    create(api, owner_org, name="Alpha")
    beta = create(api, owner_org, name="Beta")
    response = patch(api, owner_org, beta["id"], name="ALPHA")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_tool"


def test_website_change_replaces_only_the_tool_domain(
    api: Api, owner_org: tuple[Identity, uuid.UUID]
) -> None:
    tool = create(api, owner_org, name="ChatGPT", catalog_key="chatgpt")

    def domains(result: dict[str, Any]) -> set[str]:
        return {a["value"] for a in result["aliases"] if a["kind"] == "domain"}

    # Same domain, different URL: the domain key must survive.
    same = patch(api, owner_org, tool["id"], website="https://chatgpt.com/g/custom").json()
    assert domains(same) == {"chatgpt.com", "chat.openai.com"}
    moved = patch(api, owner_org, tool["id"], website="https://gpt.internal.example").json()
    assert domains(moved) == {"chatgpt.com", "chat.openai.com", "gpt.internal.example"}
    cleared = patch(api, owner_org, tool["id"], website=None).json()
    assert domains(cleared) == {"chatgpt.com", "chat.openai.com"}  # catalog domains stay


def test_approval_change_is_audited_separately(
    api: Api, owner_org: tuple[Identity, uuid.UUID], owner_engine: Engine
) -> None:
    tool = create(api, owner_org)
    response = patch(api, owner_org, tool["id"], approval_status="restricted", notes="Pilot only")
    assert response.status_code == 200
    with owner_engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT action, metadata FROM audit_logs WHERE target_id = :t ORDER BY created_at"
            ),
            {"t": tool["id"]},
        ).all()
    assert [r.action for r in rows] == [
        "ai_tool.created",
        "ai_tool.approval_status_changed",
        "ai_tool.updated",
    ]
    assert rows[1].metadata == {"from": "needs_review", "to": "restricted"}
    assert rows[2].metadata == {"fields": ["notes"]}


@pytest.mark.parametrize("field", ["name", "category", "tool_type", "approval_status"])
def test_required_fields_cannot_be_cleared(
    api: Api, owner_org: tuple[Identity, uuid.UUID], field: str
) -> None:
    tool = create(api, owner_org)
    response = patch(api, owner_org, tool["id"], **{field: None})
    assert response.status_code == 422


def test_owner_must_be_a_member_and_is_cleared_on_removal(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail]
) -> None:
    owner, org_id = owner_org
    maja = new_identity("maja")
    membership_id = api.add_member(org_id, owner, maja, "security_manager", outbox)
    me = api.client.get("/api/v1/me", headers=api.headers(maja)).json()
    tool = create(api, owner_org, owner_user_id=me["id"])
    assert tool["owner"]["email"] == maja.email

    api.client.delete(f"/api/v1/members/{membership_id}", headers=api.headers(owner, org_id))
    assert get(api, owner_org, f"/{tool['id']}")["owner"] is None
    response = patch(api, owner_org, tool["id"], owner_user_id=me["id"])
    assert response.json()["error"]["code"] == "owner_not_member"


# --- Archiving --------------------------------------------------------------------------


def test_archive_and_restore(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    owner, org_id = owner_org
    tool = create(api, owner_org)
    headers = api.headers(owner, org_id)
    archived = api.client.post(f"{BASE}/{tool['id']}/archive", headers=headers).json()
    assert archived["archived_at"] is not None
    assert get(api, owner_org)["total"] == 0
    assert get(api, owner_org, state="archived")["total"] == 1
    assert patch(api, owner_org, tool["id"], notes="x").json()["error"]["code"] == (
        "ai_tool_archived"
    )
    # Evidence is preserved while archived.
    assert get(api, owner_org, f"/{tool['id']}/observations")["total"] == 1
    restored = api.client.post(f"{BASE}/{tool['id']}/restore", headers=headers).json()
    assert restored["archived_at"] is None


# --- Aliases ----------------------------------------------------------------------------


def test_alias_management(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    owner, org_id = owner_org
    headers = api.headers(owner, org_id)
    tool = create(api, owner_org, name="Assistant", website="https://assistant.example")
    other = create(api, owner_org, name="Other Tool")

    added = api.client.post(
        f"{BASE}/{tool['id']}/aliases",
        json={"kind": "domain", "value": "https://WWW.Assist.Example/login"},
        headers=headers,
    )
    assert added.status_code == 201
    assert (added.json()["value"], added.json()["source"]) == ("assist.example", "manual")

    # Idempotent for the same tool; a conflict for another tool.
    same = api.client.post(
        f"{BASE}/{tool['id']}/aliases",
        json={"kind": "domain", "value": "assist.example"},
        headers=headers,
    )
    assert same.json()["id"] == added.json()["id"]
    taken = api.client.post(
        f"{BASE}/{other['id']}/aliases",
        json={"kind": "domain", "value": "assist.example"},
        headers=headers,
    )
    assert taken.status_code == 409
    assert taken.json()["error"]["details"]["tool"]["id"] == tool["id"]

    invalid = api.client.post(
        f"{BASE}/{tool['id']}/aliases", json={"kind": "domain", "value": "nope"}, headers=headers
    )
    assert invalid.json()["error"]["code"] == "invalid_domain"

    tool_alias = next(
        a for a in get(api, owner_org, f"/{tool['id']}")["aliases"] if a["source"] == "tool"
    )
    protected = api.client.delete(
        f"{BASE}/{tool['id']}/aliases/{tool_alias['id']}", headers=headers
    )
    assert protected.json()["error"]["code"] == "alias_protected"

    removed = api.client.delete(
        f"{BASE}/{tool['id']}/aliases/{added.json()['id']}", headers=headers
    )
    assert removed.status_code == 204
    create(api, owner_org, name="Assist", website="https://assist.example", allow_similar=True)


# --- Authorization ----------------------------------------------------------------------


@pytest.fixture
def team(api: Api, outbox: list[SentEmail]) -> tuple[uuid.UUID, dict[str, Identity]]:
    identities = {role: new_identity(role) for role in ROLES}
    org_id = api.create_org(identities["owner"])
    for role in ROLES[1:]:
        api.add_member(org_id, identities["owner"], identities[role], role, outbox)
    return org_id, identities


READERS = {"owner", "admin", "security_manager", "department_manager", "auditor"}
MANAGERS = {"owner", "admin", "security_manager"}


def test_inventory_authorization_matrix(
    api: Api, team: tuple[uuid.UUID, dict[str, Identity]]
) -> None:
    org_id, identities = team
    owner_headers = api.headers(identities["owner"], org_id)
    tool = api.client.post(
        BASE, json={"name": "Seed", "category": "other"}, headers=owner_headers
    ).json()

    for role, identity in identities.items():
        h = api.headers(identity, org_id)
        reads = [
            api.client.get(BASE, headers=h),
            api.client.get(f"{BASE}/{tool['id']}", headers=h),
            api.client.get(f"{BASE}/{tool['id']}/observations", headers=h),
            api.client.get(f"{BASE}/catalog", headers=h),
            api.client.get("/api/v1/dashboard/summary", headers=h),
        ]
        for r in reads:
            assert r.status_code == (200 if role in READERS else 403), (role, r.text)

        writes = [
            api.client.post(BASE, json={"name": f"T {role}", "category": "other"}, headers=h),
            api.client.patch(f"{BASE}/{tool['id']}", json={"notes": role}, headers=h),
            api.client.post(
                f"{BASE}/{tool['id']}/aliases",
                json={"kind": "name", "value": f"alias {role}"},
                headers=h,
            ),
        ]
        for w in writes:
            assert (w.status_code < 400) is (role in MANAGERS), (role, w.status_code, w.text)
            if role not in MANAGERS:
                assert w.status_code == 403


# --- Summary ----------------------------------------------------------------------------


def test_summary_counts_active_tools_only(api: Api, owner_org: tuple[Identity, uuid.UUID]) -> None:
    owner, org_id = owner_org
    create(api, owner_org, name="A", approval_status="approved")
    create(api, owner_org, name="Bravo Tool", approval_status="approved", category="research")
    archived = create(api, owner_org, name="Charlie Tool", approval_status="blocked")
    api.client.post(f"{BASE}/{archived['id']}/archive", headers=api.headers(owner, org_id))

    summary = api.client.get("/api/v1/dashboard/summary", headers=api.headers(owner, org_id)).json()
    assert summary["total"] == 2
    assert summary["by_approval_status"] == {"approved": 2}
    assert summary["by_category"] == {"general_assistant": 1, "research": 1}
    assert summary["added_last_30_days"] == 2
    assert [t["name"] for t in summary["recent"]] == ["Bravo Tool", "A"]
