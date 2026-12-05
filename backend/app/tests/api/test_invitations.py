import uuid

import pytest
from sqlalchemy import Engine, text

from app.tests.conftest import Api, Identity, SentEmail, invitation_token, new_identity


@pytest.fixture
def owner_org(api: Api) -> tuple[Identity, uuid.UUID]:
    owner = new_identity("owner")
    return owner, api.create_org(owner)


def _invite(
    api: Api, owner: Identity, org_id: uuid.UUID, email: str, role: str = "employee"
) -> dict:  # type: ignore[type-arg]
    response = api.client.post(
        "/api/v1/members/invitations",
        json={"email": email, "role": role},
        headers=api.headers(owner, org_id),
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def _accept(api: Api, identity: Identity, token: str):  # type: ignore[no-untyped-def]
    return api.client.post(
        "/api/v1/invitations/accept", json={"token": token}, headers=api.headers(identity)
    )


def test_invitation_flow(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail], owner_engine: Engine
) -> None:
    owner, org_id = owner_org
    invitee = new_identity("bojan")
    created = _invite(api, owner, org_id, invitee.email.upper(), "auditor")
    assert created["email"] == invitee.email  # normalised
    assert created["email_sent"] is True
    assert outbox[-1].to == invitee.email

    pending = api.client.get(
        "/api/v1/members/invitations", headers=api.headers(owner, org_id)
    ).json()
    assert pending["total"] == 1

    accepted = _accept(api, invitee, invitation_token(outbox[-1]))
    assert accepted.status_code == 200
    assert accepted.json()["role"] == "auditor"
    assert accepted.json()["organization_id"] == str(org_id)

    pending = api.client.get(
        "/api/v1/members/invitations", headers=api.headers(owner, org_id)
    ).json()
    assert pending["total"] == 0

    with owner_engine.connect() as conn:
        token_hash = conn.scalar(text("SELECT token_hash FROM invitations"))
        actions = conn.scalars(text("SELECT action FROM audit_logs ORDER BY created_at")).all()
    assert invitation_token(outbox[-1]) not in token_hash  # only the hash is stored
    assert actions == ["organization.created", "member.invited", "member.joined"]


def test_invitation_email_is_localised(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail]
) -> None:
    owner, org_id = owner_org
    api.client.patch(
        "/api/v1/organizations/current",
        json={"default_locale": "sl"},
        headers=api.headers(owner, org_id),
    )
    _invite(api, owner, org_id, "maja@example.com")
    assert outbox[-1].subject.startswith("Povabljeni")
    assert "/sl/invite/" in outbox[-1].body


def test_token_cannot_be_reused(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail]
) -> None:
    owner, org_id = owner_org
    invitee = new_identity("bojan")
    _invite(api, owner, org_id, invitee.email)
    token = invitation_token(outbox[-1])
    assert _accept(api, invitee, token).status_code == 200
    reused = _accept(api, invitee, token)
    assert reused.status_code == 410


def test_email_must_match_and_be_verified(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail]
) -> None:
    owner, org_id = owner_org
    invitee = new_identity("bojan")
    _invite(api, owner, org_id, invitee.email)
    token = invitation_token(outbox[-1])

    stranger = _accept(api, new_identity("mallory"), token)
    assert stranger.status_code == 403
    assert stranger.json()["error"]["code"] == "invitation_email_mismatch"

    unverified = Identity(sub=invitee.sub, email=invitee.email, email_verified=False)
    response = _accept(api, unverified, token)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


def test_revoked_and_expired_invitations(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail], owner_engine: Engine
) -> None:
    owner, org_id = owner_org
    revoked_user, expired_user = new_identity("rev"), new_identity("exp")

    created = _invite(api, owner, org_id, revoked_user.email)
    revoked_token = invitation_token(outbox[-1])
    assert (
        api.client.delete(
            f"/api/v1/members/invitations/{created['id']}", headers=api.headers(owner, org_id)
        ).status_code
        == 204
    )
    assert _accept(api, revoked_user, revoked_token).status_code == 410

    _invite(api, owner, org_id, expired_user.email)
    expired_token = invitation_token(outbox[-1])
    with owner_engine.begin() as conn:
        conn.execute(
            text("UPDATE invitations SET expires_at = now() - interval '1 hour' WHERE email = :e"),
            {"e": expired_user.email},
        )
    response = _accept(api, expired_user, expired_token)
    assert response.status_code == 410
    assert response.json()["error"]["code"] == "invitation_expired"

    # An expired invitation can be replaced by a fresh one.
    _invite(api, owner, org_id, expired_user.email)
    assert _accept(api, expired_user, invitation_token(outbox[-1])).status_code == 200


def test_unknown_token(api: Api) -> None:
    response = _accept(api, new_identity(), "x" * 43)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "invitation_not_found"


def test_duplicate_pending_and_existing_member(
    api: Api, owner_org: tuple[Identity, uuid.UUID], outbox: list[SentEmail]
) -> None:
    owner, org_id = owner_org
    invitee = new_identity("bojan")
    _invite(api, owner, org_id, invitee.email)
    again = api.client.post(
        "/api/v1/members/invitations",
        json={"email": invitee.email, "role": "employee"},
        headers=api.headers(owner, org_id),
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "invitation_pending"

    member = api.client.post(
        "/api/v1/members/invitations",
        json={"email": owner.email, "role": "employee"},
        headers=api.headers(owner, org_id),
    )
    assert member.status_code == 409
    assert member.json()["error"]["code"] == "already_member"


def test_failed_email_delivery_is_reported(
    api: Api, owner_org: tuple[Identity, uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import email as email_service

    monkeypatch.setattr(email_service, "send_email", lambda **_: False)
    owner, org_id = owner_org
    created = _invite(api, owner, org_id, "x@example.com")
    assert created["email_sent"] is False
