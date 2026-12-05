-- M1: tenant schema, immutable legacy bootstrap, and tenant-aware RLS.
-- PostgreSQL 16+. Forward-only. Run through scripts/migrate.sh with a pre-M1 backup.
BEGIN;

DO $$
BEGIN
  IF current_setting('server_version_num')::integer < 160000 THEN
    RAISE EXCEPTION 'PostgreSQL 16+ required';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='pm_migrator'
                 AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls) THEN
    RAISE EXCEPTION 'Safe pm_migrator role is required';
  END IF;
  IF to_regclass('pm.tenants') IS NOT NULL THEN
    RAISE EXCEPTION 'M1 tenant schema already exists without migration ledger; investigate manually';
  END IF;
END $$;

SET ROLE pm_migrator;

CREATE TABLE pm.tenants (
  id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),
  status text NOT NULL DEFAULT 'ACTIVE'
    CHECK (status IN ('ACTIVE','SUSPENDED','DELETION_PENDING','DELETED','TOMBSTONED')),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  updated_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT
);

CREATE TABLE pm.tenant_memberships (
  tenant_id uuid NOT NULL REFERENCES pm.tenants(id) ON DELETE RESTRICT,
  user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  role text NOT NULL CHECK (role IN ('TENANT_OWNER','TENANT_ADMIN','TENANT_MEMBER')),
  status text NOT NULL DEFAULT 'ACTIVE'
    CHECK (status IN ('INVITED','PENDING','ACTIVE','SUSPENDED','REVOKED','EXPIRED')),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  updated_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  revoked_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  revoked_at timestamptz,
  PRIMARY KEY (tenant_id,user_id),
  CHECK ((status='REVOKED' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL)
      OR (status<>'REVOKED' AND revoked_at IS NULL AND revoked_by IS NULL))
);
CREATE UNIQUE INDEX uq_tenant_single_active_owner
  ON pm.tenant_memberships(tenant_id)
  WHERE role='TENANT_OWNER' AND status='ACTIVE';
CREATE INDEX ix_tenant_memberships_user_status
  ON pm.tenant_memberships(user_id,status,tenant_id);

CREATE TABLE pm.tenant_audit_events (
  id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES pm.tenants(id) ON DELETE RESTRICT,
  actor_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  subject_user_id uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  event_type text NOT NULL,
  details jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details)='object'),
  recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX ix_tenant_audit_events_tenant_time
  ON pm.tenant_audit_events(tenant_id,recorded_at,id);

-- A single deployment bootstrap is allowed only once. This metadata row is
-- not tenant content and is readable only by the non-login function owner.
CREATE TABLE pm.tenant_bootstrap_state (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  initialized boolean NOT NULL DEFAULT false
);
INSERT INTO pm.tenant_bootstrap_state(singleton,initialized) VALUES(true,false);
REVOKE ALL ON pm.tenant_bootstrap_state FROM PUBLIC,pm_runtime,pm_verifier;

CREATE FUNCTION pm.mark_tenant_bootstrap_initialized()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
  RETURN NEW;
END;
$$;
CREATE TRIGGER trg_tenant_bootstrap_initialized
AFTER INSERT ON pm.tenants
FOR EACH ROW EXECUTE FUNCTION pm.mark_tenant_bootstrap_initialized();

ALTER TABLE pm.projects ADD COLUMN tenant_id uuid;
ALTER TABLE pm.project_members ADD COLUMN tenant_id uuid;
ALTER TABLE pm.project_members
  ADD COLUMN status text NOT NULL DEFAULT 'ACTIVE'
    CHECK (status IN ('ACTIVE','REVOKED')),
  ADD COLUMN updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  ADD COLUMN updated_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  ADD COLUMN revoked_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
  ADD COLUMN revoked_at timestamptz,
  ADD CONSTRAINT ck_project_member_revocation
    CHECK ((status='REVOKED' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL)
        OR (status='ACTIVE' AND revoked_at IS NULL AND revoked_by IS NULL)),
  ADD CONSTRAINT ck_project_owner_membership_active
    CHECK (role<>'OWNER' OR status='ACTIVE');

-- Preserve the exact historical aggregate representation: tenant_id is
-- authorization metadata, not a retroactive change to Project event payloads.
CREATE OR REPLACE FUNCTION pm.aggregate_state(p_project uuid,p_type text,p_id uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE v jsonb;
BEGIN
  CASE p_type
    WHEN 'PROJECT' THEN
      SELECT to_jsonb(x)-ARRAY['memory_sequence','last_event_hash','created_at','tenant_id']
        INTO v FROM pm.projects x WHERE x.id=p_id AND x.id=p_project;
    WHEN 'SESSION' THEN
      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.sessions x
       WHERE x.id=p_id AND x.project_id=p_project;
    WHEN 'OBJECTIVE' THEN
      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.objectives x
       WHERE x.id=p_id AND x.project_id=p_project;
    WHEN 'DECISION' THEN
      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.decisions x
       WHERE x.id=p_id AND x.project_id=p_project;
    WHEN 'TASK' THEN
      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.tasks x
       WHERE x.id=p_id AND x.project_id=p_project;
    WHEN 'EVIDENCE' THEN
      SELECT to_jsonb(x)-ARRAY['created_at'] INTO v FROM pm.evidence x
       WHERE x.id=p_id AND x.project_id=p_project;
    ELSE RAISE EXCEPTION 'UNKNOWN_AGGREGATE_TYPE';
  END CASE;
  RETURN v;
END;
$$;

-- Legacy data updates must not invoke application-actor guards: the migration
-- runs under the trusted administrator, not an end-user session_user.
ALTER TABLE pm.projects DISABLE TRIGGER USER;
ALTER TABLE pm.project_members DISABLE TRIGGER USER;

-- Deterministic legacy bootstrap. Existing project ownership is accepted only
-- when every project has the same owner and that owner is backed by exactly
-- one distinct enabled RUNTIME identity. Otherwise the transaction aborts.
DO $$
DECLARE
  v_projects bigint;
  v_owner_count bigint;
  v_runtime_users bigint;
  v_owner uuid;
  v_tenant uuid;
BEGIN
  SELECT count(*) INTO v_projects FROM pm.projects;
  IF v_projects > 0 THEN
    SELECT count(DISTINCT owner_user_id), min(owner_user_id::text)::uuid
      INTO v_owner_count,v_owner FROM pm.projects;
    IF v_owner_count <> 1 THEN
      RAISE EXCEPTION 'M1_BOOTSTRAP_AMBIGUOUS: existing projects have multiple human owners';
    END IF;
    SELECT count(DISTINCT user_id) INTO v_runtime_users
      FROM pm.database_identities
     WHERE enabled AND identity_kind='RUNTIME';
    IF v_runtime_users <> 1 OR NOT EXISTS (
      SELECT 1 FROM pm.database_identities
       WHERE enabled AND identity_kind='RUNTIME' AND user_id=v_owner
    ) THEN
      RAISE EXCEPTION 'M1_BOOTSTRAP_AMBIGUOUS: one trusted enabled RUNTIME identity matching the existing project owner is required';
    END IF;
    IF EXISTS (
      SELECT 1 FROM pm.projects p
      WHERE NOT EXISTS (
        SELECT 1 FROM pm.project_members m
         WHERE m.project_id=p.id AND m.user_id=p.owner_user_id AND m.role='OWNER'
      )
    ) THEN
      RAISE EXCEPTION 'M1_BOOTSTRAP_INVALID: project owner and OWNER membership disagree';
    END IF;

    v_tenant:=public.gen_random_uuid();
    INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
    VALUES(v_tenant,'Legacy Bootstrap Workspace',
           'legacy-'||substr(replace(v_tenant::text,'-',''),1,16),
           'ACTIVE',v_owner,v_owner);
    INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
    VALUES(v_tenant,v_owner,'TENANT_OWNER','ACTIVE',v_owner);
    INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
    SELECT v_tenant,m.user_id,'TENANT_MEMBER','ACTIVE',v_owner
      FROM (SELECT DISTINCT user_id FROM pm.project_members WHERE user_id<>v_owner) m;
    UPDATE pm.projects SET tenant_id=v_tenant;
    UPDATE pm.project_members SET tenant_id=v_tenant;
    UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
  END IF;
END $$;

ALTER TABLE pm.projects ENABLE TRIGGER USER;
ALTER TABLE pm.project_members ENABLE TRIGGER USER;

ALTER TABLE pm.projects
  ALTER COLUMN tenant_id SET NOT NULL,
  ADD CONSTRAINT fk_projects_tenant
    FOREIGN KEY(tenant_id) REFERENCES pm.tenants(id) ON DELETE RESTRICT,
  ADD CONSTRAINT uq_projects_tenant_id UNIQUE(tenant_id,id);

ALTER TABLE pm.project_members
  ALTER COLUMN tenant_id SET NOT NULL,
  ADD CONSTRAINT fk_project_members_project_tenant
    FOREIGN KEY(tenant_id,project_id) REFERENCES pm.projects(tenant_id,id) ON DELETE RESTRICT,
  ADD CONSTRAINT fk_project_members_tenant_user
    FOREIGN KEY(tenant_id,user_id) REFERENCES pm.tenant_memberships(tenant_id,user_id) ON DELETE RESTRICT;

-- Tenant membership predicates always derive the actor from session_user.
CREATE FUNCTION pm.is_active_tenant_member(p_tenant uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM pm.tenant_memberships tm
      JOIN pm.tenants t ON t.id=tm.tenant_id
     WHERE tm.tenant_id=p_tenant
       AND tm.user_id=pm.authenticated_actor()
       AND tm.status='ACTIVE'
       AND t.status='ACTIVE'
  );
$$;

CREATE FUNCTION pm.has_tenant_role(p_tenant uuid,p_roles text[])
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM pm.tenant_memberships tm
      JOIN pm.tenants t ON t.id=tm.tenant_id
     WHERE tm.tenant_id=p_tenant
       AND tm.user_id=pm.authenticated_actor()
       AND tm.status='ACTIVE'
       AND t.status='ACTIVE'
       AND tm.role=ANY(p_roles)
  );
$$;

CREATE OR REPLACE FUNCTION pm.has_project_role(
  p_project uuid,p_actor uuid,p_allowed text[]
)
RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  IF p_actor IS DISTINCT FROM pm.authenticated_actor() THEN
    RETURN false;
  END IF;
  RETURN EXISTS (
    SELECT 1
      FROM pm.project_members m
      JOIN pm.tenant_memberships tm
        ON tm.tenant_id=m.tenant_id AND tm.user_id=m.user_id
      JOIN pm.tenants t ON t.id=m.tenant_id
     WHERE m.project_id=p_project
       AND m.user_id=p_actor
       AND m.role=ANY(p_allowed)
       AND m.status='ACTIVE'
       AND tm.status='ACTIVE'
       AND t.status='ACTIVE'
  );
END;
$$;

-- Optional tenant_id is a selector, never a capability. If omitted, exactly
-- one active membership is required. The first legacy/single-user request may
-- create one bootstrap tenant only when no tenant exists anywhere.
CREATE FUNCTION pm.resolve_actor_tenant(p_tenant uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE
  v_actor uuid;
  v_count bigint;
  v_tenant uuid;
  v_initialized boolean;
  v_runtime_count bigint;
  v_runtime_user uuid;
BEGIN
  v_actor:=pm.require_runtime_identity();
  IF p_tenant IS NOT NULL THEN
    IF NOT pm.is_active_tenant_member(p_tenant) THEN
      RAISE EXCEPTION 'TENANT_MEMBERSHIP_REQUIRED' USING ERRCODE='42501';
    END IF;
    RETURN p_tenant;
  END IF;

  SELECT count(*),min(tm.tenant_id::text)::uuid
    INTO v_count,v_tenant
    FROM pm.tenant_memberships tm
    JOIN pm.tenants t ON t.id=tm.tenant_id
   WHERE tm.user_id=v_actor AND tm.status='ACTIVE' AND t.status='ACTIVE';
  IF v_count=1 THEN RETURN v_tenant; END IF;
  IF v_count>1 THEN
    RAISE EXCEPTION 'TENANT_SELECTION_REQUIRED' USING ERRCODE='22023';
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended('pm:m1:bootstrap-tenant',0));
  SELECT initialized INTO v_initialized
    FROM pm.tenant_bootstrap_state WHERE singleton FOR UPDATE;
  IF v_initialized OR EXISTS (SELECT 1 FROM pm.tenants) THEN
    RAISE EXCEPTION 'ACTIVE_TENANT_MEMBERSHIP_REQUIRED' USING ERRCODE='42501';
  END IF;

  -- Never let the first request arbitrarily claim an existing deployment.
  -- Bootstrap is allowed only when trusted DB identity records prove that
  -- exactly one enabled RUNTIME human exists and it is the current actor.
  SELECT count(DISTINCT user_id),min(user_id::text)::uuid
    INTO v_runtime_count,v_runtime_user
    FROM pm.database_identities
   WHERE enabled AND identity_kind='RUNTIME';
  IF v_runtime_count<>1 OR v_runtime_user IS DISTINCT FROM v_actor THEN
    RAISE EXCEPTION 'TENANT_BOOTSTRAP_AMBIGUOUS: exactly one enabled RUNTIME identity is required'
      USING ERRCODE='42501';
  END IF;

  v_tenant:=public.gen_random_uuid();
  INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
  VALUES(v_tenant,'Workspace',
         'workspace-'||substr(replace(v_actor::text,'-',''),1,16),
         'ACTIVE',v_actor,v_actor);
  INSERT INTO pm.tenant_memberships(tenant_id,user_id,role,status,created_by)
  VALUES(v_tenant,v_actor,'TENANT_OWNER','ACTIVE',v_actor);
  UPDATE pm.tenant_bootstrap_state SET initialized=true WHERE singleton;
  RETURN v_tenant;
END;
$$;

CREATE FUNCTION pm.validate_project_tenant_member()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE v_tenant uuid;
BEGIN
  SELECT tenant_id INTO v_tenant FROM pm.projects WHERE id=NEW.project_id;
  IF NOT FOUND OR NEW.tenant_id IS DISTINCT FROM v_tenant
     OR (NEW.status='ACTIVE' AND NOT EXISTS (
       SELECT 1 FROM pm.tenant_memberships tm
        JOIN pm.tenants t ON t.id=tm.tenant_id
       WHERE tm.tenant_id=NEW.tenant_id AND tm.user_id=NEW.user_id
         AND tm.status='ACTIVE' AND t.status='ACTIVE'
     )) THEN
    RAISE EXCEPTION 'PROJECT_MEMBER_MUST_BE_ACTIVE_TENANT_MEMBER'
      USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER trg_project_member_tenant_guard
BEFORE INSERT OR UPDATE OF tenant_id,project_id,user_id,status ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.validate_project_tenant_member();

CREATE FUNCTION pm.guard_project_tenant_immutable()
RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  IF TG_OP='UPDATE' AND NEW.tenant_id IS DISTINCT FROM OLD.tenant_id THEN
    RAISE EXCEPTION 'PROJECT_TENANT_OWNERSHIP_IS_IMMUTABLE'
      USING ERRCODE='42501';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER trg_project_tenant_immutable
BEFORE UPDATE ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_tenant_immutable();

-- Keep the existing owner-membership entrypoint but bind the row to its
-- immutable project tenant and require active tenant membership.
CREATE OR REPLACE FUNCTION pm.create_initial_owner_membership(p_project uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE
  v_actor uuid;
  v_owner uuid;
  v_tenant uuid;
  v_sequence bigint;
BEGIN
  v_actor:=pm.require_runtime_identity();
  SELECT owner_user_id,tenant_id,memory_sequence
    INTO v_owner,v_tenant,v_sequence
    FROM pm.projects WHERE id=p_project;
  IF NOT FOUND OR v_owner<>v_actor OR v_sequence<>0
     OR NOT pm.is_active_tenant_member(v_tenant) THEN
    RAISE EXCEPTION 'INVALID_INITIAL_OWNER_MEMBERSHIP' USING ERRCODE='42501';
  END IF;
  IF EXISTS (SELECT 1 FROM pm.project_members WHERE project_id=p_project) THEN
    RAISE EXCEPTION 'INITIAL_OWNER_MEMBERSHIP_ALREADY_EXISTS';
  END IF;
  INSERT INTO pm.project_members(tenant_id,project_id,user_id,role,added_by)
  VALUES(v_tenant,p_project,v_actor,'OWNER',v_actor);
END;
$$;

CREATE FUNCTION pm.prevent_project_owner_tenant_revocation()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  IF TG_OP='DELETE' THEN
    RAISE EXCEPTION 'TENANT_MEMBERSHIP_HARD_DELETE_PROHIBITED'
      USING ERRCODE='42501';
  END IF;
  -- Use catalog membership rather than pg_has_role: PostgreSQL superusers
  -- implicitly pass pg_has_role checks but are not application identities.
  IF NOT EXISTS (
    WITH RECURSIVE runtime_members(oid) AS (
      SELECT oid FROM pg_roles WHERE rolname='pm_runtime'
      UNION
      SELECT am.member FROM pg_auth_members am
        JOIN runtime_members rm ON am.roleid=rm.oid
    )
    SELECT 1 FROM runtime_members
     WHERE oid=(SELECT oid FROM pg_roles WHERE rolname=session_user)
  ) THEN
    RETURN NEW;
  END IF;
  IF NEW.status IS DISTINCT FROM 'ACTIVE'
     AND EXISTS (
       SELECT 1 FROM pm.projects p
        WHERE p.tenant_id=OLD.tenant_id AND p.owner_user_id=OLD.user_id
     ) THEN
    RAISE EXCEPTION 'PROJECT_OWNER_MUST_TRANSFER_OWNERSHIP_BEFORE_TENANT_REVOCATION'
      USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER trg_tenant_membership_owner_guard
BEFORE UPDATE OF status OR DELETE ON pm.tenant_memberships
FOR EACH ROW EXECUTE FUNCTION pm.prevent_project_owner_tenant_revocation();

-- Tenant-owner invariant: an ACTIVE tenant must retain an active TENANT_OWNER.
CREATE FUNCTION pm.validate_tenant_owner_final()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE v_tenant uuid;
BEGIN
  IF TG_TABLE_NAME='tenants' THEN
    v_tenant:=COALESCE(NEW.id,OLD.id);
  ELSE
    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
  END IF;
  IF EXISTS (SELECT 1 FROM pm.tenants WHERE id=v_tenant AND status='ACTIVE')
     AND NOT EXISTS (
       SELECT 1 FROM pm.tenant_memberships
        WHERE tenant_id=v_tenant AND role='TENANT_OWNER' AND status='ACTIVE'
     ) THEN
    RAISE EXCEPTION 'ACTIVE_TENANT_REQUIRES_ACTIVE_OWNER'
      USING ERRCODE='23514';
  END IF;
  RETURN NULL;
END;
$$;
CREATE CONSTRAINT TRIGGER ctr_tenant_owner_after_tenant
AFTER INSERT OR UPDATE ON pm.tenants
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_tenant_owner_final();
CREATE CONSTRAINT TRIGGER ctr_tenant_owner_after_membership
AFTER INSERT OR UPDATE OR DELETE ON pm.tenant_memberships
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_tenant_owner_final();

-- Append-only audit records for membership and tenant lifecycle mutations.
CREATE FUNCTION pm.touch_tenant_updated_at()
RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  NEW.updated_at:=clock_timestamp();
  RETURN NEW;
END;
$$;

CREATE FUNCTION pm.prevent_tenant_hard_delete()
RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  RAISE EXCEPTION 'TENANT_HARD_DELETE_PROHIBITED: use a lifecycle status'
    USING ERRCODE='42501';
END;
$$;
CREATE TRIGGER trg_tenants_no_hard_delete
BEFORE DELETE ON pm.tenants
FOR EACH ROW EXECUTE FUNCTION pm.prevent_tenant_hard_delete();

CREATE FUNCTION pm.prevent_project_membership_hard_delete()
RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,pm,pg_temp
AS $$
BEGIN
  RAISE EXCEPTION 'PROJECT_MEMBERSHIP_HARD_DELETE_PROHIBITED: use REVOKED status'
    USING ERRCODE='42501';
END;
$$;
CREATE TRIGGER trg_project_members_no_hard_delete
BEFORE DELETE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.prevent_project_membership_hard_delete();
CREATE TRIGGER trg_tenants_touch_updated_at
BEFORE UPDATE ON pm.tenants
FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();
CREATE TRIGGER trg_tenant_memberships_touch_updated_at
BEFORE UPDATE ON pm.tenant_memberships
FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();
CREATE TRIGGER trg_project_members_touch_updated_at
BEFORE UPDATE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.touch_tenant_updated_at();

CREATE FUNCTION pm.record_tenant_audit()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE
  v_tenant uuid;
  v_actor uuid;
  v_subject uuid;
  v_details jsonb;
BEGIN
  IF TG_TABLE_NAME='tenants' THEN
    v_tenant:=COALESCE(NEW.id,OLD.id);
    v_actor:=COALESCE(NEW.updated_by,NEW.created_by,OLD.updated_by,OLD.created_by);
    v_details:=jsonb_build_object('status',COALESCE(NEW.status,OLD.status));
  ELSIF TG_TABLE_NAME='tenant_memberships' THEN
    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
    v_subject:=COALESCE(NEW.user_id,OLD.user_id);
    v_actor:=COALESCE(NEW.updated_by,NEW.revoked_by,NEW.created_by,
                      OLD.updated_by,OLD.revoked_by,OLD.created_by);
    v_details:=jsonb_build_object('role',COALESCE(NEW.role,OLD.role),
      'status',COALESCE(NEW.status,OLD.status));
  ELSE
    v_tenant:=COALESCE(NEW.tenant_id,OLD.tenant_id);
    v_subject:=COALESCE(NEW.user_id,OLD.user_id);
    v_actor:=COALESCE(NEW.revoked_by,NEW.updated_by,NEW.added_by,
                      OLD.revoked_by,OLD.updated_by,OLD.added_by);
    v_details:=jsonb_build_object('project_id',COALESCE(NEW.project_id,OLD.project_id),
      'role',COALESCE(NEW.role,OLD.role),'status',COALESCE(NEW.status,OLD.status));
  END IF;
  IF v_actor IS NULL THEN
    RAISE EXCEPTION 'TENANT_AUDIT_ACTOR_REQUIRED' USING ERRCODE='23502';
  END IF;
  INSERT INTO pm.tenant_audit_events(tenant_id,actor_user_id,subject_user_id,event_type,details)
  VALUES(v_tenant,v_actor,v_subject,TG_TABLE_NAME||'_'||lower(TG_OP),v_details);
  RETURN NULL;
END;
$$;

-- Bootstrap provenance is recorded before FORCE RLS is enabled. It is not an
-- event in the immutable Project history and does not alter any event hash.
DO $$
DECLARE v_tenant uuid; v_actor uuid;
BEGIN
  SELECT id,created_by INTO v_tenant,v_actor FROM pm.tenants ORDER BY created_at LIMIT 1;
  IF v_tenant IS NOT NULL THEN
    INSERT INTO pm.tenant_audit_events(tenant_id,actor_user_id,event_type,details)
    VALUES(v_tenant,v_actor,'M1_LEGACY_BOOTSTRAP_COMPLETED',
      jsonb_build_object('project_count',(SELECT count(*) FROM pm.projects)));
  END IF;
END $$;

CREATE TRIGGER trg_tenant_audit
AFTER INSERT OR UPDATE ON pm.tenants
FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
CREATE TRIGGER trg_tenant_membership_audit
AFTER INSERT OR UPDATE OR DELETE ON pm.tenant_memberships
FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
CREATE TRIGGER trg_project_membership_audit
AFTER INSERT OR UPDATE OR DELETE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.record_tenant_audit();
CREATE TRIGGER trg_tenant_audit_immutable
BEFORE UPDATE OR DELETE ON pm.tenant_audit_events
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable();

-- Replace the permissive pre-M1 policies before installing tenant-aware ones.
DROP POLICY IF EXISTS projects_member_read ON pm.projects;
DROP POLICY IF EXISTS projects_owner_insert ON pm.projects;
DROP POLICY IF EXISTS projects_member_update ON pm.projects;
DROP POLICY IF EXISTS members_member_read ON pm.project_members;
DROP POLICY IF EXISTS snapshots_member_read ON pm.memory_snapshots;
DROP POLICY IF EXISTS sessions_member_read ON pm.sessions;
DROP POLICY IF EXISTS objectives_member_read ON pm.objectives;
DROP POLICY IF EXISTS decisions_member_read ON pm.decisions;
DROP POLICY IF EXISTS tasks_member_read ON pm.tasks;
DROP POLICY IF EXISTS evidence_member_read ON pm.evidence;
DROP POLICY IF EXISTS events_member_read ON pm.memory_events;
DROP POLICY IF EXISTS event_refs_member_read ON pm.event_evidence_refs;
DROP POLICY IF EXISTS task_evidence_member_read ON pm.task_evidence;
DROP POLICY IF EXISTS snapshots_runtime_insert ON pm.memory_snapshots;
DROP POLICY IF EXISTS sessions_runtime_insert ON pm.sessions;
DROP POLICY IF EXISTS sessions_runtime_update ON pm.sessions;
DROP POLICY IF EXISTS objectives_runtime_insert ON pm.objectives;
DROP POLICY IF EXISTS objectives_runtime_update ON pm.objectives;
DROP POLICY IF EXISTS decisions_runtime_insert ON pm.decisions;
DROP POLICY IF EXISTS decisions_runtime_update ON pm.decisions;
DROP POLICY IF EXISTS tasks_runtime_insert ON pm.tasks;
DROP POLICY IF EXISTS tasks_runtime_update ON pm.tasks;
DROP POLICY IF EXISTS evidence_runtime_insert ON pm.evidence;
DROP POLICY IF EXISTS evidence_runtime_update ON pm.evidence;
DROP POLICY IF EXISTS events_runtime_insert ON pm.memory_events;
DROP POLICY IF EXISTS event_refs_runtime_insert ON pm.event_evidence_refs;
DROP POLICY IF EXISTS task_evidence_runtime_insert ON pm.task_evidence;

-- RLS is forced on all tenant and Project-owned tables. pm_migrator is a
-- NOLOGIN/NOBYPASSRLS owner for SECURITY DEFINER business/validation functions;
-- its tenant-table policies are privileged, while its Project-data policies
-- still require the session_user actor's active tenant + project role.
ALTER TABLE pm.tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.tenants FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.tenant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.tenant_memberships FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.tenant_audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.tenant_audit_events FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.projects FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.project_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.project_members FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.app_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.app_users FORCE ROW LEVEL SECURITY;
ALTER TABLE pm.idempotency_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.idempotency_requests FORCE ROW LEVEL SECURITY;

CREATE POLICY tenants_member_read ON pm.tenants
FOR SELECT TO pm_runtime,pm_verifier
USING (pm.is_active_tenant_member(id));
CREATE POLICY tenants_function_owner ON pm.tenants
FOR ALL TO pm_migrator USING (true) WITH CHECK (true);

CREATE POLICY tenant_memberships_member_read ON pm.tenant_memberships
FOR SELECT TO pm_runtime,pm_verifier
USING (user_id=pm.authenticated_actor()
  OR pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
CREATE POLICY tenant_memberships_function_owner ON pm.tenant_memberships
FOR ALL TO pm_migrator USING (true) WITH CHECK (true);

CREATE POLICY tenant_audit_admin_read ON pm.tenant_audit_events
FOR SELECT TO pm_runtime,pm_verifier
USING (pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
CREATE POLICY tenant_audit_function_owner ON pm.tenant_audit_events
FOR ALL TO pm_migrator USING (true) WITH CHECK (true);

CREATE POLICY projects_member_read ON pm.projects
FOR SELECT TO pm_runtime,pm_verifier
USING (pm.has_project_role(id,pm.authenticated_actor(),
                           ARRAY['OWNER','EDITOR','VIEWER']));
CREATE POLICY projects_function_owner_bootstrap_read ON pm.projects
FOR SELECT TO pm_migrator
USING ((owner_user_id=pm.authenticated_actor()
        AND pm.is_active_tenant_member(tenant_id))
       OR pm.has_project_role(id,pm.authenticated_actor(),
                              ARRAY['OWNER','EDITOR','VIEWER']));
-- Tenant administrators may inspect only the minimal Project owner metadata
-- inside this non-login SECURITY DEFINER boundary to prevent revoking a
-- tenant member who still owns a Project. This is not a content-access policy.
CREATE POLICY projects_function_tenant_admin_guard ON pm.projects
FOR SELECT TO pm_migrator
USING (pm.has_tenant_role(tenant_id,ARRAY['TENANT_OWNER','TENANT_ADMIN']));
CREATE POLICY projects_owner_insert ON pm.projects
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (owner_user_id=pm.require_runtime_identity()
            AND pm.is_active_tenant_member(tenant_id));
CREATE POLICY projects_member_update ON pm.projects
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY project_members_function_owner_read ON pm.project_members
FOR SELECT TO pm_migrator USING (pm.is_active_tenant_member(tenant_id));
CREATE POLICY project_members_member_read ON pm.project_members
FOR SELECT TO pm_runtime,pm_verifier
USING (pm.has_project_role(project_id,pm.authenticated_actor(),
                           ARRAY['OWNER','EDITOR','VIEWER']));
CREATE POLICY project_members_initial_owner_insert ON pm.project_members
FOR INSERT TO pm_migrator
WITH CHECK (user_id=pm.authenticated_actor() AND role='OWNER'
            AND pm.is_active_tenant_member(tenant_id));

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'memory_snapshots','sessions','objectives','decisions','tasks','evidence',
    'memory_events','event_evidence_refs','task_evidence'
  ] LOOP
    EXECUTE format('ALTER TABLE pm.%I ENABLE ROW LEVEL SECURITY',t);
    EXECUTE format('ALTER TABLE pm.%I FORCE ROW LEVEL SECURITY',t);
    EXECUTE format(
      'CREATE POLICY %I ON pm.%I FOR SELECT TO pm_runtime,pm_verifier,pm_migrator USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY[''OWNER'',''EDITOR'',''VIEWER'']))',
      t||'_tenant_project_read',t);
  END LOOP;
END $$;

-- Writes remain OWNER/EDITOR-only. Verifier writes occur only through the
-- narrowly granted pm.verify_evidence SECURITY DEFINER entrypoint.
CREATE POLICY snapshots_runtime_insert ON pm.memory_snapshots
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY sessions_runtime_insert ON pm.sessions
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (user_id=pm.authenticated_actor()
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY sessions_runtime_update ON pm.sessions
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY objectives_runtime_insert ON pm.objectives
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (created_by=pm.authenticated_actor()
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY objectives_runtime_update ON pm.objectives
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY decisions_runtime_insert ON pm.decisions
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (created_by=pm.authenticated_actor() AND status='PROPOSED'
  AND approved_by IS NULL AND approved_at IS NULL
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY decisions_runtime_update ON pm.decisions
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY tasks_runtime_insert ON pm.tasks
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (created_by=pm.authenticated_actor()
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY tasks_runtime_update ON pm.tasks
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY evidence_runtime_insert ON pm.evidence
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (created_by=pm.authenticated_actor()
  AND verification_status IN ('UNVERIFIED','USER_REPORTED')
  AND verified_by IS NULL AND verified_at IS NULL AND verification_method IS NULL
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY evidence_runtime_update ON pm.evidence
FOR UPDATE TO pm_runtime,pm_migrator
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY events_runtime_insert ON pm.memory_events
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (actor_user_id=pm.authenticated_actor()
  AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY event_refs_runtime_insert ON pm.event_evidence_refs
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));
CREATE POLICY task_evidence_runtime_insert ON pm.task_evidence
FOR INSERT TO pm_runtime,pm_migrator
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY idempotency_actor_select ON pm.idempotency_requests
FOR SELECT TO pm_migrator
USING (user_id=pm.authenticated_actor()
  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])));
CREATE POLICY idempotency_actor_insert ON pm.idempotency_requests
FOR INSERT TO pm_migrator
WITH CHECK (user_id=pm.authenticated_actor());
CREATE POLICY idempotency_actor_update ON pm.idempotency_requests
FOR UPDATE TO pm_migrator
USING (user_id=pm.authenticated_actor()
  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])))
WITH CHECK (user_id=pm.authenticated_actor()
  AND (project_id IS NULL OR pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR','VIEWER'])));

CREATE POLICY app_users_function_owner ON pm.app_users
FOR ALL TO pm_migrator USING (true) WITH CHECK (true);

-- Idempotency replay must re-check current Project authorization. This prevents
-- a revoked/suspended member from replaying a previously completed operation.
CREATE OR REPLACE FUNCTION pm.acquire_idempotency(
  p_operation text,p_key text,p_request_hash bytea
)
RETURNS TABLE(acquired boolean,replay_project_id uuid,replay_event_id uuid,replay_response jsonb)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,pm,pg_temp
AS $$
DECLARE
  v_actor uuid;
  v_row pm.idempotency_requests%ROWTYPE;
BEGIN
  v_actor:=pm.authenticated_actor();
  IF p_key IS NULL OR length(btrim(p_key))=0 OR octet_length(p_request_hash)<>32 THEN
    RAISE EXCEPTION 'INVALID_IDEMPOTENCY_INPUT';
  END IF;
  INSERT INTO pm.idempotency_requests(user_id,operation,idempotency_key,request_sha256)
  VALUES(v_actor,p_operation,p_key,p_request_hash)
  ON CONFLICT(user_id,operation,idempotency_key) DO NOTHING;
  SELECT * INTO v_row FROM pm.idempotency_requests
   WHERE user_id=v_actor AND operation=p_operation AND idempotency_key=p_key FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'IDEMPOTENCY_RECORD_NOT_ACCESSIBLE' USING ERRCODE='42501';
  END IF;
  IF v_row.request_sha256<>p_request_hash THEN
    RAISE EXCEPTION 'IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST' USING ERRCODE='23505';
  END IF;
  IF v_row.response_json IS NOT NULL THEN
    IF v_row.project_id IS NOT NULL AND NOT pm.has_project_role(
      v_row.project_id,v_actor,ARRAY['OWNER','EDITOR','VIEWER']) THEN
      RAISE EXCEPTION 'PROJECT_ACCESS_REVOKED' USING ERRCODE='42501';
    END IF;
    RETURN QUERY SELECT false,v_row.project_id,v_row.event_id,v_row.response_json;
  ELSE
    RETURN QUERY SELECT true,NULL::uuid,NULL::uuid,NULL::jsonb;
  END IF;
END;
$$;

-- Audit and identity functions are deliberately not PUBLIC entrypoints.
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON pm.database_identities,pm.idempotency_requests,
              pm.tenant_bootstrap_state
FROM pm_runtime,pm_verifier;
REVOKE ALL ON pm.tenants,pm.tenant_memberships,pm.tenant_audit_events
FROM pm_runtime,pm_verifier;
REVOKE ALL ON pm.project_members FROM pm_runtime,pm_verifier;
REVOKE INSERT,UPDATE,DELETE ON
  pm.projects,pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence,
  pm.memory_snapshots,pm.memory_events,pm.event_evidence_refs,pm.task_evidence
FROM pm_verifier;

GRANT SELECT ON pm.tenants,pm.tenant_memberships,pm.tenant_audit_events
TO pm_runtime,pm_verifier;
GRANT SELECT ON pm.app_users,pm.projects,pm.project_members,pm.memory_snapshots,
  pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence,
  pm.memory_events,pm.event_evidence_refs,pm.task_evidence
TO pm_runtime,pm_verifier;

GRANT INSERT(id,name,slug,description,owner_user_id,tenant_id)
ON pm.projects TO pm_runtime;
GRANT UPDATE(name,description,version) ON pm.projects TO pm_runtime;

GRANT EXECUTE ON FUNCTION pm.authenticated_actor() TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.has_project_role(uuid,uuid,text[]) TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.is_active_tenant_member(uuid) TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.has_tenant_role(uuid,text[]) TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.resolve_actor_tenant(uuid) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.require_runtime_identity() TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.require_verifier_identity() TO pm_verifier;
GRANT EXECUTE ON FUNCTION pm.create_initial_owner_membership(uuid) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.acquire_idempotency(text,text,bytea) TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.complete_idempotency(text,text,uuid,uuid,jsonb) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.verify_evidence(uuid,uuid,bigint,text,text,bytea,uuid) TO pm_verifier;

-- Final privilege/ownership checks. A login that can bypass RLS invalidates
-- the tenant boundary even when every policy is correct.
DO $$
DECLARE v_bad text;
BEGIN
  WITH RECURSIVE app_members(oid) AS (
    SELECT oid FROM pg_roles WHERE rolname IN ('pm_runtime','pm_verifier')
    UNION
    SELECT m.member FROM pg_auth_members m
      JOIN app_members a ON a.oid=m.roleid
  )
  SELECT string_agg(r.rolname,',') INTO v_bad
    FROM pg_roles r JOIN app_members a ON a.oid=r.oid
   WHERE r.rolname NOT IN ('pm_runtime','pm_verifier')
     AND (r.rolsuper OR r.rolbypassrls);
  IF v_bad IS NOT NULL THEN
    RAISE EXCEPTION 'Unsafe application LOGIN roles (SUPERUSER/BYPASSRLS): %',v_bad;
  END IF;

  SELECT string_agg(c.relname,',') INTO v_bad
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_roles r ON r.oid=c.relowner
   WHERE n.nspname='pm' AND c.relkind IN ('r','p')
     AND r.rolname<>'pm_migrator';
  IF v_bad IS NOT NULL THEN
    RAISE EXCEPTION 'Unexpected pm table owners: %',v_bad;
  END IF;

  IF EXISTS (
    SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
     WHERE n.nspname='pm' AND c.relkind IN ('r','p')
       AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity)
       AND c.relname NOT IN ('database_identities','tenant_bootstrap_state')
  ) THEN
    RAISE EXCEPTION 'A tenant/Project table lacks ENABLE+FORCE ROW LEVEL SECURITY';
  END IF;
END $$;

-- Security review guard: every SECURITY DEFINER function must be owned by the
-- non-login, NOBYPASSRLS migration/function role and pin search_path.
DO $$
DECLARE r record;
BEGIN
  FOR r IN
    SELECT p.oid::regprocedure AS signature, owner.rolname AS owner_name,
           p.proconfig
      FROM pg_proc p
      JOIN pg_namespace n ON n.oid=p.pronamespace
      JOIN pg_roles owner ON owner.oid=p.proowner
     WHERE n.nspname='pm' AND p.prosecdef
  LOOP
    IF r.owner_name<>'pm_migrator'
       OR NOT EXISTS (SELECT 1 FROM unnest(COALESCE(r.proconfig,ARRAY[]::text[])) c
                       WHERE c LIKE 'search_path=%') THEN
      RAISE EXCEPTION 'Unsafe SECURITY DEFINER function: % owner=% config=%',
        r.signature,r.owner_name,r.proconfig;
    END IF;
  END LOOP;
END $$;

RESET ROLE;
INSERT INTO public.pm_schema_migrations(version)
VALUES ('0002_tenant_foundation');
COMMIT;
