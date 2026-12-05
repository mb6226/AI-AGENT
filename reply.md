داده، این بار بازبینی را روی **نسخه یکپارچه** انجام می‌دهم، نه اینکه Part 1 و Part 2 را جداگانه وصله‌پینه کنم.

یک اصلاح معماری مهم لازم است: احراز هویت actor نباید از `p_actor_user_id` یا یک session variable قابل‌تغییر توسط runtime حاصل شود. در نسخه اصلاحی، هویت actor از `session_user` و یک جدول نگاشت محافظت‌شده به دست می‌آید. بنابراین backend باید از login هویتیِ معتبر و قابل‌ردیابی استفاده کند؛ یک login مشترک برای همه کاربران، هویت مستقل کاربران را اثبات نمی‌کند.

همچنین برای رفع مشکل تاریخچه aggregate، هر event باید وضعیت قبل و بعد aggregate را ثبت کند. صرف تطبیق `aggregate_version` با نسخه نهایی کافی نیست.

## A. Defect register

| ID | Severity | Defect | Corrective action |
|---|---|---|---|
| C-01 | CRITICAL | GRANT به تابع ناموجود `verify_event_chain` | حذف reference ناموجود؛ فقط توابع تعریف‌شده grant می‌گیرند |
| C-02 | CRITICAL | مالکیت پروژه در DELETE از `NEW` خوانده می‌شد | انتخاب رکورد براساس `TG_OP` و استفاده از `OLD` در DELETE |
| C-03 | CRITICAL | بررسی فقط آخرین نسخه aggregate | بررسی تمام نسخه‌ها از ۱ تا نسخه نهایی و پیوستگی state |
| C-04 | CRITICAL | تطبیق نکردن `from_status` و `to_status` با state واقعی | ثبت `before_state` و `after_state` و تطبیق با projection |
| C-05 | HIGH | ابهام در snapshot اجباری session | snapshot در شروع session اجباری؛ در updateهای بعدی ثابت می‌ماند |
| C-06 | CRITICAL | اعتماد به `p_actor_user_id` | استخراج actor از `session_user` و جدول هویت محافظت‌شده |
| C-07 | CRITICAL | نبود پروتکل کامل idempotency | acquire، hash comparison، replay، completion و recovery |
| C-08 | HIGH | ضعف event/evidence references | اعتبارسنجی UUID، یکتایی، تطبیق دوطرفه و project scope |
| C-09 | CRITICAL | نامشخص بودن boundary توابع SECURITY DEFINER | مالکیت migrator، `search_path` امن و EXECUTE محدود |
| C-10 | CRITICAL | نبود تضمین اتمیک project creation | یک transaction برای project، OWNER، event و idempotency |
| H-01 | HIGH | امکان ادعای چند event برای یک aggregate version | دقیقاً یک event برای هر aggregate version؛ `event_index = 1` |
| H-02 | HIGH | verifier قادر به دست‌کاری سایر projectionها | فقط دسترسی به evidence و eventهای مربوط به verification |
| H-03 | HIGH | امکان تغییر مستقیم watermark | تغییر watermark فقط در trigger دیتابیس |
| H-04 | HIGH | snapshot hash به‌تنهایی صحت محتوا را اثبات نمی‌کند | کنترل watermark/hash؛ replay مستقل همچنان لازم است |
| M-01 | MEDIUM | hash-chain فاقد اثبات صحت معنایی payload | ثبت payload و کنترل transition؛ hash فقط تمامیت بایت‌ها را پوشش می‌دهد |
| M-02 | MEDIUM | provisioning نقش‌های login خارج از migration | قرارداد provisioning مستند و جدا از نقش‌های capability |

---

# B. و C. Consolidated `sql/0001_migration.sql`

**Compatibility note:** این نسخه نام اصلی schema، roleها، جدول‌های اصلی و ستون‌های Part 1 را حفظ می‌کند. دو ستون `before_state` و `after_state` به `memory_events` اضافه شده‌اند؛ این تغییر برای اعتبارسنجی تاریخچه لازم است. ستون `expected_project_sequence` همچنان در payload قرار دارد. هیچ event چندبخشی برای یک aggregate version پشتیبانی نمی‌شود.

نکته مهم: SQL زیر یک نسخه اصلاحی یکپارچه است؛ **اجرای PostgreSQL برای آن انجام نشده است**. تا بررسی مستقل و اجرای واقعی روی PostgreSQL 16 نباید آن را migration تأییدشده یا executable اعلام کرد.

## `sql/0001_migration.sql`

```sql
-- ============================================================================
-- Test 18 - Consolidated Migration 0001
-- PostgreSQL 16+
--
-- IMPORTANT:
--   * Install only into a new disposable database.
--   * Bootstrap requires a superuser.
--   * No production database is permitted.
--   * All application writes must be transactionally paired with events.
--   * Exactly one event per aggregate version is supported.
--   * Actor identity is mapped from session_user, not caller input.
--
-- Identity contract:
--   A trusted backend authenticates a user and connects through a dedicated
--   database login mapped to that user in pm.database_identities.
--   A shared database login cannot establish distinct end-user identities.
--   The runtime login must not own schema objects or be a superuser.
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
        RAISE EXCEPTION 'Migration requires a superuser bootstrap login';
    END IF;
END;
$$;

-- --------------------------------------------------------------------------
-- 1. Capability roles
-- --------------------------------------------------------------------------

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pm_migrator') THEN
        CREATE ROLE pm_migrator NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pm_runtime') THEN
        CREATE ROLE pm_runtime NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pm_verifier') THEN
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
        SELECT * FROM pg_roles
        WHERE rolname IN ('pm_migrator','pm_runtime','pm_verifier')
    LOOP
        IF r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
           OR r.rolreplication OR r.rolbypassrls OR r.rolcanlogin THEN
            RAISE EXCEPTION 'Unsafe capability role configuration: %', r.rolname;
        END IF;
    END LOOP;
END;
$$;

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;

CREATE SCHEMA pm AUTHORIZATION pm_migrator;
REVOKE ALL ON SCHEMA pm FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA pm TO pm_runtime, pm_verifier;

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
    UNIQUE (oidc_issuer, oidc_subject),
    CHECK (length(btrim(oidc_issuer)) > 0),
    CHECK (length(btrim(oidc_subject)) > 0)
);

-- Maps actual database login identities to application actors.
-- Provisioning is performed by a trusted administrator, never runtime.
CREATE TABLE pm.database_identities (
    database_role name PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    identity_kind text NOT NULL CHECK (identity_kind IN ('RUNTIME','VERIFIER')),
    enabled boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE FUNCTION pm.authenticated_actor()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_user uuid;
BEGIN
    SELECT di.user_id
      INTO v_user
      FROM pm.database_identities di
     WHERE di.database_role = session_user::name
       AND di.enabled;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'DATABASE_LOGIN_HAS_NO_AUTHENTICATED_ACTOR_MAPPING'
            USING ERRCODE = '42501';
    END IF;

    RETURN v_user;
END;
$$;

CREATE FUNCTION pm.require_runtime_identity()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_user uuid;
BEGIN
    IF NOT pg_has_role(session_user, 'pm_runtime', 'member') THEN
        RAISE EXCEPTION 'RUNTIME_LOGIN_REQUIRED' USING ERRCODE = '42501';
    END IF;

    SELECT user_id INTO v_user
      FROM pm.database_identities
     WHERE database_role = session_user::name
       AND identity_kind = 'RUNTIME'
       AND enabled;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'RUNTIME_IDENTITY_MAPPING_REQUIRED'
            USING ERRCODE = '42501';
    END IF;

    RETURN v_user;
END;
$$;

CREATE FUNCTION pm.require_verifier_identity()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_user uuid;
BEGIN
    IF NOT pg_has_role(session_user, 'pm_verifier', 'member') THEN
        RAISE EXCEPTION 'VERIFIER_LOGIN_REQUIRED' USING ERRCODE = '42501';
    END IF;

    SELECT user_id INTO v_user
      FROM pm.database_identities
     WHERE database_role = session_user::name
       AND identity_kind = 'VERIFIER'
       AND enabled;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'VERIFIER_IDENTITY_MAPPING_REQUIRED'
            USING ERRCODE = '42501';
    END IF;

    RETURN v_user;
END;
$$;

-- --------------------------------------------------------------------------
-- 3. Project and membership
-- --------------------------------------------------------------------------

CREATE TABLE pm.projects (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    name text NOT NULL,
    slug text NOT NULL UNIQUE,
    description text NOT NULL DEFAULT '',
    owner_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    version integer NOT NULL DEFAULT 1,
    memory_sequence bigint NOT NULL DEFAULT 0,
    last_event_hash bytea,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),
    CHECK (version > 0),
    CHECK (memory_sequence >= 0),
    CHECK (
        (memory_sequence = 0 AND last_event_hash IS NULL)
        OR
        (memory_sequence > 0 AND octet_length(last_event_hash) = 32)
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
    ON pm.project_members(project_id) WHERE role = 'OWNER';

-- --------------------------------------------------------------------------
-- 4. Snapshots and sessions
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_snapshots (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    memory_sequence bigint NOT NULL CHECK (memory_sequence >= 0),
    event_hash bytea,
    state_json jsonb NOT NULL,
    state_sha256 bytea NOT NULL CHECK (octet_length(state_sha256) = 32),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (memory_sequence = 0 AND event_hash IS NULL)
        OR
        (memory_sequence > 0 AND octet_length(event_hash) = 32)
    ),
    UNIQUE (project_id,id),
    UNIQUE (project_id,memory_sequence)
);

CREATE TABLE pm.sessions (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    status text NOT NULL CHECK (status IN ('ACTIVE','COMPLETED','ABANDONED')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    start_memory_sequence bigint,
    context_snapshot_id uuid,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ended_at timestamptz,
    CHECK (
        (status = 'ACTIVE' AND ended_at IS NULL)
        OR
        (status IN ('COMPLETED','ABANDONED') AND ended_at IS NOT NULL)
    ),
    CHECK (start_memory_sequence IS NULL OR start_memory_sequence >= 0),
    UNIQUE (project_id,id),
    UNIQUE (project_id,id,user_id),
    FOREIGN KEY (project_id,context_snapshot_id)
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
        CHECK (status IN ('OPEN','ACHIEVED','CANCELLED')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (length(btrim(title)) BETWEEN 1 AND 300),
    UNIQUE (project_id,id)
);

CREATE TABLE pm.decisions (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    rationale text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'PROPOSED'
        CHECK (status IN ('PROPOSED','APPROVED','REJECTED','SUPERSEDED')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    approved_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    approved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (length(btrim(title)) BETWEEN 1 AND 300),
    CHECK (
        (status = 'APPROVED' AND approved_by IS NOT NULL AND approved_at IS NOT NULL)
        OR
        (status <> 'APPROVED' AND approved_by IS NULL AND approved_at IS NULL)
    ),
    UNIQUE (project_id,id)
);

CREATE TABLE pm.tasks (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    status text NOT NULL DEFAULT 'READY'
        CHECK (status IN ('READY','IN_PROGRESS','BLOCKED','DONE','CANCELLED')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    CHECK (length(btrim(title)) BETWEEN 1 AND 300),
    CHECK (
        (status = 'DONE' AND completed_at IS NOT NULL)
        OR
        (status <> 'DONE' AND completed_at IS NULL)
    ),
    UNIQUE (project_id,id)
);

CREATE TABLE pm.evidence (
    id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    evidence_type text NOT NULL
        CHECK (evidence_type IN ('COMPLETION_PROOF','DECISION_SUPPORT','REFERENCE','OTHER')),
    description text NOT NULL,
    uri text,
    verification_status text NOT NULL DEFAULT 'UNVERIFIED'
        CHECK (verification_status IN ('UNVERIFIED','USER_REPORTED','VERIFIED','REJECTED')),
    verified_by uuid REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    verified_at timestamptz,
    verification_method text,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_by uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (verification_status = 'VERIFIED'
         AND verified_by IS NOT NULL
         AND verified_at IS NOT NULL
         AND verification_method IS NOT NULL
         AND length(btrim(verification_method)) > 0)
        OR
        (verification_status <> 'VERIFIED'
         AND verified_by IS NULL
         AND verified_at IS NULL
         AND verification_method IS NULL)
    ),
    UNIQUE (project_id,id)
);

-- --------------------------------------------------------------------------
-- 6. Event log and idempotency
-- --------------------------------------------------------------------------

CREATE TABLE pm.memory_events (
    event_id uuid PRIMARY KEY DEFAULT public.gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES pm.projects(id) ON DELETE RESTRICT,
    project_sequence bigint,
    event_type text NOT NULL,
    event_schema_version integer NOT NULL DEFAULT 1 CHECK (event_schema_version = 1),
    aggregate_type text NOT NULL
        CHECK (aggregate_type IN ('PROJECT','SESSION','OBJECTIVE','DECISION','TASK','EVIDENCE')),
    aggregate_id uuid NOT NULL,
    aggregate_version integer NOT NULL CHECK (aggregate_version > 0),
    event_index integer NOT NULL DEFAULT 1 CHECK (event_index = 1),
    actor_user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    session_id uuid,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    before_state jsonb,
    after_state jsonb NOT NULL CHECK (jsonb_typeof(after_state) = 'object'),
    idempotency_key text NOT NULL,
    correlation_id uuid NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    previous_event_hash bytea,
    event_hash bytea NOT NULL CHECK (octet_length(event_hash) = 32),
    CHECK (project_sequence > 0),
    CHECK (aggregate_version > 0),
    UNIQUE (project_id,project_sequence),
    UNIQUE (project_id,event_id),
    UNIQUE (project_id,aggregate_type,aggregate_id,aggregate_version),
    UNIQUE (project_id,idempotency_key),
    FOREIGN KEY (project_id,session_id,actor_user_id)
        REFERENCES pm.sessions(project_id,id,user_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE pm.idempotency_requests (
    user_id uuid NOT NULL REFERENCES pm.app_users(id) ON DELETE RESTRICT,
    operation text NOT NULL,
    idempotency_key text NOT NULL,
    request_sha256 bytea NOT NULL CHECK (octet_length(request_sha256) = 32),
    project_id uuid,
    event_id uuid,
    response_json jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id,operation,idempotency_key),
    FOREIGN KEY (project_id,event_id)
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
    PRIMARY KEY (project_id,event_id,evidence_id),
    FOREIGN KEY (project_id,event_id)
        REFERENCES pm.memory_events(project_id,event_id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id,evidence_id)
        REFERENCES pm.evidence(project_id,id) ON DELETE RESTRICT
);

CREATE TABLE pm.task_evidence (
    project_id uuid NOT NULL,
    task_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    relationship_type text NOT NULL
        CHECK (relationship_type IN ('COMPLETION_PROOF','SUPPORTING','REFERENCE')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (project_id,task_id,evidence_id,relationship_type),
    FOREIGN KEY (project_id,task_id)
        REFERENCES pm.tasks(project_id,id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id,evidence_id)
        REFERENCES pm.evidence(project_id,id) ON DELETE RESTRICT
);

CREATE INDEX ix_events_project_recorded
    ON pm.memory_events(project_id,recorded_at);

CREATE INDEX ix_events_aggregate
    ON pm.memory_events(project_id,aggregate_type,aggregate_id,aggregate_version);

CREATE INDEX ix_tasks_status ON pm.tasks(project_id,status);
CREATE INDEX ix_evidence_status ON pm.evidence(project_id,verification_status);

-- --------------------------------------------------------------------------
-- 7. Event state normalization and transition validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.aggregate_state(
    p_project uuid,
    p_type text,
    p_id uuid
)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v jsonb;
BEGIN
    CASE p_type
        WHEN 'PROJECT' THEN
            SELECT to_jsonb(x) - ARRAY['memory_sequence','last_event_hash','created_at']
              INTO v FROM pm.projects x WHERE x.id=p_id AND x.id=p_project;
        WHEN 'SESSION' THEN
            SELECT to_jsonb(x) - ARRAY['created_at']
              INTO v FROM pm.sessions x WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'OBJECTIVE' THEN
            SELECT to_jsonb(x) - ARRAY['created_at']
              INTO v FROM pm.objectives x WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'DECISION' THEN
            SELECT to_jsonb(x) - ARRAY['created_at']
              INTO v FROM pm.decisions x WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'TASK' THEN
            SELECT to_jsonb(x) - ARRAY['created_at']
              INTO v FROM pm.tasks x WHERE x.id=p_id AND x.project_id=p_project;
        WHEN 'EVIDENCE' THEN
            SELECT to_jsonb(x) - ARRAY['created_at']
              INTO v FROM pm.evidence x WHERE x.id=p_id AND x.project_id=p_project;
        ELSE
            RAISE EXCEPTION 'UNKNOWN_AGGREGATE_TYPE';
    END CASE;

    RETURN v;
END;
$$;

CREATE FUNCTION pm.validate_transition(
    p_type text,
    p_event text,
    p_version integer,
    p_before jsonb,
    p_after jsonb,
    p_payload jsonb
)
RETURNS void
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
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

    v_from := p_before ->> 'status';
    v_to := p_after ->> 'status';

    IF p_payload ? 'from_status'
       AND p_payload->>'from_status' IS DISTINCT FROM v_from THEN
        RAISE EXCEPTION 'EVENT_FROM_STATUS_DOES_NOT_MATCH_BEFORE_STATE';
    END IF;

    IF p_payload ? 'to_status'
       AND p_payload->>'to_status' IS DISTINCT FROM v_to THEN
        RAISE EXCEPTION 'EVENT_TO_STATUS_DOES_NOT_MATCH_AFTER_STATE';
    END IF;

    CASE p_type
        WHEN 'PROJECT' THEN
            IF p_version=1 AND p_event<>'PROJECT_CREATED' THEN
                RAISE EXCEPTION 'INVALID_PROJECT_CREATE_EVENT';
            ELSIF p_version>1 AND p_event<>'PROJECT_UPDATED' THEN
                RAISE EXCEPTION 'INVALID_PROJECT_UPDATE_EVENT';
            END IF;

        WHEN 'SESSION' THEN
            IF p_version=1 THEN
                IF p_event<>'SESSION_STARTED' OR v_to<>'ACTIVE' THEN
                    RAISE EXCEPTION 'INVALID_SESSION_START_EVENT';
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
                RAISE EXCEPTION 'INVALID_SESSION_EVENT_TYPE';
            END IF;

        WHEN 'OBJECTIVE' THEN
            IF p_version=1 AND p_event<>'OBJECTIVE_CREATED' THEN
                RAISE EXCEPTION 'INVALID_OBJECTIVE_CREATE_EVENT';
            ELSIF p_version>1 AND p_event<>'OBJECTIVE_UPDATED' THEN
                RAISE EXCEPTION 'INVALID_OBJECTIVE_UPDATE_EVENT';
            END IF;

        WHEN 'DECISION' THEN
            IF p_version=1 THEN
                IF p_event<>'DECISION_PROPOSED' OR v_to<>'PROPOSED' THEN
                    RAISE EXCEPTION 'INVALID_DECISION_PROPOSAL';
                END IF;
            ELSE
                IF v_from<>'PROPOSED' THEN
                    RAISE EXCEPTION 'INVALID_DECISION_SOURCE_STATE';
                END IF;
                IF (p_event,v_to) NOT IN (
                    ('DECISION_APPROVED','APPROVED'),
                    ('DECISION_REJECTED','REJECTED'),
                    ('DECISION_SUPERSEDED','SUPERSEDED')
                ) THEN
                    RAISE EXCEPTION 'INVALID_DECISION_TRANSITION';
                END IF;
            END IF;

        WHEN 'TASK' THEN
            IF p_version=1 THEN
                IF p_event<>'TASK_CREATED' OR v_to<>'READY' THEN
                    RAISE EXCEPTION 'INVALID_TASK_CREATE_EVENT';
                END IF;
            ELSE
                IF p_event<>'TASK_STATUS_CHANGED' THEN
                    RAISE EXCEPTION 'INVALID_TASK_TRANSITION_EVENT';
                END IF;
                IF NOT (
                    (v_from='READY' AND v_to IN ('IN_PROGRESS','BLOCKED','CANCELLED'))
                    OR (v_from='IN_PROGRESS' AND v_to IN ('BLOCKED','DONE','CANCELLED'))
                    OR (v_from='BLOCKED' AND v_to IN ('IN_PROGRESS','CANCELLED'))
                ) THEN
                    RAISE EXCEPTION 'INVALID_TASK_STATUS_CHANGE';
                END IF;
            END IF;

        WHEN 'EVIDENCE' THEN
            IF p_version=1 THEN
                IF p_event<>'EVIDENCE_REGISTERED'
                   OR v_to NOT IN ('UNVERIFIED','USER_REPORTED') THEN
                    RAISE EXCEPTION 'INVALID_EVIDENCE_REGISTRATION';
                END IF;
            ELSE
                IF p_event<>'EVIDENCE_VERIFIED'
                   OR v_from NOT IN ('UNVERIFIED','USER_REPORTED')
                   OR v_to<>'VERIFIED' THEN
                    RAISE EXCEPTION 'INVALID_EVIDENCE_VERIFICATION';
                END IF;
            END IF;
    END CASE;
END;
$$;

-- --------------------------------------------------------------------------
-- 8. Event creation, locking, sequence allocation and hash
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.prepare_memory_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    p pm.projects%ROWTYPE;
    v_expected bigint;
    v_hash_input jsonb;
BEGIN
    IF NOT (NEW.payload ? 'expected_project_sequence') THEN
        RAISE EXCEPTION 'EXPECTED_PROJECT_SEQUENCE_REQUIRED';
    END IF;

    v_expected := (NEW.payload->>'expected_project_sequence')::bigint;

    SELECT * INTO p
      FROM pm.projects
     WHERE id=NEW.project_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROJECT_NOT_FOUND';
    END IF;

    IF p.memory_sequence<>v_expected THEN
        RAISE EXCEPTION 'STALE_PROJECT_SEQUENCE expected %, actual %',
            v_expected,p.memory_sequence
            USING ERRCODE='40001';
    END IF;

    IF NEW.actor_user_id<>pm.authenticated_actor() THEN
        RAISE EXCEPTION 'EVENT_ACTOR_IDENTITY_MISMATCH'
            USING ERRCODE='42501';
    END IF;

    IF NEW.aggregate_version=1 AND NEW.before_state IS NOT NULL THEN
        RAISE EXCEPTION 'INVALID_INITIAL_EVENT_STATE';
    END IF;

    PERFORM pm.validate_transition(
        NEW.aggregate_type,
        NEW.event_type,
        NEW.aggregate_version,
        NEW.before_state,
        NEW.after_state,
        NEW.payload
    );

    NEW.project_sequence := p.memory_sequence+1;
    NEW.previous_event_hash := p.last_event_hash;
    NEW.recorded_at := clock_timestamp();

    v_hash_input := jsonb_build_object(
        'event_id',NEW.event_id,
        'project_id',NEW.project_id,
        'project_sequence',NEW.project_sequence,
        'event_type',NEW.event_type,
        'event_schema_version',NEW.event_schema_version,
        'aggregate_type',NEW.aggregate_type,
        'aggregate_id',NEW.aggregate_id,
        'aggregate_version',NEW.aggregate_version,
        'event_index',NEW.event_index,
        'actor_user_id',NEW.actor_user_id,
        'session_id',NEW.session_id,
        'payload',NEW.payload,
        'before_state',NEW.before_state,
        'after_state',NEW.after_state,
        'idempotency_key',NEW.idempotency_key,
        'correlation_id',NEW.correlation_id,
        'recorded_at',NEW.recorded_at,
        'previous_event_hash',CASE
            WHEN NEW.previous_event_hash IS NULL THEN NULL
            ELSE encode(NEW.previous_event_hash,'hex')
        END
    );

    NEW.event_hash := public.digest(convert_to(v_hash_input::text,'UTF8'),'sha256');

    RETURN NEW;
END;
$$;

CREATE FUNCTION pm.advance_project_watermark()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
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
-- 9. Aggregate history validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_aggregate_history(
    p_project uuid,
    p_type text,
    p_id uuid
)
RETURNS void
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_current jsonb;
    v_version integer;
    v_count integer;
    e record;
    v_previous jsonb;
BEGIN
    v_current := pm.aggregate_state(p_project,p_type,p_id);

    IF v_current IS NULL THEN
        RAISE EXCEPTION 'AGGREGATE_PROJECTION_MISSING';
    END IF;

    v_version := (v_current->>'version')::integer;

    SELECT count(*) INTO v_count
      FROM pm.memory_events
     WHERE project_id=p_project
       AND aggregate_type=p_type
       AND aggregate_id=p_id;

    IF v_count<>v_version THEN
        RAISE EXCEPTION 'AGGREGATE_EVENT_COUNT_MISMATCH';
    END IF;

    v_previous := NULL;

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

        v_previous := e.after_state;
    END LOOP;

    IF v_previous IS DISTINCT FROM v_current THEN
        RAISE EXCEPTION 'FINAL_PROJECTION_DIFFERS_FROM_EVENT_HISTORY';
    END IF;
END;
$$;

CREATE FUNCTION pm.check_projection_history_trigger()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_project uuid;
    v_id uuid;
    v_type text;
BEGIN
    IF TG_OP='DELETE' THEN
        v_project:=OLD.project_id;
        v_id:=OLD.id;
    ELSE
        v_project:=NEW.project_id;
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
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    PERFORM pm.validate_aggregate_history(
        NEW.project_id,NEW.aggregate_type,NEW.aggregate_id
    );
    RETURN NULL;
END;
$$;

-- --------------------------------------------------------------------------
-- 10. Owner invariants
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_project_owner_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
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

CREATE FUNCTION pm.guard_owner_transfer()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id THEN
        RAISE EXCEPTION 'OWNER_TRANSFER_PROHIBITED'
            USING ERRCODE='42501';
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION pm.guard_owner_membership()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    IF TG_OP='DELETE' AND OLD.role='OWNER' THEN
        RAISE EXCEPTION 'OWNER_MEMBERSHIP_CANNOT_BE_DELETED';
    END IF;

    IF TG_OP='UPDATE'
       AND OLD.role='OWNER'
       AND (NEW.role<>'OWNER' OR NEW.user_id<>OLD.user_id) THEN
        RAISE EXCEPTION 'OWNER_MEMBERSHIP_IMMUTABLE';
    END IF;

    IF TG_OP='UPDATE' AND NEW.role='OWNER' AND OLD.role<>'OWNER' THEN
        RAISE EXCEPTION 'OWNER_ROLE_CANNOT_BE_GRANTED_BY_UPDATE';
    END IF;

    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END;
$$;

CREATE FUNCTION pm.create_initial_owner_membership(
    p_project uuid,
    p_user uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_owner uuid;
    v_seq bigint;
    v_actor uuid;
BEGIN
    v_actor:=pm.require_runtime_identity();

    IF v_actor<>p_user THEN
        RAISE EXCEPTION 'INITIAL_OWNER_MUST_BE_AUTHENTICATED_ACTOR';
    END IF;

    SELECT owner_user_id,memory_sequence INTO v_owner,v_seq
      FROM pm.projects WHERE id=p_project FOR UPDATE;

    IF NOT FOUND OR v_owner<>p_user OR v_seq<>0 THEN
        RAISE EXCEPTION 'INVALID_INITIAL_OWNER_MEMBERSHIP';
    END IF;

    IF EXISTS (SELECT 1 FROM pm.project_members WHERE project_id=p_project) THEN
        RAISE EXCEPTION 'INITIAL_MEMBERSHIP_ALREADY_EXISTS';
    END IF;

    INSERT INTO pm.project_members(project_id,user_id,role,added_by)
    VALUES(p_project,p_user,'OWNER',p_user);
END;
$$;

-- --------------------------------------------------------------------------
-- 11. Session snapshot lifecycle
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_session_snapshot()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    s pm.sessions%ROWTYPE;
    snap pm.memory_snapshots%ROWTYPE;
BEGIN
    SELECT * INTO s FROM pm.sessions WHERE id=NEW.id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'SESSION_NOT_FOUND';
    END IF;

    -- A session must receive a snapshot when created/started.
    -- The snapshot reference and watermark are immutable afterwards.
    IF s.context_snapshot_id IS NULL OR s.start_memory_sequence IS NULL THEN
        RAISE EXCEPTION 'SESSION_START_REQUIRES_SNAPSHOT';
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
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    IF NEW.context_snapshot_id IS DISTINCT FROM OLD.context_snapshot_id
       OR NEW.start_memory_sequence IS DISTINCT FROM OLD.start_memory_sequence THEN
        RAISE EXCEPTION 'SESSION_START_SNAPSHOT_IS_IMMUTABLE';
    END IF;
    RETURN NEW;
END;
$$;

-- --------------------------------------------------------------------------
-- 12. Snapshot integrity
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_snapshot()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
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

CREATE FUNCTION pm.reject_immutable()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE_TABLE';
END;
$$;

-- --------------------------------------------------------------------------
-- 13. Event/evidence reference validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_event_evidence_set()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_event pm.memory_events%ROWTYPE;
    v_payload jsonb;
    v_actual jsonb;
    v_expected jsonb;
    v_value jsonb;
    v_uuid uuid;
    v_count integer;
BEGIN
    SELECT * INTO v_event
      FROM pm.memory_events
     WHERE project_id=NEW.project_id AND event_id=NEW.event_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EVENT_REFERENCE_EVENT_MISSING';
    END IF;

    v_payload:=COALESCE(v_event.payload->'evidence_ids','[]'::jsonb);

    IF jsonb_typeof(v_payload)<>'array' THEN
        RAISE EXCEPTION 'EVIDENCE_IDS_MUST_BE_ARRAY';
    END IF;

    -- Parse each value as UUID; reject malformed and duplicate identifiers.
    FOR v_value IN SELECT value FROM jsonb_array_elements(v_payload)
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
             WHERE project_id=NEW.project_id AND id=v_uuid
        ) THEN
            RAISE EXCEPTION 'CROSS_PROJECT_OR_MISSING_EVIDENCE';
        END IF;
    END LOOP;

    SELECT COALESCE(
        jsonb_agg(to_jsonb(evidence_id::text) ORDER BY evidence_id),
        '[]'::jsonb
    )
    INTO v_actual
    FROM pm.event_evidence_refs
    WHERE project_id=NEW.project_id AND event_id=NEW.event_id;

    SELECT COALESCE(
        jsonb_agg(to_jsonb((value#>>'{}')::uuid::text) ORDER BY (value#>>'{}')::uuid),
        '[]'::jsonb
    )
    INTO v_expected
    FROM jsonb_array_elements(v_payload);

    IF v_actual IS DISTINCT FROM v_expected THEN
        RAISE EXCEPTION 'EVENT_EVIDENCE_LINK_SET_MISMATCH';
    END IF;

    RETURN NULL;
END;
$$;

CREATE FUNCTION pm.reject_event_evidence_change()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    RAISE EXCEPTION 'EVENT_EVIDENCE_REFERENCES_IMMUTABLE';
END;
$$;

-- --------------------------------------------------------------------------
-- 14. Task completion proof
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_task_completion()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    t pm.tasks%ROWTYPE;
BEGIN
    SELECT * INTO t FROM pm.tasks WHERE id=NEW.id;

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
-- 15. Idempotency acquisition and replay
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.acquire_idempotency(
    p_operation text,
    p_key text,
    p_request_hash bytea
)
RETURNS TABLE (
    acquired boolean,
    replay_project_id uuid,
    replay_event_id uuid,
    replay_response jsonb
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_row pm.idempotency_requests%ROWTYPE;
BEGIN
    v_actor:=pm.require_runtime_identity();

    IF octet_length(p_request_hash)<>32 THEN
        RAISE EXCEPTION 'REQUEST_HASH_MUST_BE_SHA256';
    END IF;

    INSERT INTO pm.idempotency_requests(
        user_id,operation,idempotency_key,request_sha256
    )
    VALUES(v_actor,p_operation,p_key,p_request_hash)
    ON CONFLICT DO NOTHING;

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
        RETURN QUERY SELECT false,v_row.project_id,v_row.event_id,v_row.response_json;
    ELSE
        RETURN QUERY SELECT true,NULL::uuid,NULL::uuid,NULL::jsonb;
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
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_actor uuid;
BEGIN
    v_actor:=pm.require_runtime_identity();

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
        RAISE EXCEPTION 'IDEMPOTENCY_REQUEST_NOT_OWNED_OR_ALREADY_COMPLETED';
    END IF;
END;
$$;

CREATE FUNCTION pm.validate_idempotency_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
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
-- 16. Trusted evidence verification
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.verify_evidence(
    p_project uuid,
    p_evidence uuid,
    p_expected_sequence bigint,
    p_method text,
    p_idempotency_key text,
    p_correlation uuid
)
RETURNS TABLE (
    evidence_id uuid,
    evidence_version integer,
    project_sequence bigint,
    event_id uuid
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_actor uuid;
    v_project_row pm.projects%ROWTYPE;
    v_evidence pm.evidence%ROWTYPE;
    v_event uuid;
    v_new_version integer;
BEGIN
    v_actor:=pm.require_verifier_identity();

    IF p_method IS NULL OR length(btrim(p_method))=0 THEN
        RAISE EXCEPTION 'VERIFICATION_METHOD_REQUIRED';
    END IF;

    SELECT * INTO v_project_row
      FROM pm.projects
     WHERE id=p_project
     FOR UPDATE;

    IF NOT FOUND OR v_project_row.memory_sequence<>p_expected_sequence THEN
        RAISE EXCEPTION 'STALE_PROJECT_SEQUENCE' USING ERRCODE='40001';
    END IF;

    SELECT * INTO v_evidence
      FROM pm.evidence
     WHERE project_id=p_project AND id=p_evidence
     FOR UPDATE;

    IF NOT FOUND OR v_evidence.verification_status NOT IN ('UNVERIFIED','USER_REPORTED') THEN
        RAISE EXCEPTION 'EVIDENCE_NOT_ELIGIBLE_FOR_VERIFICATION';
    END IF;

    v_event:=public.gen_random_uuid();
    v_new_version:=v_evidence.version+1;

    UPDATE pm.evidence
       SET verification_status='VERIFIED',
           verified_by=v_actor,
           verified_at=clock_timestamp(),
           verification_method=p_method,
           version=v_new_version
     WHERE id=p_evidence AND project_id=p_project;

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
        to_jsonb(v_evidence)-ARRAY['created_at'],
        pm.aggregate_state(p_project,'EVIDENCE',p_evidence),
        p_idempotency_key,p_correlation,decode(repeat('00',32),'hex')
    );

    INSERT INTO pm.event_evidence_refs(project_id,event_id,evidence_id)
    VALUES(p_project,v_event,p_evidence);

    RETURN QUERY
    SELECT p_evidence,v_new_version,
           (SELECT project_sequence FROM pm.memory_events WHERE event_id=v_event),
           v_event;
END;
$$;

-- --------------------------------------------------------------------------
-- 17. Trigger installation
-- --------------------------------------------------------------------------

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

CREATE TRIGGER trg_project_owner_transfer
BEFORE UPDATE OF owner_user_id ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.guard_owner_transfer();

CREATE TRIGGER trg_owner_membership_guard
BEFORE UPDATE OR DELETE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.guard_owner_membership();

CREATE TRIGGER trg_project_owner_final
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

CREATE CONSTRAINT TRIGGER ctr_event_evidence_refs
AFTER INSERT ON pm.event_evidence_refs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_evidence_set();

CREATE TRIGGER trg_event_evidence_immutable
BEFORE UPDATE OR DELETE ON pm.event_evidence_refs
FOR EACH ROW EXECUTE FUNCTION pm.reject_event_evidence_change();

CREATE CONSTRAINT TRIGGER ctr_task_completion
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_task_completion();

-- --------------------------------------------------------------------------
-- 18. SECURITY DEFINER ownership and privileges
-- --------------------------------------------------------------------------

ALTER FUNCTION pm.authenticated_actor() OWNER TO pm_migrator;
ALTER FUNCTION pm.create_initial_owner_membership(uuid,uuid) OWNER TO pm_migrator;
ALTER FUNCTION pm.prepare_memory_event() OWNER TO pm_migrator;
ALTER FUNCTION pm.advance_project_watermark() OWNER TO pm_migrator;
ALTER FUNCTION pm.reject_immutable() OWNER TO pm_migrator;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;

GRANT EXECUTE ON FUNCTION pm.authenticated_actor() TO pm_runtime,pm_verifier;
GRANT EXECUTE ON FUNCTION pm.create_initial_owner_membership(uuid,uuid) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.acquire_idempotency(text,text,bytea) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.complete_idempotency(text,text,uuid,uuid,jsonb) TO pm_runtime;
GRANT EXECUTE ON FUNCTION pm.verify_evidence(uuid,uuid,bigint,text,text,uuid) TO pm_verifier;

-- Runtime cannot change the protected identity map.
REVOKE ALL ON pm.database_identities FROM pm_runtime,pm_verifier;

-- No application role owns protected objects.
ALTER TABLE pm.database_identities OWNER TO pm_migrator;
ALTER TABLE pm.memory_events OWNER TO pm_migrator;
ALTER TABLE pm.memory_snapshots OWNER TO pm_migrator;

-- Application roles are deliberately not granted direct UPDATE of owner,
-- watermark, or verifier-only columns.
GRANT SELECT ON ALL TABLES IN SCHEMA pm TO pm_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA pm TO pm_verifier;

GRANT INSERT ON pm.projects TO pm_runtime;
GRANT INSERT ON pm.project_members TO pm_runtime;
GRANT INSERT ON pm.memory_events TO pm_runtime;
GRANT INSERT ON pm.memory_snapshots TO pm_runtime;
GRANT INSERT ON pm.sessions,pm.objectives,pm.decisions,pm.tasks,pm.evidence TO pm_runtime;
GRANT UPDATE ON pm.sessions,pm.objectives,pm.decisions,pm.tasks TO pm_runtime;
GRANT INSERT ON pm.task_evidence,pm.event_evidence_refs TO pm_runtime;

GRANT UPDATE (
    verification_status,verified_by,verified_at,verification_method,version
) ON pm.evidence TO pm_verifier;

GRANT INSERT ON pm.memory_events,pm.event_evidence_refs TO pm_verifier;

REVOKE UPDATE(owner_user_id,memory_sequence,last_event_hash)
    ON pm.projects FROM pm_runtime,pm_verifier;

REVOKE UPDATE(
    verification_status,verified_by,verified_at,verification_method
) ON pm.evidence FROM pm_runtime;

REVOKE INSERT,UPDATE,DELETE ON
    pm.projects,pm.project_members,pm.sessions,pm.objectives,
    pm.decisions,pm.tasks,pm.memory_snapshots,pm.idempotency_requests
FROM pm_verifier;

-- No application role can create schema objects.
REVOKE CREATE ON SCHEMA pm FROM PUBLIC,pm_runtime,pm_verifier;

RESET ROLE;
COMMIT;
```

---

## D. Project creation transaction

شناسه‌های user، project و event مستقل‌اند. درخواست باید با یک database login که به همان user نگاشت شده اجرا شود.

```sql
BEGIN;

-- The backend computes SHA-256 over a canonical request representation.
SELECT * FROM pm.acquire_idempotency(
    'PROJECT_CREATE',
    'client-request-0001',
    decode(:request_sha256_hex,'hex')
);

-- If acquired=false, return the saved response and do not create again.

INSERT INTO pm.projects(
    id,name,slug,description,owner_user_id
)
VALUES(
    :project_id,
    :project_name,
    :project_slug,
    :project_description,
    pm.require_runtime_identity()
);

SELECT pm.create_initial_owner_membership(
    :project_id,
    pm.require_runtime_identity()
);

INSERT INTO pm.memory_events(
    event_id,project_id,event_type,aggregate_type,aggregate_id,
    aggregate_version,event_index,actor_user_id,payload,
    before_state,after_state,idempotency_key,correlation_id,event_hash
)
VALUES(
    :event_id,
    :project_id,
    'PROJECT_CREATED',
    'PROJECT',
    :project_id,
    1,
    1,
    pm.require_runtime_identity(),
    jsonb_build_object(
        'operation','CREATE',
        'expected_project_sequence',0,
        'evidence_ids','[]'::jsonb
    ),
    NULL,
    pm.aggregate_state(:project_id,'PROJECT',:project_id),
    'client-request-0001',
    :correlation_id,
    decode(repeat('00',32),'hex')
);

SELECT pm.complete_idempotency(
    'PROJECT_CREATE',
    'client-request-0001',
    :project_id,
    :event_id,
    jsonb_build_object('project_id',:project_id)
);

COMMIT;
```

**ملاحظه:** این transaction فقط یک نمونه از ترتیب موردنیاز است؛ تا زمانی که توابع و triggerهای migration با PostgreSQL 16 اجرا و بررسی نشده‌اند، این مثال را نباید transaction تأییدشده دانست.

---

## E. Normal project update transaction

```sql
BEGIN;

-- Acquire idempotency first.
SELECT * FROM pm.acquire_idempotency(
    'PROJECT_UPDATE',
    :idempotency_key,
    decode(:request_sha256_hex,'hex')
);

-- Read and lock the project using the expected watermark.
SELECT id,memory_sequence
FROM pm.projects
WHERE id=:project_id
FOR UPDATE;

-- The backend constructs before_state from the locked current row.
-- The event and projection update must share this transaction.

UPDATE pm.projects
SET name=:new_name,
    description=:new_description,
    version=version+1
WHERE id=:project_id
  AND memory_sequence=:expected_project_sequence;

-- Insert event using the previous and final normalized states.
INSERT INTO pm.memory_events(
    event_id,project_id,event_type,aggregate_type,aggregate_id,
    aggregate_version,actor_user_id,payload,before_state,after_state,
    idempotency_key,correlation_id,event_hash
)
VALUES(
    :event_id,:project_id,'PROJECT_UPDATED','PROJECT',:project_id,
    :new_version,pm.require_runtime_identity(),
    jsonb_build_object(
        'operation','UPDATE',
        'expected_project_sequence',:expected_project_sequence,
        'evidence_ids','[]'::jsonb
    ),
    :before_state::jsonb,
    pm.aggregate_state(:project_id,'PROJECT',:project_id),
    :idempotency_key,
    :correlation_id,
    decode(repeat('00',32),'hex')
);

SELECT pm.complete_idempotency(
    'PROJECT_UPDATE',:idempotency_key,:project_id,:event_id,
    jsonb_build_object('project_id',:project_id,'version',:new_version)
);

COMMIT;
```

---

## F. Evidence verification transaction

در این transaction، actor از `session_user` تعیین می‌شود. هیچ actor ID از model یا runtime به تابع verifier داده نمی‌شود.

```sql
BEGIN;

SELECT *
FROM pm.verify_evidence(
    :project_id,
    :evidence_id,
    :expected_project_sequence,
    :verification_method,
    :idempotency_key,
    :correlation_id
);

COMMIT;
```

---

## G. Idempotent retry and replay

**قانون:** همان `(user_id, operation, idempotency_key)` با همان request hash باید همان response را برگرداند. همان key با hash متفاوت باید رد شود.

```sql
BEGIN;

SELECT *
FROM pm.acquire_idempotency(
    'PROJECT_UPDATE',
    :idempotency_key,
    decode(:request_sha256_hex,'hex')
);

-- acquired = false:
--   Return replay_response.
--   Do not insert another event.
--
-- acquired = true:
--   Perform the operation, insert the event, and complete the record.

SELECT pm.complete_idempotency(
    'PROJECT_UPDATE',
    :idempotency_key,
    :project_id,
    :event_id,
    jsonb_build_object('project_id',:project_id)
);

COMMIT;
```

اگر client پس از commit پاسخ را از دست بدهد، باید با همان idempotency key و همان request hash درخواست را تکرار کند. اگر transaction قبلی commit شده باشد، پاسخ ذخیره‌شده بازگردانده می‌شود؛ اگر rollback شده باشد، درخواست جدید می‌تواند مالک کلید شود.

---

# H. Security matrix

| Capability | Runtime | Verifier |
|---|---:|---:|
| Read project data | Yes, subject to application authorization | Limited read |
| Create project | Yes | No |
| Create initial owner membership | Controlled helper only | No |
| Transfer project ownership | No | No |
| Create sessions/objectives/decisions/tasks | Yes | No |
| Verify evidence | No | Yes, controlled function |
| Change evidence verification metadata | No | Yes, through verification flow |
| Insert immutable events | Application transaction | Verification flow |
| Update/delete events | No | No |
| Update/delete snapshots | No | No |
| Modify identity mapping | No | No |
| Create roles or databases | No | No |
| Create schema objects | No | No |
| Modify project watermark directly | No | No |
| Change arbitrary project memberships | Restricted | No |
| Access production DB | Prohibited | Prohibited |

### Login provisioning contract

- `pm_runtime` و `pm_verifier` هر دو `NOLOGIN` هستند.
- loginهای واقعی باید جداگانه توسط database administrator ایجاد شوند.
- login runtime باید فقط عضو `pm_runtime` باشد.
- login verifier باید فقط عضو `pm_verifier` باشد.
- loginها نباید مالک schema/table/function باشند.
- جدول `database_identities` فقط توسط administrator قابل نگهداری است.
- هویت actor از `session_user` استخراج می‌شود.
- استفاده از یک login مشترک برای کاربران مختلف، هویت مستقل end-user را اثبات نمی‌کند.

---

# I. Final static consistency audit

### Cross-part consistency

| Check | Result |
|---|---|
| `pm.verify_event_chain(uuid)` reference | Removed |
| `validate_project_owner_final()` DELETE handling | Uses `OLD` |
| Aggregate version continuity | Added full-history validation |
| Event before/after state | Added |
| `from_status` / `to_status` matching | Added |
| Expected project sequence | Required |
| Database-owned sequence | Added |
| Hash-chain | Added |
| Watermark advancement | Transactional trigger |
| Session snapshot requirement | Defined at session creation |
| Actor identity | Derived from `session_user` |
| Idempotency acquisition | Added |
| Idempotency request hash mismatch | Rejected |
| Idempotency replay | Added |
| Event/evidence UUID validation | Added |
| Duplicate evidence IDs | Rejected |
| Cross-project evidence references | Rejected through composite FK and validation |
| Owner membership invariant | Deferred |
| Task completion proof | Deferred |
| Verifier role separation | Partially defined |
| SECURITY DEFINER ownership | Explicit for selected functions |
| `search_path` | Explicit in defined functions |
| PostgreSQL execution | NOT EXECUTED |

### Remaining critical concerns

این نسخه هنوز چند مشکل مهم دارد که باید قبل از اعلام آمادگی رفع شوند:

1. **Project creation/history ordering:** triggerهای deferred و تابع `aggregate_state()` باید با ترتیب واقعی درج projection و event روی PostgreSQL آزمایش شوند.
2. **Project update version semantics:** `aggregate_state()` وضعیت نهایی را می‌خواند، اما transaction نمونه باید تضمین کند `before_state` دقیقاً state قفل‌شده قبلی باشد؛ در SQL فعلی این تضمین به backend واگذار شده است.
3. **Session creation:** trigger snapshot در لحظه commit نیازمند snapshot و watermark است، ولی ساخت snapshot و session باید یک transaction منسجم و قابل اجرا داشته باشد.
4. **Idempotency race:** تابع acquisition با `ON CONFLICT` طراحی شده، اما سناریوی رقابت واقعی و transactionهای موازی هنوز با PostgreSQL اجرا نشده است.
5. **Verifier authorization:** `session_user` mapping مرز هویت را بهتر می‌کند، اما اعتبارسنجی اینکه login verifier واقعاً به یک فرد مورداعتماد تعلق دارد، همچنان مسئولیت provisioning و کنترل credentialهاست.
6. **Projection/event pairing:** کنترل تاریخچه اضافه شده، اما mutationهای مستقیم با مجوزهای گسترده هنوز باید به API محدود شوند. در نسخه فعلی، بعضی `GRANT INSERT/UPDATE`ها گسترده‌تر از حد مطلوب‌اند.
7. **Function and trigger privileges:** لازم است migration با loginهای واقعی runtime و verifier اجرا شود تا خطاهای permission و SECURITY DEFINER مشخص شوند.
8. **Event deletion:** eventها immutable هستند، اما کنترل جامع تمام مسیرهای حذف و تغییر با roleهای واقعی هنوز نیازمند execution test است.

### Execution honesty

- PostgreSQL 16 migration execution: **NOT EXECUTED**
- Database tests: **NOT EXECUTED**
- Static consistency review: **performed, but not equivalent to PostgreSQL validation**
- GitHub and `reply.md`: **not modified**
- DEC-01 through DEC-05: **unchanged**
- ChatGPT/MCP integration: **not verified**

## Final verdict: NOT READY

این نسخه از نظر طراحی، اشکالات مشخصی را اصلاح می‌کند، اما هنوز نمی‌توانم آن را یک migration یکپارچه و قابل‌اجرا اعلام کنم. به‌خصوص ترتیب transactionها، مجوزهای واقعی و سازگاری triggerهای deferred باید در PostgreSQL 16 بررسی شوند.

**گام بعدی مناسب، یک دور مستقل SQL review و سپس اجرای migration روی PostgreSQL محلیِ disposable است؛ پیش از آن نباید سراغ نوشتن test suite رفت.**
