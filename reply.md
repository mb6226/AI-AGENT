========================= 1 failed, 2 passed in 9.10s ==========================
cyrus@Cyrus:~/AI-AGENT$ cd ~/AI-AGENT

echo "========== AMBIGUOUS OWNER TEST =========="
sed -n '240,350p' tests/test_m1_upgrade.py

echo "========== MIGRATION OWNER LOGIC =========="
grep -nEi -C 5 'owner|ambiguous|legacy|identity|tenant|count|raise|exception' sql/0002_tenant_foundation.sql scripts/migrate.sh
========== AMBIGUOUS OWNER TEST ==========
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
========== MIGRATION OWNER LOGIC ==========
sql/0002_tenant_foundation.sql:1:-- M1: tenant schema, immutable legacy bootstrap, and tenant-aware RLS.
sql/0002_tenant_foundation.sql-2--- PostgreSQL 16+. Forward-only. Run through scripts/migrate.sh with a pre-M1 backup.
sql/0002_tenant_foundation.sql-3-BEGIN;
sql/0002_tenant_foundation.sql-4-
sql/0002_tenant_foundation.sql-5-DO $$
sql/0002_tenant_foundation.sql-6-BEGIN
sql/0002_tenant_foundation.sql-7-  IF current_setting('server_version_num')::integer < 160000 THEN
sql/0002_tenant_foundation.sql:8:    RAISE EXCEPTION 'PostgreSQL 16+ required';
sql/0002_tenant_foundation.sql-9-  END IF;
sql/0002_tenant_foundation.sql-10-  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='pm_migrator'
sql/0002_tenant_foundation.sql-11-                 AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls) THEN
sql/0002_tenant_foundation.sql:12:    RAISE EXCEPTION 'Safe pm_migrator role is required';
sql/0002_tenant_foundation.sql-13-  END IF;
sql/0002_tenant_foundation.sql:14:  IF to_regclass('pm.tenants') IS NOT NULL THEN
sql/0002_tenant_foundation.sql:15:    RAISE EXCEPTION 'M1 tenant schema already exists without migration ledger; investigate manually';
sql/0002_tenant_foundation.sql-16-  END IF;
sql/0002_tenant_foundation.sql-17-END $$;
sql/0002_tenant_foundation.sql-18-
sql/0002_tenant_foundation.sql-19-SET ROLE pm_migrator;
sql/0002_tenant_foundation.sql-20-
sql/0002_tenant_foundation.sql:21:CREATE TABLE pm.tenants (
sql/0002_tenant_foundation.sql-22-  id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
sql/0002_tenant_foundation.sql-23-  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
sql/0002_tenant_foundation.sql-24-  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),
sql/0002_tenant_foundation.sql-25-  status text NOT NULL DEFAULT 'ACTIVE'
sql/0002_tenant_foundation.sql-26-    CHECK (status IN ('ACTIVE','SUSPENDED','DELETION_PENDING','DELETED','TOMBSTONED')),
--
sql/0002_tenant_foundation.sql-28-  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
sql/0002_tenant_foundation.sql-29-  created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-30-  updated_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT
sql/0002_tenant_foundation.sql-31-);
sql/0002_tenant_foundation.sql-32-
sql/0002_tenant_foundation.sql:33:CREATE TABLE pm.tenant_memberships (
sql/0002_tenant_foundation.sql:34:  tenant_id uuid NOT NULL REFERENCES pm.tenants(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-35-  user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql:36:  role text NOT NULL CHECK (role IN ('TENANT_OWNER','TENANT_ADMIN','TENANT_MEMBER')),
sql/0002_tenant_foundation.sql-37-  status text NOT NULL DEFAULT 'ACTIVE'
sql/0002_tenant_foundation.sql-38-    CHECK (status IN ('INVITED','PENDING','ACTIVE','SUSPENDED','REVOKED','EXPIRED')),
sql/0002_tenant_foundation.sql-39-  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
sql/0002_tenant_foundation.sql-40-  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
sql/0002_tenant_foundation.sql-41-  created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-42-  updated_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-43-  revoked_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-44-  revoked_at timestamptz,
sql/0002_tenant_foundation.sql:45:  PRIMARY KEY (tenant_id,user_id),
sql/0002_tenant_foundation.sql-46-  CHECK ((status='REVOKED' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL)
sql/0002_tenant_foundation.sql-47-      OR (status<>'REVOKED' AND revoked_at IS NULL AND revoked_by IS NULL))
sql/0002_tenant_foundation.sql-48-);
sql/0002_tenant_foundation.sql:49:CREATE UNIQUE INDEX uq_tenant_single_active_owner
sql/0002_tenant_foundation.sql:50:  ON pm.tenant_memberships(tenant_id)
sql/0002_tenant_foundation.sql:51:  WHERE role='TENANT_OWNER' AND status='ACTIVE';
sql/0002_tenant_foundation.sql:52:CREATE INDEX ix_tenant_memberships_user_status
sql/0002_tenant_foundation.sql:53:  ON pm.tenant_memberships(user_id,status,tenant_id);
sql/0002_tenant_foundation.sql-54-
sql/0002_tenant_foundation.sql:55:CREATE TABLE pm.tenant_audit_events (
sql/0002_tenant_foundation.sql-56-  id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
sql/0002_tenant_foundation.sql:57:  tenant_id uuid NOT NULL REFERENCES pm.tenants(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-58-  actor_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-59-  subject_user_id uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-60-  event_type text NOT NULL,
sql/0002_tenant_foundation.sql-61-  details jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details)='object'),
sql/0002_tenant_foundation.sql-62-  recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
sql/0002_tenant_foundation.sql-63-);
sql/0002_tenant_foundation.sql:64:CREATE INDEX ix_tenant_audit_events_tenant_time
sql/0002_tenant_foundation.sql:65:  ON pm.tenant_audit_events(tenant_id,recorded_at,id);
sql/0002_tenant_foundation.sql-66-
sql/0002_tenant_foundation.sql-67--- A single deployment bootstrap is allowed only once. This metadata row is
sql/0002_tenant_foundation.sql:68:-- not tenant content and is readable only by the non-login function owner.
sql/0002_tenant_foundation.sql:69:CREATE TABLE pm.tenant_bootstrap_state (
sql/0002_tenant_foundation.sql-70-  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
sql/0002_tenant_foundation.sql-71-  initialized boolean NOT NULL DEFAULT false
sql/0002_tenant_foundation.sql-72-);
sql/0002_tenant_foundation.sql:73:INSERT INTO pm.tenant_bootstrap_state(singleton,initialized) VALUES(true,false);
sql/0002_tenant_foundation.sql:74:REVOKE ALL ON pm.tenant_bootstrap_state FROM PUBLIC,pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-75-
sql/0002_tenant_foundation.sql:76:CREATE FUNCTION pm.mark_tenant_bootstrap_initialized()
sql/0002_tenant_foundation.sql-77-RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-78-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-79-AS $$
sql/0002_tenant_foundation.sql-80-BEGIN
sql/0002_tenant_foundation.sql:81:  UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
sql/0002_tenant_foundation.sql-82-  RETURN NEW;
sql/0002_tenant_foundation.sql-83-END;
sql/0002_tenant_foundation.sql-84-$$;
sql/0002_tenant_foundation.sql:85:CREATE TRIGGER trg_tenant_bootstrap_initialized
sql/0002_tenant_foundation.sql:86:AFTER INSERT ON pm.tenants
sql/0002_tenant_foundation.sql:87:FOR EACH ROW EXECUTE FUNCTION pm.mark_tenant_bootstrap_initialized();
sql/0002_tenant_foundation.sql-88-
sql/0002_tenant_foundation.sql:89:ALTER TABLE pm.projects ADD COLUMN tenant_id uuid;
sql/0002_tenant_foundation.sql:90:ALTER TABLE pm.project_members ADD COLUMN tenant_id uuid;
sql/0002_tenant_foundation.sql-91-ALTER TABLE pm.project_members
sql/0002_tenant_foundation.sql-92-  ADD COLUMN status text NOT NULL DEFAULT 'ACTIVE'
sql/0002_tenant_foundation.sql-93-    CHECK (status IN ('ACTIVE','REVOKED')),
sql/0002_tenant_foundation.sql-94-  ADD COLUMN updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
sql/0002_tenant_foundation.sql-95-  ADD COLUMN updated_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-96-  ADD COLUMN revoked_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql-97-  ADD COLUMN revoked_at timestamptz,
sql/0002_tenant_foundation.sql-98-  ADD CONSTRAINT ck_project_member_revocation
sql/0002_tenant_foundation.sql-99-    CHECK ((status='REVOKED' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL)
sql/0002_tenant_foundation.sql-100-        OR (status='ACTIVE' AND revoked_at IS NULL AND revoked_by IS NULL)),
sql/0002_tenant_foundation.sql:101:  ADD CONSTRAINT ck_project_owner_membership_active
sql/0002_tenant_foundation.sql:102:    CHECK (role<>'OWNER' OR status='ACTIVE');
sql/0002_tenant_foundation.sql-103-
sql/0002_tenant_foundation.sql:104:-- Preserve the exact historical aggregate representation: tenant_id is
sql/0002_tenant_foundation.sql-105--- authorization metadata, not a retroactive change to Project event payloads.
sql/0002_tenant_foundation.sql-106-CREATE OR REPLACE FUNCTION pm.aggregate_state(p_project uuid,p_type text,p_id uuid)
sql/0002_tenant_foundation.sql-107-RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
sql/0002_tenant_foundation.sql-108-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-109-AS $$
sql/0002_tenant_foundation.sql-110-DECLARE v jsonb;
sql/0002_tenant_foundation.sql-111-BEGIN
sql/0002_tenant_foundation.sql-112-  CASE p_type
sql/0002_tenant_foundation.sql-113-    WHEN 'PROJECT' THEN
sql/0002_tenant_foundation.sql:114:      SELECT to_jsonb(x)-ARRAY['memory_sequence','last_event_hash','created_at','tenant_id']
sql/0002_tenant_foundation.sql-115-        INTO v FROM pm.projects x WHERE x.id=p_id AND x.id=p_project;
sql/0002_tenant_foundation.sql-116-    WHEN 'SESSION' THEN
sql/0002_tenant_foundation.sql-117-      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.sessions x
sql/0002_tenant_foundation.sql-118-       WHERE x.id=p_id AND x.project_id=p_project;
sql/0002_tenant_foundation.sql-119-    WHEN 'OBJECTIVE' THEN
--
sql/0002_tenant_foundation.sql-126-      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.tasks x
sql/0002_tenant_foundation.sql-127-       WHERE x.id=p_id AND x.project_id=p_project;
sql/0002_tenant_foundation.sql-128-    WHEN 'EVIDENCE' THEN
sql/0002_tenant_foundation.sql-129-      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.evidence x
sql/0002_tenant_foundation.sql-130-       WHERE x.id=p_id AND x.project_id=p_project;
sql/0002_tenant_foundation.sql:131:    ELSE RAISE EXCEPTION 'UNKNOWN_AGGREGATE_TYPE';
sql/0002_tenant_foundation.sql-132-  END CASE;
sql/0002_tenant_foundation.sql-133-  RETURN v;
sql/0002_tenant_foundation.sql-134-END;
sql/0002_tenant_foundation.sql-135-$$;
sql/0002_tenant_foundation.sql-136-
sql/0002_tenant_foundation.sql:137:-- Legacy data updates must not invoke application-actor guards: the migration
sql/0002_tenant_foundation.sql-138--- runs under the trusted administrator, not an end-user session_user.
sql/0002_tenant_foundation.sql-139-ALTER TABLE pm.projects DISABLE TRIGGER USER;
sql/0002_tenant_foundation.sql-140-ALTER TABLE pm.project_members DISABLE TRIGGER USER;
sql/0002_tenant_foundation.sql-141-
sql/0002_tenant_foundation.sql:142:-- Deterministic legacy bootstrap. Existing project ownership is accepted only
sql/0002_tenant_foundation.sql:143:-- when every project has the same owner and that owner is backed by exactly
sql/0002_tenant_foundation.sql:144:-- one distinct enabled RUNTIME identity. Otherwise the transaction aborts.
sql/0002_tenant_foundation.sql-145-DO $$
sql/0002_tenant_foundation.sql-146-DECLARE
sql/0002_tenant_foundation.sql-147-  v_projects bigint;
sql/0002_tenant_foundation.sql:148:  v_owner_count bigint;
sql/0002_tenant_foundation.sql-149-  v_runtime_users bigint;
sql/0002_tenant_foundation.sql:150:  v_owner uuid;
sql/0002_tenant_foundation.sql:151:  v_tenant uuid;
sql/0002_tenant_foundation.sql-152-BEGIN
sql/0002_tenant_foundation.sql:153:  SELECT count(*) INTO v_projects FROM pm.projects;
sql/0002_tenant_foundation.sql-154-  IF v_projects > 0 THEN
sql/0002_tenant_foundation.sql:155:    SELECT count(DISTINCT owner_user_id), min(owner_user_id::text)::uuid
sql/0002_tenant_foundation.sql:156:      INTO v_owner_count,v_owner FROM pm.projects;
sql/0002_tenant_foundation.sql:157:    IF v_owner_count <> 1 THEN
sql/0002_tenant_foundation.sql:158:      RAISE EXCEPTION 'M1_BOOTSTRAP_AMBIGUOUS: existing projects have multiple human owners';
sql/0002_tenant_foundation.sql-159-    END IF;
sql/0002_tenant_foundation.sql:160:    SELECT count(DISTINCT user_id) INTO v_runtime_users
sql/0002_tenant_foundation.sql-161-      FROM pm.database_identities
sql/0002_tenant_foundation.sql:162:     WHERE enabled AND identity_kind='RUNTIME';
sql/0002_tenant_foundation.sql-163-    IF v_runtime_users <> 1 OR NOT EXISTS (
sql/0002_tenant_foundation.sql-164-      SELECT 1 FROM pm.database_identities
sql/0002_tenant_foundation.sql:165:       WHERE enabled AND identity_kind='RUNTIME' AND user_id=v_owner
sql/0002_tenant_foundation.sql-166-    ) THEN
sql/0002_tenant_foundation.sql:167:      RAISE EXCEPTION 'M1_BOOTSTRAP_AMBIGUOUS: one trusted enabled RUNTIME identity matching the existing project owner is required';
sql/0002_tenant_foundation.sql-168-    END IF;
sql/0002_tenant_foundation.sql-169-    IF EXISTS (
sql/0002_tenant_foundation.sql-170-      SELECT 1 FROM pm.projects p
sql/0002_tenant_foundation.sql-171-      WHERE NOT EXISTS (
sql/0002_tenant_foundation.sql-172-        SELECT 1 FROM pm.project_members m
sql/0002_tenant_foundation.sql:173:         WHERE m.project_id=p.id AND m.user_id=p.owner_user_id AND m.role='OWNER'
sql/0002_tenant_foundation.sql-174-      )
sql/0002_tenant_foundation.sql-175-    ) THEN
sql/0002_tenant_foundation.sql:176:      RAISE EXCEPTION 'M1_BOOTSTRAP_INVALID: project owner and OWNER membership disagree';
sql/0002_tenant_foundation.sql-177-    END IF;
sql/0002_tenant_foundation.sql-178-
sql/0002_tenant_foundation.sql:179:    v_tenant:=public.gen_random_uuid();
sql/0002_tenant_foundation.sql:180:    INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
sql/0002_tenant_foundation.sql:181:    VALUES(v_tenant,'Legacy Bootstrap Workspace',
sql/0002_tenant_foundation.sql:182:           'legacy-'||substr(replace(v_tenant::text,'-',''),1,16),
sql/0002_tenant_foundation.sql:183:           'ACTIVE',v_owner,v_owner);
sql/0002_tenant_foundation.sql:184:    INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
sql/0002_tenant_foundation.sql:185:    VALUES(v_tenant,v_owner,'TENANT_OWNER','ACTIVE',v_owner);
sql/0002_tenant_foundation.sql:186:    INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
sql/0002_tenant_foundation.sql:187:    SELECT v_tenant,m.user_id,'TENANT_MEMBER','ACTIVE',v_owner
sql/0002_tenant_foundation.sql:188:      FROM (SELECT DISTINCT user_id FROM pm.project_members WHERE user_id<>v_owner) m;
sql/0002_tenant_foundation.sql:189:    UPDATE pm.projects SET tenant_id=v_tenant;
sql/0002_tenant_foundation.sql:190:    UPDATE pm.project_members SET tenant_id=v_tenant;
sql/0002_tenant_foundation.sql:191:    UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
sql/0002_tenant_foundation.sql-192-  END IF;
sql/0002_tenant_foundation.sql-193-END $$;
sql/0002_tenant_foundation.sql-194-
sql/0002_tenant_foundation.sql-195-ALTER TABLE pm.projects ENABLE TRIGGER USER;
sql/0002_tenant_foundation.sql-196-ALTER TABLE pm.project_members ENABLE TRIGGER USER;
sql/0002_tenant_foundation.sql-197-
sql/0002_tenant_foundation.sql-198-ALTER TABLE pm.projects
sql/0002_tenant_foundation.sql:199:  ALTER COLUMN tenant_id SET NOT NULL,
sql/0002_tenant_foundation.sql:200:  ADD CONSTRAINT fk_projects_tenant
sql/0002_tenant_foundation.sql:201:    FOREIGN KEY(tenant_id) REFERENCES pm.tenants(id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql:202:  ADD CONSTRAINT uq_projects_tenant_id UNIQUE(tenant_id,id);
sql/0002_tenant_foundation.sql-203-
sql/0002_tenant_foundation.sql-204-ALTER TABLE pm.project_members
sql/0002_tenant_foundation.sql:205:  ALTER COLUMN tenant_id SET NOT NULL,
sql/0002_tenant_foundation.sql:206:  ADD CONSTRAINT fk_project_members_project_tenant
sql/0002_tenant_foundation.sql:207:    FOREIGN KEY(tenant_id,project_id) REFERENCES pm.projects(tenant_id,id) ON DELETE RESTRICT,
sql/0002_tenant_foundation.sql:208:  ADD CONSTRAINT fk_project_members_tenant_user
sql/0002_tenant_foundation.sql:209:    FOREIGN KEY(tenant_id,user_id) REFERENCES pm.tenant_memberships(tenant_id,user_id) ON DELETE RESTRICT;
sql/0002_tenant_foundation.sql-210-
sql/0002_tenant_foundation.sql:211:-- Tenant membership predicates always derive the actor from session_user.
sql/0002_tenant_foundation.sql:212:CREATE FUNCTION pm.is_active_tenant_member(p_tenant uuid)
sql/0002_tenant_foundation.sql-213-RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
sql/0002_tenant_foundation.sql-214-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-215-AS $$
sql/0002_tenant_foundation.sql-216-  SELECT EXISTS (
sql/0002_tenant_foundation.sql-217-    SELECT 1
sql/0002_tenant_foundation.sql:218:      FROM pm.tenant_memberships tm
sql/0002_tenant_foundation.sql:219:      JOIN pm.tenants t ON t.id=tm.tenant_id
sql/0002_tenant_foundation.sql:220:     WHERE tm.tenant_id=p_tenant
sql/0002_tenant_foundation.sql-221-       AND tm.user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql-222-       AND tm.status='ACTIVE'
sql/0002_tenant_foundation.sql-223-       AND t.status='ACTIVE'
sql/0002_tenant_foundation.sql-224-  );
sql/0002_tenant_foundation.sql-225-$$;
sql/0002_tenant_foundation.sql-226-
sql/0002_tenant_foundation.sql:227:CREATE FUNCTION pm.has_tenant_role(p_tenant uuid,p_roles text[])
sql/0002_tenant_foundation.sql-228-RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
sql/0002_tenant_foundation.sql-229-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-230-AS $$
sql/0002_tenant_foundation.sql-231-  SELECT EXISTS (
sql/0002_tenant_foundation.sql-232-    SELECT 1
sql/0002_tenant_foundation.sql:233:      FROM pm.tenant_memberships tm
sql/0002_tenant_foundation.sql:234:      JOIN pm.tenants t ON t.id=tm.tenant_id
sql/0002_tenant_foundation.sql:235:     WHERE tm.tenant_id=p_tenant
sql/0002_tenant_foundation.sql-236-       AND tm.user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql-237-       AND tm.status='ACTIVE'
sql/0002_tenant_foundation.sql-238-       AND t.status='ACTIVE'
sql/0002_tenant_foundation.sql-239-       AND tm.role=ANY(p_roles)
sql/0002_tenant_foundation.sql-240-  );
--
sql/0002_tenant_foundation.sql-251-    RETURN false;
sql/0002_tenant_foundation.sql-252-  END IF;
sql/0002_tenant_foundation.sql-253-  RETURN EXISTS (
sql/0002_tenant_foundation.sql-254-    SELECT 1
sql/0002_tenant_foundation.sql-255-      FROM pm.project_members m
sql/0002_tenant_foundation.sql:256:      JOIN pm.tenant_memberships tm
sql/0002_tenant_foundation.sql:257:        ON tm.tenant_id=m.tenant_id AND tm.user_id=m.user_id
sql/0002_tenant_foundation.sql:258:      JOIN pm.tenants t ON t.id=m.tenant_id
sql/0002_tenant_foundation.sql-259-     WHERE m.project_id=p_project
sql/0002_tenant_foundation.sql-260-       AND m.user_id=p_actor
sql/0002_tenant_foundation.sql-261-       AND m.role=ANY(p_allowed)
sql/0002_tenant_foundation.sql-262-       AND m.status='ACTIVE'
sql/0002_tenant_foundation.sql-263-       AND tm.status='ACTIVE'
sql/0002_tenant_foundation.sql-264-       AND t.status='ACTIVE'
sql/0002_tenant_foundation.sql-265-  );
sql/0002_tenant_foundation.sql-266-END;
sql/0002_tenant_foundation.sql-267-$$;
sql/0002_tenant_foundation.sql-268-
sql/0002_tenant_foundation.sql:269:-- Optional tenant_id is a selector, never a capability. If omitted, exactly
sql/0002_tenant_foundation.sql:270:-- one active membership is required. The first legacy/single-user request may
sql/0002_tenant_foundation.sql:271:-- create one bootstrap tenant only when no tenant exists anywhere.
sql/0002_tenant_foundation.sql:272:CREATE FUNCTION pm.resolve_actor_tenant(p_tenant uuid DEFAULT NULL)
sql/0002_tenant_foundation.sql-273-RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER
sql/0002_tenant_foundation.sql-274-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-275-AS $$
sql/0002_tenant_foundation.sql-276-DECLARE
sql/0002_tenant_foundation.sql-277-  v_actor uuid;
sql/0002_tenant_foundation.sql:278:  v_count bigint;
sql/0002_tenant_foundation.sql:279:  v_tenant uuid;
sql/0002_tenant_foundation.sql-280-  v_initialized boolean;
sql/0002_tenant_foundation.sql:281:  v_runtime_count bigint;
sql/0002_tenant_foundation.sql-282-  v_runtime_user uuid;
sql/0002_tenant_foundation.sql-283-BEGIN
sql/0002_tenant_foundation.sql:284:  v_actor:=pm.require_runtime_identity();
sql/0002_tenant_foundation.sql:285:  IF p_tenant IS NOT NULL THEN
sql/0002_tenant_foundation.sql:286:    IF NOT pm.is_active_tenant_member(p_tenant) THEN
sql/0002_tenant_foundation.sql:287:      RAISE EXCEPTION 'TENANT_MEMBERSHIP_REQUIRED' USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-288-    END IF;
sql/0002_tenant_foundation.sql:289:    RETURN p_tenant;
sql/0002_tenant_foundation.sql-290-  END IF;
sql/0002_tenant_foundation.sql-291-
sql/0002_tenant_foundation.sql:292:  SELECT count(*),min(tm.tenant_id::text)::uuid
sql/0002_tenant_foundation.sql:293:    INTO v_count,v_tenant
sql/0002_tenant_foundation.sql:294:    FROM pm.tenant_memberships tm
sql/0002_tenant_foundation.sql:295:    JOIN pm.tenants t ON t.id=tm.tenant_id
sql/0002_tenant_foundation.sql-296-   WHERE tm.user_id=v_actor AND tm.status='ACTIVE' AND t.status='ACTIVE';
sql/0002_tenant_foundation.sql:297:  IF v_count=1 THEN RETURN v_tenant; END IF;
sql/0002_tenant_foundation.sql:298:  IF v_count>1 THEN
sql/0002_tenant_foundation.sql:299:    RAISE EXCEPTION 'TENANT_SELECTION_REQUIRED' USING ERRCODE='22023';
sql/0002_tenant_foundation.sql-300-  END IF;
sql/0002_tenant_foundation.sql-301-
sql/0002_tenant_foundation.sql:302:  PERFORM pg_advisory_xact_lock(hashtextextended('pm:m1:bootstrap-tenant',0));
sql/0002_tenant_foundation.sql-303-  SELECT initialized INTO v_initialized
sql/0002_tenant_foundation.sql:304:    FROM pm.tenant_bootstrap_state WHERE singleton FOR UPDATE;
sql/0002_tenant_foundation.sql:305:  IF v_initialized OR EXISTS (SELECT 1 FROM pm.tenants) THEN
sql/0002_tenant_foundation.sql:306:    RAISE EXCEPTION 'ACTIVE_TENANT_MEMBERSHIP_REQUIRED' USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-307-  END IF;
sql/0002_tenant_foundation.sql-308-
sql/0002_tenant_foundation.sql-309-  -- Never let the first request arbitrarily claim an existing deployment.
sql/0002_tenant_foundation.sql:310:  -- Bootstrap is allowed only when trusted DB identity records prove that
sql/0002_tenant_foundation.sql-311-  -- exactly one enabled RUNTIME human exists and it is the current actor.
sql/0002_tenant_foundation.sql:312:  SELECT count(DISTINCT user_id),min(user_id::text)::uuid
sql/0002_tenant_foundation.sql:313:    INTO v_runtime_count,v_runtime_user
sql/0002_tenant_foundation.sql-314-    FROM pm.database_identities
sql/0002_tenant_foundation.sql:315:   WHERE enabled AND identity_kind='RUNTIME';
sql/0002_tenant_foundation.sql:316:  IF v_runtime_count<>1 OR v_runtime_user IS DISTINCT FROM v_actor THEN
sql/0002_tenant_foundation.sql:317:    RAISE EXCEPTION 'TENANT_BOOTSTRAP_AMBIGUOUS: exactly one enabled RUNTIME identity is required'
sql/0002_tenant_foundation.sql-318-      USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-319-  END IF;
sql/0002_tenant_foundation.sql-320-
sql/0002_tenant_foundation.sql:321:  v_tenant:=public.gen_random_uuid();
sql/0002_tenant_foundation.sql:322:  INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
sql/0002_tenant_foundation.sql:323:  VALUES(v_tenant,'Workspace',
sql/0002_tenant_foundation.sql-324-         'workspace-'||substr(replace(v_actor::text,'-',''),1,16),
sql/0002_tenant_foundation.sql-325-         'ACTIVE',v_actor,v_actor);
sql/0002_tenant_foundation.sql:326:  INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
sql/0002_tenant_foundation.sql:327:  VALUES(v_tenant,v_actor,'TENANT_OWNER','ACTIVE',v_actor);
sql/0002_tenant_foundation.sql:328:  UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
sql/0002_tenant_foundation.sql:329:  RETURN v_tenant;
sql/0002_tenant_foundation.sql-330-END;
sql/0002_tenant_foundation.sql-331-$$;
sql/0002_tenant_foundation.sql-332-
sql/0002_tenant_foundation.sql:333:CREATE FUNCTION pm.validate_project_tenant_member()
sql/0002_tenant_foundation.sql-334-RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-335-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-336-AS $$
sql/0002_tenant_foundation.sql:337:DECLARE v_tenant uuid;
sql/0002_tenant_foundation.sql-338-BEGIN
sql/0002_tenant_foundation.sql:339:  SELECT tenant_id INTO v_tenant FROM pm.projects WHERE id=NEW.project_id;
sql/0002_tenant_foundation.sql:340:  IF NOT FOUND OR NEW.tenant_id IS DISTINCT FROM v_tenant
sql/0002_tenant_foundation.sql-341-     OR (NEW.status='ACTIVE' AND NOT EXISTS (
sql/0002_tenant_foundation.sql:342:       SELECT 1 FROM pm.tenant_memberships tm
sql/0002_tenant_foundation.sql:343:        JOIN pm.tenants t ON t.id=tm.tenant_id
sql/0002_tenant_foundation.sql:344:       WHERE tm.tenant_id=NEW.tenant_id AND tm.user_id=NEW.user_id
sql/0002_tenant_foundation.sql-345-         AND tm.status='ACTIVE' AND t.status='ACTIVE'
sql/0002_tenant_foundation.sql-346-     )) THEN
sql/0002_tenant_foundation.sql:347:    RAISE EXCEPTION 'PROJECT_MEMBER_MUST_BE_ACTIVE_TENANT_MEMBER'
sql/0002_tenant_foundation.sql-348-      USING ERRCODE='23514';
sql/0002_tenant_foundation.sql-349-  END IF;
sql/0002_tenant_foundation.sql-350-  RETURN NEW;
sql/0002_tenant_foundation.sql-351-END;
sql/0002_tenant_foundation.sql-352-$$;
sql/0002_tenant_foundation.sql:353:CREATE TRIGGER trg_project_member_tenant_guard
sql/0002_tenant_foundation.sql:354:BEFORE INSERT OR UPDATE OF tenant_id,project_id,user_id,status ON pm.project_members
sql/0002_tenant_foundation.sql:355:FOR EACH ROW EXECUTE FUNCTION pm.validate_project_tenant_member();
sql/0002_tenant_foundation.sql-356-
sql/0002_tenant_foundation.sql:357:CREATE FUNCTION pm.guard_project_tenant_immutable()
sql/0002_tenant_foundation.sql-358-RETURNS trigger LANGUAGE plpgsql
sql/0002_tenant_foundation.sql-359-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-360-AS $$
sql/0002_tenant_foundation.sql-361-BEGIN
sql/0002_tenant_foundation.sql:362:  IF TG_OP='UPDATE' AND NEW.tenant_id IS DISTINCT FROM OLD.tenant_id THEN
sql/0002_tenant_foundation.sql:363:    RAISE EXCEPTION 'PROJECT_TENANT_OWNERSHIP_IS_IMMUTABLE'
sql/0002_tenant_foundation.sql-364-      USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-365-  END IF;
sql/0002_tenant_foundation.sql-366-  RETURN NEW;
sql/0002_tenant_foundation.sql-367-END;
sql/0002_tenant_foundation.sql-368-$$;
sql/0002_tenant_foundation.sql:369:CREATE TRIGGER trg_project_tenant_immutable
sql/0002_tenant_foundation.sql-370-BEFORE UPDATE ON pm.projects
sql/0002_tenant_foundation.sql:371:FOR EACH ROW EXECUTE FUNCTION pm.guard_project_tenant_immutable();
sql/0002_tenant_foundation.sql-372-
sql/0002_tenant_foundation.sql:373:-- Keep the existing owner-membership entrypoint but bind the row to its
sql/0002_tenant_foundation.sql:374:-- immutable project tenant and require active tenant membership.
sql/0002_tenant_foundation.sql:375:CREATE OR REPLACE FUNCTION pm.create_initial_owner_membership(p_project uuid)
sql/0002_tenant_foundation.sql-376-RETURNS void LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-377-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-378-AS $$
sql/0002_tenant_foundation.sql-379-DECLARE
sql/0002_tenant_foundation.sql-380-  v_actor uuid;
sql/0002_tenant_foundation.sql:381:  v_owner uuid;
sql/0002_tenant_foundation.sql:382:  v_tenant uuid;
sql/0002_tenant_foundation.sql-383-  v_sequence bigint;
sql/0002_tenant_foundation.sql-384-BEGIN
sql/0002_tenant_foundation.sql:385:  v_actor:=pm.require_runtime_identity();
sql/0002_tenant_foundation.sql:386:  SELECT owner_user_id,tenant_id,memory_sequence
sql/0002_tenant_foundation.sql:387:    INTO v_owner,v_tenant,v_sequence
sql/0002_tenant_foundation.sql-388-    FROM pm.projects WHERE id=p_project;
sql/0002_tenant_foundation.sql:389:  IF NOT FOUND OR v_owner<>v_actor OR v_sequence<>0
sql/0002_tenant_foundation.sql:390:     OR NOT pm.is_active_tenant_member(v_tenant) THEN
sql/0002_tenant_foundation.sql:391:    RAISE EXCEPTION 'INVALID_INITIAL_OWNER_MEMBERSHIP' USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-392-  END IF;
sql/0002_tenant_foundation.sql-393-  IF EXISTS (SELECT 1 FROM pm.project_members WHERE project_id=p_project) THEN
sql/0002_tenant_foundation.sql:394:    RAISE EXCEPTION 'INITIAL_OWNER_MEMBERSHIP_ALREADY_EXISTS';
sql/0002_tenant_foundation.sql-395-  END IF;
sql/0002_tenant_foundation.sql:396:  INSERT INTO pm.project_members(tenant_id,project_id,user_id,role,added_by)
sql/0002_tenant_foundation.sql:397:  VALUES(v_tenant,p_project,v_actor,'OWNER',v_actor);
sql/0002_tenant_foundation.sql-398-END;
sql/0002_tenant_foundation.sql-399-$$;
sql/0002_tenant_foundation.sql-400-
sql/0002_tenant_foundation.sql:401:CREATE FUNCTION pm.prevent_project_owner_tenant_revocation()
sql/0002_tenant_foundation.sql-402-RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-403-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-404-AS $$
sql/0002_tenant_foundation.sql-405-BEGIN
sql/0002_tenant_foundation.sql-406-  IF TG_OP='DELETE' THEN
sql/0002_tenant_foundation.sql:407:    RAISE EXCEPTION 'TENANT_MEMBERSHIP_HARD_DELETE_PROHIBITED'
sql/0002_tenant_foundation.sql-408-      USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-409-  END IF;
sql/0002_tenant_foundation.sql-410-  -- Use catalog membership rather than pg_has_role: PostgreSQL superusers
sql/0002_tenant_foundation.sql-411-  -- implicitly pass pg_has_role checks but are not application identities.
sql/0002_tenant_foundation.sql-412-  IF NOT EXISTS (
--
sql/0002_tenant_foundation.sql-422-    RETURN NEW;
sql/0002_tenant_foundation.sql-423-  END IF;
sql/0002_tenant_foundation.sql-424-  IF NEW.status IS DISTINCT FROM 'ACTIVE'
sql/0002_tenant_foundation.sql-425-     AND EXISTS (
sql/0002_tenant_foundation.sql-426-       SELECT 1 FROM pm.projects p
sql/0002_tenant_foundation.sql:427:        WHERE p.tenant_id=OLD.tenant_id AND p.owner_user_id=OLD.user_id
sql/0002_tenant_foundation.sql-428-     ) THEN
sql/0002_tenant_foundation.sql:429:    RAISE EXCEPTION 'PROJECT_OWNER_MUST_TRANSFER_OWNERSHIP_BEFORE_TENANT_REVOCATION'
sql/0002_tenant_foundation.sql-430-      USING ERRCODE='23514';
sql/0002_tenant_foundation.sql-431-  END IF;
sql/0002_tenant_foundation.sql-432-  RETURN NEW;
sql/0002_tenant_foundation.sql-433-END;
sql/0002_tenant_foundation.sql-434-$$;
sql/0002_tenant_foundation.sql:435:CREATE TRIGGER trg_tenant_membership_owner_guard
sql/0002_tenant_foundation.sql:436:BEFORE UPDATE OF status OR DELETE ON pm.tenant_memberships
sql/0002_tenant_foundation.sql:437:FOR EACH ROW EXECUTE FUNCTION pm.prevent_project_owner_tenant_revocation();
sql/0002_tenant_foundation.sql-438-
sql/0002_tenant_foundation.sql:439:-- Tenant-owner invariant: an ACTIVE tenant must retain an active TENANT_OWNER.
sql/0002_tenant_foundation.sql:440:CREATE FUNCTION pm.validate_tenant_owner_final()
sql/0002_tenant_foundation.sql-441-RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-442-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-443-AS $$
sql/0002_tenant_foundation.sql:444:DECLARE v_tenant uuid;
sql/0002_tenant_foundation.sql-445-BEGIN
sql/0002_tenant_foundation.sql:446:  IF TG_TABLE_NAME='tenants' THEN
sql/0002_tenant_foundation.sql:447:    v_tenant:=COALESCE(NEW.id,OLD.id);
sql/0002_tenant_foundation.sql-448-  ELSE
sql/0002_tenant_foundation.sql:449:    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
sql/0002_tenant_foundation.sql-450-  END IF;
sql/0002_tenant_foundation.sql:451:  IF EXISTS (SELECT 1 FROM pm.tenants WHERE id=v_tenant AND status='ACTIVE')
sql/0002_tenant_foundation.sql-452-     AND NOT EXISTS (
sql/0002_tenant_foundation.sql:453:       SELECT 1 FROM pm.tenant_memberships
sql/0002_tenant_foundation.sql:454:        WHERE tenant_id=v_tenant AND role='TENANT_OWNER' AND status='ACTIVE'
sql/0002_tenant_foundation.sql-455-     ) THEN
sql/0002_tenant_foundation.sql:456:    RAISE EXCEPTION 'ACTIVE_TENANT_REQUIRES_ACTIVE_OWNER'
sql/0002_tenant_foundation.sql-457-      USING ERRCODE='23514';
sql/0002_tenant_foundation.sql-458-  END IF;
sql/0002_tenant_foundation.sql-459-  RETURN NULL;
sql/0002_tenant_foundation.sql-460-END;
sql/0002_tenant_foundation.sql-461-$$;
sql/0002_tenant_foundation.sql:462:CREATE CONSTRAINT TRIGGER ctr_tenant_owner_after_tenant
sql/0002_tenant_foundation.sql:463:AFTER INSERT OR UPDATE ON pm.tenants
sql/0002_tenant_foundation.sql-464-DEFERRABLE INITIALLY DEFERRED
sql/0002_tenant_foundation.sql:465:FOR EACH ROW EXECUTE FUNCTION pm.validate_tenant_owner_final();
sql/0002_tenant_foundation.sql:466:CREATE CONSTRAINT TRIGGER ctr_tenant_owner_after_membership
sql/0002_tenant_foundation.sql:467:AFTER INSERT OR UPDATE OR DELETE ON pm.tenant_memberships
sql/0002_tenant_foundation.sql-468-DEFERRABLE INITIALLY DEFERRED
sql/0002_tenant_foundation.sql:469:FOR EACH ROW EXECUTE FUNCTION pm.validate_tenant_owner_final();
sql/0002_tenant_foundation.sql-470-
sql/0002_tenant_foundation.sql:471:-- Append-only audit records for membership and tenant lifecycle mutations.
sql/0002_tenant_foundation.sql:472:CREATE FUNCTION pm.touch_tenant_updated_at()
sql/0002_tenant_foundation.sql-473-RETURNS trigger LANGUAGE plpgsql
sql/0002_tenant_foundation.sql-474-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-475-AS $$
sql/0002_tenant_foundation.sql-476-BEGIN
sql/0002_tenant_foundation.sql-477-  NEW.updated_at:=clock_timestamp();
sql/0002_tenant_foundation.sql-478-  RETURN NEW;
sql/0002_tenant_foundation.sql-479-END;
sql/0002_tenant_foundation.sql-480-$$;
sql/0002_tenant_foundation.sql-481-
sql/0002_tenant_foundation.sql:482:CREATE FUNCTION pm.prevent_tenant_hard_delete()
sql/0002_tenant_foundation.sql-483-RETURNS trigger LANGUAGE plpgsql
sql/0002_tenant_foundation.sql-484-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-485-AS $$
sql/0002_tenant_foundation.sql-486-BEGIN
sql/0002_tenant_foundation.sql:487:  RAISE EXCEPTION 'TENANT_HARD_DELETE_PROHIBITED: use a lifecycle status'
sql/0002_tenant_foundation.sql-488-    USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-489-END;
sql/0002_tenant_foundation.sql-490-$$;
sql/0002_tenant_foundation.sql:491:CREATE TRIGGER trg_tenants_no_hard_delete
sql/0002_tenant_foundation.sql:492:BEFORE DELETE ON pm.tenants
sql/0002_tenant_foundation.sql:493:FOR EACH ROW EXECUTE FUNCTION pm.prevent_tenant_hard_delete();
sql/0002_tenant_foundation.sql-494-
sql/0002_tenant_foundation.sql-495-CREATE FUNCTION pm.prevent_project_membership_hard_delete()
sql/0002_tenant_foundation.sql-496-RETURNS trigger LANGUAGE plpgsql
sql/0002_tenant_foundation.sql-497-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-498-AS $$
sql/0002_tenant_foundation.sql-499-BEGIN
sql/0002_tenant_foundation.sql:500:  RAISE EXCEPTION 'PROJECT_MEMBERSHIP_HARD_DELETE_PROHIBITED: use REVOKED status'
sql/0002_tenant_foundation.sql-501-    USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-502-END;
sql/0002_tenant_foundation.sql-503-$$;
sql/0002_tenant_foundation.sql-504-CREATE TRIGGER trg_project_members_no_hard_delete
sql/0002_tenant_foundation.sql-505-BEFORE DELETE ON pm.project_members
sql/0002_tenant_foundation.sql-506-FOR EACH ROW EXECUTE FUNCTION pm.prevent_project_membership_hard_delete();
sql/0002_tenant_foundation.sql:507:CREATE TRIGGER trg_tenants_touch_updated_at
sql/0002_tenant_foundation.sql:508:BEFORE UPDATE ON pm.tenants
sql/0002_tenant_foundation.sql:509:FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();
sql/0002_tenant_foundation.sql:510:CREATE TRIGGER trg_tenant_memberships_touch_updated_at
sql/0002_tenant_foundation.sql:511:BEFORE UPDATE ON pm.tenant_memberships
sql/0002_tenant_foundation.sql:512:FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();
sql/0002_tenant_foundation.sql-513-CREATE TRIGGER trg_project_members_touch_updated_at
sql/0002_tenant_foundation.sql-514-BEFORE UPDATE ON pm.project_members
sql/0002_tenant_foundation.sql:515:FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();
sql/0002_tenant_foundation.sql-516-
sql/0002_tenant_foundation.sql:517:CREATE FUNCTION pm.record_tenant_audit()
sql/0002_tenant_foundation.sql-518-RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
sql/0002_tenant_foundation.sql-519-SET search_path=pg_catalog,pm,pg_temp
sql/0002_tenant_foundation.sql-520-AS $$
sql/0002_tenant_foundation.sql-521-DECLARE
sql/0002_tenant_foundation.sql:522:  v_tenant uuid;
sql/0002_tenant_foundation.sql-523-  v_actor uuid;
sql/0002_tenant_foundation.sql-524-  v_subject uuid;
sql/0002_tenant_foundation.sql-525-  v_details jsonb;
sql/0002_tenant_foundation.sql-526-BEGIN
sql/0002_tenant_foundation.sql:527:  IF TG_TABLE_NAME='tenants' THEN
sql/0002_tenant_foundation.sql:528:    v_tenant:=COALESCE(NEW.id,OLD.id);
sql/0002_tenant_foundation.sql-529-    v_actor:=COALESCE(NEW.updated_by,NEW.created_by,OLD.updated_by,OLD.created_by);
sql/0002_tenant_foundation.sql-530-    v_details:=jsonb_build_object('status',COALESCE(NEW.status,OLD.status));
sql/0002_tenant_foundation.sql:531:  ELSIF TG_TABLE_NAME='tenant_memberships' THEN
sql/0002_tenant_foundation.sql:532:    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
sql/0002_tenant_foundation.sql-533-    v_subject:=COALESCE(NEW.user_id,OLD.user_id);
sql/0002_tenant_foundation.sql-534-    v_actor:=COALESCE(NEW.updated_by,NEW.revoked_by,NEW.created_by,
sql/0002_tenant_foundation.sql-535-                      OLD.updated_by,OLD.revoked_by,OLD.created_by);
sql/0002_tenant_foundation.sql-536-    v_details:=jsonb_build_object('role',COALESCE(NEW.role,OLD.role),
sql/0002_tenant_foundation.sql-537-      'status',COALESCE(NEW.status,OLD.status));
sql/0002_tenant_foundation.sql-538-  ELSE
sql/0002_tenant_foundation.sql:539:    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
sql/0002_tenant_foundation.sql-540-    v_subject:=COALESCE(NEW.user_id,OLD.user_id);
sql/0002_tenant_foundation.sql-541-    v_actor:=COALESCE(NEW.revoked_by,NEW.updated_by,NEW.added_by,
sql/0002_tenant_foundation.sql-542-                      OLD.revoked_by,OLD.updated_by,OLD.added_by);
sql/0002_tenant_foundation.sql-543-    v_details:=jsonb_build_object('project_id',COALESCE(NEW.project_id,OLD.project_id),
sql/0002_tenant_foundation.sql-544-      'role',COALESCE(NEW.role,OLD.role),'status',COALESCE(NEW.status,OLD.status));
sql/0002_tenant_foundation.sql-545-  END IF;
sql/0002_tenant_foundation.sql-546-  IF v_actor IS NULL THEN
sql/0002_tenant_foundation.sql:547:    RAISE EXCEPTION 'TENANT_AUDIT_ACTOR_REQUIRED' USING ERRCODE='23502';
sql/0002_tenant_foundation.sql-548-  END IF;
sql/0002_tenant_foundation.sql:549:  INSERT INTO pm.tenant_audit_events(tenant_id,actor_user_id,subject_user_id,event_type,details)
sql/0002_tenant_foundation.sql:550:  VALUES(v_tenant,v_actor,v_subject,TG_TABLE_NAME||'_'||lower(TG_OP),v_details);
sql/0002_tenant_foundation.sql-551-  RETURN NULL;
sql/0002_tenant_foundation.sql-552-END;
sql/0002_tenant_foundation.sql-553-$$;
sql/0002_tenant_foundation.sql-554-
sql/0002_tenant_foundation.sql-555--- Bootstrap provenance is recorded before FORCE RLS is enabled. It is not an
sql/0002_tenant_foundation.sql-556--- event in the immutable Project history and does not alter any event hash.
sql/0002_tenant_foundation.sql-557-DO $$
sql/0002_tenant_foundation.sql:558:DECLARE v_tenant uuid; v_actor uuid;
sql/0002_tenant_foundation.sql-559-BEGIN
sql/0002_tenant_foundation.sql:560:  SELECT id,created_by INTO v_tenant,v_actor FROM pm.tenants ORDER BY created_at LIMIT 1;
sql/0002_tenant_foundation.sql:561:  IF v_tenant IS NOT NULL THEN
sql/0002_tenant_foundation.sql:562:    INSERT INTO pm.tenant_audit_events(tenant_id,actor_user_id,event_type,details)
sql/0002_tenant_foundation.sql:563:    VALUES(v_tenant,v_actor,'M1_LEGACY_BOOTSTRAP_COMPLETED',
sql/0002_tenant_foundation.sql:564:      jsonb_build_object('project_count',(SELECT count(*) FROM pm.projects)));
sql/0002_tenant_foundation.sql-565-  END IF;
sql/0002_tenant_foundation.sql-566-END $$;
sql/0002_tenant_foundation.sql-567-
sql/0002_tenant_foundation.sql:568:CREATE TRIGGER trg_tenant_audit
sql/0002_tenant_foundation.sql:569:AFTER INSERT OR UPDATE ON pm.tenants
sql/0002_tenant_foundation.sql:570:FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
sql/0002_tenant_foundation.sql:571:CREATE TRIGGER trg_tenant_membership_audit
sql/0002_tenant_foundation.sql:572:AFTER INSERT OR UPDATE OR DELETE ON pm.tenant_memberships
sql/0002_tenant_foundation.sql:573:FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
sql/0002_tenant_foundation.sql-574-CREATE TRIGGER trg_project_membership_audit
sql/0002_tenant_foundation.sql-575-AFTER INSERT OR UPDATE OR DELETE ON pm.project_members
sql/0002_tenant_foundation.sql:576:FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
sql/0002_tenant_foundation.sql:577:CREATE TRIGGER trg_tenant_audit_immutable
sql/0002_tenant_foundation.sql:578:BEFORE UPDATE OR DELETE ON pm.tenant_audit_events
sql/0002_tenant_foundation.sql-579-FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable();
sql/0002_tenant_foundation.sql-580-
sql/0002_tenant_foundation.sql:581:-- Replace the permissive pre-M1 policies before installing tenant-aware ones.
sql/0002_tenant_foundation.sql-582-DROP POLICY IF EXISTS projects_member_read ON pm.projects;
sql/0002_tenant_foundation.sql:583:DROP POLICY IF EXISTS projects_owner_insert ON pm.projects;
sql/0002_tenant_foundation.sql-584-DROP POLICY IF EXISTS projects_member_update ON pm.projects;
sql/0002_tenant_foundation.sql-585-DROP POLICY IF EXISTS members_member_read ON pm.project_members;
sql/0002_tenant_foundation.sql-586-DROP POLICY IF EXISTS snapshots_member_read ON pm.memory_snapshots;
sql/0002_tenant_foundation.sql-587-DROP POLICY IF EXISTS sessions_member_read ON pm.sessions;
sql/0002_tenant_foundation.sql-588-DROP POLICY IF EXISTS objectives_member_read ON pm.objectives;
--
sql/0002_tenant_foundation.sql-605-DROP POLICY IF EXISTS evidence_runtime_update ON pm.evidence;
sql/0002_tenant_foundation.sql-606-DROP POLICY IF EXISTS events_runtime_insert ON pm.memory_events;
sql/0002_tenant_foundation.sql-607-DROP POLICY IF EXISTS event_refs_runtime_insert ON pm.event_evidence_refs;
sql/0002_tenant_foundation.sql-608-DROP POLICY IF EXISTS task_evidence_runtime_insert ON pm.task_evidence;
sql/0002_tenant_foundation.sql-609-
sql/0002_tenant_foundation.sql:610:-- RLS is forced on all tenant and Project-owned tables. pm_migrator is a
sql/0002_tenant_foundation.sql:611:-- NOLOGIN/NOBYPASSRLS owner for SECURITY DEFINER business/validation functions;
sql/0002_tenant_foundation.sql:612:-- its tenant-table policies are privileged, while its Project-data policies
sql/0002_tenant_foundation.sql:613:-- still require the session_user actor's active tenant + project role.
sql/0002_tenant_foundation.sql:614:ALTER TABLE pm.tenants ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql:615:ALTER TABLE pm.tenants FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql:616:ALTER TABLE pm.tenant_memberships ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql:617:ALTER TABLE pm.tenant_memberships FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql:618:ALTER TABLE pm.tenant_audit_events ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql:619:ALTER TABLE pm.tenant_audit_events FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-620-ALTER TABLE pm.projects ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-621-ALTER TABLE pm.projects FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-622-ALTER TABLE pm.project_members ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-623-ALTER TABLE pm.project_members FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-624-ALTER TABLE pm.app_users ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-625-ALTER TABLE pm.app_users FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-626-ALTER TABLE pm.idempotency_requests ENABLE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-627-ALTER TABLE pm.idempotency_requests FORCE ROW LEVEL SECURITY;
sql/0002_tenant_foundation.sql-628-
sql/0002_tenant_foundation.sql:629:CREATE POLICY tenants_member_read ON pm.tenants
sql/0002_tenant_foundation.sql-630-FOR SELECT TO pm_runtime,pm_verifier
sql/0002_tenant_foundation.sql:631:USING (pm.is_active_tenant_member(id));
sql/0002_tenant_foundation.sql:632:CREATE POLICY tenants_function_owner ON pm.tenants
sql/0002_tenant_foundation.sql-633-FOR ALL TO pm_migrator USING (true) WITH CHECK (true);
sql/0002_tenant_foundation.sql-634-
sql/0002_tenant_foundation.sql:635:CREATE POLICY tenant_memberships_member_read ON pm.tenant_memberships
sql/0002_tenant_foundation.sql-636-FOR SELECT TO pm_runtime,pm_verifier
sql/0002_tenant_foundation.sql-637-USING (user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:638:  OR pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
sql/0002_tenant_foundation.sql:639:CREATE POLICY tenant_memberships_function_owner ON pm.tenant_memberships
sql/0002_tenant_foundation.sql-640-FOR ALL TO pm_migrator USING (true) WITH CHECK (true);
sql/0002_tenant_foundation.sql-641-
sql/0002_tenant_foundation.sql:642:CREATE POLICY tenant_audit_admin_read ON pm.tenant_audit_events
sql/0002_tenant_foundation.sql-643-FOR SELECT TO pm_runtime,pm_verifier
sql/0002_tenant_foundation.sql:644:USING (pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
sql/0002_tenant_foundation.sql:645:CREATE POLICY tenant_audit_function_owner ON pm.tenant_audit_events
sql/0002_tenant_foundation.sql-646-FOR ALL TO pm_migrator USING (true) WITH CHECK (true);
sql/0002_tenant_foundation.sql-647-
sql/0002_tenant_foundation.sql-648-CREATE POLICY projects_member_read ON pm.projects
sql/0002_tenant_foundation.sql-649-FOR SELECT TO pm_runtime,pm_verifier
sql/0002_tenant_foundation.sql-650-USING (pm.has_project_role(id,pm.authenticated_actor(),
sql/0002_tenant_foundation.sql:651:                           ARRAY['OWNER','EDITOR','VIEWER']));
sql/0002_tenant_foundation.sql:652:CREATE POLICY projects_function_owner_bootstrap_read ON pm.projects
sql/0002_tenant_foundation.sql-653-FOR SELECT TO pm_migrator
sql/0002_tenant_foundation.sql:654:USING ((owner_user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:655:        AND pm.is_active_tenant_member(tenant_id))
sql/0002_tenant_foundation.sql-656-       OR pm.has_project_role(id,pm.authenticated_actor(),
sql/0002_tenant_foundation.sql:657:                              ARRAY['OWNER','EDITOR','VIEWER']));
sql/0002_tenant_foundation.sql:658:-- Tenant administrators may inspect only the minimal Project owner metadata
sql/0002_tenant_foundation.sql-659--- inside this non-login SECURITY DEFINER boundary to prevent revoking a
sql/0002_tenant_foundation.sql:660:-- tenant member who still owns a Project. This is not a content-access policy.
sql/0002_tenant_foundation.sql:661:CREATE POLICY projects_function_tenant_admin_guard ON pm.projects
sql/0002_tenant_foundation.sql-662-FOR SELECT TO pm_migrator
sql/0002_tenant_foundation.sql:663:USING (pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
sql/0002_tenant_foundation.sql:664:CREATE POLICY projects_owner_insert ON pm.projects
sql/0002_tenant_foundation.sql-665-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:666:WITH CHECK (owner_user_id=pm.require_runtime_identity()
sql/0002_tenant_foundation.sql:667:            AND pm.is_active_tenant_member(tenant_id));
sql/0002_tenant_foundation.sql-668-CREATE POLICY projects_member_update ON pm.projects
sql/0002_tenant_foundation.sql-669-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:670:USING (pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:671:WITH CHECK (pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-672-
sql/0002_tenant_foundation.sql:673:CREATE POLICY project_members_function_owner_read ON pm.project_members
sql/0002_tenant_foundation.sql:674:FOR SELECT TO pm_migrator USING (pm.is_active_tenant_member(tenant_id));
sql/0002_tenant_foundation.sql-675-CREATE POLICY project_members_member_read ON pm.project_members
sql/0002_tenant_foundation.sql-676-FOR SELECT TO pm_runtime,pm_verifier
sql/0002_tenant_foundation.sql-677-USING (pm.has_project_role(project_id,pm.authenticated_actor(),
sql/0002_tenant_foundation.sql:678:                           ARRAY['OWNER','EDITOR','VIEWER']));
sql/0002_tenant_foundation.sql:679:CREATE POLICY project_members_initial_owner_insert ON pm.project_members
sql/0002_tenant_foundation.sql-680-FOR INSERT TO pm_migrator
sql/0002_tenant_foundation.sql:681:WITH CHECK (user_id=pm.authenticated_actor() AND role='OWNER'
sql/0002_tenant_foundation.sql:682:            AND pm.is_active_tenant_member(tenant_id));
sql/0002_tenant_foundation.sql-683-
sql/0002_tenant_foundation.sql-684-DO $$
sql/0002_tenant_foundation.sql-685-DECLARE t text;
sql/0002_tenant_foundation.sql-686-BEGIN
sql/0002_tenant_foundation.sql-687-  FOREACH t IN ARRAY ARRAY[
--
sql/0002_tenant_foundation.sql-689-    'memory_events','event_evidence_refs','task_evidence'
sql/0002_tenant_foundation.sql-690-  ] LOOP
sql/0002_tenant_foundation.sql-691-    EXECUTE format('ALTER TABLE pm.%I ENABLE ROW LEVEL SECURITY',t);
sql/0002_tenant_foundation.sql-692-    EXECUTE format('ALTER TABLE pm.%I FORCE ROW LEVEL SECURITY',t);
sql/0002_tenant_foundation.sql-693-    EXECUTE format(
sql/0002_tenant_foundation.sql:694:      'CREATE POLICY %I ON pm.%I FOR SELECT TO pm_runtime,pm_verifier,pm_migrator USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY[''OWNER'',''EDITOR'',''VIEWER'']))',
sql/0002_tenant_foundation.sql:695:      t||'_tenant_project_read',t);
sql/0002_tenant_foundation.sql-696-  END LOOP;
sql/0002_tenant_foundation.sql-697-END $$;
sql/0002_tenant_foundation.sql-698-
sql/0002_tenant_foundation.sql:699:-- Writes remain OWNER/EDITOR-only. Verifier writes occur only through the
sql/0002_tenant_foundation.sql-700--- narrowly granted pm.verify_evidence SECURITY DEFINER entrypoint.
sql/0002_tenant_foundation.sql-701-CREATE POLICY snapshots_runtime_insert ON pm.memory_snapshots
sql/0002_tenant_foundation.sql-702-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:703:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-704-CREATE POLICY sessions_runtime_insert ON pm.sessions
sql/0002_tenant_foundation.sql-705-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-706-WITH CHECK (user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:707:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-708-CREATE POLICY sessions_runtime_update ON pm.sessions
sql/0002_tenant_foundation.sql-709-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:710:USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:711:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-712-CREATE POLICY objectives_runtime_insert ON pm.objectives
sql/0002_tenant_foundation.sql-713-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-714-WITH CHECK (created_by=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:715:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-716-CREATE POLICY objectives_runtime_update ON pm.objectives
sql/0002_tenant_foundation.sql-717-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:718:USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:719:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-720-CREATE POLICY decisions_runtime_insert ON pm.decisions
sql/0002_tenant_foundation.sql-721-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-722-WITH CHECK (created_by=pm.authenticated_actor() AND status='PROPOSED'
sql/0002_tenant_foundation.sql-723-  AND approved_by IS NULL AND approved_at IS NULL
sql/0002_tenant_foundation.sql:724:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-725-CREATE POLICY decisions_runtime_update ON pm.decisions
sql/0002_tenant_foundation.sql-726-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:727:USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:728:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-729-CREATE POLICY tasks_runtime_insert ON pm.tasks
sql/0002_tenant_foundation.sql-730-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-731-WITH CHECK (created_by=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:732:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-733-CREATE POLICY tasks_runtime_update ON pm.tasks
sql/0002_tenant_foundation.sql-734-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:735:USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:736:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-737-CREATE POLICY evidence_runtime_insert ON pm.evidence
sql/0002_tenant_foundation.sql-738-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-739-WITH CHECK (created_by=pm.authenticated_actor()
sql/0002_tenant_foundation.sql-740-  AND verification_status IN ('UNVERIFIED','USER_REPORTED')
sql/0002_tenant_foundation.sql-741-  AND verified_by IS NULL AND verified_at IS NULL AND verification_method IS NULL
sql/0002_tenant_foundation.sql:742:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-743-CREATE POLICY evidence_runtime_update ON pm.evidence
sql/0002_tenant_foundation.sql-744-FOR UPDATE TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:745:USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
sql/0002_tenant_foundation.sql:746:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-747-CREATE POLICY events_runtime_insert ON pm.memory_events
sql/0002_tenant_foundation.sql-748-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql-749-WITH CHECK (actor_user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:750:  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-751-CREATE POLICY event_refs_runtime_insert ON pm.event_evidence_refs
sql/0002_tenant_foundation.sql-752-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:753:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-754-CREATE POLICY task_evidence_runtime_insert ON pm.task_evidence
sql/0002_tenant_foundation.sql-755-FOR INSERT TO pm_runtime,pm_migrator
sql/0002_tenant_foundation.sql:756:WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
sql/0002_tenant_foundation.sql-757-
sql/0002_tenant_foundation.sql-758-CREATE POLICY idempotency_actor_select ON pm.idempotency_requests
sql/0002_tenant_foundation.sql-759-FOR SELECT TO pm_migrator
sql/0002_tenant_foundation.sql-760-USING (user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:761:  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])));
sql/0002_tenant_foundation.sql-762-CREATE POLICY idempotency_actor_insert ON pm.idempotency_requests
sql/0002_tenant_foundation.sql-763-FOR INSERT TO pm_migrator
sql/0002_tenant_foundation.sql-764-WITH CHECK (user_id=pm.authenticated_actor());
sql/0002_tenant_foundation.sql-765-CREATE POLICY idempotency_actor_update ON pm.idempotency_requests
sql/0002_tenant_foundation.sql-766-FOR UPDATE TO pm_migrator
sql/0002_tenant_foundation.sql-767-USING (user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:768:  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])))
sql/0002_tenant_foundation.sql-769-WITH CHECK (user_id=pm.authenticated_actor()
sql/0002_tenant_foundation.sql:770:  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])));
sql/0002_tenant_foundation.sql-771-
sql/0002_tenant_foundation.sql:772:CREATE POLICY app_users_function_owner ON pm.app_users
sql/0002_tenant_foundation.sql-773-FOR ALL TO pm_migrator USING (true) WITH CHECK (true);
sql/0002_tenant_foundation.sql-774-
sql/0002_tenant_foundation.sql-775--- Idempotency replay must re-check current Project authorization. This prevents
sql/0002_tenant_foundation.sql-776--- a revoked/suspended member from replaying a previously completed operation.
sql/0002_tenant_foundation.sql-777-CREATE OR REPLACE FUNCTION pm.acquire_idempotency(
--
sql/0002_tenant_foundation.sql-785-  v_actor uuid;
sql/0002_tenant_foundation.sql-786-  v_row pm.idempotency_requests%ROWTYPE;
sql/0002_tenant_foundation.sql-787-BEGIN
sql/0002_tenant_foundation.sql-788-  v_actor:=pm.authenticated_actor();
sql/0002_tenant_foundation.sql-789-  IF p_key IS NULL OR length(btrim(p_key))=0 OR octet_length(p_request_hash)<>32 THEN
sql/0002_tenant_foundation.sql:790:    RAISE EXCEPTION 'INVALID_IDEMPOTENCY_INPUT';
sql/0002_tenant_foundation.sql-791-  END IF;
sql/0002_tenant_foundation.sql-792-  INSERT INTO pm.idempotency_requests(user_id,operation,idempotency_key,request_sha256)
sql/0002_tenant_foundation.sql-793-  VALUES(v_actor,p_operation,p_key,p_request_hash)
sql/0002_tenant_foundation.sql-794-  ON CONFLICT(user_id,operation,idempotency_key) DO NOTHING;
sql/0002_tenant_foundation.sql-795-  SELECT * INTO v_row FROM pm.idempotency_requests
sql/0002_tenant_foundation.sql-796-   WHERE user_id=v_actor AND operation=p_operation AND idempotency_key=p_key FOR UPDATE;
sql/0002_tenant_foundation.sql-797-  IF NOT FOUND THEN
sql/0002_tenant_foundation.sql:798:    RAISE EXCEPTION 'IDEMPOTENCY_RECORD_NOT_ACCESSIBLE' USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-799-  END IF;
sql/0002_tenant_foundation.sql-800-  IF v_row.request_sha256<>p_request_hash THEN
sql/0002_tenant_foundation.sql:801:    RAISE EXCEPTION 'IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST' USING ERRCODE='23505';
sql/0002_tenant_foundation.sql-802-  END IF;
sql/0002_tenant_foundation.sql-803-  IF v_row.response_json IS NOT NULL THEN
sql/0002_tenant_foundation.sql-804-    IF v_row.project_id IS NOT NULL AND NOT pm.has_project_role(
sql/0002_tenant_foundation.sql:805:      v_row.project_id,v_actor,ARRAY['OWNER','EDITOR','VIEWER']) THEN
sql/0002_tenant_foundation.sql:806:      RAISE EXCEPTION 'PROJECT_ACCESS_REVOKED' USING ERRCODE='42501';
sql/0002_tenant_foundation.sql-807-    END IF;
sql/0002_tenant_foundation.sql-808-    RETURN QUERY SELECT false,v_row.project_id,v_row.event_id,v_row.response_json;
sql/0002_tenant_foundation.sql-809-  ELSE
sql/0002_tenant_foundation.sql-810-    RETURN QUERY SELECT true,NULL::uuid,NULL::uuid,NULL::jsonb;
sql/0002_tenant_foundation.sql-811-  END IF;
sql/0002_tenant_foundation.sql-812-END;
sql/0002_tenant_foundation.sql-813-$$;
sql/0002_tenant_foundation.sql-814-
sql/0002_tenant_foundation.sql:815:-- Audit and identity functions are deliberately not PUBLIC entrypoints.
sql/0002_tenant_foundation.sql-816-REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;
sql/0002_tenant_foundation.sql-817-REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;
sql/0002_tenant_foundation.sql-818-REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM PUBLIC;
sql/0002_tenant_foundation.sql-819-REVOKE ALL ON pm.database_identities,pm.idempotency_requests,
sql/0002_tenant_foundation.sql:820:              pm.tenant_bootstrap_state
sql/0002_tenant_foundation.sql-821-FROM pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql:822:REVOKE ALL ON pm.tenants,pm.tenant_memberships,pm.tenant_audit_events
sql/0002_tenant_foundation.sql-823-FROM pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-824-REVOKE ALL ON pm.project_members FROM pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-825-REVOKE INSERT,UPDATE,DELETE ON
sql/0002_tenant_foundation.sql-826-  pm.projects,pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence,
sql/0002_tenant_foundation.sql-827-  pm.memory_snapshots,pm.memory_events,pm.event_evidence_refs,pm.task_evidence
sql/0002_tenant_foundation.sql-828-FROM pm_verifier;
sql/0002_tenant_foundation.sql-829-
sql/0002_tenant_foundation.sql:830:GRANT SELECT ON pm.tenants,pm.tenant_memberships,pm.tenant_audit_events
sql/0002_tenant_foundation.sql-831-TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-832-GRANT SELECT ON pm.app_users,pm.projects,pm.project_members,pm.memory_snapshots,
sql/0002_tenant_foundation.sql-833-  pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence,
sql/0002_tenant_foundation.sql-834-  pm.memory_events,pm.event_evidence_refs,pm.task_evidence
sql/0002_tenant_foundation.sql-835-TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-836-
sql/0002_tenant_foundation.sql:837:GRANT INSERT(id,name,slug,description,owner_user_id,tenant_id)
sql/0002_tenant_foundation.sql-838-ON pm.projects TO pm_runtime;
sql/0002_tenant_foundation.sql-839-GRANT UPDATE(name,description,version) ON pm.projects TO pm_runtime;
sql/0002_tenant_foundation.sql-840-
sql/0002_tenant_foundation.sql-841-GRANT EXECUTE ON FUNCTION pm.authenticated_actor() TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-842-GRANT EXECUTE ON FUNCTION pm.has_project_role(uuid,uuid,text[]) TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql:843:GRANT EXECUTE ON FUNCTION pm.is_active_tenant_member(uuid) TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql:844:GRANT EXECUTE ON FUNCTION pm.has_tenant_role(uuid,text[]) TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql:845:GRANT EXECUTE ON FUNCTION pm.resolve_actor_tenant(uuid) TO pm_runtime;
sql/0002_tenant_foundation.sql:846:GRANT EXECUTE ON FUNCTION pm.require_runtime_identity() TO pm_runtime;
sql/0002_tenant_foundation.sql:847:GRANT EXECUTE ON FUNCTION pm.require_verifier_identity() TO pm_verifier;
sql/0002_tenant_foundation.sql:848:GRANT EXECUTE ON FUNCTION pm.create_initial_owner_membership(uuid) TO pm_runtime;
sql/0002_tenant_foundation.sql-849-GRANT EXECUTE ON FUNCTION pm.acquire_idempotency(text,text,bytea) TO pm_runtime,pm_verifier;
sql/0002_tenant_foundation.sql-850-GRANT EXECUTE ON FUNCTION pm.complete_idempotency(text,text,uuid,uuid,jsonb) TO pm_runtime;
sql/0002_tenant_foundation.sql-851-GRANT EXECUTE ON FUNCTION pm.verify_evidence(uuid,uuid,bigint,text,text,bytea,uuid) TO pm_verifier;
sql/0002_tenant_foundation.sql-852-
sql/0002_tenant_foundation.sql:853:-- Final privilege/ownership checks. A login that can bypass RLS invalidates
sql/0002_tenant_foundation.sql:854:-- the tenant boundary even when every policy is correct.
sql/0002_tenant_foundation.sql-855-DO $$
sql/0002_tenant_foundation.sql-856-DECLARE v_bad text;
sql/0002_tenant_foundation.sql-857-BEGIN
sql/0002_tenant_foundation.sql-858-  WITH RECURSIVE app_members(oid) AS (
sql/0002_tenant_foundation.sql-859-    SELECT oid FROM pg_roles WHERE rolname IN ('pm_runtime','pm_verifier')
--
sql/0002_tenant_foundation.sql-864-  SELECT string_agg(r.rolname,',') INTO v_bad
sql/0002_tenant_foundation.sql-865-    FROM pg_roles r JOIN app_members a ON a.oid=r.oid
sql/0002_tenant_foundation.sql-866-   WHERE r.rolname NOT IN ('pm_runtime','pm_verifier')
sql/0002_tenant_foundation.sql-867-     AND (r.rolsuper OR r.rolbypassrls);
sql/0002_tenant_foundation.sql-868-  IF v_bad IS NOT NULL THEN
sql/0002_tenant_foundation.sql:869:    RAISE EXCEPTION 'Unsafe application LOGIN roles (SUPERUSER/BYPASSRLS): %',v_bad;
sql/0002_tenant_foundation.sql-870-  END IF;
sql/0002_tenant_foundation.sql-871-
sql/0002_tenant_foundation.sql-872-  SELECT string_agg(c.relname,',') INTO v_bad
sql/0002_tenant_foundation.sql-873-    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
sql/0002_tenant_foundation.sql:874:    JOIN pg_roles r ON r.oid=c.relowner
sql/0002_tenant_foundation.sql-875-   WHERE n.nspname='pm' AND c.relkind IN ('r','p')
sql/0002_tenant_foundation.sql-876-     AND r.rolname<>'pm_migrator';
sql/0002_tenant_foundation.sql-877-  IF v_bad IS NOT NULL THEN
sql/0002_tenant_foundation.sql:878:    RAISE EXCEPTION 'Unexpected pm table owners: %',v_bad;
sql/0002_tenant_foundation.sql-879-  END IF;
sql/0002_tenant_foundation.sql-880-
sql/0002_tenant_foundation.sql-881-  IF EXISTS (
sql/0002_tenant_foundation.sql-882-    SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
sql/0002_tenant_foundation.sql-883-     WHERE n.nspname='pm' AND c.relkind IN ('r','p')
sql/0002_tenant_foundation.sql-884-       AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity)
sql/0002_tenant_foundation.sql:885:       AND c.relname NOT IN ('database_identities','tenant_bootstrap_state')
sql/0002_tenant_foundation.sql-886-  ) THEN
sql/0002_tenant_foundation.sql:887:    RAISE EXCEPTION 'A tenant/Project table lacks ENABLE+FORCE ROW LEVEL SECURITY';
sql/0002_tenant_foundation.sql-888-  END IF;
sql/0002_tenant_foundation.sql-889-END $$;
sql/0002_tenant_foundation.sql-890-
sql/0002_tenant_foundation.sql-891--- Security review guard: every SECURITY DEFINER function must be owned by the
sql/0002_tenant_foundation.sql-892--- non-login, NOBYPASSRLS migration/function role and pin search_path.
sql/0002_tenant_foundation.sql-893-DO $$
sql/0002_tenant_foundation.sql-894-DECLARE r record;
sql/0002_tenant_foundation.sql-895-BEGIN
sql/0002_tenant_foundation.sql-896-  FOR r IN
sql/0002_tenant_foundation.sql:897:    SELECT p.oid::regprocedure AS signature, owner.rolname AS owner_name,
sql/0002_tenant_foundation.sql-898-           p.proconfig
sql/0002_tenant_foundation.sql-899-      FROM pg_proc p
sql/0002_tenant_foundation.sql-900-      JOIN pg_namespace n ON n.oid=p.pronamespace
sql/0002_tenant_foundation.sql:901:      JOIN pg_roles owner ON owner.oid=p.proowner
sql/0002_tenant_foundation.sql-902-     WHERE n.nspname='pm' AND p.prosecdef
sql/0002_tenant_foundation.sql-903-  LOOP
sql/0002_tenant_foundation.sql:904:    IF r.owner_name<>'pm_migrator'
sql/0002_tenant_foundation.sql-905-       OR NOT EXISTS (SELECT 1 FROM unnest(COALESCE(r.proconfig,ARRAY[]::text[])) c
sql/0002_tenant_foundation.sql-906-                       WHERE c LIKE 'search_path=%') THEN
sql/0002_tenant_foundation.sql:907:      RAISE EXCEPTION 'Unsafe SECURITY DEFINER function: % owner=% config=%',
sql/0002_tenant_foundation.sql:908:        r.signature,r.owner_name,r.proconfig;
sql/0002_tenant_foundation.sql-909-    END IF;
sql/0002_tenant_foundation.sql-910-  END LOOP;
sql/0002_tenant_foundation.sql-911-END $$;
sql/0002_tenant_foundation.sql-912-
sql/0002_tenant_foundation.sql-913-RESET ROLE;
sql/0002_tenant_foundation.sql-914-INSERT INTO public.pm_schema_migrations(version)
sql/0002_tenant_foundation.sql:915:VALUES ('0002_tenant_foundation');
sql/0002_tenant_foundation.sql-916-COMMIT;
--
scripts/migrate.sh-58-
scripts/migrate.sh-59-# M1 is forward-only. Hold the database advisory lock across both the
scripts/migrate.sh-60-# pre-migration backup and migration so concurrent migration containers cannot
scripts/migrate.sh-61-# overwrite a pre-M1 backup with a post-M1 dump.
scripts/migrate.sh-62-psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'PSQL_M1'
scripts/migrate.sh:63:SELECT pg_advisory_lock(hashtextextended('ai-project-manager:0002_tenant_foundation', 0));
scripts/migrate.sh-64-SELECT EXISTS (
scripts/migrate.sh:65:  SELECT 1 FROM public.pm_schema_migrations WHERE version='0002_tenant_foundation'
scripts/migrate.sh-66-) AS m1_already_applied \gset
scripts/migrate.sh-67-\if :m1_already_applied
scripts/migrate.sh:68:  \echo 'Migration 0002_tenant_foundation already recorded'
scripts/migrate.sh-69-\else
scripts/migrate.sh-70-  \! sh -c 'set -eu; : "${PM_M1_BACKUP_PATH:?PM_M1_BACKUP_PATH is required before applying M1}"; umask 077; mkdir -p "$(dirname "$PM_M1_BACKUP_PATH")"; tmp="${PM_M1_BACKUP_PATH}.tmp.$$"; trap "rm -f \"$tmp\"" EXIT; pg_dump --format=custom --file "$tmp" "$DATABASE_URL"; test -s "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$PM_M1_BACKUP_PATH"; trap - EXIT'
scripts/migrate.sh-71-  \if :SHELL_EXIT_CODE
scripts/migrate.sh-72-    \echo 'M1 pre-migration backup failed; migration was not applied'
scripts/migrate.sh-73-    \quit 1
scripts/migrate.sh-74-  \endif
scripts/migrate.sh:75:  \i sql/0002_tenant_foundation.sql
scripts/migrate.sh:76:  \echo 'Migration 0002_tenant_foundation applied and recorded'
scripts/migrate.sh-77-\endif
scripts/migrate.sh:78:SELECT pg_advisory_unlock(hashtextextended('ai-project-manager:0002_tenant_foundation', 0));
scripts/migrate.sh-79-PSQL_M1
cyrus@Cyrus:~/AI-AGENT$
