from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import uuid

import psycopg
from psycopg.rows import dict_row
import pytest

from project_manager import ProjectManagerService


def _tenant(admin_dsn: str, user_id: uuid.UUID, slug: str) -> uuid.UUID:
    tenant_id = uuid.uuid4()
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            """INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
               VALUES(%s,%s,%s,'ACTIVE',%s,%s)""",
            (tenant_id, "Tenant " + slug, slug, user_id, user_id),
        )
        conn.execute(
            """INSERT INTO pm.tenant_memberships
                 (tenant_id,user_id,role,status,created_by)
               VALUES(%s,%s,'TENANT_OWNER','ACTIVE',%s)""",
            (tenant_id, user_id, user_id),
        )
    return tenant_id


def _seed_project_member(admin_dsn: str, tenant_id: uuid.UUID,
                         project_id: uuid.UUID, user_id: uuid.UUID,
                         added_by: uuid.UUID, role: str) -> None:
    # This is privileged fixture seeding only. Production application roles
    # cannot write project_members; future collaboration APIs are out of M1.
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute("ALTER TABLE pm.project_members DISABLE TRIGGER USER")
        try:
            conn.execute(
                """INSERT INTO pm.project_members
                     (tenant_id,project_id,user_id,role,added_by)
                   VALUES(%s,%s,%s,%s,%s)""",
                (tenant_id, project_id, user_id, role, added_by),
            )
            conn.execute(
                """INSERT INTO pm.tenant_audit_events
                     (tenant_id,actor_user_id,subject_user_id,event_type,details)
                   VALUES(%s,%s,%s,'project_membership_fixture_seeded',
                          jsonb_build_object('project_id',%s::text,'role',%s::text))""",
                (tenant_id, added_by, user_id, str(project_id), role),
            )
        finally:
            conn.execute("ALTER TABLE pm.project_members ENABLE TRIGGER USER")


def test_tenant_project_boundary_roles_and_cross_tenant_constraints(provision_test_identities):
    users = provision_test_identities
    admin_dsn = os.environ["DATABASE_URL"]
    owner_id = users["pm_runtime_test"]
    outsider_id = users["pm_runtime_other"]
    owner = ProjectManagerService()
    outsider = ProjectManagerService(runtime_dsn=os.environ["PM_OTHER_DSN"])

    tenant_a_project = owner.create_project(
        "Tenant A private", "tenant-a-" + uuid.uuid4().hex[:12],
        idempotency_key="tenant-a-" + uuid.uuid4().hex,
    )
    private_a = uuid.UUID(tenant_a_project["project_id"])
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        tenant_a = conn.execute(
            "SELECT tenant_id FROM pm.projects WHERE id=%s", (private_a,)
        ).fetchone()["tenant_id"]

    # The same human belongs to a second tenant. A missing selector is
    # ambiguous; an explicit selector is accepted only after DB membership.
    tenant_b = _tenant(admin_dsn, outsider_id, "tenant-b-" + uuid.uuid4().hex[:10])
    with pytest.raises(ValueError):
        outsider.create_project(
            "Ambiguous tenant", "ambiguous-" + uuid.uuid4().hex[:12],
            idempotency_key="ambiguous-" + uuid.uuid4().hex,
        )
    project_b_result = outsider.create_project(
        "Tenant B project", "tenant-b-project-" + uuid.uuid4().hex[:10],
        idempotency_key="tenant-b-project-" + uuid.uuid4().hex,
        tenant_id=tenant_b,
    )
    project_b = uuid.UUID(project_b_result["project_id"])

    # Project tenant ownership cannot be reassigned by an application login.
    with psycopg.connect(os.environ["PM_RUNTIME_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute(
                    "UPDATE pm.projects SET tenant_id=%s WHERE id=%s",
                    (tenant_b, private_a),
                )

    # Tenant A owner cannot read, modify, or discover Tenant B's project.
    assert owner.get_project_recovery(project_b) is None
    assert owner.get_project_memory(project_b) is None
    with psycopg.connect(os.environ["PM_RUNTIME_DSN"], row_factory=dict_row) as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM pm.projects WHERE id=%s", (project_b,)
        ).fetchone()["n"] == 0
        changed = conn.execute(
            "UPDATE pm.projects SET name='cross-tenant-write' WHERE id=%s",
            (project_b,),
        )
        assert changed.rowcount == 0
        for table in (
            "objectives", "tasks", "decisions", "memory_events", "sessions",
            "memory_snapshots", "evidence", "event_evidence_refs", "task_evidence",
        ):
            assert conn.execute(
                f"SELECT count(*) AS n FROM pm.{table} WHERE project_id=%s",
                (project_b,),
            ).fetchone()["n"] == 0, table

    # Tenant Admin membership alone does not grant access to this Project.
    assert outsider.get_project_recovery(private_a) is None

    # Explicit VIEWER membership grants read only, never Editor operations.
    viewable_result = owner.create_project(
        "Viewer project", "viewer-" + uuid.uuid4().hex[:12],
        idempotency_key="viewer-project-" + uuid.uuid4().hex,
    )
    viewable = uuid.UUID(viewable_result["project_id"])
    _seed_project_member(admin_dsn, tenant_a, viewable, outsider_id, owner_id, "VIEWER")
    assert outsider.get_project_memory(viewable) is not None
    with pytest.raises(LookupError):
        outsider.create_task(
            viewable, "Viewer must not write", expected_sequence=1,
            idempotency_key="viewer-write-" + uuid.uuid4().hex,
        )
    with psycopg.connect(os.environ["PM_OTHER_DSN"], row_factory=dict_row) as conn:
        changed = conn.execute(
            "UPDATE pm.projects SET name='viewer-write' WHERE id=%s", (viewable,)
        )
        assert changed.rowcount == 0

    # Revoking the explicit Project Membership also removes access immediately,
    # even while the user's Tenant Administrator membership remains active.
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute("ALTER TABLE pm.project_members DISABLE TRIGGER USER")
        try:
            conn.execute(
                """UPDATE pm.project_members
                      SET status='REVOKED',revoked_at=clock_timestamp(),revoked_by=%s,
                          updated_by=%s,updated_at=clock_timestamp()
                    WHERE project_id=%s AND user_id=%s""",
                (owner_id, owner_id, viewable, outsider_id),
            )
            conn.execute(
                """INSERT INTO pm.tenant_audit_events
                     (tenant_id,actor_user_id,subject_user_id,event_type,details)
                   VALUES(%s,%s,%s,'project_membership_revoked',
                          jsonb_build_object('project_id',%s::text))""",
                (tenant_a, owner_id, outsider_id, str(viewable)),
            )
        finally:
            conn.execute("ALTER TABLE pm.project_members ENABLE TRIGGER USER")
    assert outsider.get_project_memory(viewable) is None
    with psycopg.connect(admin_dsn) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute(
                    "DELETE FROM pm.project_members WHERE project_id=%s AND user_id=%s",
                    (viewable, outsider_id),
                )

    # Client GUCs are not identity credentials; session_user remains decisive.
    with psycopg.connect(os.environ["PM_OTHER_DSN"], row_factory=dict_row) as conn:
        conn.execute("SELECT set_config('pm.actor_user_id',%s,false)", (str(owner_id),))
        assert conn.execute(
            "SELECT pm.authenticated_actor() AS actor"
        ).fetchone()["actor"] == outsider_id
        assert conn.execute(
            "SELECT count(*) AS n FROM pm.projects WHERE id=%s", (private_a,)
        ).fetchone()["n"] == 0

    # Client-selected Tenant IDs are selectors only, not ownership authority.
    unassigned_tenant = _tenant(admin_dsn, owner_id, "unassigned-" + uuid.uuid4().hex[:10])
    with pytest.raises(PermissionError):
        outsider.create_project(
            "Forged tenant assignment", "forged-" + uuid.uuid4().hex[:12],
            idempotency_key="forged-" + uuid.uuid4().hex,
            tenant_id=unassigned_tenant,
        )
    with psycopg.connect(admin_dsn) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute("DELETE FROM pm.tenants WHERE id=%s", (unassigned_tenant,))

    # Database composite FKs reject a Project Membership whose tenant does
    # not own that Project, even when the user is a member of both tenants.
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute("ALTER TABLE pm.project_members DISABLE TRIGGER USER")
        try:
            with pytest.raises(psycopg.errors.ForeignKeyViolation):
                with conn.transaction():
                    conn.execute(
                        """INSERT INTO pm.project_members
                             (tenant_id,project_id,user_id,role,added_by)
                           VALUES(%s,%s,%s,'VIEWER',%s)""",
                        (tenant_b, private_a, outsider_id, owner_id),
                    )
        finally:
            conn.execute("ALTER TABLE pm.project_members ENABLE TRIGGER USER")

    # Composite Project-scoped FKs also prevent Event/Evidence and
    # Task/Evidence references from crossing Project boundaries.
    task_a = owner.create_task(
        private_a, "Tenant A task", expected_sequence=1,
        idempotency_key="tenant-a-task-" + uuid.uuid4().hex,
    )
    evidence_b = outsider.register_evidence(
        project_b, "REFERENCE", "Tenant B evidence", None,
        expected_sequence=1, idempotency_key="tenant-b-evidence-" + uuid.uuid4().hex,
    )
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        event_a = conn.execute(
            "SELECT event_id FROM pm.memory_events WHERE project_id=%s ORDER BY project_sequence LIMIT 1",
            (private_a,),
        ).fetchone()["event_id"]
        conn.execute("ALTER TABLE pm.event_evidence_refs DISABLE TRIGGER USER")
        conn.execute("ALTER TABLE pm.task_evidence DISABLE TRIGGER USER")
        try:
            with pytest.raises(psycopg.errors.ForeignKeyViolation):
                with conn.transaction():
                    conn.execute(
                        """INSERT INTO pm.event_evidence_refs(project_id,event_id,evidence_id)
                           VALUES(%s,%s,%s)""",
                        (private_a, event_a, uuid.UUID(evidence_b["evidence_id"])),
                    )
            with pytest.raises(psycopg.errors.ForeignKeyViolation):
                with conn.transaction():
                    conn.execute(
                        """INSERT INTO pm.task_evidence(project_id,task_id,evidence_id,relationship_type)
                           VALUES(%s,%s,%s,'REFERENCE')""",
                        (private_a, uuid.UUID(task_a["task_id"]),
                         uuid.UUID(evidence_b["evidence_id"])),
                    )
        finally:
            conn.execute("ALTER TABLE pm.event_evidence_refs ENABLE TRIGGER USER")
            conn.execute("ALTER TABLE pm.task_evidence ENABLE TRIGGER USER")

    # Avoid leaking extra active memberships into the session-scoped fixture.
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            "UPDATE pm.tenants SET status='DELETED',updated_by=%s WHERE id IN (%s,%s)",
            (owner_id, tenant_b, unassigned_tenant),
        )


def test_revocation_and_tenant_suspension_are_immediate(provision_test_identities):
    users = provision_test_identities
    admin_dsn = os.environ["DATABASE_URL"]
    owner_id = users["pm_runtime_test"]
    outsider_id = users["pm_runtime_other"]
    owner = ProjectManagerService()
    outsider = ProjectManagerService(runtime_dsn=os.environ["PM_OTHER_DSN"])

    project = owner.create_project(
        "Lifecycle project", "lifecycle-" + uuid.uuid4().hex[:12],
        idempotency_key="lifecycle-" + uuid.uuid4().hex,
    )
    project_id = uuid.UUID(project["project_id"])
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        tenant_id = conn.execute(
            "SELECT tenant_id FROM pm.projects WHERE id=%s", (project_id,)
        ).fetchone()["tenant_id"]
    _seed_project_member(admin_dsn, tenant_id, project_id, outsider_id, owner_id, "VIEWER")
    assert outsider.get_project_memory(project_id) is not None
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            """UPDATE pm.tenant_memberships
                  SET status='REVOKED',revoked_at=clock_timestamp(),revoked_by=%s
                WHERE tenant_id=%s AND user_id=%s""",
            (owner_id, tenant_id, outsider_id),
        )
    assert outsider.get_project_recovery(project_id) is None

    # Restore the member, then prove INVITED is also non-authorizing.
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            """UPDATE pm.tenant_memberships
                  SET status='ACTIVE',revoked_at=NULL,revoked_by=NULL
                WHERE tenant_id=%s AND user_id=%s""",
            (tenant_id, outsider_id),
        )
    assert outsider.get_project_memory(project_id) is not None
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            "UPDATE pm.tenant_memberships SET status='INVITED',updated_by=%s WHERE tenant_id=%s AND user_id=%s",
            (owner_id, tenant_id, outsider_id),
        )
    assert outsider.get_project_memory(project_id) is None
    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            "UPDATE pm.tenant_memberships SET status='ACTIVE',updated_by=%s WHERE tenant_id=%s AND user_id=%s",
            (owner_id, tenant_id, outsider_id),
        )
        conn.execute(
            "UPDATE pm.tenants SET status='SUSPENDED',updated_by=%s WHERE id=%s",
            (owner_id, tenant_id),
        )
    assert owner.get_project_memory(project_id) is None
    assert outsider.get_project_memory(project_id) is None

    with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
        conn.execute(
            "UPDATE pm.tenants SET status='ACTIVE',updated_by=%s WHERE id=%s",
            (owner_id, tenant_id),
        )
    assert owner.get_project_memory(project_id) is not None

    for blocked_status in ("DELETION_PENDING", "DELETED", "TOMBSTONED"):
        with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
            conn.execute(
                "UPDATE pm.tenants SET status=%s,updated_by=%s WHERE id=%s",
                (blocked_status, owner_id, tenant_id),
            )
        assert owner.get_project_memory(project_id) is None
        with psycopg.connect(admin_dsn, row_factory=dict_row) as conn:
            conn.execute(
                "UPDATE pm.tenants SET status='ACTIVE',updated_by=%s WHERE id=%s",
                (owner_id, tenant_id),
            )
    assert owner.get_project_memory(project_id) is not None


def test_concurrent_distinct_database_identities_never_bleed(provision_test_identities):
    users = provision_test_identities
    owner_dsn = os.environ["PM_RUNTIME_DSN"]
    other_dsn = os.environ["PM_OTHER_DSN"]
    owner = ProjectManagerService()
    project_a = owner.create_project(
        "Concurrency A", "concurrency-a-" + uuid.uuid4().hex[:10],
        idempotency_key="concurrency-a-" + uuid.uuid4().hex,
    )
    project_a_id = uuid.UUID(project_a["project_id"])
    tenant_b = _tenant(os.environ["DATABASE_URL"], users["pm_runtime_other"],
                       "concurrency-b-" + uuid.uuid4().hex[:10])
    other = ProjectManagerService(runtime_dsn=other_dsn)
    project_b = other.create_project(
        "Concurrency B", "concurrency-b-project-" + uuid.uuid4().hex[:10],
        idempotency_key="concurrency-b-" + uuid.uuid4().hex,
        tenant_id=tenant_b,
    )
    project_b_id = uuid.UUID(project_b["project_id"])

    def probe(dsn: str, expected_actor: uuid.UUID, visible_project: uuid.UUID,
              hidden_project: uuid.UUID, injected_actor: uuid.UUID):
        # Reuse each authenticated connection across many short transactions.
        # The service currently has no shared cross-user pool; each DB LOGIN
        # retains its own physical connection and session_user.
        observations = []
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            for _ in range(40):
                with conn.transaction():
                    conn.execute(
                        "SELECT set_config('pm.actor_user_id',%s,true)",
                        (str(injected_actor),),
                    )
                    actor = conn.execute(
                        "SELECT pm.authenticated_actor() AS actor"
                    ).fetchone()["actor"]
                    visible = conn.execute(
                        "SELECT count(*) AS n FROM pm.projects WHERE id=%s",
                        (visible_project,),
                    ).fetchone()["n"]
                    hidden = conn.execute(
                        "SELECT count(*) AS n FROM pm.projects WHERE id=%s",
                        (hidden_project,),
                    ).fetchone()["n"]
                    observations.append((actor,visible,hidden))
        return observations

    with ThreadPoolExecutor(max_workers=2) as pool:
        owner_future = pool.submit(
            probe, owner_dsn, users["pm_runtime_test"], project_a_id,
            project_b_id, users["pm_runtime_other"],
        )
        other_future = pool.submit(
            probe, other_dsn, users["pm_runtime_other"], project_b_id,
            project_a_id, users["pm_runtime_test"],
        )
        owner_observations = owner_future.result()
        other_observations = other_future.result()

    assert len(owner_observations) == 40
    assert len(other_observations) == 40
    assert all(actor == users["pm_runtime_test"] and visible == 1 and hidden == 0
               for actor,visible,hidden in owner_observations)
    assert all(actor == users["pm_runtime_other"] and visible == 1 and hidden == 0
               for actor,visible,hidden in other_observations)

    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        conn.execute(
            "UPDATE pm.tenants SET status='DELETED',updated_by=%s WHERE id=%s",
            (users["pm_runtime_test"], tenant_b),
        )


def test_database_security_posture_table_owners_bypassrls_and_definers(
    provision_test_identities,
):
    admin_dsn = os.environ["DATABASE_URL"]
    with psycopg.connect(admin_dsn) as conn:
        tables = conn.execute(
            """SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity,r.rolname
                 FROM pg_class c
                 JOIN pg_namespace n ON n.oid=c.relnamespace
                 JOIN pg_roles r ON r.oid=c.relowner
                WHERE n.nspname='pm' AND c.relkind IN ('r','p')"""
        ).fetchall()
        assert tables
        for name, enabled, forced, owner in tables:
            assert owner == "pm_migrator", (name, owner)
            if name not in {"database_identities", "tenant_bootstrap_state"}:
                assert enabled and forced, (name, enabled, forced)

        roles = conn.execute(
            """SELECT rolname,rolsuper,rolbypassrls,rolcanlogin
                 FROM pg_roles
                WHERE rolname IN ('pm_migrator','pm_runtime','pm_verifier')"""
        ).fetchall()
        role_map = {row[0]: row[1:] for row in roles}
        assert role_map["pm_migrator"] == (False, False, False)
        assert role_map["pm_runtime"] == (False, False, False)
        assert role_map["pm_verifier"] == (False, False, False)

        unsafe_logins = conn.execute(
            """WITH RECURSIVE app_members(oid) AS (
                   SELECT oid FROM pg_roles WHERE rolname IN ('pm_runtime','pm_verifier')
                   UNION
                   SELECT m.member FROM pg_auth_members m
                     JOIN app_members a ON a.oid=m.roleid
                 )
                 SELECT r.rolname FROM pg_roles r
                   JOIN app_members a ON a.oid=r.oid
                  WHERE r.rolname NOT IN ('pm_runtime','pm_verifier')
                    AND (r.rolsuper OR r.rolbypassrls)"""
        ).fetchall()
        assert unsafe_logins == []

        definers = conn.execute(
            """SELECT p.proname,r.rolname,p.proconfig
                 FROM pg_proc p
                 JOIN pg_namespace n ON n.oid=p.pronamespace
                 JOIN pg_roles r ON r.oid=p.proowner
                WHERE n.nspname='pm' AND p.prosecdef"""
        ).fetchall()
        assert definers
        for name, owner, config in definers:
            assert owner == "pm_migrator", (name, owner)
            assert any(item.startswith("search_path=") for item in (config or [])), (name, config)

        views = conn.execute(
            """SELECT c.relname,c.relkind FROM pg_class c
                 JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='pm' AND c.relkind IN ('v','m')"""
        ).fetchall()
        assert views == []

        forbidden = [
            ("pm_runtime", "pm.database_identities", "SELECT"),
            ("pm_verifier", "pm.database_identities", "SELECT"),
            ("pm_runtime", "pm.idempotency_requests", "SELECT"),
            ("pm_verifier", "pm.idempotency_requests", "SELECT"),
            ("pm_runtime", "pm.tenant_memberships", "INSERT"),
            ("pm_runtime", "pm.tenant_memberships", "UPDATE"),
            ("pm_runtime", "pm.tenant_memberships", "DELETE"),
            ("pm_runtime", "pm.project_members", "INSERT"),
            ("pm_runtime", "pm.project_members", "UPDATE"),
            ("pm_runtime", "pm.project_members", "DELETE"),
            ("pm_verifier", "pm.projects", "UPDATE"),
            ("pm_verifier", "pm.evidence", "UPDATE"),
        ]
        for role, table, privilege in forbidden:
            assert not conn.execute(
                "SELECT has_table_privilege(%s,%s,%s)", (role, table, privilege)
            ).fetchone()[0], (role, table, privilege)
