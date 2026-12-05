داده، ادامه می‌دهم و محدودیت ZIP را کنار می‌گذارم. این بار خروجی را مستقیماً به‌صورت فایل‌های متنی تحویل می‌دهم.

**نکته مهم درباره صحت فنی:** نسخه قبلی را مبنای کار قرار می‌دهم، اما آن را بدون اصلاح تأیید نمی‌کنم. در پیاده‌سازی قبلی، کنترل `expected_sequence` عملاً enforce نمی‌شد، رویدادها از روی نوع aggregate و شماره نسخه حدس زده می‌شدند و پروتکل verifier کامل نبود. این موارد باید در خود Migration اصلاح شوند، نه اینکه صرفاً در تست‌ها دور زده شوند.

## Test 18 — Delivery manifest

| # | File | Status |
|---|---|---|
| 1 | `sql/0001_migration.sql` | Part 1 of 2 — in progress |
| 2 | `tests/test_database.py` | Not delivered |
| 3 | `scripts/run_integration.py` | Not delivered |
| 4 | `project_creation.sql` | Not delivered |
| 5 | `requirements.txt` | Not delivered |
| 6 | `README.md` | Not delivered |

---

# 1. `sql/0001_migration.sql`
## Part 1 of 2 — schemas, roles, tables, constraints, and core validation functions

این بخش شامل تعریف schema، roleها، تمام جدول‌های اصلی و محدودیت‌های پایه است. فایل تا دریافت Part 2 کامل محسوب نمی‌شود و هنوز قابل اجرا نیست.

```sql
-- ============================================================================
-- Test 18 - Migration 0001
-- PostgreSQL 16+
--
-- Persistent Project Memory foundation.
--
-- SECURITY MODEL
--   pm_migrator : NOLOGIN owner of schema objects; migration bootstrap role
--   pm_runtime  : NOLOGIN application runtime capability role
--   pm_verifier: NOLOGIN trusted evidence-verification capability role
--
-- IMPORTANT
--   * Run only in a newly-created disposable database.
--   * Run as a dedicated bootstrap superuser.
--   * Do not run against production.
--   * Application login roles must not own schema objects.
--   * User identity must come from validated backend authentication.
--   * Model-generated input is never an authority for actor_user_id.
--
-- EVENT MODEL
--   Exactly one immutable event per aggregate version.
--   event_index is therefore fixed to 1.
--   Multiple events for one aggregate version are NOT supported.
--   Project sequence allocation and event hashing are database-owned.
--
-- This migration is intentionally fail-fast.
-- ============================================================================

BEGIN;

-- --------------------------------------------------------------------------
-- 0. Bootstrap preconditions
-- --------------------------------------------------------------------------

DO $bootstrap$
DECLARE
    v_version integer;
    v_is_super boolean;
BEGIN
    v_version := current_setting('server_version_num')::integer;

    IF v_version < 160000 THEN
        RAISE EXCEPTION
            'PostgreSQL 16 or newer is required. Detected server_version_num=%',
            v_version;
    END IF;

    SELECT r.rolsuper
      INTO v_is_super
      FROM pg_catalog.pg_roles AS r
     WHERE r.rolname = current_user;

    IF NOT COALESCE(v_is_super, false) THEN
        RAISE EXCEPTION
            'Migration bootstrap requires a superuser account';
    END IF;
END;
$bootstrap$;

-- --------------------------------------------------------------------------
-- 1. Roles
-- --------------------------------------------------------------------------

DO $roles$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'pm_migrator'
    ) THEN
        CREATE ROLE pm_migrator
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'pm_runtime'
    ) THEN
        CREATE ROLE pm_runtime
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'pm_verifier'
    ) THEN
        CREATE ROLE pm_verifier
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
END;
$roles$;

-- Existing role definitions must not silently be accepted if unsafe.
DO $role_audit$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT rolname, rolsuper, rolcreatedb, rolcreaterole,
               rolreplication, rolbypassrls, rolcanlogin
          FROM pg_catalog.pg_roles
         WHERE rolname IN ('pm_migrator', 'pm_runtime', 'pm_verifier')
    LOOP
        IF r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
           OR r.rolreplication OR r.rolbypassrls OR r.rolcanlogin THEN
            RAISE EXCEPTION
                'Unsafe pre-existing role configuration for %', r.rolname;
        END IF;
    END LOOP;
END;
$role_audit$;

-- --------------------------------------------------------------------------
-- 2. Extensions and schema
-- --------------------------------------------------------------------------

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;

CREATE SCHEMA pm AUTHORIZATION pm_migrator;

REVOKE ALL ON SCHEMA pm FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA pm TO pm_runtime, pm_verifier;

SET ROLE pm_migrator;

-- --------------------------------------------------------------------------
-- 3. Application identities
-- --------------------------------------------------------------------------

CREATE TABLE pm.app_users (
    id              uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    oidc_issuer     text NOT NULL,
    oidc_subject    text NOT NULL,
    email           text,
    created_at      timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT uq_app_user_oidc
        UNIQUE (oidc_issuer, oidc_subject),

    CONSTRAINT ck_oidc_issuer_nonempty
        CHECK (length(btrim(oidc_issuer)) > 0),

    CONSTRAINT ck_oidc_subject_nonempty
        CHECK (length(btrim(oidc_subject)) > 0)
);

-- --------------------------------------------------------------------------
-- 4. Projects
-- --------------------------------------------------------------------------

CREATE TABLE pm.projects (
    id              uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    name            text NOT NULL,
    slug            text NOT NULL,
    description     text NOT NULL DEFAULT '',
    owner_user_id   uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    version         integer NOT NULL DEFAULT 1,
    memory_sequence bigint NOT NULL DEFAULT 0,
    last_event_hash bytea,

    created_at      timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_project_name
        CHECK (length(btrim(name)) BETWEEN 1 AND 200),

    CONSTRAINT ck_project_slug
        CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),

    CONSTRAINT ck_project_version
        CHECK (version > 0),

    CONSTRAINT ck_project_sequence
        CHECK (memory_sequence >= 0),

    CONSTRAINT ck_project_watermark_hash
        CHECK (
            (memory_sequence = 0 AND last_event_hash IS NULL)
            OR
            (memory_sequence > 0 AND octet_length(last_event_hash) = 32)
        ),

    CONSTRAINT uq_project_slug UNIQUE (slug)
);

-- --------------------------------------------------------------------------
-- 5. Project membership
-- --------------------------------------------------------------------------

CREATE TABLE pm.project_members (
    project_id  uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    user_id     uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    role        text NOT NULL,
    added_by    uuid
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    created_at  timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT pk_project_members
        PRIMARY KEY (project_id, user_id),

    CONSTRAINT ck_project_member_role
        CHECK (role IN ('OWNER', 'EDITOR', 'VIEWER'))
);

CREATE UNIQUE INDEX uq_project_single_owner
    ON pm.project_members(project_id)
    WHERE role = 'OWNER';

-- --------------------------------------------------------------------------
-- 6. Memory snapshots
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_snapshots (
    id              uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id      uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    memory_sequence bigint NOT NULL,
    event_hash      bytea,

    state_json      jsonb NOT NULL,
    state_sha256    bytea NOT NULL,

    created_at      timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_snapshot_sequence
        CHECK (memory_sequence >= 0),

    CONSTRAINT ck_snapshot_state_hash_length
        CHECK (octet_length(state_sha256) = 32),

    CONSTRAINT ck_snapshot_event_hash
        CHECK (
            (memory_sequence = 0 AND event_hash IS NULL)
            OR
            (memory_sequence > 0 AND octet_length(event_hash) = 32)
        ),

    CONSTRAINT uq_snapshot_project_id
        UNIQUE (project_id, id),

    CONSTRAINT uq_snapshot_project_sequence
        UNIQUE (project_id, memory_sequence)
);

-- --------------------------------------------------------------------------
-- 7. Sessions
-- --------------------------------------------------------------------------

CREATE TABLE pm.sessions (
    id                      uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id              uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    user_id                 uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    status                  text NOT NULL,
    version                 integer NOT NULL DEFAULT 1,

    start_memory_sequence   bigint,
    context_snapshot_id    uuid,

    started_at              timestamptz NOT NULL DEFAULT clock_timestamp(),
    ended_at                timestamptz,

    CONSTRAINT ck_session_status
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'ABANDONED')),

    CONSTRAINT ck_session_version
        CHECK (version > 0),

    CONSTRAINT ck_session_status_timestamps
        CHECK (
            (status = 'ACTIVE' AND ended_at IS NULL)
            OR
            (status IN ('COMPLETED', 'ABANDONED') AND ended_at IS NOT NULL)
        ),

    CONSTRAINT ck_session_start_watermark
        CHECK (
            start_memory_sequence IS NULL
            OR start_memory_sequence >= 0
        ),

    CONSTRAINT uq_session_project_id
        UNIQUE (project_id, id),

    CONSTRAINT uq_session_project_id_user
        UNIQUE (project_id, id, user_id),

    CONSTRAINT fk_session_snapshot
        FOREIGN KEY (project_id, context_snapshot_id)
        REFERENCES pm.memory_snapshots(project_id, id)
        DEFERRABLE INITIALLY DEFERRED
);

-- --------------------------------------------------------------------------
-- 8. Objectives
-- --------------------------------------------------------------------------

CREATE TABLE pm.objectives (
    id          uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id  uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    title       text NOT NULL,
    description text NOT NULL DEFAULT '',
    status      text NOT NULL DEFAULT 'OPEN',

    version     integer NOT NULL DEFAULT 1,

    created_by  uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    created_at  timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_objective_title
        CHECK (length(btrim(title)) BETWEEN 1 AND 300),

    CONSTRAINT ck_objective_status
        CHECK (status IN ('OPEN', 'ACHIEVED', 'CANCELLED')),

    CONSTRAINT ck_objective_version
        CHECK (version > 0),

    CONSTRAINT uq_objective_project_id
        UNIQUE (project_id, id)
);

-- --------------------------------------------------------------------------
-- 9. Decisions
-- --------------------------------------------------------------------------

CREATE TABLE pm.decisions (
    id          uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id  uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    title       text NOT NULL,
    rationale   text NOT NULL DEFAULT '',
    status      text NOT NULL DEFAULT 'PROPOSED',

    version     integer NOT NULL DEFAULT 1,

    created_by  uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    approved_by uuid
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    approved_at timestamptz,

    created_at  timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_decision_title
        CHECK (length(btrim(title)) BETWEEN 1 AND 300),

    CONSTRAINT ck_decision_status
        CHECK (
            status IN ('PROPOSED', 'APPROVED', 'REJECTED', 'SUPERSEDED')
        ),

    CONSTRAINT ck_decision_version
        CHECK (version > 0),

    CONSTRAINT ck_decision_approval_fields
        CHECK (
            (status = 'APPROVED'
                AND approved_by IS NOT NULL
                AND approved_at IS NOT NULL)
            OR
            (status <> 'APPROVED'
                AND approved_by IS NULL
                AND approved_at IS NULL)
        ),

    CONSTRAINT uq_decision_project_id
        UNIQUE (project_id, id)
);

-- --------------------------------------------------------------------------
-- 10. Tasks
-- --------------------------------------------------------------------------

CREATE TABLE pm.tasks (
    id           uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id   uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    title        text NOT NULL,
    status       text NOT NULL DEFAULT 'READY',

    version      integer NOT NULL DEFAULT 1,

    created_by   uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    created_at   timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,

    CONSTRAINT ck_task_title
        CHECK (length(btrim(title)) BETWEEN 1 AND 300),

    CONSTRAINT ck_task_status
        CHECK (
            status IN (
                'READY',
                'IN_PROGRESS',
                'BLOCKED',
                'DONE',
                'CANCELLED'
            )
        ),

    CONSTRAINT ck_task_version
        CHECK (version > 0),

    CONSTRAINT ck_task_completion_timestamp
        CHECK (
            (status = 'DONE' AND completed_at IS NOT NULL)
            OR
            (status <> 'DONE' AND completed_at IS NULL)
        ),

    CONSTRAINT uq_task_project_id
        UNIQUE (project_id, id)
);

-- --------------------------------------------------------------------------
-- 11. Evidence
-- --------------------------------------------------------------------------

CREATE TABLE pm.evidence (
    id                  uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id          uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    evidence_type       text NOT NULL,
    description         text NOT NULL,
    uri                 text,

    verification_status text NOT NULL DEFAULT 'UNVERIFIED',

    verified_by         uuid
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    verified_at         timestamptz,
    verification_method text,

    version             integer NOT NULL DEFAULT 1,

    created_by          uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    created_at          timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_evidence_type
        CHECK (
            evidence_type IN (
                'COMPLETION_PROOF',
                'DECISION_SUPPORT',
                'REFERENCE',
                'OTHER'
            )
        ),

    CONSTRAINT ck_evidence_verification_status
        CHECK (
            verification_status IN (
                'UNVERIFIED',
                'USER_REPORTED',
                'VERIFIED',
                'REJECTED'
            )
        ),

    CONSTRAINT ck_evidence_version
        CHECK (version > 0),

    CONSTRAINT ck_evidence_verification_metadata
        CHECK (
            (
                verification_status = 'VERIFIED'
                AND verified_by IS NOT NULL
                AND verified_at IS NOT NULL
                AND verification_method IS NOT NULL
                AND length(btrim(verification_method)) > 0
            )
            OR
            (
                verification_status <> 'VERIFIED'
                AND verified_by IS NULL
                AND verified_at IS NULL
                AND verification_method IS NULL
            )
        ),

    CONSTRAINT uq_evidence_project_id
        UNIQUE (project_id, id)
);

-- --------------------------------------------------------------------------
-- 12. Immutable memory events
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_events (
    event_id            uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),

    project_id          uuid NOT NULL
        REFERENCES pm.projects(id) ON DELETE RESTRICT,

    -- Database-owned sequence. BEFORE INSERT trigger overwrites it.
    project_sequence    bigint,

    event_type          text NOT NULL,
    event_schema_version integer NOT NULL DEFAULT 1,

    aggregate_type      text NOT NULL,
    aggregate_id        uuid NOT NULL,
    aggregate_version   integer NOT NULL,

    -- One event per aggregate version. event_index is fixed to 1.
    event_index         integer NOT NULL DEFAULT 1,

    actor_user_id       uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    session_id          uuid,

    payload             jsonb NOT NULL,

    idempotency_key     text NOT NULL,
    correlation_id      uuid NOT NULL,

    recorded_at         timestamptz NOT NULL DEFAULT clock_timestamp(),

    previous_event_hash bytea,
    event_hash          bytea NOT NULL,

    CONSTRAINT ck_event_sequence
        CHECK (project_sequence > 0),

    CONSTRAINT ck_event_schema_version
        CHECK (event_schema_version > 0),

    CONSTRAINT ck_event_aggregate_type
        CHECK (
            aggregate_type IN (
                'PROJECT',
                'SESSION',
                'OBJECTIVE',
                'DECISION',
                'TASK',
                'EVIDENCE'
            )
        ),

    CONSTRAINT ck_event_aggregate_version
        CHECK (aggregate_version > 0),

    CONSTRAINT ck_event_index_single
        CHECK (event_index = 1),

    CONSTRAINT ck_event_hash_length
        CHECK (octet_length(event_hash) = 32),

    CONSTRAINT ck_event_previous_hash_length
        CHECK (
            previous_event_hash IS NULL
            OR octet_length(previous_event_hash) = 32
        ),

    CONSTRAINT ck_event_idempotency_key
        CHECK (length(btrim(idempotency_key)) BETWEEN 1 AND 200),

    CONSTRAINT uq_event_project_sequence
        UNIQUE (project_id, project_sequence),

    CONSTRAINT uq_event_project_event_id
        UNIQUE (project_id, event_id),

    CONSTRAINT uq_event_aggregate_version
        UNIQUE (
            project_id,
            aggregate_type,
            aggregate_id,
            aggregate_version
        ),

    CONSTRAINT uq_event_project_idempotency
        UNIQUE (project_id, idempotency_key),

    -- A session event actor must be the owner of that session.
    CONSTRAINT fk_event_session_actor
        FOREIGN KEY (project_id, session_id, actor_user_id)
        REFERENCES pm.sessions(project_id, id, user_id)
        DEFERRABLE INITIALLY DEFERRED
);

-- --------------------------------------------------------------------------
-- 13. Task/evidence relationships
-- --------------------------------------------------------------------------

CREATE TABLE pm.task_evidence (
    project_id       uuid NOT NULL,
    task_id          uuid NOT NULL,
    evidence_id      uuid NOT NULL,

    relationship_type text NOT NULL,

    created_at       timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT pk_task_evidence
        PRIMARY KEY (
            project_id,
            task_id,
            evidence_id,
            relationship_type
        ),

    CONSTRAINT ck_task_evidence_relationship
        CHECK (
            relationship_type IN (
                'COMPLETION_PROOF',
                'SUPPORTING',
                'REFERENCE'
            )
        ),

    CONSTRAINT fk_task_evidence_task
        FOREIGN KEY (project_id, task_id)
        REFERENCES pm.tasks(project_id, id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_task_evidence_evidence
        FOREIGN KEY (project_id, evidence_id)
        REFERENCES pm.evidence(project_id, id)
        ON DELETE RESTRICT
);

-- --------------------------------------------------------------------------
-- 14. Event/evidence relationships
-- --------------------------------------------------------------------------

CREATE TABLE pm.event_evidence_refs (
    project_id  uuid NOT NULL,
    event_id    uuid NOT NULL,
    evidence_id uuid NOT NULL,

    CONSTRAINT pk_event_evidence_refs
        PRIMARY KEY (project_id, event_id, evidence_id),

    CONSTRAINT fk_event_evidence_event
        FOREIGN KEY (project_id, event_id)
        REFERENCES pm.memory_events(project_id, event_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_event_evidence_evidence
        FOREIGN KEY (project_id, evidence_id)
        REFERENCES pm.evidence(project_id, id)
        ON DELETE RESTRICT
);

-- --------------------------------------------------------------------------
-- 15. Idempotency records
-- --------------------------------------------------------------------------

CREATE TABLE pm.idempotency_requests (
    user_id         uuid NOT NULL
        REFERENCES pm.app_users(id) ON DELETE RESTRICT,

    operation       text NOT NULL,
    idempotency_key text NOT NULL,

    request_sha256  bytea NOT NULL,

    project_id      uuid,
    event_id        uuid,

    response_json   jsonb,

    created_at      timestamptz NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT pk_idempotency_requests
        PRIMARY KEY (user_id, operation, idempotency_key),

    CONSTRAINT ck_idempotency_request_hash
        CHECK (octet_length(request_sha256) = 32),

    CONSTRAINT ck_idempotency_operation
        CHECK (length(btrim(operation)) BETWEEN 1 AND 120),

    CONSTRAINT ck_idempotency_key
        CHECK (length(btrim(idempotency_key)) BETWEEN 1 AND 200),

    CONSTRAINT fk_idempotency_event
        FOREIGN KEY (project_id, event_id)
        REFERENCES pm.memory_events(project_id, event_id)
        DEFERRABLE INITIALLY DEFERRED,

    CONSTRAINT ck_idempotency_completion_shape
        CHECK (
            (
                project_id IS NULL
                AND event_id IS NULL
                AND response_json IS NULL
            )
            OR
            (
                project_id IS NOT NULL
                AND event_id IS NOT NULL
                AND response_json IS NOT NULL
            )
        )
);

-- --------------------------------------------------------------------------
-- 16. Indexes
-- --------------------------------------------------------------------------

CREATE INDEX ix_events_project_recorded
    ON pm.memory_events(project_id, recorded_at);

CREATE INDEX ix_events_project_aggregate
    ON pm.memory_events(
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version
    );

CREATE INDEX ix_sessions_project_user_status
    ON pm.sessions(project_id, user_id, status);

CREATE INDEX ix_tasks_project_status
    ON pm.tasks(project_id, status);

CREATE INDEX ix_evidence_project_status
    ON pm.evidence(project_id, verification_status);

CREATE INDEX ix_task_evidence_task
    ON pm.task_evidence(project_id, task_id);

CREATE INDEX ix_event_evidence_event
    ON pm.event_evidence_refs(project_id, event_id);

-- --------------------------------------------------------------------------
-- 17. Core validation functions
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.reject_immutable_mutation()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    RAISE EXCEPTION
        'IMMUTABLE_RECORD: %.% cannot be changed',
        TG_TABLE_SCHEMA,
        TG_TABLE_NAME
        USING ERRCODE = '42501';
END;
$function$;

CREATE FUNCTION pm.reject_owner_transfer()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id THEN
        RAISE EXCEPTION
            'OWNER_TRANSFER_NOT_SUPPORTED'
            USING ERRCODE = '42501';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE FUNCTION pm.enforce_projection_version_step()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_old_business jsonb;
    v_new_business jsonb;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.version <> 1 THEN
            RAISE EXCEPTION
                'INITIAL_AGGREGATE_VERSION_MUST_BE_1'
                USING ERRCODE = '23514';
        END IF;

        RETURN NEW;
    END IF;

    v_old_business :=
        to_jsonb(OLD) - ARRAY['version', 'created_at'];

    v_new_business :=
        to_jsonb(NEW) - ARRAY['version', 'created_at'];

    IF TG_TABLE_NAME = 'projects' THEN
        v_old_business :=
            v_old_business - ARRAY['memory_sequence', 'last_event_hash'];

        v_new_business :=
            v_new_business - ARRAY['memory_sequence', 'last_event_hash'];

    ELSIF TG_TABLE_NAME = 'sessions' THEN
        v_old_business :=
            v_old_business - ARRAY[
                'start_memory_sequence',
                'context_snapshot_id',
                'started_at'
            ];

        v_new_business :=
            v_new_business - ARRAY[
                'start_memory_sequence',
                'context_snapshot_id',
                'started_at'
            ];
    END IF;

    IF v_old_business IS DISTINCT FROM v_new_business THEN
        IF NEW.version <> OLD.version + 1 THEN
            RAISE EXCEPTION
                'BUSINESS_UPDATE_MUST_INCREMENT_VERSION_BY_ONE'
                USING ERRCODE = '23514';
        END IF;
    ELSIF NEW.version <> OLD.version THEN
        RAISE EXCEPTION
            'VERSION_CANNOT_CHANGE_WITHOUT_BUSINESS_UPDATE'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE FUNCTION pm.enforce_decision_transition()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'PROPOSED' OR NEW.version <> 1 THEN
            RAISE EXCEPTION
                'DECISION_MUST_START_PROPOSED_AT_VERSION_1'
                USING ERRCODE = '23514';
        END IF;

        RETURN NEW;
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF OLD.status <> 'PROPOSED'
           OR NEW.status NOT IN ('APPROVED', 'REJECTED', 'SUPERSEDED') THEN
            RAISE EXCEPTION
                'INVALID_DECISION_STATE_TRANSITION'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.status = 'APPROVED' THEN
            IF NEW.approved_by IS NULL OR NEW.approved_at IS NULL THEN
                RAISE EXCEPTION
                    'APPROVAL_METADATA_REQUIRED'
                    USING ERRCODE = '23514';
            END IF;

            IF NOT EXISTS (
                SELECT 1
                  FROM pm.project_members AS m
                 WHERE m.project_id = NEW.project_id
                   AND m.user_id = NEW.approved_by
                   AND m.role = 'OWNER'
            ) THEN
                RAISE EXCEPTION
                    'DECISION_APPROVAL_REQUIRES_PROJECT_OWNER'
                    USING ERRCODE = '42501';
            END IF;
        ELSE
            IF NEW.approved_by IS NOT NULL OR NEW.approved_at IS NOT NULL THEN
                RAISE EXCEPTION
                    'NON_APPROVED_DECISION_CANNOT_HAVE_APPROVAL_METADATA'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE FUNCTION pm.guard_verified_evidence()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF NEW.verification_status = 'VERIFIED' THEN
        IF current_user <> 'pm_verifier' THEN
            RAISE EXCEPTION
                'VERIFICATION_REQUIRES_PM_VERIFIER_ROLE'
                USING ERRCODE = '42501';
        END IF;

        IF TG_OP = 'INSERT' THEN
            RAISE EXCEPTION
                'EVIDENCE_MUST_BE_REGISTERED_BEFORE_VERIFICATION'
                USING ERRCODE = '23514';
        END IF;

        IF OLD.verification_status NOT IN ('UNVERIFIED', 'USER_REPORTED') THEN
            RAISE EXCEPTION
                'INVALID_EVIDENCE_VERIFICATION_SOURCE_STATE'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.version <> OLD.version + 1 THEN
            RAISE EXCEPTION
                'VERIFICATION_MUST_INCREMENT_EVIDENCE_VERSION'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.verified_by IS NULL
           OR NEW.verified_at IS NULL
           OR NEW.verification_method IS NULL
           OR length(btrim(NEW.verification_method)) = 0 THEN
            RAISE EXCEPTION
                'VERIFICATION_METADATA_REQUIRED'
                USING ERRCODE = '23514';
        END IF;

    ELSIF TG_OP = 'UPDATE'
       AND OLD.verification_status = 'VERIFIED' THEN

        RAISE EXCEPTION
            'VERIFIED_EVIDENCE_IS_TERMINAL'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE FUNCTION pm.enforce_task_status_transition()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'READY' OR NEW.version <> 1 THEN
            RAISE EXCEPTION
                'TASK_MUST_START_READY_AT_VERSION_1'
                USING ERRCODE = '23514';
        END IF;

        RETURN NEW;
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF NOT (
            (OLD.status = 'READY'
                AND NEW.status IN ('IN_PROGRESS', 'BLOCKED', 'CANCELLED'))
            OR
            (OLD.status = 'IN_PROGRESS'
                AND NEW.status IN ('BLOCKED', 'DONE', 'CANCELLED'))
            OR
            (OLD.status = 'BLOCKED'
                AND NEW.status IN ('IN_PROGRESS', 'CANCELLED'))
        ) THEN
            RAISE EXCEPTION
                'INVALID_TASK_STATUS_TRANSITION'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE FUNCTION pm.enforce_session_transition()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'ACTIVE' OR NEW.version <> 1 THEN
            RAISE EXCEPTION
                'SESSION_MUST_START_ACTIVE_AT_VERSION_1'
                USING ERRCODE = '23514';
        END IF;

        RETURN NEW;
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF OLD.status <> 'ACTIVE'
           OR NEW.status NOT IN ('COMPLETED', 'ABANDONED') THEN
            RAISE EXCEPTION
                'INVALID_SESSION_STATUS_TRANSITION'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.ended_at IS NULL THEN
            RAISE EXCEPTION
                'SESSION_END_TIMESTAMP_REQUIRED'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

-- ============================================================================
-- END OF PART 1
-- Part 2 adds event transition validation, hash-chain allocation, deferred
-- consistency triggers, snapshot checks, verifier transaction, grants,
-- revocations, ownership finalization, and COMMIT.
-- ============================================================================
```

---

## Static observations before Part 2

این موارد را عمداً در طراحی Part 1 ثابت کرده‌ام:

1. **یک event برای هر aggregate version:** `event_index` فقط مقدار `1` را می‌پذیرد و unique constraint هم همین سیاست را enforce می‌کند. پشتیبانی از چند event برای یک version ادعا نمی‌شود.
2. **Evidence verification:** فقط `pm_verifier` مجاز به انتقال evidence به `VERIFIED` است؛ صرف داشتن `verified_by` یا metadata کافی نیست.
3. **Task completion:** مسیر `DONE` فقط با یک transition معتبر قابل قبول خواهد بود و در Part 2 کنترل deferred برای وجود completion proof معتبر نهایی می‌شود.
4. **Actor/session ownership:** foreign key مرکب در جدول event تضمین می‌کند actor با مالک session تطبیق داشته باشد.
5. **Owner transfer:** تابع guard انتقال مالکیت را ممنوع می‌کند؛ invariant وجود عضویت OWNER در Part 2 به‌صورت deferred بررسی می‌شود.

**این‌ها هنوز نتیجه اجرای PostgreSQL نیستند.** فعلاً فقط محتوای فایل و قواعدی هستند که باید در بخش بعدی با eventها و triggerهای نهایی یکپارچه شوند.

## ادامه لازم

**Part 2 همین فایل** باید با این بخش‌ها تمام شود:

- `prepare_memory_event()` با transitionهای صریح و `expected_sequence` اجباری؛
- sequence و hash chain دیتابیس‌محور؛
- تطبیق event و projection در هر دو جهت؛
- deferred triggerهای نهایی برای owner، snapshot، idempotency، evidence references و task completion؛
- تابع اتمیک `verify_evidence()`؛
- privilege grants و revocations؛
- ownership نهایی توابع و اشیا؛
- `COMMIT`.

تا تحویل Part 2، فایل `sql/0001_migration.sql` **ناقص و غیرقابل اجرا** است.
