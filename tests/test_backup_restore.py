from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from project_manager import ProjectManagerService


def test_pg_dump_restore_preserves_project_history_and_session_recovery(
    provision_test_identities, tmp_path: Path
):
    """Round-trip projections, verified evidence links, events and snapshot."""
    admin_dsn = os.environ["DATABASE_URL"]
    runtime_dsn = os.environ["PM_RUNTIME_DSN"]
    verifier_dsn = os.environ["PM_VERIFIER_DSN"]
    restored_db = "pm_restore_" + uuid.uuid4().hex[:16]
    backup_path = tmp_path / "project-manager.dump"

    service = ProjectManagerService()
    project = service.create_project(
        "Backup restore acceptance",
        "restore-" + uuid.uuid4().hex[:12],
        "The source project must survive a custom-format backup and isolated restore",
        "restore-project-" + uuid.uuid4().hex,
    )
    project_id = uuid.UUID(project["project_id"])
    objective = service.create_objective(
        project_id, "Preserve all memory", "Restore projections and event chain",
        expected_sequence=1, idempotency_key="restore-objective-" + uuid.uuid4().hex,
    )
    task = service.create_task(
        project_id, "Validate restored task", expected_sequence=2,
        idempotency_key="restore-task-" + uuid.uuid4().hex,
    )
    decision = service.create_decision(
        project_id, "Keep PostgreSQL authoritative", "Snapshots do not replace events",
        expected_sequence=3, idempotency_key="restore-decision-" + uuid.uuid4().hex,
    )
    evidence = service.register_evidence(
        project_id, "COMPLETION_PROOF", "Backup acceptance evidence", None,
        expected_sequence=4, idempotency_key="restore-evidence-" + uuid.uuid4().hex,
    )
    evidence_id = uuid.UUID(evidence["evidence_id"])
    task_id = uuid.UUID(task["task_id"])
    service.verify_evidence(
        project_id, evidence_id, expected_sequence=5,
        method="backup/restore acceptance verifier",
        idempotency_key="restore-verify-" + uuid.uuid4().hex,
    )
    service.start_task(
        project_id, task_id, expected_sequence=6,
        idempotency_key="restore-start-" + uuid.uuid4().hex,
    )
    service.complete_task(
        project_id, task_id, evidence_id, expected_sequence=7,
        idempotency_key="restore-complete-" + uuid.uuid4().hex,
    )
    session = service.create_session(
        project_id, expected_sequence=8,
        idempotency_key="restore-session-" + uuid.uuid4().hex,
    )
    source = service.get_project_recovery(project_id)
    assert source is not None
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        source_counts = {
            table: conn.execute(
                sql.SQL("SELECT count(*) AS n FROM pm.{}").format(sql.Identifier(table))
            ).fetchone()["n"]
            for table in (
                "projects","project_members","tenants","tenant_memberships",
                "tenant_audit_events","objectives","tasks","decisions","evidence",
                "sessions","memory_snapshots","memory_events","event_evidence_refs",
                "task_evidence","idempotency_requests",
            )
        }
        source_event_integrity = conn.execute(
            """SELECT event_id,project_sequence,event_hash,previous_event_hash,
                      recorded_at,actor_user_id
                 FROM pm.memory_events WHERE project_id=%s ORDER BY project_sequence""",
            (project_id,),
        ).fetchall()
        source_snapshot_integrity = conn.execute(
            """SELECT id,memory_sequence,event_hash,state_sha256,created_at
                 FROM pm.memory_snapshots WHERE project_id=%s ORDER BY memory_sequence""",
            (project_id,),
        ).fetchall()
        source_tenant = conn.execute(
            "SELECT tenant_id,owner_user_id FROM pm.projects WHERE id=%s", (project_id,)
        ).fetchone()
    assert len(source["events"]) == 9
    assert len(source["task_evidence"]) == 1
    assert source["tasks"][0]["status"] == "DONE"
    assert source["evidence"][0]["verification_status"] == "VERIFIED"
    assert source["recovery"]["latest_session_snapshot_valid"] is True
    assert source["recovery"]["history"]["integrity"]["valid"] is True

    subprocess.run(
        ["pg_dump", "--format=custom", "--file", str(backup_path), admin_dsn],
        check=True, capture_output=True, text=True, timeout=60,
    )
    assert backup_path.is_file() and backup_path.stat().st_size > 0

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restored_db)))
    restore_dsn = make_conninfo(admin_dsn, dbname=restored_db)
    try:
        assert conninfo_to_dict(restore_dsn)["dbname"] == restored_db
        subprocess.run(
            ["pg_restore", "--exit-on-error", "--dbname", restore_dsn, str(backup_path)],
            check=True, capture_output=True, text=True, timeout=120,
        )
        restored_runtime = make_conninfo(runtime_dsn, dbname=restored_db)
        restored_verifier = make_conninfo(verifier_dsn, dbname=restored_db)
        restored_service = ProjectManagerService(
            runtime_dsn=restored_runtime, verifier_dsn=restored_verifier
        )
        recovered = restored_service.get_project_recovery(project_id)
        assert recovered is not None
        with psycopg.connect(restore_dsn, row_factory=dict_row) as conn:
            restored_counts = {
                table: conn.execute(
                    sql.SQL("SELECT count(*) AS n FROM pm.{}").format(sql.Identifier(table))
                ).fetchone()["n"]
                for table in source_counts
            }
            restored_event_integrity = conn.execute(
                """SELECT event_id,project_sequence,event_hash,previous_event_hash,
                          recorded_at,actor_user_id
                     FROM pm.memory_events WHERE project_id=%s ORDER BY project_sequence""",
                (project_id,),
            ).fetchall()
            restored_snapshot_integrity = conn.execute(
                """SELECT id,memory_sequence,event_hash,state_sha256,created_at
                     FROM pm.memory_snapshots WHERE project_id=%s ORDER BY memory_sequence""",
                (project_id,),
            ).fetchall()
            restored_tenant = conn.execute(
                "SELECT tenant_id,owner_user_id FROM pm.projects WHERE id=%s", (project_id,)
            ).fetchone()
        assert restored_counts == source_counts
        assert restored_event_integrity == source_event_integrity
        assert restored_snapshot_integrity == source_snapshot_integrity
        assert restored_tenant == source_tenant
        assert recovered["project"]["name"] == source["project"]["name"]
        assert recovered["project"]["description"] == source["project"]["description"]
        assert [str(x["id"]) for x in recovered["objectives"]] == [objective["objective_id"]]
        assert [str(x["id"]) for x in recovered["tasks"]] == [task["task_id"]]
        assert [str(x["id"]) for x in recovered["decisions"]] == [decision["decision_id"]]
        assert [str(x["id"]) for x in recovered["evidence"]] == [evidence["evidence_id"]]
        assert len(recovered["events"]) == len(source["events"]) == 9
        assert recovered["tasks"][0]["status"] == "DONE"
        assert recovered["evidence"][0]["verification_status"] == "VERIFIED"
        assert recovered["task_evidence"] == source["task_evidence"]
        assert recovered["event_evidence_refs"] == source["event_evidence_refs"]
        assert [x["event_hash"] for x in recovered["events"]] == [
            x["event_hash"] for x in source["events"]
        ]
        assert [x["previous_event_hash"] for x in recovered["events"]] == [
            x["previous_event_hash"] for x in source["events"]
        ]
        assert str(recovered["recovery"]["latest_session"]["session_id"]) == session["session_id"]
        assert str(recovered["recovery"]["latest_session"]["snapshot_id"]) == session["snapshot_id"]
        assert recovered["recovery"]["latest_session_snapshot_valid"] is True
        assert recovered["recovery"]["history"]["integrity"]["valid"] is True
        assert recovered["continuation_summary"] == source["continuation_summary"]
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                    sql.Identifier(restored_db)
                )
            )
