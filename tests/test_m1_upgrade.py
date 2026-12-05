from __future__ import annotations

import os
from pathlib import Path
import subprocess
import uuid

import psycopg
import pytest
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
        assert str(recovery["project"]["id"]) == str(project_id)
        assert str(recovery["objectives"][0]["id"]) == str(objective["objective_id"])
        assert str(recovery["tasks"][0]["id"]) == str(task["task_id"])
        assert str(recovery["decisions"][0]["id"]) == str(decision["decision_id"])
        assert str(recovery["evidence"][0]["id"]) == str(evidence["evidence_id"])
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



def test_ambiguous_legacy_owners_fail_closed_with_backup_and_transaction_rollback(
    provision_test_identities, tmp_path: Path
):
    """The migration must stop, preserve the pre-M1 backup, and leave 0001 intact."""
    admin_dsn = os.environ["DATABASE_URL"]
    db_name = "pm_m1_ambiguous_" + uuid.uuid4().hex[:12]
    backup_path = tmp_path / "ambiguous-pre-m1.dump"
    role_a = "pm_m1_amb_a_" + uuid.uuid4().hex[:8]
    role_b = "pm_m1_amb_b_" + uuid.uuid4().hex[:8]
    password_a = uuid.uuid4().hex + "Aa1!"
    password_b = uuid.uuid4().hex + "Bb2!"
    user_a, user_b = uuid.uuid4(), uuid.uuid4()

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_runtime").format(
                sql.Identifier(role_a), sql.Literal(password_a)
            )
        )
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_runtime").format(
                sql.Identifier(role_b), sql.Literal(password_b)
            )
        )

    params = conninfo_to_dict(admin_dsn)
    params["dbname"] = db_name
    db_admin = make_conninfo(**params)
    try:
        _psql(db_admin, ROOT / "sql" / "0001_migration.sql")
        with psycopg.connect(db_admin) as conn:
            conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,'https://m1-ambiguous.invalid','owner-a'),
                         (%s,'https://m1-ambiguous.invalid','owner-b')""",
                (user_a,user_b),
            )
            conn.execute(
                """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                   VALUES(%s,%s,'RUNTIME'),(%s,%s,'RUNTIME')""",
                (role_a,user_a,role_b,user_b),
            )
            conn.execute(
                """CREATE TABLE public.pm_schema_migrations(
                     version text PRIMARY KEY,
                     applied_at timestamptz NOT NULL DEFAULT clock_timestamp())"""
            )
            conn.execute(
                "INSERT INTO public.pm_schema_migrations(version) VALUES('0001_initial')"
            )
            conn.execute("ALTER TABLE pm.projects DISABLE TRIGGER USER")
            conn.execute("ALTER TABLE pm.project_members DISABLE TRIGGER USER")
            project_a, project_b = uuid.uuid4(), uuid.uuid4()
            conn.execute(
                """INSERT INTO pm.projects(id,name,slug,owner_user_id)
                   VALUES(%s,'Legacy A',%s,%s),(%s,'Legacy B',%s,%s)""",
                (project_a,"legacy-a-"+uuid.uuid4().hex[:10],user_a,
                 project_b,"legacy-b-"+uuid.uuid4().hex[:10],user_b),
            )
            conn.execute(
                """INSERT INTO pm.project_members(project_id,user_id,role,added_by)
                   VALUES(%s,%s,'OWNER',%s),(%s,%s,'OWNER',%s)""",
                (project_a,user_a,user_a,project_b,user_b,user_b),
            )
            conn.execute("ALTER TABLE pm.projects ENABLE TRIGGER USER")
            conn.execute("ALTER TABLE pm.project_members ENABLE TRIGGER USER")

        env = dict(os.environ)
        env.pop("DATABASE_URL_FILE", None)
        env["DATABASE_URL"] = db_admin
        env["PM_M1_BACKUP_PATH"] = str(backup_path)
        result = subprocess.run(
            ["sh", str(ROOT / "scripts" / "migrate.sh")],
            env=env, capture_output=True, text=True, timeout=240,
        )
        assert result.returncode != 0
        assert "M1_BOOTSTRAP_AMBIGUOUS" in (result.stdout + result.stderr)
        assert backup_path.is_file() and backup_path.stat().st_size > 0

        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            assert conn.execute("SELECT to_regclass('pm.tenants') AS value").fetchone()["value"] is None
            assert not conn.execute(
                """SELECT EXISTS (
                     SELECT 1 FROM information_schema.columns
                      WHERE table_schema='pm' AND table_name='projects'
                        AND column_name='tenant_id') AS present"""
            ).fetchone()["present"]
            projects = conn.execute(
                "SELECT id,owner_user_id FROM pm.projects ORDER BY id"
            ).fetchall()
            memberships = conn.execute(
                "SELECT project_id,user_id,role FROM pm.project_members ORDER BY project_id"
            ).fetchall()
            ledger = conn.execute(
                "SELECT version FROM public.pm_schema_migrations ORDER BY version"
            ).fetchall()
        assert {row["id"] for row in projects} == {project_a,project_b}
        assert {row["owner_user_id"] for row in projects} == {user_a,user_b}
        assert len(memberships) == 2
        assert ledger == [{"version":"0001_initial"}]
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(db_name))
            )
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role_a)))
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role_b)))



def test_fresh_single_identity_bootstrap_and_explicit_second_user_membership(
    provision_test_identities,
):
    admin_dsn = os.environ["DATABASE_URL"]
    db_name = "pm_m1_fresh_" + uuid.uuid4().hex[:12]
    role_a = "pm_m1_fresh_a_" + uuid.uuid4().hex[:8]
    role_b = "pm_m1_fresh_b_" + uuid.uuid4().hex[:8]
    password_a = uuid.uuid4().hex + "Aa1!"
    password_b = uuid.uuid4().hex + "Bb2!"
    user_a, user_b = uuid.uuid4(), uuid.uuid4()

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_runtime").format(
                sql.Identifier(role_a), sql.Literal(password_a)
            )
        )
    params = conninfo_to_dict(admin_dsn)
    params["dbname"] = db_name
    db_admin = make_conninfo(**params)
    runtime_a = make_conninfo(**dict(params,user=role_a,password=password_a))
    try:
        _psql(db_admin, ROOT / "sql" / "0001_migration.sql")
        with psycopg.connect(db_admin) as conn:
            conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,'https://m1-fresh.invalid','user-a')""",
                (user_a,),
            )
            conn.execute(
                """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                   VALUES(%s,%s,'RUNTIME')""",
                (role_a,user_a),
            )
            conn.execute(
                """CREATE TABLE public.pm_schema_migrations(
                     version text PRIMARY KEY,
                     applied_at timestamptz NOT NULL DEFAULT clock_timestamp())"""
            )
            conn.execute(
                "INSERT INTO public.pm_schema_migrations(version) VALUES('0001_initial')"
            )
        _psql(db_admin, ROOT / "sql" / "0002_tenant_foundation.sql")

        service_a = ProjectManagerService(runtime_dsn=runtime_a)
        first = service_a.create_project(
            "First workspace project", "first-" + uuid.uuid4().hex[:12],
            idempotency_key="first-" + uuid.uuid4().hex,
        )
        first_project = uuid.UUID(first["project_id"])
        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            tenant_id = conn.execute(
                "SELECT tenant_id FROM pm.projects WHERE id=%s", (first_project,)
            ).fetchone()["tenant_id"]
            owner_membership = conn.execute(
                """SELECT role,status FROM pm.tenant_memberships
                    WHERE tenant_id=%s AND user_id=%s""",
                (tenant_id,user_a),
            ).fetchone()
        assert owner_membership == {"role":"TENANT_OWNER","status":"ACTIVE"}

        # A second mapped DB identity cannot claim a second implicit Tenant.
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE pm_runtime").format(
                    sql.Identifier(role_b), sql.Literal(password_b)
                )
            )
        runtime_b = make_conninfo(**dict(params,user=role_b,password=password_b))
        with psycopg.connect(db_admin) as conn:
            conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,'https://m1-fresh.invalid','user-b')""",
                (user_b,),
            )
            conn.execute(
                """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                   VALUES(%s,%s,'RUNTIME')""",
                (role_b,user_b),
            )
        service_b = ProjectManagerService(runtime_dsn=runtime_b)
        with pytest.raises(PermissionError):
            service_b.create_project(
                "Unassigned user project", "unassigned-" + uuid.uuid4().hex[:12],
                idempotency_key="unassigned-" + uuid.uuid4().hex,
            )

        # Once an administrator explicitly provisions Tenant Membership,
        # the second user may create a Project in that Tenant.
        with psycopg.connect(db_admin) as conn:
            conn.execute(
                """INSERT INTO pm.tenant_memberships
                     (tenant_id,user_id,role,status,created_by)
                   VALUES(%s,%s,'TENANT_MEMBER','ACTIVE',%s)""",
                (tenant_id,user_b,user_a),
            )
        second = service_b.create_project(
            "Explicitly assigned project", "assigned-" + uuid.uuid4().hex[:12],
            idempotency_key="assigned-" + uuid.uuid4().hex,
            tenant_id=tenant_id,
        )
        with psycopg.connect(db_admin, row_factory=dict_row) as conn:
            second_row = conn.execute(
                "SELECT tenant_id,owner_user_id FROM pm.projects WHERE id=%s",
                (uuid.UUID(second["project_id"]),),
            ).fetchone()
        assert second_row == {"tenant_id":tenant_id,"owner_user_id":user_b}
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(db_name))
            )
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role_a)))
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role_b)))
