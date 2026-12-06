"""Integrated MCP server for the AI Project Manager.

The HTTP endpoint supports either Auth0 OAuth resource-server mode for one
explicitly allowlisted subject or the legacy deployment-scoped bearer credential.
Each process uses one actor-bound PostgreSQL LOGIN; do not share its database
DSN across end users. Multi-user operation requires a separate per-subject
database identity/connection router and is not implemented here.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from .oauth import Auth0JWTVerifier, REQUIRED_SCOPE, load_auth0_config

from .service import ProjectManagerService

logger = logging.getLogger("ai_project_manager.mcp")


def _secret_setting(name: str) -> str:
    file_path = os.environ.get(f"{name}_FILE")
    value = Path(file_path).read_text(encoding="utf-8").strip() if file_path else os.environ.get(name, "")
    return value


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


service = ProjectManagerService()
oauth_config = load_auth0_config()
AUTH_META = (
    {"securitySchemes": [{"type": "oauth2", "scopes": [REQUIRED_SCOPE]}]}
    if oauth_config is not None
    else None
)
if oauth_config is None:
    mcp = FastMCP("ai-project-manager")
else:
    mcp = FastMCP(
        "ai-project-manager",
        token_verifier=Auth0JWTVerifier(oauth_config),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(oauth_config.issuer),
            resource_server_url=AnyHttpUrl(oauth_config.audience),
            required_scopes=[REQUIRED_SCOPE],
            validate_token_resource=True,
        ),
    )


def _invoke(tool_name: str, operation: Callable[[], Any]) -> Any:
    """Consistent audit logging and error propagation for MCP tool calls."""
    try:
        result = operation()
    except (ValueError, LookupError, PermissionError) as exc:
        logger.warning("mcp_tool_rejected tool=%s error_type=%s",
                       tool_name, type(exc).__name__)
        raise
    except Exception:
        logger.exception("mcp_tool_failed tool=%s", tool_name)
        raise RuntimeError("Internal project manager error; consult server logs") from None
    logger.info("mcp_tool_succeeded tool=%s", tool_name)
    return result


@mcp.tool(meta=AUTH_META)
def create_project(name: str, slug: str, description: str = "",
                   idempotency_key: str = "", tenant_id: str = "") -> dict:
    """Create a project for an active tenant membership; tenant_id is a validated selector."""
    selected_tenant = uuid.UUID(tenant_id) if tenant_id else None
    return _invoke("create_project", lambda: service.create_project(
        name, slug, description, idempotency_key or None,
        tenant_id=selected_tenant
    ))


@mcp.tool(meta=AUTH_META)
def update_project(project_id: str, expected_version: int, name: str,
                   description: str, idempotency_key: str) -> dict:
    """Update project metadata with an immutable event and optimistic version check."""
    return _invoke("update_project", lambda: service.update_project(
        uuid.UUID(project_id), expected_version=expected_version, name=name,
        description=description, idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def get_project_overview(project_id: str) -> dict | None:
    """Retrieve authorized project, objectives, tasks, decisions, sessions, evidence and history."""
    return _invoke("get_project_overview", lambda: service.get_project_overview(
        uuid.UUID(project_id)
    ))


@mcp.tool(meta=AUTH_META)
def get_project_recovery(project_id: str) -> dict | None:
    """Recover full project state, event history and latest validated session snapshot."""
    return _invoke("get_project_recovery", lambda: service.get_project_recovery(
        uuid.UUID(project_id)
    ))


@mcp.tool(meta=AUTH_META)
def create_objective(project_id: str, title: str, description: str,
                     expected_sequence: int, idempotency_key: str) -> dict:
    """Create an OPEN project objective with an immutable event."""
    return _invoke("create_objective", lambda: service.create_objective(
        uuid.UUID(project_id), title, description, expected_sequence=expected_sequence,
        idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def get_project_memory(project_id: str) -> dict | None:
    """Read the authorized project's current projection and immutable event history."""
    return _invoke("get_project_memory", lambda: service.get_project_memory(uuid.UUID(project_id)))


@mcp.tool(meta=AUTH_META)
def create_session(project_id: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Create a session and immutable recovery snapshot."""
    return _invoke("create_session", lambda: service.create_session(
        uuid.UUID(project_id), expected_sequence=expected_sequence,
        idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def recover_session(project_id: str, session_id: str) -> dict | None:
    """Recover a session from its immutable PostgreSQL snapshot."""
    return _invoke("recover_session", lambda: service.recover_session(
        uuid.UUID(project_id), uuid.UUID(session_id)
    ))


@mcp.tool(meta=AUTH_META)
def create_task(project_id: str, title: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Persist a task and its creation event."""
    return _invoke("create_task", lambda: service.create_task(
        uuid.UUID(project_id), title, expected_sequence=expected_sequence,
        idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def create_decision(project_id: str, title: str, rationale: str,
                    expected_sequence: int, idempotency_key: str) -> dict:
    """Persist a proposed decision and its event."""
    return _invoke("create_decision", lambda: service.create_decision(
        uuid.UUID(project_id), title, rationale, expected_sequence=expected_sequence,
        idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def register_evidence(project_id: str, evidence_type: str, description: str, uri: str | None,
                      expected_sequence: int, idempotency_key: str) -> dict:
    """Register unverified evidence. Registration never implies verification."""
    return _invoke("register_evidence", lambda: service.register_evidence(
        uuid.UUID(project_id), evidence_type, description, uri,
        expected_sequence=expected_sequence, idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def verify_evidence(project_id: str, evidence_id: str, expected_sequence: int,
                    method: str, idempotency_key: str) -> dict:
    """Verify evidence through the separate verifier database identity."""
    return _invoke("verify_evidence", lambda: service.verify_evidence(
        uuid.UUID(project_id), uuid.UUID(evidence_id), expected_sequence=expected_sequence,
        method=method, idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def start_task(project_id: str, task_id: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Start a READY task using an explicit IN_PROGRESS transition."""
    return _invoke("start_task", lambda: service.start_task(
        uuid.UUID(project_id), uuid.UUID(task_id), expected_sequence=expected_sequence,
        idempotency_key=idempotency_key
    ))


@mcp.tool(meta=AUTH_META)
def complete_task(project_id: str, task_id: str, evidence_id: str,
                  expected_sequence: int, idempotency_key: str) -> dict:
    """Complete a task only when verified completion-proof evidence is linked."""
    return _invoke("complete_task", lambda: service.complete_task(
        uuid.UUID(project_id), uuid.UUID(task_id), uuid.UUID(evidence_id),
        expected_sequence=expected_sequence, idempotency_key=idempotency_key
    ))



class HealthCheckMiddleware:
    """Keep unauthenticated liveness/readiness probes available in OAuth mode."""

    def __init__(self, app: Any):
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] == "http" and scope.get("method") == "GET":
            path = scope.get("path", "")
            if path == "/health/live":
                body = b'{"status":"live"}'
                status = 200
            elif path == "/health/ready":
                try:
                    service.check_database()
                    status, body = 200, b'{"status":"ready","database":"reachable"}'
                except Exception:
                    logger.exception("readiness_check_failed")
                    status, body = 503, b'{"status":"not_ready","database":"unreachable"}'
            else:
                await self.app(scope, receive, send)
                return
            await send({
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


class BearerTokenMiddleware:
    """Small ASGI auth boundary; compare tokens in constant time."""

    def __init__(self, app: Any, token: str):
        self.app = app
        self._token = token.encode("utf-8")

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if scope.get("method") == "GET" and path == "/health/live":
            body = b'{"status":"live"}'
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode("ascii")),
                                    (b"cache-control", b"no-store")]})
            await send({"type": "http.response.body", "body": body})
            return
        if scope.get("method") == "GET" and path == "/health/ready":
            try:
                service.check_database()
                status, body = 200, b'{"status":"ready","database":"reachable"}'
            except Exception:
                logger.exception("readiness_check_failed")
                status, body = 503, b'{"status":"not_ready","database":"unreachable"}'
            await send({"type": "http.response.start", "status": status,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode("ascii")),
                                    (b"cache-control", b"no-store")]})
            await send({"type": "http.response.body", "body": body})
            return
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, credential = supplied.partition(" ")
        valid = (
            scheme.lower() == "bearer"
            and bool(credential)
            and hmac.compare_digest(credential.encode("utf-8"), self._token)
        )
        if not valid:
            logger.warning("mcp_http_auth_rejected path=%s", scope.get("path", ""))
            body = b'{"error":"unauthorized"}'
            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b'Bearer realm="ai-project-manager"'),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def create_app() -> Any:
    """Build the OAuth-protected or legacy bearer-authenticated MCP application."""
    if oauth_config is not None:
        return HealthCheckMiddleware(mcp.streamable_http_app())
    token = _secret_setting("PM_MCP_BEARER_TOKEN")
    if len(token) < 32:
        raise RuntimeError("PM_MCP_BEARER_TOKEN must be configured with at least 32 characters")
    inner = mcp.streamable_http_app()
    return BearerTokenMiddleware(inner, token)


def main() -> None:
    """Run the integrated server over Streamable HTTP."""
    import uvicorn

    host = os.environ.get("PM_MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("PM_MCP_PORT", "8000"))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    try:
        uvicorn.run(create_app(), host=host, port=port,
                    log_level=os.environ.get("LOG_LEVEL", "info").lower(),
                    log_config=None, timeout_graceful_shutdown=25)
    finally:
        service.close() if hasattr(service, "close") else None


if __name__ == "__main__":
    main()
