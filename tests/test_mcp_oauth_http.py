from __future__ import annotations

import asyncio

import httpx
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl


RESOURCE_URL = "https://mcp.example.com/mcp"
ISSUER_URL = "https://tenant.example.auth0.com/"
REQUIRED_SCOPE = "project_manager:access"


class RejectAllTokens(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        return None


def test_oauth_http_publishes_protected_resource_metadata_and_bearer_challenge():
    """Exercise the SDK's real HTTP resource-server discovery and auth boundary."""
    server = FastMCP(
        "oauth-http-acceptance",
        token_verifier=RejectAllTokens(),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(ISSUER_URL),
            resource_server_url=AnyHttpUrl(RESOURCE_URL),
            required_scopes=[REQUIRED_SCOPE],
            validate_token_resource=True,
        ),
    )
    app = server.streamable_http_app()

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://mcp.example.com",
        ) as client:
            metadata_response = await client.get(
                "/.well-known/oauth-protected-resource/mcp"
            )
            assert metadata_response.status_code == 200
            metadata = metadata_response.json()
            assert metadata["resource"] == RESOURCE_URL
            assert metadata["authorization_servers"] == [ISSUER_URL]
            assert REQUIRED_SCOPE in metadata["scopes_supported"]
            assert "header" in metadata["bearer_methods_supported"]

            unauthenticated = await client.get("/mcp")
            assert unauthenticated.status_code == 401
            challenge = unauthenticated.headers.get("www-authenticate", "")
            assert challenge.lower().startswith("bearer ")
            # The SDK quotes auth-param values; assert semantics, not formatting.
            assert "resource_metadata=" in challenge
            assert (
                "https://mcp.example.com/.well-known/oauth-protected-resource/mcp"
                in challenge
            )

            rejected = await client.get(
                "/mcp", headers={"Authorization": "Bearer deliberately-invalid"}
            )
            assert rejected.status_code == 401

    asyncio.run(exercise())


def test_create_app_wires_oauth_and_keeps_health_checks_public(monkeypatch):
    """Exercise the project's create_app() OAuth branch, not only FastMCP alone."""
    from project_manager import mcp_server
    from project_manager.oauth import Auth0Config

    config = Auth0Config(
        issuer=ISSUER_URL,
        audience=RESOURCE_URL,
        allowed_subject="auth0|integration-user",
        allowed_client_id="chatgpt-client-id",
        jwks_url=ISSUER_URL + ".well-known/jwks.json",
    )
    oauth_server = FastMCP(
        "ai-project-manager",
        token_verifier=RejectAllTokens(),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(config.issuer),
            resource_server_url=AnyHttpUrl(config.audience),
            required_scopes=[REQUIRED_SCOPE],
            validate_token_resource=True,
        ),
    )
    monkeypatch.setattr(mcp_server, "oauth_config", config)
    monkeypatch.setattr(mcp_server, "mcp", oauth_server)
    monkeypatch.setattr(mcp_server.service, "check_database", lambda: None)

    app = mcp_server.create_app()

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://mcp.example.com",
        ) as client:
            live = await client.get("/health/live")
            assert live.status_code == 200
            assert live.json() == {"status": "live"}

            ready = await client.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json() == {
                "status": "ready",
                "database": "reachable",
            }

            metadata = await client.get(
                "/.well-known/oauth-protected-resource/mcp"
            )
            assert metadata.status_code == 200
            assert metadata.json()["resource"] == RESOURCE_URL

            unauthenticated = await client.get("/mcp")
            assert unauthenticated.status_code == 401
            challenge = unauthenticated.headers.get("www-authenticate", "")
            assert challenge.lower().startswith("bearer ")
            assert "resource_metadata=" in challenge
            assert (
                "https://mcp.example.com/.well-known/oauth-protected-resource/mcp"
                in challenge
            )

            rejected = await client.get(
                "/mcp", headers={"Authorization": "Bearer deliberately-invalid"}
            )
            assert rejected.status_code == 401

    asyncio.run(exercise())
