from __future__ import annotations

import hashlib
import json
import os
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def _secret_setting(name: str, default: str | None = None) -> str | None:
    file_path = os.environ.get(f"{name}_FILE")
    if file_path:
        with open(file_path, "r", encoding="utf-8") as secret_file:
            value = secret_file.read().strip()
        if not value:
            raise RuntimeError(f"{name}_FILE contains an empty secret")
        return value
    return os.environ.get(name, default)


class ProjectManagerService:
    """Transactional application service.

    Each process/tenant must use a database LOGIN mapped to exactly one
    authenticated application user in pm.database_identities. Never use a
    shared database login to impersonate arbitrary users.
    """

    def __init__(self, runtime_dsn: str | None = None, verifier_dsn: str | None = None):
        self.runtime_dsn = runtime_dsn or _secret_setting("PM_RUNTIME_DSN")
        if not self.runtime_dsn:
            raise RuntimeError("PM_RUNTIME_DSN or PM_RUNTIME_DSN_FILE must be configured")
        self.verifier_dsn = verifier_dsn or _secret_setting("PM_VERIFIER_DSN", self.runtime_dsn)

    @contextmanager
    def _connection(
        self, verifier: bool = False, isolation_level: str = "READ COMMITTED"
    ) -> Iterator[psycopg.Connection]:
        if isolation_level not in {"READ COMMITTED", "REPEATABLE READ"}:
            raise ValueError("unsupported transaction isolation level")
        dsn = self.verifier_dsn if verifier else self.runtime_dsn
        with psycopg.connect(
            dsn, row_factory=dict_row,
            connect_timeout=int(os.environ.get("PM_DB_CONNECT_TIMEOUT", "5")),
        ) as conn:
            conn.execute(f"SET TRANSACTION ISOLATION LEVEL {isolation_level}")
            yield conn

    @staticmethod
    def _hash(payload: dict[str, Any]) -> bytes:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).digest()

    @staticmethod
    def _actor(conn: psycopg.Connection) -> uuid.UUID:
        return conn.execute("SELECT pm.require_runtime_identity() AS actor").fetchone()["actor"]

    @staticmethod
    def _state(conn: psycopg.Connection, table: str, aggregate_id: uuid.UUID) -> dict[str, Any]:
        allowed = {
            "projects": "memory_sequence,last_event_hash,created_at,tenant_id",
            "sessions": "created_at",
            "objectives": "created_at",
            "tasks": "created_at",
            "decisions": "created_at",
            "evidence": "created_at",
        }
        if table not in allowed:
            raise ValueError("unsupported aggregate table")
        excluded = allowed[table].split(",")
        row = conn.execute(
            f"SELECT to_jsonb(x)-%s::text[] AS state FROM pm.{table} x WHERE x.id=%s",
            (excluded, aggregate_id),
        ).fetchone()
        if row is None:
            raise LookupError(f"{table} aggregate not found")
        return row["state"]

    @staticmethod
    def _event(
        conn: psycopg.Connection,
        *,
        project_id: uuid.UUID,
        event_type: str,
        aggregate_type: str,
        aggregate_id: uuid.UUID,
        aggregate_version: int,
        actor_id: uuid.UUID,
        expected_sequence: int,
        after_state: dict[str, Any],
        before_state: dict[str, Any] | None,
        idempotency_key: str,
        correlation_id: uuid.UUID,
        session_id: uuid.UUID | None = None,
        payload_extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = {"expected_project_sequence": expected_sequence}
        if payload_extra:
            payload.update(payload_extra)
        event_id = uuid.uuid4()
        row = conn.execute(
            """
            INSERT INTO pm.memory_events(
                event_id,project_id,event_type,aggregate_type,aggregate_id,
                aggregate_version,event_index,actor_user_id,session_id,payload,
                before_state,after_state,idempotency_key,correlation_id,event_hash
            )
            VALUES(%s,%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING event_id,project_sequence,event_hash
            """,
            (
                event_id, project_id, event_type, aggregate_type, aggregate_id,
                aggregate_version, actor_id, session_id, Jsonb(payload),
                Jsonb(before_state) if before_state is not None else None,
                Jsonb(after_state), idempotency_key, correlation_id, bytes(32),
            ),
        ).fetchone()
        return row

    def _idempotent(
        self,
        conn: psycopg.Connection,
        operation: str,
        key: str,
        request: dict[str, Any],
    ) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT * FROM pm.acquire_idempotency(%s,%s,%s)",
            (operation, key, self._hash(request)),
        ).fetchone()
        if not row["acquired"]:
            return row["replay_response"]
        return None

    @staticmethod
    def _complete(
        conn: psycopg.Connection,
        operation: str,
        key: str,
        project_id: uuid.UUID,
        event_id: uuid.UUID,
        response: dict[str, Any],
    ) -> None:
        conn.execute(
            "SELECT pm.complete_idempotency(%s,%s,%s,%s,%s)",
            (operation, key, project_id, event_id, Jsonb(response)),
        )

    def create_project(
        self, name: str, slug: str, description: str = "",
        idempotency_key: str | None = None, correlation_id: uuid.UUID | None = None,
        tenant_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        key = idempotency_key or str(uuid.uuid4())
        correlation = correlation_id or uuid.uuid4()
        request = {"name": name, "slug": slug, "description": description}
        if tenant_id is not None:
            request["tenant_id"] = str(tenant_id)
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "PROJECT_CREATE", key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            try:
                tenant = conn.execute(
                    "SELECT pm.resolve_actor_tenant(%s) AS tenant_id", (tenant_id,)
                ).fetchone()["tenant_id"]
            except psycopg.errors.InvalidParameterValue as exc:
                raise ValueError(
                    "tenant_id is required when the user belongs to multiple active tenants"
                ) from exc
            except psycopg.errors.InsufficientPrivilege as exc:
                raise PermissionError(
                    "The authenticated user is not an active member of the selected tenant"
                ) from exc
            project_id = uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.projects(id,name,slug,description,owner_user_id,tenant_id)
                   VALUES(%s,%s,%s,%s,%s,%s)""",
                (project_id, name, slug, description, actor, tenant),
            )
            conn.execute("SELECT pm.create_initial_owner_membership(%s)", (project_id,))
            after = self._state(conn, "projects", project_id)
            event = self._event(
                conn, project_id=project_id, event_type="PROJECT_CREATED",
                aggregate_type="PROJECT", aggregate_id=project_id, aggregate_version=1,
                actor_id=actor, expected_sequence=0, after_state=after, before_state=None,
                idempotency_key=f"PROJECT_CREATE:{key}", correlation_id=correlation,
            )
            response = {"project_id": str(project_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "PROJECT_CREATE", key, project_id, event["event_id"], response)
            return response

    def update_project(
        self, project_id: uuid.UUID, *, expected_version: int,
        name: str, description: str, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "expected_version": expected_version,
                   "name": name, "description": description}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "PROJECT_UPDATE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            old = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                               (project_id,)).fetchone()
            if old is None:
                raise LookupError("project not found or not authorized")
            if old["version"] != expected_version:
                raise ValueError("stale project version")
            before = self._state(conn, "projects", project_id)
            conn.execute(
                "UPDATE pm.projects SET name=%s,description=%s,version=version+1 WHERE id=%s",
                (name, description, project_id),
            )
            after = self._state(conn, "projects", project_id)
            event = self._event(
                conn, project_id=project_id, event_type="PROJECT_UPDATED",
                aggregate_type="PROJECT", aggregate_id=project_id,
                aggregate_version=expected_version + 1, actor_id=actor,
                expected_sequence=old["memory_sequence"], after_state=after,
                before_state=before, idempotency_key=f"PROJECT_UPDATE:{idempotency_key}",
                correlation_id=correlation,
            )
            response = {"project_id": str(project_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"],
                        "version": expected_version + 1}
            self._complete(conn, "PROJECT_UPDATE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def create_task(
        self, project_id: uuid.UUID, title: str, *, expected_sequence: int,
        idempotency_key: str, correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "title": title,
                   "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "TASK_CREATE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            task_id = uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.tasks(id,project_id,title,status,version,created_by)
                   VALUES(%s,%s,%s,'READY',1,%s)""",
                (task_id, project_id, title, actor),
            )
            after = self._state(conn, "tasks", task_id)
            event = self._event(
                conn, project_id=project_id, event_type="TASK_CREATED",
                aggregate_type="TASK", aggregate_id=task_id, aggregate_version=1,
                actor_id=actor, expected_sequence=expected_sequence,
                after_state=after, before_state=None,
                idempotency_key=f"TASK_CREATE:{idempotency_key}",
                correlation_id=correlation,
            )
            response = {"task_id": str(task_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "TASK_CREATE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def start_task(
        self, project_id: uuid.UUID, task_id: uuid.UUID, *, expected_sequence: int,
        idempotency_key: str, correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        """Move a READY task to IN_PROGRESS with its own immutable event."""
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "task_id": str(task_id),
                   "expected_sequence": expected_sequence, "target_status": "IN_PROGRESS"}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "TASK_START", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            task = conn.execute(
                "SELECT * FROM pm.tasks WHERE project_id=%s AND id=%s FOR UPDATE",
                (project_id, task_id),
            ).fetchone()
            if task is None:
                raise LookupError("task not found")
            if task["status"] != "READY":
                raise ValueError("only READY tasks can be started")
            before = self._state(conn, "tasks", task_id)
            conn.execute(
                """UPDATE pm.tasks SET status='IN_PROGRESS',version=version+1
                   WHERE project_id=%s AND id=%s""",
                (project_id, task_id),
            )
            after = self._state(conn, "tasks", task_id)
            event = self._event(
                conn, project_id=project_id, event_type="TASK_STATUS_CHANGED",
                aggregate_type="TASK", aggregate_id=task_id,
                aggregate_version=task["version"] + 1, actor_id=actor,
                expected_sequence=expected_sequence, after_state=after,
                before_state=before, idempotency_key=f"TASK_START:{idempotency_key}",
                correlation_id=correlation,
                payload_extra={"from_status": "READY", "to_status": "IN_PROGRESS"},
            )
            response = {"task_id": str(task_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"],
                        "version": task["version"] + 1, "status": "IN_PROGRESS"}
            self._complete(conn, "TASK_START", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def complete_task(
        self, project_id: uuid.UUID, task_id: uuid.UUID, evidence_id: uuid.UUID, *,
        expected_sequence: int, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "task_id": str(task_id),
                   "evidence_id": str(evidence_id), "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "TASK_COMPLETE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            task = conn.execute(
                "SELECT * FROM pm.tasks WHERE project_id=%s AND id=%s FOR UPDATE",
                (project_id, task_id),
            ).fetchone()
            evidence = conn.execute(
                "SELECT * FROM pm.evidence WHERE project_id=%s AND id=%s FOR UPDATE",
                (project_id, evidence_id),
            ).fetchone()
            if task is None or evidence is None:
                raise LookupError("task or evidence not found")
            if evidence["evidence_type"] != "COMPLETION_PROOF" or evidence["verification_status"] != "VERIFIED":
                raise ValueError("verified completion-proof evidence is required")
            before = self._state(conn, "tasks", task_id)
            conn.execute(
                """INSERT INTO pm.task_evidence(project_id,task_id,evidence_id,relationship_type)
                   VALUES(%s,%s,%s,'COMPLETION_PROOF')""",
                (project_id, task_id, evidence_id),
            )
            conn.execute(
                """UPDATE pm.tasks SET status='DONE',version=version+1,
                   completed_at=clock_timestamp() WHERE project_id=%s AND id=%s""",
                (project_id, task_id),
            )
            after = self._state(conn, "tasks", task_id)
            event = self._event(
                conn, project_id=project_id, event_type="TASK_STATUS_CHANGED",
                aggregate_type="TASK", aggregate_id=task_id,
                aggregate_version=task["version"] + 1, actor_id=actor,
                expected_sequence=expected_sequence, after_state=after,
                before_state=before, idempotency_key=f"TASK_COMPLETE:{idempotency_key}",
                correlation_id=correlation,
                payload_extra={"from_status": task["status"], "to_status": "DONE"},
            )
            response = {"task_id": str(task_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": task["version"] + 1}
            self._complete(conn, "TASK_COMPLETE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def create_decision(
        self, project_id: uuid.UUID, title: str, rationale: str, *,
        expected_sequence: int, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "title": title, "rationale": rationale,
                   "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "DECISION_CREATE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            decision_id = uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.decisions(id,project_id,title,rationale,status,version,created_by)
                   VALUES(%s,%s,%s,%s,'PROPOSED',1,%s)""",
                (decision_id, project_id, title, rationale, actor),
            )
            after = self._state(conn, "decisions", decision_id)
            event = self._event(
                conn, project_id=project_id, event_type="DECISION_PROPOSED",
                aggregate_type="DECISION", aggregate_id=decision_id,
                aggregate_version=1, actor_id=actor, expected_sequence=expected_sequence,
                after_state=after, before_state=None,
                idempotency_key=f"DECISION_CREATE:{idempotency_key}",
                correlation_id=correlation,
            )
            response = {"decision_id": str(decision_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "DECISION_CREATE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def create_objective(
        self, project_id: uuid.UUID, title: str, description: str = "", *,
        expected_sequence: int, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "title": title,
                   "description": description, "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "OBJECTIVE_CREATE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            objective_id = uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.objectives(
                     id,project_id,title,description,status,version,created_by
                   ) VALUES(%s,%s,%s,%s,'OPEN',1,%s)""",
                (objective_id, project_id, title, description, actor),
            )
            after = self._state(conn, "objectives", objective_id)
            event = self._event(
                conn, project_id=project_id, event_type="OBJECTIVE_CREATED",
                aggregate_type="OBJECTIVE", aggregate_id=objective_id,
                aggregate_version=1, actor_id=actor, expected_sequence=expected_sequence,
                after_state=after, before_state=None,
                idempotency_key=f"OBJECTIVE_CREATE:{idempotency_key}",
                correlation_id=correlation,
            )
            response = {"objective_id": str(objective_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "OBJECTIVE_CREATE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def create_session(
        self, project_id: uuid.UUID, *, expected_sequence: int,
        idempotency_key: str, correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "SESSION_CREATE", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            snapshot_id, session_id = uuid.uuid4(), uuid.uuid4()
            snapshot = {
                "project": self._state(conn, "projects", project_id),
                "memory_sequence": project["memory_sequence"],
                "last_event_hash": project["last_event_hash"].hex() if project["last_event_hash"] else None,
            }
            snapshot_json = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), default=str)
            conn.execute(
                """INSERT INTO pm.memory_snapshots(
                     id,project_id,memory_sequence,event_hash,state_json,state_sha256
                   ) VALUES(%s,%s,%s,%s,%s::jsonb,
                     public.digest(convert_to((%s::jsonb)::text,'UTF8'),'sha256'))""",
                (snapshot_id, project_id, expected_sequence, project["last_event_hash"],
                 snapshot_json, snapshot_json),
            )
            conn.execute(
                """INSERT INTO pm.sessions(
                     id,project_id,user_id,status,version,start_memory_sequence,context_snapshot_id
                   ) VALUES(%s,%s,%s,'ACTIVE',1,%s,%s)""",
                (session_id, project_id, actor, expected_sequence, snapshot_id),
            )
            after = self._state(conn, "sessions", session_id)
            event = self._event(
                conn, project_id=project_id, event_type="SESSION_STARTED",
                aggregate_type="SESSION", aggregate_id=session_id, aggregate_version=1,
                actor_id=actor, expected_sequence=expected_sequence,
                after_state=after, before_state=None,
                idempotency_key=f"SESSION_CREATE:{idempotency_key}",
                correlation_id=correlation, session_id=session_id,
            )
            response = {"session_id": str(session_id), "snapshot_id": str(snapshot_id),
                        "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "SESSION_CREATE", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def register_evidence(
        self, project_id: uuid.UUID, evidence_type: str, description: str, uri: str | None, *,
        expected_sequence: int, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "evidence_type": evidence_type,
                   "description": description, "uri": uri, "expected_sequence": expected_sequence}
        with self._connection() as conn, conn.transaction():
            replay = self._idempotent(conn, "EVIDENCE_REGISTER", idempotency_key, request)
            if replay is not None:
                return replay
            actor = self._actor(conn)
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s FOR UPDATE",
                                   (project_id,)).fetchone()
            if project is None:
                raise LookupError("project not found or not authorized")
            if project["memory_sequence"] != expected_sequence:
                raise ValueError("stale project sequence")
            evidence_id = uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.evidence(
                     id,project_id,evidence_type,description,uri,verification_status,version,created_by
                   ) VALUES(%s,%s,%s,%s,%s,'UNVERIFIED',1,%s)""",
                (evidence_id, project_id, evidence_type, description, uri, actor),
            )
            after = self._state(conn, "evidence", evidence_id)
            event = self._event(
                conn, project_id=project_id, event_type="EVIDENCE_REGISTERED",
                aggregate_type="EVIDENCE", aggregate_id=evidence_id, aggregate_version=1,
                actor_id=actor, expected_sequence=expected_sequence,
                after_state=after, before_state=None,
                idempotency_key=f"EVIDENCE_REGISTER:{idempotency_key}",
                correlation_id=correlation,
            )
            response = {"evidence_id": str(evidence_id), "event_id": str(event["event_id"]),
                        "project_sequence": event["project_sequence"], "version": 1}
            self._complete(conn, "EVIDENCE_REGISTER", idempotency_key, project_id,
                           event["event_id"], response)
            return response

    def verify_evidence(
        self, project_id: uuid.UUID, evidence_id: uuid.UUID, *,
        expected_sequence: int, method: str, idempotency_key: str,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        correlation = correlation_id or uuid.uuid4()
        request = {"project_id": str(project_id), "evidence_id": str(evidence_id),
                   "expected_sequence": expected_sequence, "method": method}
        with self._connection(verifier=True) as conn, conn.transaction():
            return conn.execute(
                """SELECT pm.verify_evidence(%s,%s,%s,%s,%s,%s,%s) AS response""",
                (project_id, evidence_id, expected_sequence, method, idempotency_key,
                 self._hash(request), correlation),
            ).fetchone()["response"]

    def get_project_memory(self, project_id: uuid.UUID) -> dict[str, Any] | None:
        with self._connection() as conn:
            project = conn.execute("SELECT * FROM pm.projects WHERE id=%s", (project_id,)).fetchone()
            if project is None:
                return None
            # PostgreSQL bytea values must be encoded before crossing the
            # JSON/MCP boundary; raw bytes are not valid UTF-8 JSON strings.
            if project.get("last_event_hash") is not None:
                project["last_event_hash"] = project["last_event_hash"].hex()
            events = conn.execute(
                """SELECT event_id,project_sequence,event_type,event_schema_version,
                          aggregate_type,aggregate_id,aggregate_version,actor_user_id,
                          session_id,payload,before_state,after_state,idempotency_key,
                          correlation_id,recorded_at,
                          encode(previous_event_hash,'hex') AS previous_event_hash,
                          encode(event_hash,'hex') AS event_hash
                   FROM pm.memory_events WHERE project_id=%s ORDER BY project_sequence""",
                (project_id,),
            ).fetchall()
            return {"project": project, "events": events}

    @staticmethod
    def _project_overview_on_connection(
        conn: psycopg.Connection, project_id: uuid.UUID
    ) -> dict[str, Any] | None:
        """Read all project-scoped projections and event history on one transaction."""
        project = conn.execute(
            "SELECT * FROM pm.projects WHERE id=%s", (project_id,)
        ).fetchone()
        if project is None:
            return None
        if project.get("last_event_hash") is not None:
            project["last_event_hash"] = project["last_event_hash"].hex()
        collections = {}
        ordering = {
            "objectives": "created_at,id",
            "decisions": "created_at,id",
            "tasks": "created_at,id",
            "sessions": "started_at,id",
            "evidence": "created_at,id",
        }
        for table, order_by in ordering.items():
            collections[table] = conn.execute(
                f"SELECT * FROM pm.{table} WHERE project_id=%s ORDER BY {order_by}",
                (project_id,),
            ).fetchall()
        events = conn.execute(
            """SELECT event_id,project_sequence,event_type,event_schema_version,
                      aggregate_type,aggregate_id,aggregate_version,actor_user_id,
                      session_id,payload,before_state,after_state,idempotency_key,
                      correlation_id,recorded_at,
                      encode(previous_event_hash,'hex') AS previous_event_hash,
                      encode(event_hash,'hex') AS event_hash
               FROM pm.memory_events WHERE project_id=%s ORDER BY project_sequence""",
            (project_id,),
        ).fetchall()
        task_evidence = conn.execute(
            """SELECT task_id,evidence_id,relationship_type,created_at
               FROM pm.task_evidence WHERE project_id=%s
               ORDER BY task_id,evidence_id,relationship_type""",
            (project_id,),
        ).fetchall()
        event_evidence_refs = conn.execute(
            """SELECT event_id,evidence_id
               FROM pm.event_evidence_refs WHERE project_id=%s
               ORDER BY event_id,evidence_id""",
            (project_id,),
        ).fetchall()
        return {
            "project": project,
            **collections,
            "events": events,
            "task_evidence": task_evidence,
            "event_evidence_refs": event_evidence_refs,
        }

    def get_project_overview(self, project_id: uuid.UUID) -> dict[str, Any] | None:
        """Read all project-scoped projections and event history under RLS."""
        with self._connection() as conn:
            return self._project_overview_on_connection(conn, project_id)

    def check_database(self) -> None:
        """Fail readiness when the configured runtime database is unreachable."""
        with self._connection() as conn:
            conn.execute("SELECT 1").fetchone()

    def recover_session(
        self, project_id: uuid.UUID, session_id: uuid.UUID
    ) -> dict[str, Any] | None:
        """Recover one persisted snapshot and report its integrity checks."""
        with self._connection() as conn:
            row = conn.execute(
                """SELECT s.id AS session_id,s.status,s.start_memory_sequence,
                          snap.id AS snapshot_id,
                          snap.memory_sequence AS snapshot_memory_sequence,
                          encode(snap.event_hash,'hex') AS event_hash,
                          snap.state_json,
                          encode(snap.state_sha256,'hex') AS state_sha256,
                          (snap.state_sha256 =
                           public.digest(convert_to(snap.state_json::text,'UTF8'),'sha256'))
                            AS snapshot_hash_valid,
                          (snap.memory_sequence=s.start_memory_sequence)
                            AS snapshot_matches_session_start,
                          (snap.memory_sequence=0 AND snap.event_hash IS NULL)
                          OR EXISTS (
                              SELECT 1 FROM pm.memory_events e
                               WHERE e.project_id=s.project_id
                                 AND e.project_sequence=snap.memory_sequence
                                 AND e.event_hash=snap.event_hash
                          ) AS snapshot_event_anchor_valid
                   FROM pm.sessions s
                   JOIN pm.memory_snapshots snap
                     ON snap.project_id=s.project_id AND snap.id=s.context_snapshot_id
                   WHERE s.project_id=%s AND s.id=%s""",
                (project_id, session_id),
            ).fetchone()
        if row is not None:
            row["snapshot_integrity_valid"] = bool(
                row["snapshot_hash_valid"]
                and row["snapshot_matches_session_start"]
                and row["snapshot_event_anchor_valid"]
            )
        return row

    def get_project_recovery(self, project_id: uuid.UUID) -> dict[str, Any] | None:
        """Build a database-only continuation package for a fresh conversation.

        The complete event history and all current projections remain authoritative.
        The latest session snapshot is included as a checkpoint, never as a replacement
        for history. Risk tracking and project-level status are explicitly reported as
        unsupported because the current schema has no corresponding domain records.
        """
        # Projections, events and the selected latest session must share one
        # PostgreSQL MVCC snapshot; otherwise concurrent writes could mix versions.
        with self._connection(isolation_level="REPEATABLE READ") as conn:
            overview = self._project_overview_on_connection(conn, project_id)
            if overview is None:
                return None
            latest = conn.execute(
                """SELECT s.id AS session_id,s.status,s.start_memory_sequence,
                          s.started_at,s.ended_at,snap.id AS snapshot_id,
                          snap.memory_sequence AS snapshot_memory_sequence,
                          encode(snap.event_hash,'hex') AS event_hash,
                          snap.state_json,
                          (snap.memory_sequence=s.start_memory_sequence)
                            AS snapshot_matches_session_start,
                          encode(snap.state_sha256,'hex') AS state_sha256,
                          (snap.state_sha256 =
                           public.digest(convert_to(snap.state_json::text,'UTF8'),'sha256'))
                            AS snapshot_hash_valid,
                          (snap.memory_sequence=0 AND snap.event_hash IS NULL)
                          OR EXISTS (
                              SELECT 1 FROM pm.memory_events e
                               WHERE e.project_id=s.project_id
                                 AND e.project_sequence=snap.memory_sequence
                                 AND e.event_hash=snap.event_hash
                          ) AS snapshot_event_anchor_valid
                   FROM pm.sessions s
                   JOIN pm.memory_snapshots snap
                     ON snap.project_id=s.project_id AND snap.id=s.context_snapshot_id
                   WHERE s.project_id=%s
                   ORDER BY s.started_at DESC,s.id DESC
                   LIMIT 1""",
                (project_id,),
            ).fetchone()

        tasks = overview["tasks"]
        blockers = [task for task in tasks if task["status"] == "BLOCKED"]
        in_progress = [task for task in tasks if task["status"] == "IN_PROGRESS"]
        ready = [task for task in tasks if task["status"] == "READY"]
        next_actions = [
            {"type": "CONTINUE_TASK", "task_id": str(task["id"]),
             "title": task["title"], "reason": "Task is already IN_PROGRESS"}
            for task in in_progress
        ] + [
            {"type": "START_TASK", "task_id": str(task["id"]),
             "title": task["title"], "reason": "Task is READY"}
            for task in ready
        ]

        project = overview["project"]
        events = overview["events"]
        expected_sequence = int(project["memory_sequence"])
        sequence_contiguous = (
            len(events) == expected_sequence
            and all(int(event["project_sequence"]) == index
                    for index, event in enumerate(events, start=1))
        )
        hash_links_valid = bool(sequence_contiguous)
        previous_hash = None
        for event in events:
            if event["previous_event_hash"] != previous_hash:
                hash_links_valid = False
                break
            previous_hash = event["event_hash"]
        project_head_matches = (
            (expected_sequence == 0 and project["last_event_hash"] is None)
            or (
                bool(events)
                and events[-1]["event_hash"] == project["last_event_hash"]
            )
        )
        history_integrity_valid = bool(
            sequence_contiguous and hash_links_valid and project_head_matches
        )
        snapshot_valid = bool(
            latest
            and latest["snapshot_hash_valid"]
            and latest["snapshot_event_anchor_valid"]
            and latest["snapshot_matches_session_start"]
        )
        overview["recovery"] = {
            "project_status": "NOT_TRACKED_BY_CURRENT_SCHEMA",
            "risk_register": {
                "supported": False,
                "items": [],
                "limitation": "No first-class project risk table or lifecycle exists yet.",
            },
            "blockers": blockers,
            "next_recommended_actions": next_actions[:10],
            "latest_session": latest,
            "latest_session_snapshot_valid": snapshot_valid if latest else None,
            "history": {
                "event_count": len(overview["events"]),
                "latest_project_sequence": project["memory_sequence"],
                "complete_event_history_included": sequence_contiguous,
                "integrity": {
                    "sequence_contiguous": sequence_contiguous,
                    "hash_chain_links_valid": hash_links_valid,
                    "project_head_matches_last_event": project_head_matches,
                    "valid": history_integrity_valid,
                },
            },
        }
        overview["continuation_summary"] = (
            f"Project {project['name']} (ID {project['id']}) has "
            f"{len(overview['events'])} persisted events through sequence "
            f"{project['memory_sequence']}. It has {len(overview['objectives'])} "
            f"objectives, {len(tasks)} tasks, {len(overview['decisions'])} decisions, "
            f"and {len(overview['evidence'])} evidence records. "
            f"{len(overview['task_evidence'])} task-evidence links and "
            f"{len(overview['event_evidence_refs'])} event-evidence references. "
            f"{len(blockers)} tasks are blocked and {len(in_progress)} are in progress. "
            + ("The latest session snapshot passed its content-hash and event-anchor checks. "
               if latest and snapshot_valid else
               "No valid latest-session snapshot is available. ")
            + ("The full immutable event history passed sequence and hash-link integrity checks. "
               if history_integrity_valid else
               "WARNING: event history completeness or hash-chain integrity checks failed. ")
            + "Current project projections are included. "
            "Project status and a first-class risk register are not tracked by the current schema."
        )
        return overview
