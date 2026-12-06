from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from project_manager import oauth


def _verifier(monkeypatch, *, subject="auth0|user-123"):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    class FakeJWKClient:
        def __init__(self, *_args, **_kwargs):
            pass

        def get_signing_key_from_jwt(self, _token):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(oauth, "PyJWKClient", FakeJWKClient)
    config = oauth.Auth0Config(
        issuer="https://tenant.example.auth0.com/",
        audience="https://mcp.example.com/mcp",
        allowed_subject=subject,
        allowed_client_id="chatgpt-client-id",
        jwks_url="https://tenant.example.auth0.com/.well-known/jwks.json",
    )
    return oauth.Auth0JWTVerifier(config), private_key, config


def _token(private_key, config, **overrides):
    claims = {
        "iss": config.issuer,
        "aud": config.audience,
        "sub": config.allowed_subject,
        "azp": "chatgpt-client-id",
        "scope": oauth.REQUIRED_SCOPE,
        "iat": int(time.time()) - 60,
        "exp": 1_900_003_600,
    }
    claims.update(overrides)
    return jwt.encode(claims, private_key, algorithm="RS256")


def test_auth0_verifier_accepts_correct_scoped_access_token(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config)

    result = asyncio.run(verifier.verify_token(token))

    assert result is not None
    assert result.subject == config.allowed_subject
    assert result.client_id == "chatgpt-client-id"
    assert result.resource == config.audience
    assert oauth.REQUIRED_SCOPE in result.scopes


def test_auth0_verifier_rejects_another_subject(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config, sub="auth0|somebody-else")

    assert asyncio.run(verifier.verify_token(token)) is None


def test_auth0_verifier_rejects_another_oauth_client(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config, azp="untrusted-client-id")

    assert asyncio.run(verifier.verify_token(token)) is None


def test_auth0_verifier_rejects_wrong_audience(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config, aud="https://other.example.com")

    assert asyncio.run(verifier.verify_token(token)) is None


def test_auth0_verifier_rejects_missing_scope(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config, scope="openid profile")

    assert asyncio.run(verifier.verify_token(token)) is None


def test_auth0_verifier_rejects_expired_token(monkeypatch):
    verifier, private_key, config = _verifier(monkeypatch)
    token = _token(private_key, config, exp=1_700_000_000)

    assert asyncio.run(verifier.verify_token(token)) is None


def test_auth0_config_requires_all_oauth_settings(monkeypatch):
    monkeypatch.setenv("PM_OIDC_ISSUER", "https://tenant.example.auth0.com/")
    monkeypatch.delenv("PM_MCP_RESOURCE_URL", raising=False)
    monkeypatch.delenv("PM_OIDC_ALLOWED_SUBJECT", raising=False)
    monkeypatch.delenv("PM_OIDC_ALLOWED_CLIENT_ID", raising=False)
    monkeypatch.delenv("PM_OIDC_JWKS_URL", raising=False)

    try:
        oauth.load_auth0_config()
    except RuntimeError as exc:
        assert "PM_MCP_RESOURCE_URL" in str(exc)
    else:
        raise AssertionError("partial OAuth configuration must fail closed")
