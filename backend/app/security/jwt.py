"""Verification of Better Auth JWTs against the published JWKS.

Better Auth (Next.js) signs short-lived JWTs (default EdDSA/Ed25519) and serves
the public keys at ``/api/auth/jwks``. Keys are cached in-process; an unknown
``kid`` triggers a refetch (key rotation), rate-limited so a stream of forged
tokens cannot turn into a stream of JWKS requests.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx2
import jwt
from jwt import PyJWK

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError

logger = logging.getLogger(__name__)

JwksFetcher = Callable[[], dict[str, Any]]


@dataclass(frozen=True, slots=True)
class AuthClaims:
    subject: str
    email: str
    email_verified: bool
    name: str | None


def http_jwks_fetcher(url: str) -> JwksFetcher:
    def fetch() -> dict[str, Any]:
        response = httpx2.get(url, timeout=5.0)
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        return data

    return fetch


class JwksCache:
    def __init__(self, fetcher: JwksFetcher, *, min_refresh_interval: float) -> None:
        self._fetcher = fetcher
        self._min_refresh_interval = min_refresh_interval
        self._keys: dict[str, PyJWK] = {}
        self._last_fetch: float | None = None
        self._lock = threading.Lock()

    def get_key(self, kid: str) -> PyJWK:
        key = self._keys.get(kid)
        if key is not None:
            return key
        with self._lock:
            key = self._keys.get(kid)
            if key is None and self._may_refresh():
                self._refresh()
                key = self._keys.get(kid)
        if key is None:
            raise UnauthorizedError(code="invalid_token")
        return key

    def _may_refresh(self) -> bool:
        if self._last_fetch is None:
            return True
        return time.monotonic() - self._last_fetch >= self._min_refresh_interval

    def _refresh(self) -> None:
        self._last_fetch = time.monotonic()
        try:
            document = self._fetcher()
        except (httpx2.HTTPError, ValueError) as exc:
            logger.warning("jwks_fetch_failed", extra={"error": type(exc).__name__})
            raise ServiceUnavailableError(code="auth_unavailable") from exc
        keys: dict[str, PyJWK] = {}
        for entry in document.get("keys", []):
            kid = entry.get("kid")
            if not kid:
                continue
            try:
                keys[kid] = PyJWK(entry)
            except jwt.PyJWTError:
                logger.warning("jwks_key_skipped", extra={"kid": kid})
        self._keys = keys


class TokenVerifier:
    def __init__(self, settings: Settings, jwks: JwksCache) -> None:
        self._settings = settings
        self._jwks = jwks

    def verify(self, token: str) -> AuthClaims:
        allowed = self._settings.auth_jwt_algorithms
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError(code="invalid_token") from exc

        kid = header.get("kid")
        if not isinstance(kid, str) or header.get("alg") not in allowed:
            raise UnauthorizedError(code="invalid_token")

        key = self._jwks.get_key(kid)
        try:
            claims = jwt.decode(
                token,
                key=key,
                algorithms=allowed,
                audience=self._settings.auth_jwt_audience,
                issuer=self._settings.auth_jwt_issuer,
                leeway=self._settings.auth_jwt_leeway_seconds,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError(code="token_expired") from exc
        except jwt.PyJWTError as exc:
            raise UnauthorizedError(code="invalid_token") from exc

        email = claims.get("email")
        if not isinstance(email, str) or not email:
            raise UnauthorizedError(code="invalid_token")
        name = claims.get("name")
        return AuthClaims(
            subject=str(claims["sub"]),
            email=email.strip().lower(),
            email_verified=claims.get("emailVerified") is True,
            name=name if isinstance(name, str) and name else None,
        )
