import os

from mcp.server.fastmcp import FastMCP

from .service import ProjectManagerService

service = ProjectManagerService()
mcp = FastMCP("ai-project-manager")


@mcp.tool()
def create_project(name: str, slug: str, description: str = "", idempotency_key: str = "") -> dict:
    """Create a project owned by the authenticated database identity."""
    return service.create_project(name, slug, description, idempotency_key or None)


@mcp.tool()
def get_project_memory(project_id: str) -> dict | None:
    """Read the authorized project's current projection and immutable event history."""
    return service.get_project_memory(__import__("uuid").UUID(project_id))


@mcp.tool()
def create_session(project_id: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Create a session and immutable recovery snapshot."""
    return service.create_session(__import__("uuid").UUID(project_id),
                                  expected_sequence=expected_sequence,
                                  idempotency_key=idempotency_key)


@mcp.tool()
def create_task(project_id: str, title: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Persist a task and its creation event."""
    return service.create_task(__import__("uuid").UUID(project_id), title,
                               expected_sequence=expected_sequence,
                               idempotency_key=idempotency_key)


@mcp.tool()
def create_decision(project_id: str, title: str, rationale: str,
                    expected_sequence: int, idempotency_key: str) -> dict:
    """Persist a proposed decision and its event."""
    return service.create_decision(__import__("uuid").UUID(project_id), title, rationale,
                                   expected_sequence=expected_sequence,
                                   idempotency_key=idempotency_key)


@mcp.tool()
def register_evidence(project_id: str, evidence_type: str, description: str, uri: str | None,
                      expected_sequence: int, idempotency_key: str) -> dict:
    """Register unverified evidence. Registration never implies verification."""
    return service.register_evidence(__import__("uuid").UUID(project_id), evidence_type,
                                     description, uri, expected_sequence=expected_sequence,
                                     idempotency_key=idempotency_key)


@mcp.tool()
def verify_evidence(project_id: str, evidence_id: str, expected_sequence: int,
                    method: str, idempotency_key: str) -> dict:
    """Verify evidence through the separate verifier database identity."""
    return service.verify_evidence(__import__("uuid").UUID(project_id),
                                   __import__("uuid").UUID(evidence_id),
                                   expected_sequence=expected_sequence, method=method,
                                   idempotency_key=idempotency_key)


@mcp.tool()
def start_task(project_id: str, task_id: str, expected_sequence: int, idempotency_key: str) -> dict:
    """Start a READY task using an explicit IN_PROGRESS transition."""
    return service.start_task(__import__("uuid").UUID(project_id),
                              __import__("uuid").UUID(task_id),
                              expected_sequence=expected_sequence,
                              idempotency_key=idempotency_key)


@mcp.tool()
def complete_task(project_id: str, task_id: str, evidence_id: str,
                  expected_sequence: int, idempotency_key: str) -> dict:
    """Complete a task only when verified completion-proof evidence is linked."""
    return service.complete_task(__import__("uuid").UUID(project_id),
                                 __import__("uuid").UUID(task_id),
                                 __import__("uuid").UUID(evidence_id),
                                 expected_sequence=expected_sequence,
                                 idempotency_key=idempotency_key)


if __name__ == "__main__":
    mcp.run()
