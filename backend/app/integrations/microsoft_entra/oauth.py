"""Connect flow: administrator sign-in (OpenID Connect + PKCE), then admin consent.

Why two steps: the admin consent redirect is not signed, so its ``tenant`` value
cannot be trusted on its own. The sign-in step yields an ID token, received
directly from the token endpoint over TLS (OpenID Connect Core 3.1.3.7 allows TLS
server validation in place of a signature check), whose ``tid`` identifies the
administrator's tenant. Consent is then requested for exactly that tenant, and
the connection is only accepted if the consent redirect names the same tenant and
an app-only Graph call succeeds.

Requires the app registration to emit the ``acct`` optional claim in ID tokens
(0 = member of the tenant, 1 = guest), so guests cannot connect a tenant.
"""

import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx2
import jwt

from app.core.config import Settings
from app.integrations.base import IntegrationError
from app.integrations.microsoft_entra.graph import GRAPH_SCOPE, TIMEOUT

# Tenant ID of personal Microsoft accounts (documented in the ID token claims reference).
PERSONAL_ACCOUNTS_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"
CLOCK_SKEW = 300


@dataclass(frozen=True)
class VerifiedAdministrator:
    tenant_id: str
    object_id: str


def sign_in_url(settings: Settings, *, state: str, nonce: str, code_challenge: str) -> str:
    params = {
        "client_id": settings.entra_client_id or "",
        "response_type": "code",
        "redirect_uri": settings.entra_redirect_uri,
        "response_mode": "query",
        "scope": "openid profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return (
        f"{settings.entra_login_base_url}/organizations/oauth2/v2.0/authorize?{urlencode(params)}"
    )


def admin_consent_url(settings: Settings, *, tenant_id: str, state: str) -> str:
    params = {
        "client_id": settings.entra_client_id or "",
        "scope": GRAPH_SCOPE,
        "redirect_uri": settings.entra_redirect_uri,
        "state": state,
    }
    return f"{settings.entra_login_base_url}/{tenant_id}/v2.0/adminconsent?{urlencode(params)}"


def verify_administrator(
    settings: Settings,
    *,
    code: str,
    code_verifier: str,
    nonce: str,
    http: httpx2.Client | None = None,
) -> VerifiedAdministrator:
    """Redeem the authorization code and validate the ID token's claims."""
    client = http or httpx2.Client(timeout=TIMEOUT)
    data = {
        "client_id": settings.entra_client_id or "",
        "client_secret": settings.entra_client_secret.get_secret_value()
        if settings.entra_client_secret
        else "",
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.entra_redirect_uri,
        "code_verifier": code_verifier,
        "scope": "openid profile",
    }
    url = f"{settings.entra_login_base_url}/organizations/oauth2/v2.0/token"
    try:
        response = client.post(url, data=data)
    except httpx2.HTTPError as exc:
        raise IntegrationError("provider_unavailable", retryable=True) from exc
    if response.status_code != 200:
        raise IntegrationError("sign_in_failed")
    id_token = response.json().get("id_token")
    if not isinstance(id_token, str):
        raise IntegrationError("sign_in_failed")
    try:
        claims = jwt.decode(id_token, options={"verify_signature": False})
    except jwt.PyJWTError as exc:
        raise IntegrationError("sign_in_failed") from exc
    return _check_claims(settings, claims, nonce)


def _check_claims(
    settings: Settings, claims: dict[str, object], nonce: str
) -> VerifiedAdministrator:
    tenant_id = claims.get("tid")
    object_id = claims.get("oid")
    now = time.time()
    if not isinstance(tenant_id, str) or not isinstance(object_id, str):
        raise IntegrationError("sign_in_failed")
    expected_issuer = f"{settings.entra_login_base_url}/{tenant_id}/v2.0"
    exp = claims.get("exp")
    if (
        claims.get("aud") != settings.entra_client_id
        or claims.get("iss") != expected_issuer
        or claims.get("nonce") != nonce
        or not isinstance(exp, int | float)
        or exp + CLOCK_SKEW < now
    ):
        raise IntegrationError("sign_in_failed")
    if tenant_id == PERSONAL_ACCOUNTS_TENANT:
        raise IntegrationError("personal_account")
    acct = claims.get("acct")
    if acct is None:
        raise IntegrationError("integration_misconfigured")  # optional claim not enabled
    if acct != 0:
        raise IntegrationError("guest_account")
    return VerifiedAdministrator(tenant_id=tenant_id, object_id=object_id)
