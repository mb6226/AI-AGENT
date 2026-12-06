"""Auth0 JWT verification for the MCP resource server.

This module verifies access tokens only. Auth0 remains the authorization server;
the MCP process never issues tokens or accepts ID tokens as API credentials.
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

import jwt
from jwt import PyJWKClient
from mcp.server.auth.provider import AccessToken, TokenVerifier


REQUIRED_SCOPE = "project_manager:access"


@dataclass(frozen=True)
class Auth0Config:
    issuer: str
    audience: str
    allowed_subject: str
    allowed_client_id: str
    jwks_url: str


def load_auth0_config() -> Auth0Config | None:
    """Load complete Auth0 resource-server configuration, or return None.

    Partial configuration is a startup error: it must never silently fall back
    to the legacy static bearer credential.
    """
    issuer = os.environ.get("PM_OIDC_ISSUER", "").strip()
    audience = os.environ.get("PM_MCP_RESOURCE_URL", "").strip()
    subject = os.environ.get("PM_OIDC_ALLOWED_SUBJECT", "").strip()
    client_id = os.environ.get("PM_OIDC_ALLOWED_CLIENT_ID", "").strip()
    jwks_url = os.environ.get("PM_OIDC_JWKS_URL", "").strip()

    if not any((issuer, audience, subject, client_id, jwks_url)):
        return None

    missing = [
        name for name, value in (
            ("PM_OIDC_ISSUER", issuer),
            ("PM_MCP_RESOURCE_URL", audience),
            ("PM_OIDC_ALLOWED_SUBJECT", subject),
            ("PM_OIDC_ALLOWED_CLIENT_ID", client_id),
        ) if not value
    ]
    if missing:
        raise RuntimeError(
            "Incomplete OAuth configuration; missing " + ", ".join(missing)
        )

    issuer_parts = urlsplit(issuer)
    audience_parts = urlsplit(audience)
    if issuer_parts.scheme != "https" or not issuer_parts.netloc:
        raise RuntimeError("PM_OIDC_ISSUER must be an absolute HTTPS issuer URL")
    if audience_parts.scheme != "https" or not audience_parts.netloc:
        raise RuntimeError("PM_MCP_RESOURCE_URL must be an absolute HTTPS MCP resource URL")
    if audience_parts.query or audience_parts.fragment:
        raise RuntimeError("PM_MCP_RESOURCE_URL must not contain a query or fragment")

    if not jwks_url:
        jwks_url = issuer.rstrip("/") + "/.well-known/jwks.json"
    jwks_parts = urlsplit(jwks_url)
    if jwks_parts.scheme != "https" or not jwks_parts.netloc:
        raise RuntimeError("PM_OIDC_JWKS_URL must be an absolute HTTPS URL")

    return Auth0Config(
        issuer=issuer,
        audience=audience,
        allowed_subject=subject,
        allowed_client_id=client_id,
        jwks_url=jwks_url,
    )


class Auth0JWTVerifier(TokenVerifier):
    """Verify Auth0 RS256 access tokens for one explicitly provisioned DB actor.

    The single-subject allowlist is deliberate: this repository's current MCP
    service instance uses one actor-bound PostgreSQL LOGIN. Accepting multiple
    Auth0 subjects against that one connection would break the database's
    session_user identity boundary.
    """

    def __init__(self, config: Auth0Config) -> None:
        self.config = config
        self._jwks = PyJWKClient(config.jwks_url, cache_jwk_set=True)

    def _decode(self, token: str) -> dict:
        signing_key = self._jwks.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=self.config.audience,
            issuer=self.config.issuer,
            leeway=30,
            options={"require": ["exp", "iss", "sub", "aud"]},
        )

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = await asyncio.to_thread(self._decode, token)
            subject = claims.get("sub")
            if not isinstance(subject, str) or subject != self.config.allowed_subject:
                return None

            client_id = claims.get("azp") or claims.get("client_id")
            if not isinstance(client_id, str) or client_id != self.config.allowed_client_id:
                return None

            raw_scope = claims.get("scope", "")
            if isinstance(raw_scope, str):
                scopes = raw_scope.split()
            elif isinstance(raw_scope, list) and all(isinstance(item, str) for item in raw_scope):
                scopes = raw_scope
            else:
                return None

            if REQUIRED_SCOPE not in scopes:
                return None

            expires_at = claims.get("exp")
            if not isinstance(expires_at, (int, float)):
                return None

            return AccessToken(
                token=token,
                client_id=client_id,
                scopes=scopes,
                expires_at=int(expires_at),
                resource=self.config.audience,
                subject=subject,
                claims={"iss": claims["iss"], "aud": claims["aud"]},
            )
        except (jwt.PyJWTError, KeyError, TypeError, ValueError):
            return None
        except Exception:
            # JWKS/network failures are fail-closed; do not leak provider details.
            return None
