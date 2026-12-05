-- ============================================================================
-- Test 20 - Corrective integrated Migration 0001
-- Vertical-slice implementation branch; DEC-01 through DEC-05 remain unresolved
-- PostgreSQL 16+
--
-- Baseline:
--   reply.md, main
--   Git blob SHA:
--   3aa13b6ceabaa7061a30ec0ff8c8e209244eee36
--
-- Install only into a new disposable database.
-- Bootstrap requires a trusted PostgreSQL administrator.
-- PostgreSQL execution has NOT been performed.
--
-- Identity:
--   Actor identity is mapped from session_user.
--   Shared application logins cannot prove distinct end-user identities.
--
-- Transaction model:
--   Every aggregate mutation must have exactly one corresponding event
--   for its aggregate version.
--   Event sequence allocation is database-controlled.
--   Event and projection writes must commit atomically.
-- ============================================================================

BEGIN;

DO $$
BEGIN
    IF current_setting('server_version_num')::integer < 160000 THEN
        RAISE EXCEPTION 'PostgreSQL 16+ required';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = current_user
          AND rolsuper
    ) THEN
        RAISE EXCEPTION 'Trusted superuser bootstrap required';
    END IF;
END;
$$;

-- --------------------------------------------------------------------------
-- 1. Capability roles
-- --------------------------------------------------------------------------

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='pm_migrator') THEN
        CREATE ROLE pm_migrator NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='pm_runtime') THEN
        CREATE ROLE pm_runtime NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='pm_verifier') THEN
        CREATE ROLE pm_verifier NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
END;
$$;

DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT *
        FROM pg_roles
        WHERE rolname IN ('pm_migrator','pm_runtime','pm_verifier')
    LOOP
        IF r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
           OR r.rolreplication OR r.rolbypassrls OR r.rolcanlogin THEN
            RAISE EXCEPTION 'Unsafe capability role: %',r.rolname;
        END IF;
    END LOOP;
END;
$$;

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;

CREATE SCHEMA pm AUTHORIZATION pm_migrator;
REVOKE ALL ON SCHEMA pm FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA pm TO pm_runtime,pm_verifier;

SET ROLE pm_migrator;

-- --------------------------------------------------------------------------
-- 2. Identity mapping
-- --------------------------------------------------------------------------

CREATE TABLE pm.app_users (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    oidc_issuer text NOT NULL,
    oidc_subject text NOT NULL,
    email text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (oidc_issuer,oidc_subject),
    CHECK (length(btrim(oidc_issuer))>0),
    CHECK (length(btrim(oidc_subject))>0)
);

CREATE TABLE pm.database_identities (
    database_role name PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    identity_kind text NOT NULL
        CHECK (identity_kind IN ('RUNTIME','VERIFIER')),
    enabled boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE FUNCTION pm.authenticated_actor()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_user uuid;
    v_kind text;
BEGIN
    IF NOT (
        pg_has_role(session_user,'pm_runtime','member')
        OR pg_has_role(session_user,'pm_verifier','member')
    ) THEN
        RAISE EXCEPTION 'APPLICATION_LOGIN_ROLE_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    SELECT user_id,identity_kind
      INTO v_user,v_kind
      FROM pm.database_identities
     WHERE database_role=session_user::name
       AND enabled;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'DATABASE_LOGIN_IDENTITY_NOT_MAPPED'
            USING ERRCODE='42501';
    END IF;

    IF pg_has_role(session_user,'pm_runtime','member')
       AND v_kind<>'RUNTIME' THEN
        RAISE EXCEPTION 'RUNTIME_IDENTITY_KIND_MISMATCH'
            USING ERRCODE='42501';
    END IF;

    IF pg_has_role(session_user,'pm_verifier','member')
       AND v_kind<>'VERIFIER' THEN
        RAISE EXCEPTION 'VERIFIER_IDENTITY_KIND_MISMATCH'
            USING ERRCODE='42501';
    END IF;

    RETURN v_user;
END;
$$;

CREATE FUNCTION pm.require_runtime_identity()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_user uuid;
BEGIN
    IF NOT pg_has_role(session_user,'pm_runtime','member') THEN
        RAISE EXCEPTION 'RUNTIME_LOGIN_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    v_user:=pm.authenticated_actor();
    RETURN v_user;
END;
$$;

CREATE FUNCTION pm.require_verifier_identity()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_user uuid;
BEGIN
    IF NOT pg_has_role(session_user,'pm_verifier','member') THEN
        RAISE EXCEPTION 'VERIFIER_LOGIN_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    v_user:=pm.authenticated_actor();
    RETURN v_user;
END;
$$;

-- --------------------------------------------------------------------------
-- 3. Projects and membership
-- --------------------------------------------------------------------------

CREATE TABLE pm.projects (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    name text NOT NULL,
    slug text NOT NULL UNIQUE,
    description text NOT NULL DEFAULT '',
    owner_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    version integer NOT NULL DEFAULT 1 CHECK (version>0),
    memory_sequence bigint NOT NULL DEFAULT 0 CHECK (memory_sequence>=0),
    last_event_hash bytea,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),
    CHECK (
        (memory_sequence=0 AND last_event_hash IS NULL)
        OR
        (memory_sequence>0 AND octet_length(last_event_hash)=32)
    )
);

CREATE TABLE pm.project_members (
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    role text NOT NULL CHECK (role IN ('OWNER','EDITOR','VIEWER')),
    added_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (project_id,user_id)
);

CREATE UNIQUE INDEX uq_project_single_owner
    ON pm.project_members(project_id)
    WHERE role='OWNER';

CREATE FUNCTION pm.has_project_role(
    p_project uuid,
    p_actor uuid,
    p_allowed text[]
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM pm.project_members m
        WHERE m.project_id=p_project
          AND m.user_id=p_actor
          AND m.role=ANY(p_allowed)
    );
$$;

CREATE FUNCTION pm.create_initial_owner_membership(
    p_project uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_owner uuid;
    v_sequence bigint;
BEGIN
    v_actor:=pm.require_runtime_identity();

    SELECT owner_user_id,memory_sequence
      INTO v_owner,v_sequence
      FROM pm.projects
     WHERE id=p_project
     FOR UPDATE;

    IF NOT FOUND OR v_owner<>v_actor OR v_sequence<>0 THEN
        RAISE EXCEPTION 'INVALID_INITIAL_OWNER_MEMBERSHIP'
            USING ERRCODE='42501';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pm.project_members WHERE project_id=p_project
    ) THEN
        RAISE EXCEPTION 'INITIAL_OWNER_MEMBERSHIP_ALREADY_EXISTS';
    END IF;

    INSERT INTO pm.project_members(project_id,user_id,role,added_by)
    VALUES(p_project,v_actor,'OWNER',v_actor);
END;
$$;

-- --------------------------------------------------------------------------
-- 4. Snapshots and sessions
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_snapshots (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    memory_sequence bigint NOT NULL CHECK (memory_sequence>=0),
    event_hash bytea,
    state_json jsonb NOT NULL,
    state_sha256 bytea NOT NULL CHECK (octet_length(state_sha256)=32),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (memory_sequence=0 AND event_hash IS NULL)
        OR
        (memory_sequence>0 AND octet_length(event_hash)=32)
    ),
    UNIQUE(project_id,id),
    UNIQUE(project_id,memory_sequence)
);

CREATE TABLE pm.sessions (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    status text NOT NULL
        CHECK (status IN ('ACTIVE','COMPLETED','ABANDONED')),
    version integer NOT NULL DEFAULT 1 CHECK (version>0),
    start_memory_sequence bigint NOT NULL CHECK (start_memory_sequence>=0),
    context_snapshot_id uuid NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ended_at timestamptz,
    CHECK (
        (status='ACTIVE' AND ended_at IS NULL)
        OR
        (status IN ('COMPLETED','ABANDONED') AND ended_at IS NOT NULL)
    ),
    UNIQUE(project_id,id),
    UNIQUE(project_id,id,user_id),
    FOREIGN KEY(project_id,context_snapshot_id)
        REFERENCES pm.memory_snapshots(project_id,id)
        DEFERRABLE INITIALLY DEFERRED
);

-- --------------------------------------------------------------------------
-- 5. Objectives, decisions, tasks, evidence
-- --------------------------------------------------------------------------

CREATE TABLE pm.objectives (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    description text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'OPEN'
        CHECK(status IN ('OPEN','ACHIEVED','CANCELLED')),
    version integer NOT NULL DEFAULT 1 CHECK(version>0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK(length(btrim(title)) BETWEEN 1 AND 300),
    UNIQUE(project_id,id)
);

CREATE TABLE pm.decisions (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    rationale text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'PROPOSED'
        CHECK(status IN ('PROPOSED','APPROVED','REJECTED','SUPERSEDED')),
    version integer NOT NULL DEFAULT 1 CHECK(version>0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    approved_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    approved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK(length(btrim(title)) BETWEEN 1 AND 300),
    CHECK (
        (status='APPROVED' AND approved_by IS NOT NULL AND approved_at IS NOT NULL)
        OR
        (status<>'APPROVED' AND approved_by IS NULL AND approved_at IS NULL)
    ),
    UNIQUE(project_id,id)
);

CREATE TABLE pm.tasks (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    status text NOT NULL DEFAULT 'READY'
        CHECK(status IN ('READY','IN_PROGRESS','BLOCKED','DONE','CANCELLED')),
    version integer NOT NULL DEFAULT 1 CHECK(version>0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    CHECK(length(btrim(title)) BETWEEN 1 AND 300),
    CHECK (
        (status='DONE' AND completed_at IS NOT NULL)
        OR
        (status<>'DONE' AND completed_at IS NULL)
    ),
    UNIQUE(project_id,id)
);

CREATE TABLE pm.evidence (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    evidence_type text NOT NULL
        CHECK(evidence_type IN ('COMPLETION_PROOF','DECISION_SUPPORT','REFERENCE','OTHER')),
    description text NOT NULL,
    uri text,
    verification_status text NOT NULL DEFAULT 'UNVERIFIED'
        CHECK(verification_status IN ('UNVERIFIED','USER_REPORTED','VERIFIED','REJECTED')),
    verified_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    verified_at timestamptz,
    verification_method text,
    version integer NOT NULL DEFAULT 1 CHECK(version>0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (verification_status='VERIFIED'
         AND verified_by IS NOT NULL
         AND verified_at IS NOT NULL
         AND verification_method IS NOT NULL
         AND length(btrim(verification_method))>0)
        OR
        (verification_status<>'VERIFIED'
         AND verified_by IS NULL
         AND verified_at IS NULL
         AND verification_method IS NULL)
    ),
    UNIQUE(project_id,id)
);

-- --------------------------------------------------------------------------
-- 6. Event history and idempotency
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_events (
    event_id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    project_sequence bigint,
    event_type text NOT NULL,
    event_schema_version integer NOT NULL DEFAULT 1
        CHECK(event_schema_version=1),
    aggregate_type text NOT NULL
        CHECK(aggregate_type IN ('PROJECT','SESSION','OBJECTIVE','DECISION','TASK','EVIDENCE')),
    aggregate_id uuid NOT NULL,
    aggregate_version integer NOT NULL CHECK(aggregate_version>0),
    event_index integer NOT NULL DEFAULT 1 CHECK(event_index=1),
    actor_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    session_id uuid,
    payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
    before_state jsonb,
    after_state jsonb NOT NULL CHECK(jsonb_typeof(after_state)='object'),
    idempotency_key text NOT NULL,
    correlation_id uuid NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    previous_event_hash bytea,
    event_hash bytea NOT NULL CHECK(octet_length(event_hash)=32),
    CHECK(project_sequence>0),
    UNIQUE(project_id,project_sequence),
    UNIQUE(project_id,event_id),
    UNIQUE(project_id,aggregate_type,aggregate_id,aggregate_version),
    UNIQUE(project_id,idempotency_key),
    FOREIGN KEY(project_id,session_id,actor_user_id)
        REFERENCES pm.sessions(project_id,id,user_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE pm.idempotency_requests (
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    operation text NOT NULL,
    idempotency_key text NOT NULL,
    request_sha256 bytea NOT NULL CHECK(octet_length(request_sha256)=32),
    project_id uuid,
    event_id uuid,
    response_json jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(user_id,operation,idempotency_key),
    FOREIGN KEY(project_id,event_id)
        REFERENCES pm.memory_events(project_id,event_id)
        DEFERRABLE INITIALLY DEFERRED,
    CHECK (
        (project_id IS NULL AND event_id IS NULL AND response_json IS NULL)
        OR
        (project_id IS NOT NULL AND event_id IS NOT NULL AND response_json IS NOT NULL)
    )
);

CREATE TABLE pm.event_evidence_refs (
    project_id uuid NOT NULL,
    event_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    PRIMARY KEY(project_id,event_id,evidence_id),
    FOREIGN KEY(project_id,event_id)
        REFERENCES pm.memory_events(project_id,event_id) ON DELETE RESTRICT,
    FOREIGN KEY(project_id,evidence_id)
        REFERENCES pm.evidence(project_id,id) ON DELETE RESTRICT
);

CREATE TABLE pm.task_evidence (
    project_id uuid NOT NULL,
    task_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    relationship_type text NOT NULL
        CHECK(relationship_type IN ('COMPLETION_PROOF','SUPPORTING','REFERENCE')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(project_id,task_id,evidence_id,relationship_type),
    FOREIGN KEY(project_id,task_id)
        REFERENCES pm.tasks(project_id,id) ON DELETE RESTRICT,
    FOREIGN KEY(project_id,evidence_id)
        REFERENCES pm.evidence(project_id,id) ON DELETE RESTRICT
);

CREATE INDEX ix_events_project_recorded
    ON pm.memory_events(project_id,recorded_at);
CREATE INDEX ix_events_aggregate
    ON pm.memory_events(project_id,aggregate_type,aggregate_id,aggregate_version);
CREATE INDEX ix_tasks_status ON pm.tasks(project_id,status);
CREATE INDEX ix_evidence_status ON pm.evidence(project_id,verification_status);

-- --------------------------------------------------------------------------
-- 7. Aggregate state and transition validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.aggregate_state(p_project uuid,p_type text,p_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v jsonb;
BEGIN
    CASE p_type
        WHEN 'PROJECT' THEN
            SELECT to_jsonb(x)-ARRAY['memory_sequence','last_event_hash','created_at']
              INTO v FROM pm.projects x
             WHERE x.id=p_id AND x.id=p_project;
        WHEN 'SESSION' THEN
            SELECT to_jsonb(x)-ARRAY['created_at']
              INTO v FROM pm.sessions x
             WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'OBJECTIVE' THEN
            SELECT to_jsonb(x)-ARRAY['created_at']
              INTO v FROM pm.objectives x
             WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'DECISION' THEN
            SELECT to_jsonb(x)-ARRAY['created_at']
              INTO v FROM pm.decisions x
             WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'TASK' THEN
            SELECT to_jsonb(x)-ARRAY['created_at']
              INTO v FROM pm.tasks x
             WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'EVIDENCE' THEN
            SELECT to_jsonb(x)-ARRAY['created_at']
              INTO v FROM pm.evidence x
             WHERE x.id=p_id AND x.project_id=p_project;
        ELSE
            RAISE EXCEPTION 'UNKNOWN_AGGREGATE_TYPE';
    END CASE;

    RETURN v;
END;
$$;

CREATE FUNCTION pm.validate_transition(
    p_type text,p_event text,p_version integer,
    p_before jsonb,p_after jsonb,p_payload jsonb
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_from text;
    v_to text;
BEGIN
    IF p_version=1 AND p_before IS NOT NULL THEN
        RAISE EXCEPTION 'VERSION_1_MUST_HAVE_NULL_BEFORE_STATE';
    END IF;

    IF p_version>1 AND p_before IS NULL THEN
        RAISE EXCEPTION 'LATER_VERSION_REQUIRES_BEFORE_STATE';
    END IF;

    IF p_type='EVIDENCE' THEN
        v_from:=p_before->>'verification_status';
        v_to:=p_after->>'verification_status';
    ELSE
        v_from:=p_before->>'status';
        v_to:=p_after->>'status';
    END IF;

    IF p_payload ? 'from_status'
       AND p_payload->>'from_status' IS DISTINCT FROM v_from THEN
        RAISE EXCEPTION 'FROM_STATUS_MISMATCH';
    END IF;

    IF p_payload ? 'to_status'
       AND p_payload->>'to_status' IS DISTINCT FROM v_to THEN
        RAISE EXCEPTION 'TO_STATUS_MISMATCH';
    END IF;

    CASE p_type
        WHEN 'PROJECT' THEN
            IF (p_version=1 AND p_event<>'PROJECT_CREATED')
               OR (p_version>1 AND p_event<>'PROJECT_UPDATED') THEN
                RAISE EXCEPTION 'INVALID_PROJECT_EVENT';
            END IF;

        WHEN 'SESSION' THEN
            IF p_version=1 THEN
                IF p_event<>'SESSION_STARTED' OR v_to<>'ACTIVE' THEN
                    RAISE EXCEPTION 'INVALID_SESSION_START';
                END IF;
            ELSIF p_event='SESSION_COMPLETED' THEN
                IF v_from<>'ACTIVE' OR v_to<>'COMPLETED' THEN
                    RAISE EXCEPTION 'INVALID_SESSION_COMPLETION';
                END IF;
            ELSIF p_event='SESSION_ABANDONED' THEN
                IF v_from<>'ACTIVE' OR v_to<>'ABANDONED' THEN
                    RAISE EXCEPTION 'INVALID_SESSION_ABANDONMENT';
                END IF;
            ELSE
                RAISE EXCEPTION 'INVALID_SESSION_EVENT';
            END IF;

        WHEN 'OBJECTIVE' THEN
            IF (p_version=1 AND p_event<>'OBJECTIVE_CREATED')
               OR (p_version>1 AND p_event<>'OBJECTIVE_UPDATED') THEN
                RAISE EXCEPTION 'INVALID_OBJECTIVE_EVENT';
            END IF;

        WHEN 'DECISION' THEN
            IF p_version=1 THEN
                IF p_event<>'DECISION_PROPOSED' OR v_to<>'PROPOSED' THEN
                    RAISE EXCEPTION 'INVALID_DECISION_PROPOSAL';
                END IF;
            ELSIF v_from<>'PROPOSED'
               OR (p_event,v_to) NOT IN (
                    ('DECISION_APPROVED','APPROVED'),
                    ('DECISION_REJECTED','REJECTED'),
                    ('DECISION_SUPERSEDED','SUPERSEDED')
               ) THEN
                RAISE EXCEPTION 'INVALID_DECISION_TRANSITION';
            END IF;

        WHEN 'TASK' THEN
            IF p_version=1 THEN
                IF p_event<>'TASK_CREATED' OR v_to<>'READY' THEN
                    RAISE EXCEPTION 'INVALID_TASK_CREATE';
                END IF;
            ELSIF p_event<>'TASK_STATUS_CHANGED'
               OR NOT (
                    (v_from='READY' AND v_to IN ('IN_PROGRESS','BLOCKED','CANCELLED'))
                    OR (v_from='IN_PROGRESS' AND v_to IN ('BLOCKED','DONE','CANCELLED'))
                    OR (v_from='BLOCKED' AND v_to IN ('IN_PROGRESS','CANCELLED'))
               ) THEN
                RAISE EXCEPTION 'INVALID_TASK_TRANSITION';
            END IF;

        WHEN 'EVIDENCE' THEN
            IF p_version=1 THEN
                IF p_event<>'EVIDENCE_REGISTERED'
                   OR v_to NOT IN ('UNVERIFIED','USER_REPORTED') THEN
                    RAISE EXCEPTION 'INVALID_EVIDENCE_REGISTRATION';
                END IF;
            ELSIF p_event<>'EVIDENCE_VERIFIED'
               OR v_from NOT IN ('UNVERIFIED','USER_REPORTED')
               OR v_to<>'VERIFIED' THEN
                RAISE EXCEPTION 'INVALID_EVIDENCE_VERIFICATION';
            END IF;
    END CASE;
END;
$$;

-- --------------------------------------------------------------------------
-- 8. Project authorization and projection-write guards
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.guard_project_write()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_project uuid;
BEGIN
    v_actor:=pm.authenticated_actor();

    IF TG_TABLE_NAME='projects' THEN
        IF TG_OP='INSERT' THEN
            IF NEW.owner_user_id<>v_actor
               OR NEW.memory_sequence<>0
               OR NEW.last_event_hash IS NOT NULL
               OR NEW.version<>1 THEN
                RAISE EXCEPTION 'INVALID_PROJECT_CREATION'
                    USING ERRCODE='42501';
            END IF;
            RETURN NEW;
        END IF;

        IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id
           OR NEW.memory_sequence IS DISTINCT FROM OLD.memory_sequence
           OR NEW.last_event_hash IS DISTINCT FROM OLD.last_event_hash THEN
            -- Watermark changes are permitted only from the event trigger.
            IF pg_trigger_depth()<2 THEN
                RAISE EXCEPTION 'PROTECTED_PROJECT_COLUMN'
                    USING ERRCODE='42501';
            END IF;
        END IF;

        v_project:=OLD.id;
    ELSIF TG_OP='DELETE' THEN
        v_project:=OLD.project_id;
    ELSE
        v_project:=NEW.project_id;
    END IF;

    IF NOT pm.has_project_role(v_project,v_actor,ARRAY['OWNER','EDITOR']) THEN
        RAISE EXCEPTION 'PROJECT_WRITE_MEMBERSHIP_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    IF TG_TABLE_NAME='memory_events' THEN
        IF NEW.actor_user_id<>v_actor THEN
            RAISE EXCEPTION 'EVENT_ACTOR_IDENTITY_MISMATCH'
                USING ERRCODE='42501';
        END IF;
    END IF;

    -- Keep record-field access inside a table-specific branch. PL/pgSQL
    -- must not evaluate NEW.status for trigger rows from other tables.
    IF TG_TABLE_NAME='decisions' AND TG_OP='UPDATE' THEN
        IF NEW.status='APPROVED'
           AND OLD.status<>'APPROVED'
           AND NOT pm.has_project_role(v_project,v_actor,ARRAY['OWNER']) THEN
            RAISE EXCEPTION 'ONLY_PROJECT_OWNER_CAN_APPROVE_DECISIONS'
                USING ERRCODE='42501';
        END IF;
    END IF;

    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END;
$$;

-- --------------------------------------------------------------------------
-- 9. Event creation, sequence and hash chain
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.prepare_memory_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    p pm.projects%ROWTYPE;
    v_expected bigint;
    v_hash_input jsonb;
BEGIN
    IF NOT (NEW.payload ? 'expected_project_sequence') THEN
        RAISE EXCEPTION 'EXPECTED_PROJECT_SEQUENCE_REQUIRED';
    END IF;

    v_expected:=(NEW.payload->>'expected_project_sequence')::bigint;

    SELECT * INTO p
      FROM pm.projects
     WHERE id=NEW.project_id
     FOR UPDATE;

    IF NOT FOUND OR p.memory_sequence<>v_expected THEN
        RAISE EXCEPTION 'STALE_PROJECT_SEQUENCE'
            USING ERRCODE='40001';
    END IF;

    IF NEW.actor_user_id<>pm.authenticated_actor() THEN
        RAISE EXCEPTION 'EVENT_ACTOR_IDENTITY_MISMATCH'
            USING ERRCODE='42501';
    END IF;

    IF NOT pm.has_project_role(
        NEW.project_id,NEW.actor_user_id,ARRAY['OWNER','EDITOR']
    ) THEN
        RAISE EXCEPTION 'EVENT_PROJECT_MEMBERSHIP_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    PERFORM pm.validate_transition(
        NEW.aggregate_type,NEW.event_type,NEW.aggregate_version,
        NEW.before_state,NEW.after_state,NEW.payload
    );

    NEW.project_sequence:=p.memory_sequence+1;
    NEW.previous_event_hash:=p.last_event_hash;
    NEW.recorded_at:=clock_timestamp();

    v_hash_input:=jsonb_build_object(
        'event_id',NEW.event_id,
        'project_id',NEW.project_id,
        'project_sequence',NEW.project_sequence,
        'event_type',NEW.event_type,
        'aggregate_type',NEW.aggregate_type,
        'aggregate_id',NEW.aggregate_id,
        'aggregate_version',NEW.aggregate_version,
        'actor_user_id',NEW.actor_user_id,
        'session_id',NEW.session_id,
        'payload',NEW.payload,
        'before_state',NEW.before_state,
        'after_state',NEW.after_state,
        'idempotency_key',NEW.idempotency_key,
        'correlation_id',NEW.correlation_id,
        'recorded_at',NEW.recorded_at,
        'previous_event_hash',
            CASE WHEN NEW.previous_event_hash IS NULL THEN NULL
                 ELSE encode(NEW.previous_event_hash,'hex') END
    );

    NEW.event_hash:=public.digest(
        convert_to(v_hash_input::text,'UTF8'),'sha256'
    );

    RETURN NEW;
END;
$$;

CREATE FUNCTION pm.advance_project_watermark()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
BEGIN
    UPDATE pm.projects
       SET memory_sequence=NEW.project_sequence,
           last_event_hash=NEW.event_hash
     WHERE id=NEW.project_id
       AND memory_sequence=NEW.project_sequence-1
       AND last_event_hash IS NOT DISTINCT FROM NEW.previous_event_hash;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROJECT_WATERMARK_CONFLICT'
            USING ERRCODE='40001';
    END IF;

    RETURN NEW;
END;
$$;

-- --------------------------------------------------------------------------
-- 10. Aggregate history validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_aggregate_history(
    p_project uuid,p_type text,p_id uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_current jsonb;
    v_version integer;
    v_count integer;
    v_previous jsonb;
    e record;
BEGIN
    v_current:=pm.aggregate_state(p_project,p_type,p_id);

    IF v_current IS NULL THEN
        RAISE EXCEPTION 'AGGREGATE_PROJECTION_MISSING';
    END IF;

    v_version:=(v_current->>'version')::integer;

    SELECT count(*) INTO v_count
      FROM pm.memory_events
     WHERE project_id=p_project
       AND aggregate_type=p_type
       AND aggregate_id=p_id;

    IF v_count<>v_version THEN
        RAISE EXCEPTION 'AGGREGATE_EVENT_COUNT_MISMATCH';
    END IF;

    v_previous:=NULL;

    FOR e IN
        SELECT *
          FROM pm.memory_events
         WHERE project_id=p_project
           AND aggregate_type=p_type
           AND aggregate_id=p_id
         ORDER BY aggregate_version
    LOOP
        IF e.aggregate_version<>COALESCE((v_previous->>'version')::integer,0)+1 THEN
            RAISE EXCEPTION 'AGGREGATE_VERSION_GAP';
        END IF;

        IF e.before_state IS DISTINCT FROM v_previous THEN
            RAISE EXCEPTION 'AGGREGATE_BEFORE_STATE_CHAIN_MISMATCH';
        END IF;

        PERFORM pm.validate_transition(
            e.aggregate_type,e.event_type,e.aggregate_version,
            e.before_state,e.after_state,e.payload
        );

        v_previous:=e.after_state;
    END LOOP;

    IF v_previous IS DISTINCT FROM v_current THEN
        RAISE EXCEPTION 'FINAL_PROJECTION_DIFFERS_FROM_EVENT_HISTORY';
    END IF;
END;
$$;

CREATE FUNCTION pm.check_projection_history_trigger()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_project uuid;
    v_id uuid;
    v_type text;
BEGIN
    IF TG_OP='DELETE' THEN
        IF TG_TABLE_NAME='projects' THEN
            v_project:=OLD.id;
        ELSE
            v_project:=OLD.project_id;
        END IF;
        v_id:=OLD.id;
    ELSE
        IF TG_TABLE_NAME='projects' THEN
            v_project:=NEW.id;
        ELSE
            v_project:=NEW.project_id;
        END IF;
        v_id:=NEW.id;
    END IF;

    v_type:=CASE TG_TABLE_NAME
        WHEN 'projects' THEN 'PROJECT'
        WHEN 'sessions' THEN 'SESSION'
        WHEN 'objectives' THEN 'OBJECTIVE'
        WHEN 'decisions' THEN 'DECISION'
        WHEN 'tasks' THEN 'TASK'
        WHEN 'evidence' THEN 'EVIDENCE'
    END;

    PERFORM pm.validate_aggregate_history(v_project,v_type,v_id);
    RETURN NULL;
END;
$$;

CREATE FUNCTION pm.check_event_history_trigger()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
BEGIN
    PERFORM pm.validate_aggregate_history(
        NEW.project_id,NEW.aggregate_type,NEW.aggregate_id
    );
    RETURN NULL;
END;
$$;

-- --------------------------------------------------------------------------
-- 11. Project owner and session snapshot invariants
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_project_owner_final()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_project uuid;
    v_owner uuid;
    v_count integer;
BEGIN
    IF TG_OP='DELETE' THEN
        IF TG_TABLE_NAME='projects' THEN
            v_project:=OLD.id;
        ELSE
            v_project:=OLD.project_id;
        END IF;
    ELSIF TG_TABLE_NAME='projects' THEN
        v_project:=NEW.id;
    ELSE
        v_project:=NEW.project_id;
    END IF;

    SELECT owner_user_id INTO v_owner
      FROM pm.projects WHERE id=v_project;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    SELECT count(*) INTO v_count
      FROM pm.project_members
     WHERE project_id=v_project
       AND user_id=v_owner
       AND role='OWNER';

    IF v_count<>1 THEN
        RAISE EXCEPTION 'PROJECT_MUST_HAVE_EXACTLY_ONE_OWNER';
    END IF;

    RETURN NULL;
END;
$$;

CREATE FUNCTION pm.guard_owner_membership()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
BEGIN
    IF TG_OP='DELETE' AND OLD.role='OWNER' THEN
        RAISE EXCEPTION 'OWNER_MEMBERSHIP_CANNOT_BE_DELETED';
    END IF;

    IF TG_OP='UPDATE'
       AND (OLD.role='OWNER' OR NEW.role='OWNER') THEN
        RAISE EXCEPTION 'OWNER_MEMBERSHIP_IS_IMMUTABLE';
    END IF;

    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END;
$$;

CREATE FUNCTION pm.validate_session_snapshot()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    s pm.sessions%ROWTYPE;
    snap pm.memory_snapshots%ROWTYPE;
BEGIN
    SELECT * INTO s FROM pm.sessions WHERE id=NEW.id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'SESSION_NOT_FOUND';
    END IF;

    SELECT * INTO snap
      FROM pm.memory_snapshots
     WHERE project_id=s.project_id
       AND id=s.context_snapshot_id;

    IF NOT FOUND OR snap.memory_sequence<>s.start_memory_sequence THEN
        RAISE EXCEPTION 'SESSION_SNAPSHOT_WATERMARK_INVALID';
    END IF;

    RETURN NULL;
END;
$$;

CREATE FUNCTION pm.guard_session_snapshot_update()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
BEGIN
    IF NEW.context_snapshot_id IS DISTINCT FROM OLD.context_snapshot_id
       OR NEW.start_memory_sequence IS DISTINCT FROM OLD.start_memory_sequence THEN
        RAISE EXCEPTION 'SESSION_START_SNAPSHOT_IS_IMMUTABLE';
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION pm.validate_snapshot()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_hash bytea;
    v_event_hash bytea;
BEGIN
    v_hash:=public.digest(convert_to(NEW.state_json::text,'UTF8'),'sha256');

    IF v_hash IS DISTINCT FROM NEW.state_sha256 THEN
        RAISE EXCEPTION 'SNAPSHOT_CONTENT_HASH_MISMATCH';
    END IF;

    IF NEW.memory_sequence=0 THEN
        IF NEW.event_hash IS NOT NULL THEN
            RAISE EXCEPTION 'ZERO_SEQUENCE_SNAPSHOT_HAS_EVENT_HASH';
        END IF;
    ELSE
        SELECT event_hash INTO v_event_hash
          FROM pm.memory_events
         WHERE project_id=NEW.project_id
           AND project_sequence=NEW.memory_sequence;

        IF v_event_hash IS NULL OR v_event_hash<>NEW.event_hash THEN
            RAISE EXCEPTION 'SNAPSHOT_EVENT_WATERMARK_INVALID';
        END IF;
    END IF;

    RETURN NULL;
END;
$$;

-- --------------------------------------------------------------------------
-- 12. Event/evidence bidirectional validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_event_evidence_set()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_project uuid;
    v_event uuid;
    v_payload jsonb;
    v_value jsonb;
    v_uuid uuid;
    v_expected jsonb;
    v_actual jsonb;
    v_count integer;
BEGIN
    v_project:=NEW.project_id;
    v_event:=NEW.event_id;

    SELECT payload->'evidence_ids'
      INTO v_payload
      FROM pm.memory_events
     WHERE project_id=v_project AND event_id=v_event;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EVENT_REFERENCE_EVENT_MISSING';
    END IF;

    v_payload:=COALESCE(v_payload,'[]'::jsonb);

    IF jsonb_typeof(v_payload)<>'array' THEN
        RAISE EXCEPTION 'EVIDENCE_IDS_MUST_BE_ARRAY';
    END IF;

    FOR v_value IN
        SELECT value FROM jsonb_array_elements(v_payload)
    LOOP
        IF jsonb_typeof(v_value)<>'string' THEN
            RAISE EXCEPTION 'EVIDENCE_ID_MUST_BE_STRING';
        END IF;

        BEGIN
            v_uuid:=(v_value#>>'{}')::uuid;
        EXCEPTION WHEN OTHERS THEN
            RAISE EXCEPTION 'MALFORMED_EVIDENCE_UUID';
        END;

        SELECT count(*) INTO v_count
          FROM jsonb_array_elements(v_payload) x
         WHERE x.value=v_value;

        IF v_count<>1 THEN
            RAISE EXCEPTION 'DUPLICATE_EVIDENCE_ID_IN_EVENT_PAYLOAD';
        END IF;

        IF NOT EXISTS (
            SELECT 1 FROM pm.evidence
             WHERE project_id=v_project AND id=v_uuid
        ) THEN
            RAISE EXCEPTION 'MISSING_OR_CROSS_PROJECT_EVIDENCE';
        END IF;
    END LOOP;

    SELECT COALESCE(
        jsonb_agg(to_jsonb(evidence_id::text) ORDER BY evidence_id),
        '[]'::jsonb
    )
    INTO v_actual
    FROM pm.event_evidence_refs
    WHERE project_id=v_project AND event_id=v_event;

    SELECT COALESCE(
        jsonb_agg(
            to_jsonb((value#>>'{}')::uuid::text)
            ORDER BY (value#>>'{}')::uuid
        ),
        '[]'::jsonb
    )
    INTO v_expected
    FROM jsonb_array_elements(v_payload);

    IF v_actual IS DISTINCT FROM v_expected THEN
        RAISE EXCEPTION 'EVENT_EVIDENCE_REFERENCE_SET_MISMATCH';
    END IF;

    RETURN NULL;
END;
$$;

CREATE FUNCTION pm.reject_immutable()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE_TABLE';
END;
$$;

-- --------------------------------------------------------------------------
-- 13. Task completion proof
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_task_completion()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_project uuid;
    v_task uuid;
    t pm.tasks%ROWTYPE;
BEGIN
    IF TG_TABLE_NAME='tasks' THEN
        v_project:=NEW.project_id;
        v_task:=NEW.id;
    ELSE
        v_project:=NEW.project_id;
        v_task:=NEW.task_id;
    END IF;

    SELECT * INTO t
      FROM pm.tasks
     WHERE project_id=v_project AND id=v_task;

    IF NOT FOUND OR t.status<>'DONE' THEN
        RETURN NULL;
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM pm.task_evidence te
          JOIN pm.evidence e
            ON e.project_id=te.project_id AND e.id=te.evidence_id
         WHERE te.project_id=t.project_id
           AND te.task_id=t.id
           AND te.relationship_type='COMPLETION_PROOF'
           AND e.evidence_type='COMPLETION_PROOF'
           AND e.verification_status='VERIFIED'
    ) THEN
        RAISE EXCEPTION 'TASK_DONE_REQUIRES_VERIFIED_COMPLETION_PROOF';
    END IF;

    RETURN NULL;
END;
$$;

-- --------------------------------------------------------------------------
-- 14. Controlled idempotency
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.acquire_idempotency(
    p_operation text,
    p_key text,
    p_request_hash bytea
)
RETURNS TABLE(
    acquired boolean,
    replay_project_id uuid,
    replay_event_id uuid,
    replay_response jsonb
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_row pm.idempotency_requests%ROWTYPE;
BEGIN
    v_actor:=pm.authenticated_actor();

    IF p_key IS NULL OR length(btrim(p_key))=0
       OR octet_length(p_request_hash)<>32 THEN
        RAISE EXCEPTION 'INVALID_IDEMPOTENCY_INPUT';
    END IF;

    INSERT INTO pm.idempotency_requests(
        user_id,operation,idempotency_key,request_sha256
    )
    VALUES(v_actor,p_operation,p_key,p_request_hash)
    ON CONFLICT(user_id,operation,idempotency_key) DO NOTHING;

    SELECT * INTO v_row
      FROM pm.idempotency_requests
     WHERE user_id=v_actor
       AND operation=p_operation
       AND idempotency_key=p_key
     FOR UPDATE;

    IF v_row.request_sha256<>p_request_hash THEN
        RAISE EXCEPTION 'IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST'
            USING ERRCODE='23505';
    END IF;

    IF v_row.response_json IS NOT NULL THEN
        RETURN QUERY SELECT
            false,v_row.project_id,v_row.event_id,v_row.response_json;
    ELSE
        RETURN QUERY SELECT
            true,NULL::uuid,NULL::uuid,NULL::jsonb;
    END IF;
END;
$$;

CREATE FUNCTION pm.complete_idempotency(
    p_operation text,
    p_key text,
    p_project uuid,
    p_event uuid,
    p_response jsonb
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_actor uuid;
BEGIN
    v_actor:=pm.authenticated_actor();

    UPDATE pm.idempotency_requests
       SET project_id=p_project,
           event_id=p_event,
           response_json=p_response
     WHERE user_id=v_actor
       AND operation=p_operation
       AND idempotency_key=p_key
       AND project_id IS NULL
       AND event_id IS NULL
       AND response_json IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'IDEMPOTENCY_COMPLETION_NOT_ALLOWED';
    END IF;
END;
$$;

CREATE FUNCTION pm.validate_idempotency_final()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    r pm.idempotency_requests%ROWTYPE;
BEGIN
    SELECT * INTO r
      FROM pm.idempotency_requests
     WHERE user_id=NEW.user_id
       AND operation=NEW.operation
       AND idempotency_key=NEW.idempotency_key;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF r.project_id IS NULL OR r.event_id IS NULL OR r.response_json IS NULL THEN
        RAISE EXCEPTION 'INCOMPLETE_IDEMPOTENCY_REQUEST_AT_COMMIT';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pm.memory_events
         WHERE project_id=r.project_id AND event_id=r.event_id
    ) THEN
        RAISE EXCEPTION 'IDEMPOTENCY_EVENT_REFERENCE_INVALID';
    END IF;

    RETURN NULL;
END;
$$;

-- --------------------------------------------------------------------------
-- 15. Idempotent evidence verification
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.verify_evidence(
    p_project uuid,
    p_evidence uuid,
    p_expected_sequence bigint,
    p_method text,
    p_idempotency_key text,
    p_request_hash bytea,
    p_correlation uuid
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog,pm,pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_acquired boolean;
    v_replay jsonb;
    v_project_row pm.projects%ROWTYPE;
    v_evidence pm.evidence%ROWTYPE;
    v_event uuid;
    v_new_version integer;
    v_sequence bigint;
    v_before jsonb;
    v_after jsonb;
    v_response jsonb;
BEGIN
    v_actor:=pm.require_verifier_identity();

    IF p_method IS NULL OR length(btrim(p_method))=0 THEN
        RAISE EXCEPTION 'VERIFICATION_METHOD_REQUIRED';
    END IF;

    IF NOT pm.has_project_role(
        p_project,v_actor,ARRAY['OWNER','EDITOR']
    ) THEN
        RAISE EXCEPTION 'VERIFIER_PROJECT_MEMBERSHIP_REQUIRED'
            USING ERRCODE='42501';
    END IF;

    SELECT acquired,replay_response
      INTO v_acquired,v_replay
      FROM pm.acquire_idempotency(
          'EVIDENCE_VERIFY',p_idempotency_key,p_request_hash
      );

    IF NOT v_acquired THEN
        RETURN v_replay;
    END IF;

    SELECT * INTO v_project_row
      FROM pm.projects
     WHERE id=p_project
     FOR UPDATE;

    IF NOT FOUND OR v_project_row.memory_sequence<>p_expected_sequence THEN
        RAISE EXCEPTION 'STALE_PROJECT_SEQUENCE'
            USING ERRCODE='40001';
    END IF;

    SELECT * INTO v_evidence
      FROM pm.evidence
     WHERE project_id=p_project AND id=p_evidence
     FOR UPDATE;

    IF NOT FOUND
       OR v_evidence.verification_status NOT IN ('UNVERIFIED','USER_REPORTED') THEN
        RAISE EXCEPTION 'EVIDENCE_NOT_ELIGIBLE_FOR_VERIFICATION';
    END IF;

    v_before:=to_jsonb(v_evidence)-ARRAY['created_at'];
    v_new_version:=v_evidence.version+1;
    v_event:=public.gen_random_uuid();

    UPDATE pm.evidence
       SET verification_status='VERIFIED',
           verified_by=v_actor,
           verified_at=clock_timestamp(),
           verification_method=p_method,
           version=v_new_version
     WHERE project_id=p_project AND id=p_evidence;

    v_after:=pm.aggregate_state(p_project,'EVIDENCE',p_evidence);

    INSERT INTO pm.memory_events(
        event_id,project_id,event_type,aggregate_type,aggregate_id,
        aggregate_version,event_index,actor_user_id,payload,before_state,
        after_state,idempotency_key,correlation_id,event_hash
    )
    VALUES(
        v_event,p_project,'EVIDENCE_VERIFIED','EVIDENCE',p_evidence,
        v_new_version,1,v_actor,
        jsonb_build_object(
            'operation','VERIFY',
            'from_status',v_evidence.verification_status,
            'to_status','VERIFIED',
            'expected_project_sequence',p_expected_sequence,
            'evidence_ids',jsonb_build_array(p_evidence::text)
        ),
        v_before,v_after,
        'EVIDENCE_VERIFY:'||p_idempotency_key,
        p_correlation,decode(repeat('00',32),'hex')
    );

    INSERT INTO pm.event_evidence_refs(project_id,event_id,evidence_id)
    VALUES(p_project,v_event,p_evidence);

    SELECT project_sequence INTO v_sequence
      FROM pm.memory_events
     WHERE project_id=p_project AND event_id=v_event;

    v_response:=jsonb_build_object(
        'evidence_id',p_evidence,
        'evidence_version',v_new_version,
        'project_sequence',v_sequence,
        'event_id',v_event
    );

    PERFORM pm.complete_idempotency(
        'EVIDENCE_VERIFY',p_idempotency_key,p_project,v_event,v_response
    );

    RETURN v_response;
END;
$$;

-- --------------------------------------------------------------------------
-- 16. Trigger installation
-- --------------------------------------------------------------------------

CREATE TRIGGER trg_project_guard
BEFORE INSERT OR UPDATE ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_session_guard
BEFORE INSERT OR UPDATE ON pm.sessions
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_objective_guard
BEFORE INSERT OR UPDATE ON pm.objectives
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_decision_guard
BEFORE INSERT OR UPDATE ON pm.decisions
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_task_guard
BEFORE INSERT OR UPDATE ON pm.tasks
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_evidence_guard
BEFORE INSERT OR UPDATE ON pm.evidence
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_snapshot_guard
BEFORE INSERT ON pm.memory_snapshots
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_event_guard
BEFORE INSERT ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_task_evidence_guard
BEFORE INSERT ON pm.task_evidence
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_event_evidence_guard
BEFORE INSERT ON pm.event_evidence_refs
FOR EACH ROW EXECUTE FUNCTION pm.guard_project_write();

CREATE TRIGGER trg_prepare_event
BEFORE INSERT ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.prepare_memory_event();

CREATE TRIGGER trg_advance_watermark
AFTER INSERT ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.advance_project_watermark();

CREATE TRIGGER trg_event_immutable
BEFORE UPDATE OR DELETE ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable();

CREATE TRIGGER trg_snapshot_immutable
BEFORE UPDATE OR DELETE ON pm.memory_snapshots
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable();

CREATE TRIGGER trg_event_refs_immutable
BEFORE UPDATE OR DELETE ON pm.event_evidence_refs
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable();

CREATE TRIGGER trg_membership_guard
BEFORE UPDATE OR DELETE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.guard_owner_membership();

CREATE CONSTRAINT TRIGGER ctr_project_owner_final
AFTER INSERT OR UPDATE OR DELETE ON pm.projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_project_owner_final();

CREATE CONSTRAINT TRIGGER ctr_membership_owner_final
AFTER INSERT OR UPDATE OR DELETE ON pm.project_members
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_project_owner_final();

CREATE CONSTRAINT TRIGGER ctr_project_history
AFTER INSERT OR UPDATE ON pm.projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_session_history
AFTER INSERT OR UPDATE ON pm.sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_objective_history
AFTER INSERT OR UPDATE ON pm.objectives
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_decision_history
AFTER INSERT OR UPDATE ON pm.decisions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_task_history
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_evidence_history
AFTER INSERT OR UPDATE ON pm.evidence
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_projection_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_event_history
AFTER INSERT ON pm.memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.check_event_history_trigger();

CREATE CONSTRAINT TRIGGER ctr_event_evidence_from_event
AFTER INSERT ON pm.memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_evidence_set();

CREATE CONSTRAINT TRIGGER ctr_event_evidence_from_ref
AFTER INSERT ON pm.event_evidence_refs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_evidence_set();

CREATE CONSTRAINT TRIGGER ctr_session_snapshot
AFTER INSERT OR UPDATE ON pm.sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_session_snapshot();

CREATE TRIGGER trg_session_snapshot_immutable
BEFORE UPDATE ON pm.sessions
FOR EACH ROW EXECUTE FUNCTION pm.guard_session_snapshot_update();

CREATE CONSTRAINT TRIGGER ctr_snapshot_validate
AFTER INSERT ON pm.memory_snapshots
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_snapshot();

CREATE CONSTRAINT TRIGGER ctr_idempotency_complete
AFTER INSERT OR UPDATE ON pm.idempotency_requests
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_idempotency_final();

CREATE CONSTRAINT TRIGGER ctr_task_completion
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_task_completion();

CREATE CONSTRAINT TRIGGER ctr_task_completion_link
AFTER INSERT ON pm.task_evidence
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_task_completion();

-- --------------------------------------------------------------------------
-- 17. Row-level security
-- --------------------------------------------------------------------------

ALTER TABLE pm.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.project_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.memory_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.objectives ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.memory_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.event_evidence_refs ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.task_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE pm.app_users ENABLE ROW LEVEL SECURITY;

CREATE POLICY app_users_self_read ON pm.app_users
FOR SELECT TO pm_runtime,pm_verifier
USING(id=pm.authenticated_actor());

CREATE POLICY projects_member_read ON pm.projects
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY projects_owner_insert ON pm.projects
FOR INSERT TO pm_runtime
WITH CHECK(owner_user_id=pm.require_runtime_identity());

CREATE POLICY projects_member_update ON pm.projects
FOR UPDATE TO pm_runtime
USING(pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK(pm.has_project_role(id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY members_member_read ON pm.project_members
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY snapshots_member_read ON pm.memory_snapshots
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY sessions_member_read ON pm.sessions
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY objectives_member_read ON pm.objectives
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY decisions_member_read ON pm.decisions
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY tasks_member_read ON pm.tasks
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY evidence_member_read ON pm.evidence
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY events_member_read ON pm.memory_events
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY event_refs_member_read ON pm.event_evidence_refs
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

CREATE POLICY task_evidence_member_read ON pm.task_evidence
FOR SELECT TO pm_runtime,pm_verifier
USING(pm.has_project_role(project_id,pm.authenticated_actor(),
                          ARRAY['OWNER','EDITOR','VIEWER']));

-- Runtime write policies. These policies complement the trigger guards:
-- RLS decides whether a row can be targeted; triggers validate actor and
-- immutable-history invariants for the actual mutation.
CREATE POLICY snapshots_runtime_insert ON pm.memory_snapshots
FOR INSERT TO pm_runtime
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY sessions_runtime_insert ON pm.sessions
FOR INSERT TO pm_runtime
WITH CHECK (
    user_id=pm.authenticated_actor()
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);
CREATE POLICY sessions_runtime_update ON pm.sessions
FOR UPDATE TO pm_runtime
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY objectives_runtime_insert ON pm.objectives
FOR INSERT TO pm_runtime
WITH CHECK (
    created_by=pm.authenticated_actor()
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);
CREATE POLICY objectives_runtime_update ON pm.objectives
FOR UPDATE TO pm_runtime
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY decisions_runtime_insert ON pm.decisions
FOR INSERT TO pm_runtime
WITH CHECK (
    created_by=pm.authenticated_actor()
    AND status='PROPOSED'
    AND approved_by IS NULL
    AND approved_at IS NULL
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);
CREATE POLICY decisions_runtime_update ON pm.decisions
FOR UPDATE TO pm_runtime
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY tasks_runtime_insert ON pm.tasks
FOR INSERT TO pm_runtime
WITH CHECK (
    created_by=pm.authenticated_actor()
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);
CREATE POLICY tasks_runtime_update ON pm.tasks
FOR UPDATE TO pm_runtime
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY evidence_runtime_insert ON pm.evidence
FOR INSERT TO pm_runtime
WITH CHECK (
    created_by=pm.authenticated_actor()
    AND verification_status IN ('UNVERIFIED','USER_REPORTED')
    AND verified_by IS NULL AND verified_at IS NULL AND verification_method IS NULL
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);
CREATE POLICY evidence_runtime_update ON pm.evidence
FOR UPDATE TO pm_runtime
USING (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']))
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY events_runtime_insert ON pm.memory_events
FOR INSERT TO pm_runtime
WITH CHECK (
    actor_user_id=pm.authenticated_actor()
    AND pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR'])
);

CREATE POLICY event_refs_runtime_insert ON pm.event_evidence_refs
FOR INSERT TO pm_runtime
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

CREATE POLICY task_evidence_runtime_insert ON pm.task_evidence
FOR INSERT TO pm_runtime
WITH CHECK (pm.has_project_role(project_id,pm.authenticated_actor(),ARRAY['OWNER','EDITOR']));

-- --------------------------------------------------------------------------
-- 18. Ownership, revokes and grants
-- --------------------------------------------------------------------------

-- Every SECURITY DEFINER function is created while SET ROLE pm_migrator
-- is active; therefore pm_migrator owns it.
-- All functions have a fixed search_path.
-- No SECURITY DEFINER function is exposed by PUBLIC EXECUTE.

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM PUBLIC;

-- Application roles cannot access the identity mapping or idempotency rows.
REVOKE ALL ON pm.database_identities FROM pm_runtime,pm_verifier;
REVOKE ALL ON pm.idempotency_requests FROM pm_runtime,pm_verifier;

-- Application roles cannot modify membership directly.
REVOKE ALL ON pm.project_members FROM pm_runtime,pm_verifier;

-- No direct verifier DML.
REVOKE INSERT,UPDATE,DELETE ON
    pm.projects,pm.sessions,pm.objectives,pm.decisions,pm.tasks,
    pm.evidence,pm.memory_snapshots,pm.memory_events,
    pm.event_evidence_refs,pm.task_evidence
FROM pm_verifier;

-- Read grants; RLS enforces project membership.
GRANT SELECT ON
    pm.app_users,pm.projects,pm.project_members,pm.memory_snapshots,
    pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence,
    pm.memory_events,pm.event_evidence_refs,pm.task_evidence
TO pm_runtime,pm_verifier;

-- Runtime project creation: only business columns may be supplied.
GRANT INSERT(id,name,slug,description,owner_user_id)
ON pm.projects TO pm_runtime;

-- Runtime project updates: protected owner and watermark fields excluded.
GRANT UPDATE(name,description,version)
ON pm.projects TO pm_runtime;

-- Runtime projections: column-level INSERT/UPDATE.
GRANT INSERT(id,project_id,user_id,status,version,start_memory_sequence,
             context_snapshot_id,started_at,ended_at)
ON pm.sessions TO pm_runtime;
GRANT UPDATE(status,version,ended_at)
ON pm.sessions TO pm_runtime;

GRANT INSERT(id,project_id,title,description,status,version,created_by)
ON pm.objectives TO pm_runtime;
GRANT UPDATE(title,description,status,version)
ON pm.objectives TO pm_runtime;

GRANT INSERT(id,project_id,title,rationale,status,version,created_by,
             approved_by,approved_at)
ON pm.decisions TO pm_runtime;
GRANT UPDATE(title,rationale,status,version,approved_by,approved_at)
ON pm.decisions TO pm_runtime;

GRANT INSERT(id,project_id,title,status,version,created_by,completed_at)
ON pm.tasks TO pm_runtime;
GRANT UPDATE(title,status,version,completed_at)
ON pm.tasks TO pm_runtime;

GRANT INSERT(id,project_id,evidence_type,description,uri,
             verification_status,version,created_by)
ON pm.evidence TO pm_runtime;
GRANT UPDATE(description,uri,version)
ON pm.evidence TO pm_runtime;

GRANT INSERT(id,project_id,memory_sequence,event_hash,state_json,state_sha256)
ON pm.memory_snapshots TO pm_runtime;

GRANT INSERT(
    event_id,project_id,event_type,event_schema_version,aggregate_type,
    aggregate_id,aggregate_version,event_index,actor_user_id,session_id,
    payload,before_state,after_state,idempotency_key,correlation_id,event_hash
)
ON pm.memory_events TO pm_runtime;

GRANT INSERT(project_id,event_id,evidence_id)
ON pm.event_evidence_refs TO pm_runtime;

GRANT INSERT(project_id,task_id,evidence_id,relationship_type)
ON pm.task_evidence TO pm_runtime;

-- Function entrypoints.
GRANT EXECUTE ON FUNCTION pm.authenticated_actor() TO pm_runtime,pm_verifier;
-- RLS policy expressions execute as the querying role and need explicit EXECUTE.
GRANT EXECUTE ON FUNCTION pm.has_project_role(uuid,uuid,text[]) TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.require_runtime_identity() TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.require_verifier_identity() TO pm_verifier;
GRANT EXECUTE ON FUNCTION pm.create_initial_owner_membership(uuid) TO pm_runtime;

GRANT EXECUTE ON FUNCTION
    pm.acquire_idempotency(text,text,bytea)
TO pm_runtime,pm_verifier;

GRANT EXECUTE ON FUNCTION
    pm.complete_idempotency(text,text,uuid,uuid,jsonb)
TO pm_runtime;

GRANT EXECUTE ON FUNCTION
    pm.verify_evidence(uuid,uuid,bigint,text,text,bytea,uuid)
TO pm_verifier;

-- No application schema creation.
REVOKE CREATE ON SCHEMA pm FROM PUBLIC,pm_runtime,pm_verifier;

RESET ROLE;
COMMIT;
