"""Microsoft Entra provider code: Graph client, ID token checks, normalization."""

import json
import time
from collections.abc import Callable
from typing import Any

import httpx2
import jwt
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.integrations.base import IntegrationError, SourceApplication
from app.integrations.microsoft_entra import oauth
from app.integrations.microsoft_entra.discovery import (
    EntraDiscoveryClient,
    normalize_service_principal,
)
from app.integrations.microsoft_entra.graph import GraphClient, clear_token_cache

TENANT = "11111111-2222-3333-4444-555555555555"
GRAPH = "https://graph.microsoft.com/v1.0"


@pytest.fixture
def settings() -> Settings:
    clear_token_cache()
    return Settings(
        database_url=SecretStr("postgresql://unused"),
        auth_jwks_url="http://unused",
        auth_jwt_issuer="http://unused",
        auth_jwt_audience="http://unused",
        app_base_url="https://app.example",
        app_secret_key=SecretStr("s" * 32),
        entra_client_id="client-id",
        entra_client_secret=SecretStr("client-secret"),
    )


Handler = Callable[[httpx2.Request], httpx2.Response]


def _client(handler: Handler) -> httpx2.Client:
    return httpx2.Client(transport=httpx2.MockTransport(handler))


def _token_response() -> httpx2.Response:
    return httpx2.Response(200, json={"access_token": "tok", "expires_in": 3600})


# --- Graph client ---------------------------------------------------------------------


def test_token_is_requested_once_and_cached(settings: Settings) -> None:
    calls: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request.url.host)
        if request.url.host == "login.microsoftonline.com":
            body = dict(x.split("=") for x in request.content.decode().split("&"))
            assert body["grant_type"] == "client_credentials"
            assert body["scope"] == "https%3A%2F%2Fgraph.microsoft.com%2F.default"
            assert request.url.path == f"/{TENANT}/oauth2/v2.0/token"
            return _token_response()
        assert request.headers["Authorization"] == "Bearer tok"
        return httpx2.Response(200, json={"value": []})

    graph = GraphClient(settings, TENANT, http=_client(handler))
    graph.get("servicePrincipals")
    graph.get("servicePrincipals")
    assert calls.count("login.microsoftonline.com") == 1


def test_throttling_honours_retry_after(settings: Settings) -> None:
    sleeps: list[float] = []
    responses = iter(
        [httpx2.Response(429, headers={"Retry-After": "7"}), httpx2.Response(200, json={"ok": 1})]
    )

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            return _token_response()
        return next(responses)

    graph = GraphClient(settings, TENANT, http=_client(handler), sleep=sleeps.append)
    assert graph.get("servicePrincipals") == {"ok": 1}
    assert sleeps == [7.0]


def test_persistent_throttling_is_a_retryable_error(settings: Settings) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            return _token_response()
        return httpx2.Response(503)

    graph = GraphClient(settings, TENANT, http=_client(handler), sleep=lambda _: None)
    with pytest.raises(IntegrationError) as error:
        graph.get("servicePrincipals")
    assert error.value.code == "provider_unavailable"
    assert error.value.retryable


@pytest.mark.parametrize(
    ("token_status", "graph_status", "code"),
    [
        (400, 200, "authorization_failed"),
        (200, 403, "permission_missing"),
        (200, 404, "provider_error"),
    ],
)
def test_errors_map_to_stable_codes(
    settings: Settings, token_status: int, graph_status: int, code: str
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            if token_status != 200:
                return httpx2.Response(token_status, json={"error": "invalid_client"})
            return _token_response()
        return httpx2.Response(graph_status, json={"error": {"code": "x"}})

    graph = GraphClient(settings, TENANT, http=_client(handler))
    with pytest.raises(IntegrationError) as error:
        graph.get("servicePrincipals")
    assert error.value.code == code
    assert not error.value.retryable


def test_paging_follows_next_links_on_graph_only(settings: Settings) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            return _token_response()
        if "skiptoken" in str(request.url):
            return httpx2.Response(200, json={"value": [{"id": "2"}]})
        return httpx2.Response(
            200,
            json={
                "value": [{"id": "1"}],
                "@odata.nextLink": f"{GRAPH}/servicePrincipals?$skiptoken=a",
            },
        )

    graph = GraphClient(settings, TENANT, http=_client(handler))
    pages = list(graph.paged("servicePrincipals"))
    assert [items for items, _ in pages] == [[{"id": "1"}], [{"id": "2"}]]

    # A next link to another host would leak the token: refused.
    def evil(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            return _token_response()
        return httpx2.Response(200, json={"value": [], "@odata.nextLink": "https://evil.example/x"})

    clear_token_cache()
    with pytest.raises(IntegrationError, match="provider_error"):
        list(GraphClient(settings, TENANT, http=_client(evil)).paged("servicePrincipals"))


# --- Sign-in verification -----------------------------------------------------------


def _id_token(settings: Settings, **overrides: Any) -> str:
    claims: dict[str, Any] = {
        "aud": settings.entra_client_id,
        "iss": f"https://login.microsoftonline.com/{TENANT}/v2.0",
        "tid": TENANT,
        "oid": "admin-object-id",
        "nonce": "the-nonce",
        "exp": int(time.time()) + 600,
        "acct": 0,
    }
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, "unused-signing-key-with-enough-length", algorithm="HS256")


def _verify(settings: Settings, id_token: str, *, status: int = 200) -> oauth.VerifiedAdministrator:
    seen: dict[str, str] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.update(dict(x.split("=", 1) for x in request.content.decode().split("&")))
        return httpx2.Response(status, json={"id_token": id_token})

    result = oauth.verify_administrator(
        settings,
        code="the-code",
        code_verifier="verifier",
        nonce="the-nonce",
        http=_client(handler),
    )
    assert seen["code_verifier"] == "verifier"
    assert seen["grant_type"] == "authorization_code"
    return result


def test_verified_member_administrator(settings: Settings) -> None:
    admin = _verify(settings, _id_token(settings))
    assert admin.tenant_id == TENANT


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"nonce": "replayed"}, "sign_in_failed"),
        ({"aud": "another-app"}, "sign_in_failed"),
        ({"iss": "https://login.microsoftonline.com/other/v2.0"}, "sign_in_failed"),
        ({"exp": int(time.time()) - 3600}, "sign_in_failed"),
        ({"acct": 1}, "guest_account"),
        ({"acct": None}, "integration_misconfigured"),
        (
            {
                "tid": oauth.PERSONAL_ACCOUNTS_TENANT,
                "iss": f"https://login.microsoftonline.com/{oauth.PERSONAL_ACCOUNTS_TENANT}/v2.0",
            },
            "personal_account",
        ),
    ],
)
def test_rejected_sign_ins(settings: Settings, overrides: dict[str, Any], code: str) -> None:
    with pytest.raises(IntegrationError) as error:
        _verify(settings, _id_token(settings, **overrides))
    assert error.value.code == code


def test_failed_code_redemption(settings: Settings) -> None:
    with pytest.raises(IntegrationError, match="sign_in_failed"):
        _verify(settings, _id_token(settings), status=400)


def test_urls_carry_the_expected_parameters(settings: Settings) -> None:
    sign_in = httpx2.URL(oauth.sign_in_url(settings, state="st", nonce="no", code_challenge="ch"))
    assert sign_in.path == "/organizations/oauth2/v2.0/authorize"
    assert sign_in.params["code_challenge_method"] == "S256"
    assert (
        sign_in.params["redirect_uri"]
        == "https://app.example/integrations/microsoft-entra/callback"
    )
    consent = httpx2.URL(oauth.admin_consent_url(settings, tenant_id=TENANT, state="st"))
    assert consent.path == f"/{TENANT}/v2.0/adminconsent"
    assert consent.params["scope"] == "https://graph.microsoft.com/.default"


# --- Normalization and signals ------------------------------------------------------


def test_service_principals_are_normalized() -> None:
    app = normalize_service_principal(
        {
            "id": "sp-1",
            "appId": "app-1",
            "displayName": "ChatGPT",
            "servicePrincipalType": "Application",
            "accountEnabled": True,
            "appRoleAssignmentRequired": False,
            "homepage": "https://www.ChatGPT.com/",
            "replyUrls": ["https://auth.openai.com/callback", "http://localhost:3000/cb"],
            "info": {"privacyStatementUrl": "https://openai.com/privacy"},
            "verifiedPublisher": {"displayName": "OpenAI"},
        }
    )
    assert app == SourceApplication(
        external_id="sp-1",
        name="ChatGPT",
        app_id="app-1",
        publisher="OpenAI",
        domains=("chatgpt.com", "auth.openai.com", "openai.com"),
        enabled=True,
        assignment_required=False,
    )
    assert (
        normalize_service_principal(
            {"id": "x", "displayName": "MI", "servicePrincipalType": "ManagedIdentity"}
        )
        is None
    )


def test_signals_count_assignments_and_name_permissions(settings: Settings) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "login.microsoftonline.com":
            return _token_response()
        path = request.url.path
        if path.endswith("/appRoleAssignedTo"):
            items = [{"principalType": "User"}] * 3 + [{"principalType": "Group"}]
            return httpx2.Response(200, json={"value": items})
        if path.endswith("/appRoleAssignments"):
            return httpx2.Response(
                200,
                json={
                    "value": [
                        {
                            "resourceId": "graph-sp",
                            "appRoleId": "r1",
                            "resourceDisplayName": "Microsoft Graph",
                        }
                    ]
                },
            )
        if path.endswith("/servicePrincipals/graph-sp"):
            return httpx2.Response(
                200,
                json={
                    "displayName": "Microsoft Graph",
                    "appRoles": [{"id": "r1", "value": "Mail.Read"}],
                },
            )
        return httpx2.Response(404)

    client = EntraDiscoveryClient(GraphClient(settings, TENANT, http=_client(handler)))
    signals = client.get_signals(SourceApplication(external_id="sp-1", name="ChatGPT"))
    assert (signals.assigned_users, signals.assigned_groups) == (3, 1)
    assert signals.application_permissions == ("Microsoft Graph: Mail.Read",)
    assert json.dumps(signals.application_permissions)  # serializable
