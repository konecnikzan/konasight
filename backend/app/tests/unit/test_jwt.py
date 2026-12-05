from datetime import timedelta
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError
from app.security.jwt import JwksCache, TokenVerifier
from app.tests.conftest import AUDIENCE, ISSUER, KID, Identity, Keys, make_token

IDENTITY = Identity(sub="auth-123", email="Ana@Example.com", name="Ana")


class CountingFetcher:
    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document
        self.calls = 0

    def __call__(self) -> dict[str, Any]:
        self.calls += 1
        return self.document


def verifier_for(fetcher: Any, min_refresh_interval: float = 0) -> TokenVerifier:
    return TokenVerifier(
        get_settings(), JwksCache(fetcher, min_refresh_interval=min_refresh_interval)
    )


def test_valid_token_yields_normalised_claims(keys: Keys) -> None:
    claims = verifier_for(CountingFetcher({"keys": [keys.jwk]})).verify(make_token(keys, IDENTITY))
    assert claims.subject == "auth-123"
    assert claims.email == "ana@example.com"
    assert claims.email_verified is True
    assert claims.name == "Ana"


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"expires_in": timedelta(minutes=-5)}, "token_expired"),
        ({"issuer": "https://evil.example"}, "invalid_token"),
        ({"audience": "https://other.example"}, "invalid_token"),
        ({"private_key": Ed25519PrivateKey.generate()}, "invalid_token"),
    ],
)
def test_rejects_invalid_tokens(keys: Keys, kwargs: dict[str, Any], code: str) -> None:
    verifier = verifier_for(CountingFetcher({"keys": [keys.jwk]}))
    with pytest.raises(UnauthorizedError) as exc:
        verifier.verify(make_token(keys, IDENTITY, **kwargs))
    assert exc.value.code == code


def test_rejects_unsigned_and_hs256_tokens(keys: Keys) -> None:
    verifier = verifier_for(CountingFetcher({"keys": [keys.jwk]}))
    payload = {"sub": "x", "email": "x@example.com", "iss": ISSUER, "aud": AUDIENCE}
    for token in (
        jwt.encode(payload, "", algorithm="none", headers={"kid": KID}),
        jwt.encode(payload, "a" * 32, algorithm="HS256", headers={"kid": KID}),
    ):
        with pytest.raises(UnauthorizedError):
            verifier.verify(token)


def test_rejects_garbage_and_missing_email(keys: Keys) -> None:
    verifier = verifier_for(CountingFetcher({"keys": [keys.jwk]}))
    with pytest.raises(UnauthorizedError):
        verifier.verify("not-a-jwt")
    with pytest.raises(UnauthorizedError):
        verifier.verify(make_token(keys, Identity(sub="s", email="")))


def test_unknown_kid_triggers_refetch_for_key_rotation(keys: Keys) -> None:
    new_key = Ed25519PrivateKey.generate()
    new_jwk = jwt.algorithms.OKPAlgorithm.to_jwk(new_key.public_key(), as_dict=True)
    new_jwk.update({"kid": "rotated", "alg": "EdDSA"})
    fetcher = CountingFetcher({"keys": [keys.jwk]})
    verifier = verifier_for(fetcher)

    verifier.verify(make_token(keys, IDENTITY))
    assert fetcher.calls == 1
    verifier.verify(make_token(keys, IDENTITY))
    assert fetcher.calls == 1  # cached

    fetcher.document = {"keys": [keys.jwk, new_jwk]}
    verifier.verify(make_token(keys, IDENTITY, kid="rotated", private_key=new_key))
    assert fetcher.calls == 2


def test_unknown_kid_refetch_is_rate_limited(keys: Keys) -> None:
    fetcher = CountingFetcher({"keys": [keys.jwk]})
    verifier = verifier_for(fetcher, min_refresh_interval=3600)
    verifier.verify(make_token(keys, IDENTITY))
    for _ in range(5):
        with pytest.raises(UnauthorizedError):
            verifier.verify(make_token(keys, IDENTITY, kid="forged"))
    assert fetcher.calls == 1


def test_jwks_outage_is_reported_as_unavailable(keys: Keys) -> None:
    def failing() -> dict[str, Any]:
        raise httpx2.ConnectError("down")

    with pytest.raises(ServiceUnavailableError):
        verifier_for(failing).verify(make_token(keys, IDENTITY))
