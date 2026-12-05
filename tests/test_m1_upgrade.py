from __future__ import annotations

import os
from pathlib import Path
import subprocess
import uuid

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from project_manager import ProjectManagerService


ROOT = Path(__file__).resolve().parents[1]


def _psql(dsn: str, file: Path) -> None:
    subprocess.run(
        ["psql", dsn, "-v", "ON_ERROR_STOP=1", "-f", str(file)],
        check=True, capture_output=True, text=True, timeout=180,
    )


def _event_integrity(dsn: str, project_id: uuid.UUID):
    with psycopg.connect(dsn) as conn:
        return conn.execute(
            """SELECT event_id,project_sequence,event_hash,previous_event_hash,
                      recorded_at,actor_user_id
                 FROM pm.memory_events
                WHERE project_id=%s ORDER BY project_sequence""",
            (project_id,),
        ).fetchall()


def test_single_user_pre_m1_upgrade_and_pre_m1_backup_restore_preserve_history(
    provision_test_identities, tmp_path: Path
):
    """Upgrade a real populated 0001 database without rewriting event history."""
    admin_dsn = os.environ["DATABASE_URL"]
    db_name = "pm_m1_upgrade_" + uuid.uuid4().hex[:12]
    restored_name = "pm_m1_restore_" + uuid.uuid4().hex[:12]
    backup_path = tmp_path / "pre-m1.dump"
    runtime_role = "pm_m1_rt_" + uuid.uuid4().hex[:8]
    verifier_role = "pm_m1_vr_" + uuid.uuid4().hex[:8]
    runtime_password = uuid.uuid4().hex + "Aa1!"
    verifier_password = uuid.uuid4().hex + "Bb2!"
    owner_id = uuid.uuid4()
    project_id = None

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_runtime").format(
                sql.Identifier(runtime_role), sql.Literal(runtime_password)
            ),
        )
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_verifier").format(
                sql.Identifier(verifier_role), sql.Literal(verifier_password)
            ),
        )

    params = conninfo_to_dict(admin_dsn)
    params["dbname"] = db_name
    db_admin = make_conninfo(**params)
    runtime_params = dict(params, user=runtime_role, password=runtime_password)
    verifier_params = dict(params, user=verifier_role, password=verifier_password)
    runtime_dsn = make_conninfo(**runtime_params)
    verifier_dsn = make_conninfo(**verifier_params)

    try:
        _psql(db_admin, ROOT / "sql" / "0001_migration.sql")
        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,'https://m1-upgrade.invalid','legacy-owner')""",
                (owner_id,),
            )
            conn.execute(
                """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                   VALUES(%s,%s,'RUNTIME'),(%s,%s,'VERIFIER')""",
                (runtime_role, owner_id, verifier_role, owner_id),
            )
            conn.execute(
                """CREATE TABLE public.pm_schema_migrations(
                     version text PRIMARY KEY,
                     applied_at timestamptz NOT NULL DEFAULT clock_timestamp())"""
            )
            conn.execute(
                "INSERT INTO public.pm_schema_migrations(version) VALUES('0001_initial')"
            )

        legacy = ProjectManagerService(runtime_dsn=runtime_dsn, verifier_dsn=verifier_dsn)
        project_id = uuid.uuid4()
        with psycopg.connect(runtime_dsn, row_factory=dict_row) as conn:
            actor = conn.execute("SELECT pm.require_runtime_identity() AS actor").fetchone()["actor"]
            conn.execute(
                """INSERT INTO pm.projects(id,name,slug,description,owner_user_id)
                   VALUES(%s,'Legacy project',%s,'Must retain all immutable history',%s)""",
                (project_id, "legacy-" + uuid.uuid4().hex[:12], actor),
            )
            conn.execute("SELECT pm.create_initial_owner_membership(%s)", (project_id,))
            after_state = conn.execute(
                """SELECT to_jsonb(p)-ARRAY['memory_sequence','last_event_hash','created_at'] AS state
                     FROM pm.projects p WHERE id=%s""",
                (project_id,),
            ).fetchone()["state"]
            conn.execute(
                """INSERT INTO pm.memory_events(
                     event_id,project_id,event_type,aggregate_type,aggregate_id,
                     aggregate_version,event_index,actor_user_id,payload,before_state,
                     after_state,idempotency_key,correlation_id,event_hash
                   ) VALUES(%s,%s,'PROJECT_CREATED','PROJECT',%s,1,1,%s,%s,NULL,%s,%s,%s,%s)""",
                (uuid.uuid4(), project_id, project_id, actor,
                 Jsonb({"expected_project_sequence": 0}), Jsonb(after_state),
                 "PROJECT_CREATE:legacy-" + uuid.uuid4().hex, uuid.uuid4(), bytes(32)),
            )
        objective = legacy.create_objective(
            project_id, "Legacy objective", "Historical objective",
            expected_sequence=1, idempotency_key="legacy-objective-" + uuid.uuid4().hex,
        )
        task = legacy.create_task(
            project_id, "Legacy task", expected_sequence=2,
            idempotency_key="legacy-task-" + uuid.uuid4().hex,
        )
        decision = legacy.create_decision(
            project_id, "Legacy decision", "Historical rationale",
            expected_sequence=3, idempotency_key="legacy-decision-" + uuid.uuid4().hex,
        )
        evidence = legacy.register_evidence(
            project_id, "REFERENCE", "Legacy evidence", None,
            expected_sequence=4, idempotency_key="legacy-evidence-" + uuid.uuid4().hex,
        )
        session = legacy.create_session(
            project_id, expected_sequence=5,
            idempotency_key="legacy-session-" + uuid.uuid4().hex,
        )

        before_events = _event_integrity(db_admin, project_id)
        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            before_counts = {
                table: conn.execute(
                    sql.SQL("SELECT count(*) AS n FROM pm.{}").format(sql.Identifier(table))
                ).fetchone()["n"]
                for table in (
                    "projects","project_members","memory_events","memory_snapshots",
                    "sessions","objectives","decisions","tasks","evidence",
                    "event_evidence_refs","task_evidence","idempotency_requests",
                )
            }
            before_project = conn.execute(
                """SELECT id,owner_user_id,version,memory_sequence,last_event_hash,created_at
                     FROM pm.projects WHERE id=%s""", (project_id,)
            ).fetchone()
        subprocess.run(
            ["pg_dump", "--format=custom", "--file", str(backup_path), db_admin],
            check=True, capture_output=True, text=True, timeout=120,
        )
        assert backup_path.is_file() and backup_path.stat().st_size > 0

        # The forward migration itself is transactional and records its ledger
        # row in that same transaction.
        _psql(db_admin, ROOT / "sql" / "0002_tenant_foundation.sql")

        after_events = _event_integrity(db_admin, project_id)
        assert after_events == before_events
        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            after_counts = {
                table: conn.execute(
                    sql.SQL("SELECT count(*) AS n FROM pm.{}").format(sql.Identifier(table))
                ).fetchone()["n"]
                for table in before_counts
            }
            after_project = conn.execute(
                """SELECT id,owner_user_id,version,memory_sequence,last_event_hash,created_at,
                          tenant_id
                     FROM pm.projects WHERE id=%s""", (project_id,)
            ).fetchone()
            tenant_membership = conn.execute(
                """SELECT role,status FROM pm.tenant_memberships
                    WHERE tenant_id=%s AND user_id=%s""",
                (after_project["tenant_id"], owner_id),
            ).fetchone()
            ledger = conn.execute(
                "SELECT count(*) AS n FROM public.pm_schema_migrations WHERE version='0002_tenant_foundation'"
            ).fetchone()["n"]
        assert after_counts == before_counts
        assert {k: after_project[k] for k in before_project} == before_project
        assert tenant_membership == {"role": "TENANT_OWNER", "status": "ACTIVE"}
        assert ledger == 1

        # Restoring a pre-M1 backup and applying M1 must produce the same
        # tenant association and exact historical event chain.
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restored_name)))
        restored_admin = make_conninfo(**dict(params, dbname=restored_name))
        subprocess.run(
            ["pg_restore", "--exit-on-error", "--dbname", restored_admin, str(backup_path)],
            check=True, capture_output=True, text=True, timeout=180,
        )
        _psql(restored_admin, ROOT / "sql" / "0002_tenant_foundation.sql")
        assert _event_integrity(restored_admin, project_id) == before_events
        with psycopg.connect(restored_admin, row_factory=dict_row) as conn:
            restored_project = conn.execute(
                "SELECT id,owner_user_id,tenant_id FROM pm.projects WHERE id=%s",
                (project_id,),
            ).fetchone()
            restored_counts = {
                table: conn.execute(
                    sql.SQL("SELECT count(*) AS n FROM pm.{}").format(sql.Identifier(table))
                ).fetchone()["n"]
                for table in before_counts
            }
        assert restored_project["id"] == before_project["id"]
        assert restored_project["owner_user_id"] == before_project["owner_user_id"]
        assert restored_project["tenant_id"] is not None
        assert restored_counts == before_counts

        # The migrated service can recover the original records and snapshot.
        migrated = ProjectManagerService(runtime_dsn=runtime_dsn, verifier_dsn=verifier_dsn)
        recovery = migrated.get_project_recovery(project_id)
        assert recovery is not None
        assert recovery["project"]["id"] == str(project_id)
        assert recovery["objectives"][0]["id"] == objective["objective_id"]
        assert recovery["tasks"][0]["id"] == task["task_id"]
        assert recovery["decisions"][0]["id"] == decision["decision_id"]
        assert recovery["evidence"][0]["id"] == evidence["evidence_id"]
        assert str(recovery["recovery"]["latest_session"]["session_id"]) == str(session["session_id"])
        assert recovery["recovery"]["history"]["integrity"]["valid"] is True
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(db_name))
            )
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(restored_name))
            )
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(runtime_role)))
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(verifier_role)))
