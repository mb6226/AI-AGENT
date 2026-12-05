from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
import uuid

import httpx
import uvicorn


def _tool_payload(result):
    if result.isError:
        raise AssertionError(f"MCP tool returned error: {result.content!r}")
    if getattr(result, "structuredContent", None):
        payload = result.structuredContent
        # Some SDK response adapters wrap the declared object in a result key.
        while isinstance(payload, dict) and "project" not in payload and "result" in payload:
            payload = payload["result"]
        return payload
    for item in result.content:
        if getattr(item, "type", None) == "text":
            try:
                return json.loads(item.text)
            except (TypeError, ValueError):
                continue
    raise AssertionError(f"MCP tool returned no structured payload: {result.content!r}")


def test_streamable_http_mcp_initializes_discovers_and_invokes_postgres_tools(
    provision_test_identities, monkeypatch
):
    """A real SDK client initializes, discovers tools, writes and reads PostgreSQL."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    token = "test-mcp-bearer-" + uuid.uuid4().hex + "-secure"
    monkeypatch.setenv("PM_MCP_BEARER_TOKEN", token)

    # Import only after the autouse fixture has provisioned per-user DB DSNs.
    from project_manager import mcp_server

    app = mcp_server.create_app()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=port, log_level="critical", lifespan="on"
    ))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "Streamable HTTP MCP server did not start"

    endpoint = f"http://127.0.0.1:{port}/mcp/"
    try:
        unauthenticated = httpx.get(endpoint, timeout=3, follow_redirects=False)
        assert unauthenticated.status_code == 401
        assert httpx.get(f"http://127.0.0.1:{port}/health/live", timeout=3).status_code == 200
        assert httpx.get(f"http://127.0.0.1:{port}/health/ready", timeout=3).status_code == 200

        async def exercise_protocol():
            async with httpx.AsyncClient(
                headers={"Authorization": f"Bearer {token}"},
                timeout=httpx.Timeout(30.0, read=300.0),
            ) as http_client:
                async with streamable_http_client(
                    endpoint, http_client=http_client
                ) as (read_stream, write_stream, _session_id):
                    async with ClientSession(read_stream, write_stream) as client:
                        initialized = await client.initialize()
                        assert initialized.serverInfo.name == "ai-project-manager"

                        discovered = await client.list_tools()
                        names = {tool.name for tool in discovered.tools}
                        assert {"create_project", "update_project", "get_project_memory",
                                "get_project_overview", "get_project_recovery", "create_objective", "create_session",
                                "create_task", "create_decision", "recover_session"} <= names

                        slug = "mcp-" + uuid.uuid4().hex[:12]
                        created_result = await client.call_tool(
                            "create_project",
                            arguments={
                                "name": "MCP protocol integration",
                                "slug": slug,
                                "description": "Created by a real Streamable HTTP MCP client",
                                "idempotency_key": "mcp-create-" + uuid.uuid4().hex,
                            },
                        )
                        created = _tool_payload(created_result)
                        project_id = created["project_id"]

                        memory_result = await client.call_tool(
                            "get_project_memory", arguments={"project_id": project_id}
                        )
                        memory = _tool_payload(memory_result)
                        assert "project" in memory, f"Unexpected memory payload: {memory!r}"
                        assert str(memory["project"]["id"]) == project_id
                        assert len(memory["events"]) == 1
                        assert memory["events"][0]["event_type"] == "PROJECT_CREATED"

                        objective_result = await client.call_tool(
                            "create_objective",
                            arguments={
                                "project_id": project_id,
                                "title": "Deliver MCP vertical slice",
                                "description": "Persist and retrieve project objectives",
                                "expected_sequence": 1,
                                "idempotency_key": "mcp-objective-" + uuid.uuid4().hex,
                            },
                        )
                        objective = _tool_payload(objective_result)
                        assert objective["version"] == 1

                        update_result = await client.call_tool(
                            "update_project",
                            arguments={
                                "project_id": project_id,
                                "expected_version": 1,
                                "name": "MCP protocol integration updated",
                                "description": "Updated through MCP with event history",
                                "idempotency_key": "mcp-update-" + uuid.uuid4().hex,
                            },
                        )
                        updated = _tool_payload(update_result)
                        assert updated["version"] == 2

                        overview_result = await client.call_tool(
                            "get_project_overview", arguments={"project_id": project_id}
                        )
                        overview = _tool_payload(overview_result)
                        assert len(overview["objectives"]) == 1
                        assert len(overview["events"]) == 3
                        assert overview["project"]["name"] == "MCP protocol integration updated"

                        session_result = await client.call_tool(
                            "create_session",
                            arguments={
                                "project_id": project_id,
                                "expected_sequence": 3,
                                "idempotency_key": "mcp-session-" + uuid.uuid4().hex,
                            },
                        )
                        session = _tool_payload(session_result)
                        recovery_result = await client.call_tool(
                            "recover_session",
                            arguments={
                                "project_id": project_id,
                                "session_id": session["session_id"],
                            },
                        )
                        recovered = _tool_payload(recovery_result)
                        assert recovered["snapshot_id"] == session["snapshot_id"]
                        assert recovered["state_json"]["memory_sequence"] == 3
                        return project_id

        project_id = asyncio.run(exercise_protocol())
        # Independent service-layer read proves the MCP invocation persisted
        # through the existing PostgreSQL-backed backend, not an in-memory stub.
        persisted = mcp_server.service.get_project_memory(uuid.UUID(project_id))
        assert persisted is not None
        assert persisted["project"]["slug"].startswith("mcp-")
        assert persisted["project"]["name"] == "MCP protocol integration updated"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        assert not thread.is_alive(), "MCP HTTP server failed to shut down cleanly"
