#!/usr/bin/env python3
"""End-to-end Docker Compose, named-volume, MCP, RLS and backup acceptance.

Runs only against an isolated Compose project and temporary CI secrets. All
containers are removed in a finally block; the named volume is deliberately preserved.
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import httpx
import pytest


ROOT = Path(__file__).resolve().parents[1]


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _decode(result):
    if getattr(result, "isError", False):
        raise AssertionError(f"MCP tool returned error: {result.content!r}")
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        value = structured
        while isinstance(value, dict) and "result" in value and "project" not in value:
            value = value["result"]
        return value
    for item in result.content:
        if getattr(item, "type", None) == "text":
            try:
                value = json.loads(item.text)
                while isinstance(value, dict) and "result" in value and "project" not in value:
                    value = value["result"]
                return value
            except (TypeError, ValueError):
                continue
    raise AssertionError(f"MCP returned no structured result: {result.content!r}")


async def _mcp_call(endpoint: str, token: str, tool: str, arguments: dict):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx.Timeout(30.0, read=300.0),
    ) as client_http:
        async with streamable_http_client(endpoint, http_client=client_http) as (
            read_stream, write_stream, _session_id
        ):
            async with ClientSession(read_stream, write_stream) as client:
                await client.initialize()
                if tool == "__list_tools__":
                    tools = await client.list_tools()
                    return {item.name for item in tools.tools}
                return _decode(await client.call_tool(tool, arguments=arguments))


def test_full_compose_volume_recreation_mcp_and_backup_acceptance(tmp_path: Path):
    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    project = f"pm-accept-{run_id}-{uuid.uuid4().hex[:6]}".lower()
    token = secrets.token_urlsafe(40)
    postgres_password = secrets.token_urlsafe(24)
    runtime_password = secrets.token_urlsafe(24)
    verifier_password = secrets.token_urlsafe(24)
    outsider_password = secrets.token_urlsafe(24)
    host_port = _port()
    log_path = Path(os.environ.get("COMPOSE_ACCEPTANCE_LOG", "test-results/compose-runtime.log"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = log_path.open("w", encoding="utf-8")
    secret_values = [token, postgres_password, runtime_password, verifier_password, outsider_password]

    def record(label: str, output: str):
        safe_label = label
        safe = output
        for secret in secret_values:
            safe_label = safe_label.replace(secret, "[REDACTED]")
            safe = safe.replace(secret, "[REDACTED]")
        log.write(f"\n===== {safe_label} =====\n{safe}\n")
        log.flush()

    with tempfile.TemporaryDirectory(prefix="pm-compose-secrets-") as secret_dir:
        secret_dir = Path(secret_dir)
        secret_files = {
            "postgres_password": postgres_password,
            "mcp_bearer_token": token,
            "runtime_dsn": f"postgresql://pm_runtime_ci:{runtime_password}@db:5432/project_manager",
            "verifier_dsn": f"postgresql://pm_verifier_ci:{verifier_password}@db:5432/project_manager",
            "migration_database_url": f"postgresql://postgres:{postgres_password}@db:5432/project_manager",
        }
        for name, value in secret_files.items():
            path = secret_dir / name
            path.write_text(value, encoding="utf-8")
            path.chmod(0o444)

        env = os.environ.copy()
        env.update({
            "COMPOSE_PROJECT_NAME": project,
            "POSTGRES_USER": "postgres",
            "POSTGRES_DB": "project_manager",
            "POSTGRES_PASSWORD_FILE": str(secret_dir / "postgres_password"),
            "PM_MCP_PORT": str(host_port),
            "PM_MCP_BEARER_TOKEN_FILE": str(secret_dir / "mcp_bearer_token"),
            "PM_RUNTIME_DSN_FILE": str(secret_dir / "runtime_dsn"),
            "PM_VERIFIER_DSN_FILE": str(secret_dir / "verifier_dsn"),
            "DATABASE_URL_FILE": str(secret_dir / "migration_database_url"),
            "LOG_LEVEL": "INFO",
        })

        def compose(*args, input_text=None, check=True, timeout=180, extra_env=None):
            cmd = ["docker", "compose", "-p", project, *args]
            proc = subprocess.run(
                cmd, cwd=ROOT, env={**env, **(extra_env or {})}, input=input_text,
                text=True, capture_output=True, timeout=timeout,
            )
            record("COMMAND " + " ".join(cmd), proc.stdout + proc.stderr)
            if check and proc.returncode:
                raise AssertionError(
                    f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
                    f"{proc.stdout}\n{proc.stderr}"
                )
            return proc

        def wait_http(path: str, expected=200, timeout=90):
            url = f"http://127.0.0.1:{host_port}{path}"
            deadline = time.monotonic() + timeout
            last = "no response"
            while time.monotonic() < deadline:
                try:
                    response = httpx.get(url, timeout=2)
                    last = f"HTTP {response.status_code}: {response.text}"
                    if response.status_code == expected:
                        return response
                except httpx.HTTPError as exc:
                    last = str(exc)
                time.sleep(1)
            raise AssertionError(f"{url} did not return HTTP {expected}: {last}")

        def call(tool, args):
            return asyncio.run(_mcp_call(
                f"http://127.0.0.1:{host_port}/mcp/", token, tool, args
            ))

        try:
            # Start the real services in dependency order so the trusted
            # application identities can be provisioned after migration.
            compose("up", "-d", "--build", "db", "migrate", timeout=600)
            compose("exec", "-T", "db", "pg_isready", "-U", "postgres", "-d", "project_manager")
            compose("wait", "migrate", timeout=180, check=False)
            migration_container = compose("ps", "-a", "-q", "migrate").stdout.strip()
            assert migration_container, "migration container was not created"
            migration_state = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Status}}:{{.State.ExitCode}}", migration_container],
                text=True, capture_output=True, timeout=30,
            )
            record("MIGRATION CONTAINER STATE", migration_state.stdout + migration_state.stderr)
            assert migration_state.returncode == 0 and migration_state.stdout.strip() == "exited:0", (
                f"migration service did not complete successfully: {migration_state.stdout} {migration_state.stderr}"
            )
            ledger = compose(
                "exec", "-T", "db", "psql", "-U", "postgres", "-d", "project_manager",
                "-Atqc", "SELECT count(*) FROM public.pm_schema_migrations WHERE version='0001_initial'",
            )
            assert ledger.stdout.strip() == "1", "migration ledger does not contain exactly one applied migration"

            provision_sql = f"""
            BEGIN;
            CREATE ROLE pm_runtime_ci LOGIN PASSWORD '{runtime_password}' IN ROLE pm_runtime;
            CREATE ROLE pm_verifier_ci LOGIN PASSWORD '{verifier_password}' IN ROLE pm_verifier;
            CREATE ROLE pm_runtime_other_ci LOGIN PASSWORD '{outsider_password}' IN ROLE pm_runtime;
            WITH owner AS (
              INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
              VALUES(gen_random_uuid(),'https://ci.invalid','compose-owner') RETURNING id
            )
            INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
            SELECT 'pm_runtime_ci',id,'RUNTIME' FROM owner;
            INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
            SELECT 'pm_verifier_ci',user_id,'VERIFIER'
            FROM pm.database_identities WHERE database_role='pm_runtime_ci';
            WITH outsider AS (
              INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
              VALUES(gen_random_uuid(),'https://ci.invalid','compose-outsider') RETURNING id
            )
            INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
            SELECT 'pm_runtime_other_ci',id,'RUNTIME' FROM outsider;
            DO $$
            DECLARE v_tenant uuid; v_owner uuid; v_outsider uuid;
            BEGIN
              SELECT user_id INTO v_owner FROM pm.database_identities
               WHERE database_role='pm_runtime_ci';
              SELECT user_id INTO v_outsider FROM pm.database_identities
               WHERE database_role='pm_runtime_other_ci';
              INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
              VALUES(gen_random_uuid(),'Compose Acceptance Tenant',
                'compose-'||substr(replace(gen_random_uuid()::text,'-',''),1,12),
                'ACTIVE',v_owner,v_owner) RETURNING id INTO v_tenant;
              INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
              VALUES(v_tenant,v_owner,'TENANT_OWNER','ACTIVE',v_owner),
                    (v_tenant,v_outsider,'TENANT_ADMIN','ACTIVE',v_owner);
            END $$;
            COMMIT;
            """
            compose(
                "exec", "-T", "db", "psql", "-v", "ON_ERROR_STOP=1",
                "-U", "postgres", "-d", "project_manager",
                input_text=provision_sql,
            )

            compose("up", "-d", "app", timeout=180)
            wait_http("/health/live")
            ready = wait_http("/health/ready")
            assert json.loads(ready.text)["database"] == "reachable"
            tools = call("__list_tools__", {})
            required_tools = {
                "create_project", "create_objective", "create_task",
                "create_decision", "register_evidence", "create_session",
                "get_project_recovery", "recover_session",
            }
            assert required_tools.issubset(tools), f"Missing MCP tools: {required_tools-tools}"

            project_data = call("create_project", {
                "name": "Compose persistent-volume acceptance",
                "slug": "compose-" + uuid.uuid4().hex[:12],
                "description": "Must survive app and PostgreSQL container recreation",
                "idempotency_key": "compose-create-" + uuid.uuid4().hex,
            })
            project_id = project_data["project_id"]
            objective = call("create_objective", {
                "project_id": project_id, "title": "Preserve project memory",
                "description": "Objective created through the running Compose MCP service",
                "expected_sequence": 1, "idempotency_key": "compose-objective-" + uuid.uuid4().hex,
            })
            task = call("create_task", {
                "project_id": project_id, "title": "Verify persistent storage lifecycle",
                "expected_sequence": 2, "idempotency_key": "compose-task-" + uuid.uuid4().hex,
            })
            decision = call("create_decision", {
                "project_id": project_id, "title": "PostgreSQL volume is authoritative",
                "rationale": "Container filesystems are disposable; named database storage persists",
                "expected_sequence": 3, "idempotency_key": "compose-decision-" + uuid.uuid4().hex,
            })
            evidence = call("register_evidence", {
                "project_id": project_id, "evidence_type": "REFERENCE",
                "description": "Real Compose runtime acceptance evidence",
                "uri": None, "expected_sequence": 4,
                "idempotency_key": "compose-evidence-" + uuid.uuid4().hex,
            })
            session = call("create_session", {
                "project_id": project_id, "expected_sequence": 5,
                "idempotency_key": "compose-session-" + uuid.uuid4().hex,
            })
            expected = {
                "project_id": project_id,
                "objective_id": objective["objective_id"],
                "task_id": task["task_id"],
                "decision_id": decision["decision_id"],
                "evidence_id": evidence["evidence_id"],
                "session_id": session["session_id"],
                "snapshot_id": session["snapshot_id"],
            }

            def assert_recovery(label):
                recovery = call("get_project_recovery", {"project_id": project_id})
                assert recovery["project"]["id"] == project_id, label
                assert recovery["project"]["name"] == "Compose persistent-volume acceptance", label
                assert [x["id"] for x in recovery["objectives"]] == [expected["objective_id"]], label
                assert recovery["objectives"][0]["title"] == "Preserve project memory", label
                assert [x["id"] for x in recovery["tasks"]] == [expected["task_id"]], label
                assert recovery["tasks"][0]["title"] == "Verify persistent storage lifecycle", label
                assert recovery["tasks"][0]["status"] == "READY", label
                assert [x["id"] for x in recovery["decisions"]] == [expected["decision_id"]], label
                assert recovery["decisions"][0]["rationale"] == (
                    "Container filesystems are disposable; named database storage persists"
                ), label
                assert [x["id"] for x in recovery["evidence"]] == [expected["evidence_id"]], label
                assert recovery["evidence"][0]["description"] == (
                    "Real Compose runtime acceptance evidence"
                ), label
                assert len(recovery["events"]) == 6, label
                assert recovery["recovery"]["history"]["integrity"]["valid"] is True, label
                assert recovery["recovery"]["history"]["complete_event_history_included"] is True, label
                assert recovery["recovery"]["latest_session"]["session_id"] == expected["session_id"], label
                assert recovery["recovery"]["latest_session_snapshot_valid"] is True, label
                snapshot = call("recover_session", {
                    "project_id": project_id, "session_id": expected["session_id"]
                })
                assert snapshot["snapshot_id"] == expected["snapshot_id"], label
                assert snapshot["snapshot_integrity_valid"] is True, label
                return recovery

            original = assert_recovery("initial Compose recovery")

            # RLS check: a different mapped runtime identity must not see the
            # owner project. It also must not be able to mutate it.
            hidden = compose(
                "exec", "-T", "-e", f"PGPASSWORD={outsider_password}", "db",
                "psql", "-h", "127.0.0.1", "-U", "pm_runtime_other_ci",
                "-d", "project_manager", "-Atqc",
                f"SELECT count(*) FROM pm.projects WHERE id='{project_id}'",
            )
            assert hidden.stdout.strip() == "0", "RLS exposed another user's project"
            denied = compose(
                "exec", "-T", "-e", f"PGPASSWORD={outsider_password}", "db",
                "psql", "-h", "127.0.0.1", "-U", "pm_runtime_other_ci",
                "-d", "project_manager", "-v", "ON_ERROR_STOP=1", "-c",
                f"UPDATE pm.projects SET name='unauthorized' WHERE id='{project_id}'",
                check=False,
            )
            assert denied.returncode != 0 or "UPDATE 0" in denied.stdout, (
                "Outsider unexpectedly modified the project"
            )

            # Application container recreation must not affect database memory.
            compose("up", "-d", "--force-recreate", "app", timeout=180)
            wait_http("/health/ready")
            assert_recovery("after application container recreation")

            # Record the named volume, then recreate only PostgreSQL. Never use
            # down -v; the finally block removes only this isolated project.
            volume_name = f"{project}_postgres_data"
            inspect = subprocess.run(
                ["docker", "volume", "inspect", volume_name],
                text=True, capture_output=True, timeout=30,
            )
            assert inspect.returncode == 0, "Compose named PostgreSQL volume missing"
            compose("stop", "db", timeout=90)
            compose("up", "-d", "--force-recreate", "db", timeout=180)
            deadline = time.monotonic() + 120
            healthy = False
            while time.monotonic() < deadline:
                probe = subprocess.run(
                    ["docker", "compose", "-p", project, "exec", "-T", "db",
                     "pg_isready", "-U", "postgres", "-d", "project_manager"],
                    cwd=ROOT, env=env, text=True, capture_output=True, timeout=10,
                )
                if probe.returncode == 0:
                    healthy = True
                    break
                time.sleep(2)
            assert healthy, "PostgreSQL did not become healthy after container recreation"
            compose("up", "-d", timeout=180)
            wait_http("/health/ready")
            assert_recovery("after PostgreSQL container recreation with named volume")
            inspect_after = subprocess.run(
                ["docker", "volume", "inspect", volume_name],
                text=True, capture_output=True, timeout=30,
            )
            assert inspect_after.returncode == 0
            before_volume = json.loads(inspect.stdout)[0]["Mountpoint"]
            after_volume = json.loads(inspect_after.stdout)[0]["Mountpoint"]
            assert before_volume == after_volume, "PostgreSQL named volume identity changed"

            # Exercise the actual backup wrapper, not pg_dump directly.
            pg_dump_version = compose("run", "--rm", "--no-deps", "migrate", "pg_dump", "--version")
            pg_restore_version = compose("run", "--rm", "--no-deps", "migrate", "pg_restore", "--version")
            assert " 16." in pg_dump_version.stdout, pg_dump_version.stdout
            assert " 16." in pg_restore_version.stdout, pg_restore_version.stdout
            backup_dir = tmp_path / "backup"
            backup_dir.mkdir()
            backup_dir.chmod(0o777)
            backup_file = backup_dir / "compose-acceptance.dump"
            backup_run = compose(
                "run", "--rm", "--no-deps", "-v", f"{backup_dir}:/backup-out",
                "migrate", "sh", "scripts/backup.sh", "/backup-out/compose-acceptance.dump",
                timeout=180,
            )
            assert backup_file.is_file() and backup_file.stat().st_size > 0
            assert backup_file.stat().st_mode & 0o777 == 0o600
            assert postgres_password not in backup_run.stdout + backup_run.stderr

            missing = compose(
                "run", "--rm", "--no-deps", "migrate", "sh", "-c",
                "env -u DATABASE_URL -u DATABASE_URL_FILE sh scripts/backup.sh /tmp/should-not-exist.dump",
                check=False, timeout=60,
            )
            assert missing.returncode != 0, "backup wrapper accepted missing configuration"
            invalid_secret = "invalid-config-password-" + uuid.uuid4().hex
            secret_values.append(invalid_secret)
            invalid_dsn_file = backup_dir / "invalid_dsn"
            invalid_dsn_file.write_text(
                f"postgresql://user:{invalid_secret}@invalid.invalid:5432/db", encoding="utf-8"
            )
            invalid_dsn_file.chmod(0o444)
            invalid = compose(
                "run", "--rm", "--no-deps", "-v", f"{backup_dir}:/backup-out",
                "-e", "DATABASE_URL_FILE=/backup-out/invalid_dsn",
                "migrate", "sh", "scripts/backup.sh", "/tmp/invalid.dump",
                check=False, timeout=60,
            )
            assert invalid.returncode != 0, "backup wrapper accepted invalid database configuration"
            assert invalid_secret not in invalid.stdout + invalid.stderr, "backup logs exposed credentials"

            # Restore the wrapper-produced archive into a separate database
            # in the same isolated PostgreSQL cluster and validate real rows.
            restore_db = "pm_restore_" + uuid.uuid4().hex[:12]
            compose("exec", "-T", "db", "createdb", "-U", "postgres", restore_db)
            restore_dsn = f"postgresql://postgres:{postgres_password}@db:5432/{restore_db}"
            restore_dsn_file = backup_dir / "restore_dsn"
            restore_dsn_file.write_text(restore_dsn, encoding="utf-8")
            restore_dsn_file.chmod(0o444)
            compose(
                "run", "--rm", "--no-deps", "-v", f"{backup_dir}:/backup-out",
                "migrate", "sh", "-c",
                'pg_restore --exit-on-error --no-owner --no-acl --dbname="$(cat /backup-out/restore_dsn)" /backup-out/compose-acceptance.dump',
                timeout=180,
            )
            restored_query = (
                "SELECT json_build_object("
                "'project', (SELECT count(*) FROM pm.projects WHERE id='" + project_id + "'::uuid),"
                "'objectives', (SELECT count(*) FROM pm.objectives WHERE project_id='" + project_id + "'::uuid),"
                "'tasks', (SELECT count(*) FROM pm.tasks WHERE project_id='" + project_id + "'::uuid),"
                "'decisions', (SELECT count(*) FROM pm.decisions WHERE project_id='" + project_id + "'::uuid),"
                "'evidence', (SELECT count(*) FROM pm.evidence WHERE project_id='" + project_id + "'::uuid),"
                "'sessions', (SELECT count(*) FROM pm.sessions WHERE project_id='" + project_id + "'::uuid),"
                "'events', (SELECT count(*) FROM pm.memory_events WHERE project_id='" + project_id + "'::uuid),"
                "'snapshot_hashes_valid', (SELECT bool_and(digest(state_json::text,'sha256')=state_sha256) FROM pm.memory_snapshots WHERE project_id='" + project_id + "'::uuid),"
                "'sequence_contiguous', (SELECT count(*)=6 AND min(project_sequence)=1 AND max(project_sequence)=6 FROM pm.memory_events WHERE project_id='" + project_id + "'::uuid),"
                "'event_chain_links_valid', (SELECT NOT EXISTS (SELECT 1 FROM pm.memory_events e LEFT JOIN pm.memory_events p ON p.project_id=e.project_id AND p.project_sequence=e.project_sequence-1 WHERE e.project_id='" + project_id + "'::uuid AND ((e.project_sequence=1 AND e.previous_event_hash IS NOT NULL) OR (e.project_sequence>1 AND (p.event_id IS NULL OR e.previous_event_hash IS DISTINCT FROM p.event_hash))))),"
                "'watermark_valid', (SELECT p.memory_sequence=6 AND p.last_event_hash=e.event_hash FROM pm.projects p JOIN pm.memory_events e ON e.project_id=p.id AND e.project_sequence=6 WHERE p.id='" + project_id + "'::uuid)"
                ")"
            )
            restored = compose(
                "exec", "-T", "db", "psql", "-U", "postgres", "-d", restore_db,
                "-Atqc", restored_query,
            )
            restored_state = json.loads(restored.stdout.strip())
            assert restored_state == {
                "project": 1, "objectives": 1, "tasks": 1, "decisions": 1,
                "evidence": 1, "sessions": 1, "events": 6,
                "snapshot_hashes_valid": True, "sequence_contiguous": True,
                "event_chain_links_valid": True, "watermark_valid": True,
            }, f"Restored project memory mismatch: {restored_state}"
            record("ACCEPTANCE", json.dumps({
                "project_id": project_id, "expected": expected,
                "recovered_event_count": len(original["events"]),
                "restored_state": restored_state,
                "named_volume": volume_name,
            }, indent=2))
            log.flush()
            log_contents = log_path.read_text(encoding="utf-8")
            for secret in secret_values:
                assert secret not in log_contents, "CI acceptance log contains a credential"
        finally:
            # Always clean only this isolated Compose project and its volume.
            # No shared/default project or production volume is touched.
            try:
                compose("down", "--remove-orphans", timeout=180, check=False)
            except Exception as exc:
                record("CLEANUP WARNING", str(exc))
            log.close()
