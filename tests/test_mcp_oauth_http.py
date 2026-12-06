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


def test_create_app_accepts_valid_auth0_token_and_opens_mcp_session(monkeypatch):
    """A valid Auth0 identity must pass the real verifier and initialize MCP over HTTP."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from project_manager import mcp_server
    from project_manager.oauth import Auth0Config, Auth0JWTVerifier

    config = Auth0Config(
        issuer=ISSUER_URL,
        audience=RESOURCE_URL,
        allowed_subject="auth0|integration-user",
        allowed_client_id="chatgpt-client-id",
        jwks_url=ISSUER_URL + ".well-known/jwks.json",
    )
    verifier = Auth0JWTVerifier(config)
    # The verifier's cryptographic/JWKS decoding is covered with real RS256
    # signatures in test_oauth_auth0.py. Here isolate the HTTP-to-verifier
    # integration while retaining the real claim-policy and AccessToken logic.
    verifier._decode = lambda token: {
        "iss": ISSUER_URL,
        "aud": RESOURCE_URL,
        "sub": config.allowed_subject,
        "azp": config.allowed_client_id,
        "scope": REQUIRED_SCOPE,
        "exp": 1_900_003_600,
    }
    oauth_server = FastMCP(
        "ai-project-manager",
        token_verifier=verifier,
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(config.issuer),
            resource_server_url=AnyHttpUrl(config.audience),
            required_scopes=[REQUIRED_SCOPE],
            validate_token_resource=True,
        ),
    )

    @oauth_server.tool()
    def authenticated_identity() -> str:
        """Return a marker proving the authenticated MCP tool call ran."""
        return "authenticated"

    monkeypatch.setattr(mcp_server, "oauth_config", config)
    monkeypatch.setattr(mcp_server, "mcp", oauth_server)

    app = mcp_server.create_app()

    async def exercise():
        async with oauth_server.session_manager.run():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="https://mcp.example.com",
                headers={"Authorization": "Bearer valid-test-access-token"},
            ) as http_client:
                async with streamable_http_client(
                    "https://mcp.example.com/mcp/", http_client=http_client
                ) as (read_stream, write_stream, _session_id):
                    async with ClientSession(read_stream, write_stream) as client:
                        initialized = await client.initialize()
                        assert initialized.serverInfo.name == "ai-project-manager"
    
                        discovered = await client.list_tools()
                        names = {tool.name for tool in discovered.tools}
                        assert "authenticated_identity" in names
    
                        result = await client.call_tool("authenticated_identity", arguments={})
                        assert not result.isError
                        assert any(
                            getattr(item, "text", None) == "authenticated"
                            for item in result.content
                        )

    asyncio.run(exercise())
