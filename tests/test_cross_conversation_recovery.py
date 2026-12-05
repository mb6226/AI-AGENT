from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import uuid

import httpx
import pytest


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(token: str, runtime_dsn: str, verifier_dsn: str):
    port = _free_port()
    env = os.environ.copy()
    env.update({
        "PM_MCP_HOST": "127.0.0.1",
        "PM_MCP_PORT": str(port),
        "PM_MCP_BEARER_TOKEN": token,
        "PM_RUNTIME_DSN": runtime_dsn,
        "PM_VERIFIER_DSN": verifier_dsn,
        "LOG_LEVEL": "WARNING",
    })
    process = subprocess.Popen(
        [sys.executable, "-m", "project_manager.mcp_server"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    endpoint = f"http://127.0.0.1:{port}/mcp/"
    ready_url = f"http://127.0.0.1:{port}/health/ready"
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"MCP server exited during startup: {process.returncode}")
        try:
            response = httpx.get(ready_url, timeout=1)
            if response.status_code == 200:
                return process, endpoint
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    process.terminate()
    process.wait(timeout=10)
    raise AssertionError("MCP server did not become ready")


def _stop_server(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    assert process.returncode is not None


async def _call(endpoint: str, token: str, tool: str, arguments: dict):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx.Timeout(30.0, read=300.0),
    ) as http_client:
        async with streamable_http_client(endpoint, http_client=http_client) as (
            read_stream, write_stream, _session_id
        ):
            async with ClientSession(read_stream, write_stream) as client:
                await client.initialize()
                result = await client.call_tool(tool, arguments=arguments)
                if result.isError:
                    raise AssertionError(f"{tool} failed: {result.content!r}")
                if getattr(result, "structuredContent", None) is not None:
                    payload = result.structuredContent
                    while isinstance(payload, dict) and "result" in payload and "project" not in payload:
                        payload = payload["result"]
                    return payload
                for item in result.content:
                    if getattr(item, "type", None) == "text":
                        try:
                            return json.loads(item.text)
                        except (TypeError, ValueError):
                            continue
                raise AssertionError(f"{tool} returned no structured result: {result.content!r}")


def test_conversation_a_to_b_recovers_database_history_in_fresh_server_process(
    provision_test_identities,
):
    """Conversation B has a new MCP process and reconstructs all context from PostgreSQL."""
    runtime_dsn = os.environ["PM_RUNTIME_DSN"]
    verifier_dsn = os.environ["PM_VERIFIER_DSN"]
    token_a = "conversation-a-" + uuid.uuid4().hex + "-secure-token"
    process_a, endpoint_a = _start_server(token_a, runtime_dsn, verifier_dsn)
    project_id = None
    session_id = None
    try:
        created = asyncio.run(_call(endpoint_a, token_a, "create_project", {
            "name": "Cross-conversation acceptance",
            "slug": "cross-" + uuid.uuid4().hex[:12],
            "description": "Persisted in PostgreSQL by Conversation A",
            "idempotency_key": "cross-create-" + uuid.uuid4().hex,
        }))
        project_id = created["project_id"]

        objective = asyncio.run(_call(endpoint_a, token_a, "create_objective", {
            "project_id": project_id,
            "title": "Preserve complete project continuity",
            "description": "Recover all records in a fresh conversation",
            "expected_sequence": 1,
            "idempotency_key": "cross-objective-" + uuid.uuid4().hex,
        }))
        task = asyncio.run(_call(endpoint_a, token_a, "create_task", {
            "project_id": project_id,
            "title": "Validate independent-session recovery",
            "expected_sequence": 2,
            "idempotency_key": "cross-task-" + uuid.uuid4().hex,
        }))
        decision = asyncio.run(_call(endpoint_a, token_a, "create_decision", {
            "project_id": project_id,
            "title": "PostgreSQL is the source of truth",
            "rationale": "Conversation state must survive process and session boundaries",
            "expected_sequence": 3,
            "idempotency_key": "cross-decision-" + uuid.uuid4().hex,
        }))
        evidence = asyncio.run(_call(endpoint_a, token_a, "register_evidence", {
            "project_id": project_id,
            "evidence_type": "REFERENCE",
            "description": "Conversation A acceptance evidence record",
            "uri": None,
            "expected_sequence": 4,
            "idempotency_key": "cross-evidence-" + uuid.uuid4().hex,
        }))
        session = asyncio.run(_call(endpoint_a, token_a, "create_session", {
            "project_id": project_id,
            "expected_sequence": 5,
            "idempotency_key": "cross-session-a-" + uuid.uuid4().hex,
        }))
        session_id = session["session_id"]
    finally:
        _stop_server(process_a)

    # Conversation B starts a brand-new OS process and MCP client session.
    token_b = "conversation-b-" + uuid.uuid4().hex + "-secure-token"
    process_b, endpoint_b = _start_server(token_b, runtime_dsn, verifier_dsn)
    try:
        recovery = asyncio.run(_call(endpoint_b, token_b, "get_project_recovery", {
            "project_id": project_id,
        }))
        assert recovery["project"]["id"] == project_id
        assert recovery["project"]["name"] == "Cross-conversation acceptance"
        assert recovery["objectives"][0]["id"] == objective["objective_id"]
        assert recovery["tasks"][0]["id"] == task["task_id"]
        assert recovery["tasks"][0]["status"] == "READY"
        assert recovery["decisions"][0]["id"] == decision["decision_id"]
        assert recovery["decisions"][0]["rationale"].startswith("Conversation state")
        assert recovery["evidence"][0]["id"] == evidence["evidence_id"]
        assert recovery["evidence"][0]["verification_status"] == "UNVERIFIED"
        assert len(recovery["events"]) == 6
        assert recovery["recovery"]["history"]["complete_event_history_included"] is True
        assert recovery["recovery"]["history"]["integrity"]["valid"] is True
        assert recovery["recovery"]["history"]["integrity"]["hash_chain_links_valid"] is True
        assert recovery["recovery"]["history"]["latest_project_sequence"] == 6
        assert recovery["recovery"]["latest_session"]["session_id"] == session_id
        assert recovery["recovery"]["latest_session_snapshot_valid"] is True
        assert "full immutable event history" in recovery["continuation_summary"]
        assert recovery["recovery"]["risk_register"]["supported"] is False
        assert recovery["recovery"]["project_status"] == "NOT_TRACKED_BY_CURRENT_SCHEMA"

        snapshot = asyncio.run(_call(endpoint_b, token_b, "recover_session", {
            "project_id": project_id,
            "session_id": session_id,
        }))
        assert snapshot["snapshot_id"] == session["snapshot_id"]
        assert snapshot["state_json"]["memory_sequence"] == 5
        assert snapshot["snapshot_integrity_valid"] is True

        # Create a second session from Conversation B, then recover again.
        second_session = asyncio.run(_call(endpoint_b, token_b, "create_session", {
            "project_id": project_id,
            "expected_sequence": 6,
            "idempotency_key": "cross-session-b-" + uuid.uuid4().hex,
        }))
        refreshed = asyncio.run(_call(endpoint_b, token_b, "get_project_recovery", {
            "project_id": project_id,
        }))
        assert len(refreshed["sessions"]) == 2
        assert refreshed["recovery"]["latest_session"]["session_id"] == second_session["session_id"]
        assert len(refreshed["events"]) == 7
    finally:
        _stop_server(process_b)

    # A separate database identity cannot read or mutate the owner's project.
    outsider_token = "outsider-" + uuid.uuid4().hex + "-secure-token"
    process_out, endpoint_out = _start_server(
        outsider_token, os.environ["PM_OTHER_DSN"], os.environ["PM_OTHER_DSN"]
    )
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        async def reject_outsider():
            async with httpx.AsyncClient(
                headers={"Authorization": f"Bearer {outsider_token}"}, timeout=30
            ) as http_client:
                async with streamable_http_client(endpoint_out, http_client=http_client) as (
                    read_stream, write_stream, _session_id
                ):
                    async with ClientSession(read_stream, write_stream) as client:
                        await client.initialize()
                        read_result = await client.call_tool(
                            "get_project_recovery", arguments={"project_id": project_id}
                        )
                        read_payload = getattr(read_result, "structuredContent", None)
                        if read_payload is None:
                            for item in read_result.content:
                                if getattr(item, "type", None) == "text":
                                    try:
                                        read_payload = json.loads(item.text)
                                    except (TypeError, ValueError):
                                        pass
                        while isinstance(read_payload, dict) and "result" in read_payload:
                            read_payload = read_payload["result"]
                        assert read_result.isError or read_payload is None or (
                            isinstance(read_payload, dict) and read_payload.get("project") is None
                        )
                        write_result = await client.call_tool(
                            "create_task",
                            arguments={
                                "project_id": project_id,
                                "title": "Must not be created",
                                "expected_sequence": 7,
                                "idempotency_key": "outsider-write-" + uuid.uuid4().hex,
                            },
                        )
                        assert write_result.isError

        asyncio.run(reject_outsider())
    finally:
        _stop_server(process_out)
