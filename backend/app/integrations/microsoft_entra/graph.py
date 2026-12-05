"""Minimal Microsoft Graph client: app-only token, paging, throttling and retries."""

import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx2

from app.core.config import Settings
from app.integrations.base import IntegrationError

GRAPH_SCOPE = "https://graph.microsoft.com/.default"
MAX_ATTEMPTS = 4
MAX_RETRY_AFTER = 60.0
TIMEOUT = 20.0
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}

# (client_id, tenant_id) -> (access_token, expires_at monotonic seconds)
_token_cache: dict[tuple[str, str], tuple[str, float]] = {}
_token_lock = threading.Lock()


def clear_token_cache() -> None:
    with _token_lock:
        _token_cache.clear()


def _retry_after(response: httpx2.Response, attempt: int) -> float:
    header = response.headers.get("Retry-After")
    if header and header.isdigit():
        return min(float(header), MAX_RETRY_AFTER)
    return float(2**attempt)  # documented fallback: exponential backoff


class GraphClient:
    def __init__(
        self,
        settings: Settings,
        tenant_id: str,
        *,
        http: httpx2.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not settings.entra_client_id or not settings.entra_client_secret:
            raise IntegrationError("integration_not_configured")
        self._settings = settings
        self._client_id = settings.entra_client_id
        self._client_secret = settings.entra_client_secret.get_secret_value()
        self._tenant_id = tenant_id
        self._http = http or httpx2.Client(timeout=TIMEOUT)
        self._sleep = sleep
        self._base = settings.entra_graph_base_url.rstrip("/")

    # --- Token ---------------------------------------------------------------------

    def _token(self, *, refresh: bool = False) -> str:
        key = (self._client_id, self._tenant_id)
        with _token_lock:
            cached = _token_cache.get(key)
            if cached and not refresh and cached[1] > time.monotonic():
                return cached[0]
        url = f"{self._settings.entra_login_base_url}/{self._tenant_id}/oauth2/v2.0/token"
        data = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "scope": GRAPH_SCOPE,
            "grant_type": "client_credentials",
        }
        try:
            response = self._http.post(url, data=data)
        except httpx2.HTTPError as exc:
            raise IntegrationError("provider_unavailable", retryable=True) from exc
        if response.status_code >= 500:
            raise IntegrationError("provider_unavailable", retryable=True)
        if response.status_code != 200:
            # Consent missing or revoked, app removed from the tenant, wrong secret.
            raise IntegrationError("authorization_failed")
        body = response.json()
        token = str(body["access_token"])
        expires_at = time.monotonic() + max(int(body.get("expires_in", 3600)) - 120, 60)
        with _token_lock:
            _token_cache[key] = (token, expires_at)
        return token

    # --- Requests ------------------------------------------------------------------

    def get(self, path_or_url: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        url = self._url(path_or_url)
        refreshed = False
        for attempt in range(MAX_ATTEMPTS):
            headers = {"Authorization": f"Bearer {self._token(refresh=refreshed)}"}
            try:
                response = self._http.get(url, params=params, headers=headers)
            except httpx2.HTTPError as exc:
                if attempt == MAX_ATTEMPTS - 1:
                    raise IntegrationError("provider_unavailable", retryable=True) from exc
                self._sleep(float(2**attempt))
                continue
            if response.status_code == 200:
                result: dict[str, Any] = response.json()
                return result
            if response.status_code == 401 and not refreshed:
                refreshed = True  # token revoked or expired early: fetch a new one once
                continue
            if response.status_code in _RETRYABLE_STATUS:
                wait = _retry_after(response, attempt)
                if attempt == MAX_ATTEMPTS - 1:
                    raise IntegrationError("provider_unavailable", retryable=True, retry_after=wait)
                self._sleep(wait)
                continue
            if response.status_code in (401, 403):
                raise IntegrationError("permission_missing")
            raise IntegrationError("provider_error")
        raise IntegrationError("provider_unavailable", retryable=True)

    def paged(
        self, path: str, params: dict[str, str] | None = None, *, max_pages: int = 200
    ) -> Iterator[tuple[list[dict[str, Any]], bool]]:
        """Yield (items, more_available) per page, following ``@odata.nextLink``."""
        page = self.get(path, params)
        for count in range(1, max_pages + 1):
            next_link = page.get("@odata.nextLink")
            truncated = bool(next_link) and count == max_pages
            yield list(page.get("value", [])), truncated
            if not next_link or truncated:
                return
            page = self.get(str(next_link))

    def _url(self, path_or_url: str) -> str:
        if path_or_url.startswith("https://"):
            # nextLink URLs come from the response; never send the token elsewhere.
            if not path_or_url.startswith(f"{self._base}/"):
                raise IntegrationError("provider_error")
            return path_or_url
        return f"{self._base}/{path_or_url.lstrip('/')}"
