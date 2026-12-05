"""Test fixtures.

Tests run against a real Postgres database (``konasight_test``) with the same
role layout as production: the API uses the non-owner ``konasight_app`` role so
row-level security is active, while setup/teardown uses the schema owner.

JWTs are signed with an Ed25519 key generated per test session and served
through an overridden JWKS fetcher, so the real verification code path runs.
"""

import os
import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic_settings import BaseSettings, SettingsConfigDict


class _TestEnv(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(Path(__file__).resolve().parents[3] / ".env",), extra="ignore"
    )
    test_database_url: str
    test_migration_database_url: str


_env = _TestEnv()

ISSUER = "http://test.konasight.local"
AUDIENCE = "http://test.konasight.local"
KID = "test-key-1"

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": _env.test_database_url,
        "MIGRATION_DATABASE_URL": _env.test_migration_database_url,
        "AUTH_JWKS_URL": "http://jwks.invalid/jwks",
        "AUTH_JWT_ISSUER": ISSUER,
        "AUTH_JWT_AUDIENCE": AUDIENCE,
        "LOG_LEVEL": "WARNING",
    }
)

# Imports below must happen after the environment is configured.
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.security.deps import get_token_verifier  # noqa: E402
from app.security.jwt import JwksCache, TokenVerifier  # noqa: E402
from app.services import email as email_service  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[2]
TABLES = ["audit_logs", "invitations", "memberships", "departments", "users", "organizations"]


# --- Database ---------------------------------------------------------------


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", _env.test_migration_database_url)
    return config


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    """Schema-owner connection (bypasses RLS). For setup and assertions only."""
    command.downgrade(alembic_config(), "base")
    command.upgrade(alembic_config(), "head")
    engine = create_engine(_env.test_migration_database_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def app_engine() -> Iterator[Engine]:
    """Runtime-role connection (RLS applies)."""
    engine = create_engine(_env.test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_db(owner_engine: Engine) -> Iterator[None]:
    yield
    with owner_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))


# --- Auth -------------------------------------------------------------------


@dataclass
class Keys:
    private_key: Ed25519PrivateKey
    jwk: dict[str, Any]


@pytest.fixture(scope="session")
def keys() -> Keys:
    private_key = Ed25519PrivateKey.generate()
    jwk: dict[str, Any] = jwt.algorithms.OKPAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    jwk.update({"kid": KID, "alg": "EdDSA", "use": "sig"})
    return Keys(private_key, jwk)


@dataclass
class Identity:
    sub: str
    email: str
    name: str | None = None
    email_verified: bool = True


def make_token(
    keys: Keys,
    identity: Identity,
    *,
    expires_in: timedelta = timedelta(minutes=15),
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    kid: str = KID,
    private_key: Ed25519PrivateKey | None = None,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": identity.sub,
        "email": identity.email,
        "emailVerified": identity.email_verified,
        "name": identity.name,
        "iat": now,
        "exp": now + expires_in,
        "iss": issuer,
        "aud": audience,
    }
    return jwt.encode(
        payload, private_key or keys.private_key, algorithm="EdDSA", headers={"kid": kid}
    )


@pytest.fixture
def jwks_document(keys: Keys) -> dict[str, Any]:
    return {"keys": [keys.jwk]}


@pytest.fixture
def client(jwks_document: dict[str, Any], owner_engine: Engine) -> Iterator[TestClient]:
    get_settings.cache_clear()
    app = create_app()
    verifier = TokenVerifier(
        get_settings(), JwksCache(lambda: jwks_document, min_refresh_interval=0)
    )
    app.dependency_overrides[get_token_verifier] = lambda: verifier
    with TestClient(app) as test_client:
        yield test_client


@dataclass
class SentEmail:
    to: str
    subject: str
    body: str


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[SentEmail]:
    sent: list[SentEmail] = []

    def fake_send(*, to: str, subject: str, body: str) -> bool:
        sent.append(SentEmail(to, subject, body))
        return True

    monkeypatch.setattr(email_service, "send_email", fake_send)
    return sent


def invitation_token(mail: SentEmail) -> str:
    match = re.search(r"/invite/([A-Za-z0-9_\-]+)", mail.body)
    assert match, "invitation link not found in email"
    return match.group(1)


# --- Scenario helpers ---------------------------------------------------------


class Api:
    """Thin helper that signs requests as a given identity."""

    def __init__(self, client: TestClient, keys: Keys) -> None:
        self.client = client
        self.keys = keys

    def headers(self, identity: Identity, org_id: uuid.UUID | str | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {make_token(self.keys, identity)}"}
        if org_id is not None:
            headers["X-Organization-Id"] = str(org_id)
        return headers

    def create_org(self, owner: Identity, name: str = "Acme Inc.") -> uuid.UUID:
        response = self.client.post(
            "/api/v1/organizations", json={"name": name}, headers=self.headers(owner)
        )
        assert response.status_code == 201, response.text
        return uuid.UUID(response.json()["id"])

    def add_member(
        self,
        org_id: uuid.UUID,
        inviter: Identity,
        invitee: Identity,
        role: str,
        outbox: list[SentEmail],
    ) -> uuid.UUID:
        """Invite and accept through the real API; returns the membership id."""
        response = self.client.post(
            "/api/v1/members/invitations",
            json={"email": invitee.email, "role": role},
            headers=self.headers(inviter, org_id),
        )
        assert response.status_code == 201, response.text
        token = invitation_token(outbox[-1])
        response = self.client.post(
            "/api/v1/invitations/accept", json={"token": token}, headers=self.headers(invitee)
        )
        assert response.status_code == 200, response.text
        members = self.client.get("/api/v1/members", headers=self.headers(inviter, org_id))
        return next(
            uuid.UUID(m["id"])
            for m in members.json()["items"]
            if m["user"]["email"] == invitee.email
        )


@pytest.fixture
def api(client: TestClient, keys: Keys) -> Api:
    return Api(client, keys)


def new_identity(label: str = "user", *, verified: bool = True) -> Identity:
    suffix = uuid.uuid4().hex[:8]
    return Identity(
        sub=f"auth-{label}-{suffix}",
        email=f"{label}-{suffix}@example.com",
        name=label.title(),
        email_verified=verified,
    )


# --- Discovery integrations ------------------------------------------------------------

ENTRA_TENANT = "aaaaaaaa-0000-4000-8000-000000000001"


@dataclass
class FakeEntra:
    """Stands in for Microsoft Entra: the connect flow's sign-in and the Graph reads."""

    tenant_id: str = ENTRA_TENANT
    sign_in_error: str | None = None
    validate_error: Any = None
    list_error: Any = None
    apps: list[Any] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)
    enqueued: list[tuple[uuid.UUID, uuid.UUID]] = field(default_factory=list)

    # DiscoveryClient
    def validate_connection(self) -> None:
        if self.validate_error:
            raise self.validate_error

    def list_applications(self) -> list[Any]:
        if self.list_error:
            raise self.list_error
        return list(self.apps)

    def get_signals(self, application: Any) -> Any:
        from app.integrations.base import ApplicationSignals

        return self.signals.get(application.external_id, ApplicationSignals())


@pytest.fixture
def entra(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> Iterator[FakeEntra]:
    from app.integrations.base import IntegrationError
    from app.integrations.microsoft_entra import oauth
    from app.services import integrations
    from app.workers import dispatch

    fake = FakeEntra()
    monkeypatch.setenv("ENTRA_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("ENTRA_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key-" + "x" * 32)
    get_settings.cache_clear()

    def verify_administrator(*_: Any, **kwargs: Any) -> oauth.VerifiedAdministrator:
        assert kwargs["code_verifier"]
        assert kwargs["nonce"]
        if fake.sign_in_error:
            raise IntegrationError(fake.sign_in_error)
        return oauth.VerifiedAdministrator(tenant_id=fake.tenant_id, object_id="admin")

    monkeypatch.setattr(oauth, "verify_administrator", verify_administrator)
    monkeypatch.setattr(integrations, "make_client", lambda tenant_id: fake)
    monkeypatch.setattr(dispatch, "enqueue_sync", lambda org, run: fake.enqueued.append((org, run)))
    yield fake
    get_settings.cache_clear()


def connect_entra(
    api: Api, identity: Identity, org_id: uuid.UUID, fake: FakeEntra
) -> dict[str, Any]:
    """Run the whole connect flow through the API; returns the connected integration."""
    import httpx2

    h = api.headers(identity, org_id)
    start = api.client.post("/api/v1/integrations/microsoft-entra/connect", headers=h)
    assert start.status_code == 200, start.text
    state = httpx2.URL(start.json()["url"]).params["state"]
    sign_in = api.client.post(
        "/api/v1/integrations/microsoft-entra/callback",
        json={"state": state, "code": "auth-code"},
        headers=h,
    )
    assert sign_in.status_code == 200, sign_in.text
    consent_url = httpx2.URL(sign_in.json()["next_url"])
    consent = api.client.post(
        "/api/v1/integrations/microsoft-entra/callback",
        json={
            "state": consent_url.params["state"],
            "tenant": fake.tenant_id,
            "admin_consent": "True",
        },
        headers=h,
    )
    assert consent.status_code == 200, consent.text
    integration: dict[str, Any] = consent.json()["integration"]
    return integration


def run_pending_syncs(fake: FakeEntra) -> list[Any]:
    """Execute every enqueued sync with the fake client, as the worker would."""
    from app.services import discovery_sync

    outcomes = []
    while fake.enqueued:
        org_id, run_id = fake.enqueued.pop(0)
        outcomes.append(discovery_sync.run_sync(org_id, run_id, make_client=lambda _: fake))
    return outcomes
