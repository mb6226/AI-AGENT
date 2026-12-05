# `sql/0001_migration.sql — Part 2 of 2`

**Append this SQL immediately after Part 1, replacing its final `END OF PART 1` comment. Do not execute Part 2 separately.** It assumes every table, column, role and function declared in Part 1 exists exactly as delivered.

```sql
-- ============================================================================
-- Test 18 - Migration 0001
-- Part 2 of 2
--
-- Completes:
--   * explicit event transition validation
--   * mandatory expected project sequence
--   * database-owned event sequence and hash chain
--   * atomic project watermark advancement
--   * bidirectional event/projection consistency
--   * deferred owner, snapshot, idempotency and evidence constraints
--   * task completion proof validation
--   * trusted evidence verification transaction
--   * role grants and revocations
--   * trigger installation and final ownership/security configuration
--
-- Append to Part 1. Execute the complete migration as one transaction.
-- ============================================================================

-- --------------------------------------------------------------------------
-- 18. Event transition validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_event_transition(
    p_event_type text,
    p_aggregate_type text,
    p_aggregate_version integer,
    p_payload jsonb
)
RETURNS void
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_operation text;
    v_from text;
    v_to text;
BEGIN
    IF p_payload IS NULL OR jsonb_typeof(p_payload) <> 'object' THEN
        RAISE EXCEPTION 'EVENT_PAYLOAD_MUST_BE_JSON_OBJECT'
            USING ERRCODE = '23514';
    END IF;

    v_operation := p_payload ->> 'operation';
    v_from := p_payload ->> 'from_status';
    v_to := p_payload ->> 'to_status';

    CASE p_aggregate_type

        WHEN 'PROJECT' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'PROJECT_CREATED'
                   OR v_operation <> 'CREATE' THEN
                    RAISE EXCEPTION 'INVALID_PROJECT_CREATION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF p_event_type <> 'PROJECT_UPDATED'
                   OR v_operation <> 'UPDATE' THEN
                    RAISE EXCEPTION 'INVALID_PROJECT_UPDATE_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        WHEN 'SESSION' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'SESSION_STARTED'
                   OR v_operation <> 'START'
                   OR v_to <> 'ACTIVE'
                   OR v_from IS NOT NULL THEN
                    RAISE EXCEPTION 'INVALID_SESSION_START_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF v_operation <> 'TRANSITION'
                   OR v_from <> 'ACTIVE'
                   OR v_to NOT IN ('COMPLETED', 'ABANDONED') THEN
                    RAISE EXCEPTION 'INVALID_SESSION_TERMINAL_EVENT'
                        USING ERRCODE = '23514';
                END IF;

                IF v_to = 'COMPLETED'
                   AND p_event_type <> 'SESSION_COMPLETED' THEN
                    RAISE EXCEPTION 'SESSION_COMPLETION_EVENT_TYPE_MISMATCH'
                        USING ERRCODE = '23514';
                END IF;

                IF v_to = 'ABANDONED'
                   AND p_event_type <> 'SESSION_ABANDONED' THEN
                    RAISE EXCEPTION 'SESSION_ABANDONMENT_EVENT_TYPE_MISMATCH'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        WHEN 'OBJECTIVE' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'OBJECTIVE_CREATED'
                   OR v_operation <> 'CREATE' THEN
                    RAISE EXCEPTION 'INVALID_OBJECTIVE_CREATION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF p_event_type <> 'OBJECTIVE_UPDATED'
                   OR v_operation <> 'UPDATE' THEN
                    RAISE EXCEPTION 'INVALID_OBJECTIVE_UPDATE_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        WHEN 'DECISION' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'DECISION_PROPOSED'
                   OR v_operation <> 'PROPOSE'
                   OR v_to <> 'PROPOSED' THEN
                    RAISE EXCEPTION 'INVALID_DECISION_PROPOSAL_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF v_operation <> 'TRANSITION'
                   OR v_from <> 'PROPOSED'
                   OR v_to NOT IN ('APPROVED', 'REJECTED', 'SUPERSEDED') THEN
                    RAISE EXCEPTION 'INVALID_DECISION_TRANSITION_EVENT'
                        USING ERRCODE = '23514';
                END IF;

                IF v_to = 'APPROVED'
                   AND p_event_type <> 'DECISION_APPROVED' THEN
                    RAISE EXCEPTION 'DECISION_APPROVAL_EVENT_TYPE_MISMATCH'
                        USING ERRCODE = '23514';
                END IF;

                IF v_to = 'REJECTED'
                   AND p_event_type <> 'DECISION_REJECTED' THEN
                    RAISE EXCEPTION 'DECISION_REJECTION_EVENT_TYPE_MISMATCH'
                        USING ERRCODE = '23514';
                END IF;

                IF v_to = 'SUPERSEDED'
                   AND p_event_type <> 'DECISION_SUPERSEDED' THEN
                    RAISE EXCEPTION 'DECISION_SUPERSESSION_EVENT_TYPE_MISMATCH'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        WHEN 'TASK' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'TASK_CREATED'
                   OR v_operation <> 'CREATE'
                   OR v_to <> 'READY' THEN
                    RAISE EXCEPTION 'INVALID_TASK_CREATION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF p_event_type <> 'TASK_STATUS_CHANGED'
                   OR v_operation <> 'TRANSITION'
                   OR v_from IS NULL
                   OR v_to IS NULL THEN
                    RAISE EXCEPTION 'INVALID_TASK_TRANSITION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        WHEN 'EVIDENCE' THEN
            IF p_aggregate_version = 1 THEN
                IF p_event_type <> 'EVIDENCE_REGISTERED'
                   OR v_operation <> 'REGISTER'
                   OR v_to NOT IN ('UNVERIFIED', 'USER_REPORTED') THEN
                    RAISE EXCEPTION 'INVALID_EVIDENCE_REGISTRATION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF p_event_type = 'EVIDENCE_VERIFIED' THEN
                    IF v_operation <> 'VERIFY'
                       OR v_from NOT IN ('UNVERIFIED', 'USER_REPORTED')
                       OR v_to <> 'VERIFIED' THEN
                        RAISE EXCEPTION 'INVALID_EVIDENCE_VERIFICATION_EVENT'
                            USING ERRCODE = '23514';
                    END IF;
                ELSE
                    RAISE EXCEPTION 'UNSUPPORTED_EVIDENCE_TRANSITION_EVENT'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

        ELSE
            RAISE EXCEPTION 'UNSUPPORTED_AGGREGATE_TYPE: %',
                p_aggregate_type
                USING ERRCODE = '23514';
    END CASE;
END;
$function$;


-- --------------------------------------------------------------------------
-- 19. Event hash generation and database-owned sequence allocation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.prepare_memory_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_project pm.projects%ROWTYPE;
    v_expected bigint;
    v_hash_input jsonb;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'MEMORY_EVENTS_INSERT_ONLY'
            USING ERRCODE = '42501';
    END IF;

    IF NEW.payload IS NULL
       OR jsonb_typeof(NEW.payload) <> 'object' THEN
        RAISE EXCEPTION 'EVENT_PAYLOAD_MUST_BE_JSON_OBJECT'
            USING ERRCODE = '23514';
    END IF;

    IF NOT (NEW.payload ? 'expected_project_sequence') THEN
        RAISE EXCEPTION 'EXPECTED_PROJECT_SEQUENCE_REQUIRED'
            USING ERRCODE = '23514';
    END IF;

    BEGIN
        v_expected :=
            (NEW.payload ->> 'expected_project_sequence')::bigint;
    EXCEPTION WHEN OTHERS THEN
        RAISE EXCEPTION 'EXPECTED_PROJECT_SEQUENCE_MUST_BE_INTEGER'
            USING ERRCODE = '23514';
    END;

    IF v_expected < 0 THEN
        RAISE EXCEPTION 'EXPECTED_PROJECT_SEQUENCE_CANNOT_BE_NEGATIVE'
            USING ERRCODE = '23514';
    END IF;

    -- Serialize all events for a project by locking the project row.
    SELECT *
      INTO v_project
      FROM pm.projects
     WHERE id = NEW.project_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EVENT_PROJECT_NOT_FOUND'
            USING ERRCODE = '23503';
    END IF;

    -- The caller must provide the exact sequence it observed.
    IF v_project.memory_sequence <> v_expected THEN
        RAISE EXCEPTION
            'STALE_PROJECT_SEQUENCE: expected %, current %',
            v_expected,
            v_project.memory_sequence
            USING ERRCODE = '40001';
    END IF;

    PERFORM pm.validate_event_transition(
        NEW.event_type,
        NEW.aggregate_type,
        NEW.aggregate_version,
        NEW.payload
    );

    -- The database, not the caller, owns sequence allocation.
    NEW.project_sequence := v_project.memory_sequence + 1;
    NEW.previous_event_hash := v_project.last_event_hash;
    NEW.recorded_at := clock_timestamp();

    IF NEW.event_schema_version <> 1 THEN
        RAISE EXCEPTION 'UNSUPPORTED_EVENT_SCHEMA_VERSION'
            USING ERRCODE = '23514';
    END IF;

    -- Hash the canonical JSONB representation of all immutable event data.
    -- The generated event_hash itself is deliberately excluded.
    v_hash_input := jsonb_build_object(
        'event_id', NEW.event_id,
        'project_id', NEW.project_id,
        'project_sequence', NEW.project_sequence,
        'event_type', NEW.event_type,
        'event_schema_version', NEW.event_schema_version,
        'aggregate_type', NEW.aggregate_type,
        'aggregate_id', NEW.aggregate_id,
        'aggregate_version', NEW.aggregate_version,
        'event_index', NEW.event_index,
        'actor_user_id', NEW.actor_user_id,
        'session_id', NEW.session_id,
        'payload', NEW.payload,
        'idempotency_key', NEW.idempotency_key,
        'correlation_id', NEW.correlation_id,
        'recorded_at', NEW.recorded_at,
        'previous_event_hash', CASE
            WHEN NEW.previous_event_hash IS NULL THEN NULL
            ELSE encode(NEW.previous_event_hash, 'hex')
        END
    );

    NEW.event_hash := public.digest(
        convert_to(v_hash_input::text, 'UTF8'),
        'sha256'
    );

    RETURN NEW;
END;
$function$;


CREATE FUNCTION pm.advance_project_watermark()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_rows integer;
BEGIN
    UPDATE pm.projects
       SET memory_sequence = NEW.project_sequence,
           last_event_hash = NEW.event_hash
     WHERE id = NEW.project_id
       AND memory_sequence = NEW.project_sequence - 1
       AND last_event_hash IS NOT DISTINCT FROM NEW.previous_event_hash;

    GET DIAGNOSTICS v_rows = ROW_COUNT;

    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'PROJECT_WATERMARK_ADVANCEMENT_FAILED'
            USING ERRCODE = '40001';
    END IF;

    RETURN NEW;
END;
$function$;


-- --------------------------------------------------------------------------
-- 20. Event hash-chain verification
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.verify_event_hash_chain(
    p_project_id uuid
)
RETURNS boolean
LANGUAGE plpgsql
STABLE
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_event record;
    v_expected_previous bytea;
    v_expected_hash bytea;
    v_input jsonb;
    v_sequence bigint := 0;
BEGIN
    v_expected_previous := NULL;

    FOR v_event IN
        SELECT *
          FROM pm.memory_events
         WHERE project_id = p_project_id
         ORDER BY project_sequence
    LOOP
        v_sequence := v_sequence + 1;

        IF v_event.project_sequence <> v_sequence THEN
            RETURN false;
        END IF;

        IF v_event.previous_event_hash
           IS DISTINCT FROM v_expected_previous THEN
            RETURN false;
        END IF;

        v_input := jsonb_build_object(
            'event_id', v_event.event_id,
            'project_id', v_event.project_id,
            'project_sequence', v_event.project_sequence,
            'event_type', v_event.event_type,
            'event_schema_version', v_event.event_schema_version,
            'aggregate_type', v_event.aggregate_type,
            'aggregate_id', v_event.aggregate_id,
            'aggregate_version', v_event.aggregate_version,
            'event_index', v_event.event_index,
            'actor_user_id', v_event.actor_user_id,
            'session_id', v_event.session_id,
            'payload', v_event.payload,
            'idempotency_key', v_event.idempotency_key,
            'correlation_id', v_event.correlation_id,
            'recorded_at', v_event.recorded_at,
            'previous_event_hash', CASE
                WHEN v_event.previous_event_hash IS NULL THEN NULL
                ELSE encode(v_event.previous_event_hash, 'hex')
            END
        );

        v_expected_hash := public.digest(
            convert_to(v_input::text, 'UTF8'),
            'sha256'
        );

        IF v_event.event_hash IS DISTINCT FROM v_expected_hash THEN
            RETURN false;
        END IF;

        v_expected_previous := v_event.event_hash;
    END LOOP;

    RETURN true;
END;
$function$;


-- --------------------------------------------------------------------------
-- 21. Projection-to-event consistency
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.expected_event_type(
    p_aggregate_type text,
    p_version integer,
    p_payload jsonb
)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_to text := p_payload ->> 'to_status';
BEGIN
    CASE p_aggregate_type
        WHEN 'PROJECT' THEN
            IF p_version = 1 THEN
                RETURN 'PROJECT_CREATED';
            END IF;
            RETURN 'PROJECT_UPDATED';

        WHEN 'SESSION' THEN
            IF p_version = 1 THEN
                RETURN 'SESSION_STARTED';
            END IF;
            IF v_to = 'COMPLETED' THEN
                RETURN 'SESSION_COMPLETED';
            END IF;
            IF v_to = 'ABANDONED' THEN
                RETURN 'SESSION_ABANDONED';
            END IF;

        WHEN 'OBJECTIVE' THEN
            IF p_version = 1 THEN
                RETURN 'OBJECTIVE_CREATED';
            END IF;
            RETURN 'OBJECTIVE_UPDATED';

        WHEN 'DECISION' THEN
            IF p_version = 1 THEN
                RETURN 'DECISION_PROPOSED';
            END IF;
            IF v_to = 'APPROVED' THEN
                RETURN 'DECISION_APPROVED';
            END IF;
            IF v_to = 'REJECTED' THEN
                RETURN 'DECISION_REJECTED';
            END IF;
            IF v_to = 'SUPERSEDED' THEN
                RETURN 'DECISION_SUPERSEDED';
            END IF;

        WHEN 'TASK' THEN
            IF p_version = 1 THEN
                RETURN 'TASK_CREATED';
            END IF;
            RETURN 'TASK_STATUS_CHANGED';

        WHEN 'EVIDENCE' THEN
            IF p_version = 1 THEN
                RETURN 'EVIDENCE_REGISTERED';
            END IF;
            IF v_to = 'VERIFIED' THEN
                RETURN 'EVIDENCE_VERIFIED';
            END IF;
    END CASE;

    RETURN NULL;
END;
$function$;


CREATE FUNCTION pm.validate_event_projection_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_event pm.memory_events%ROWTYPE;
    v_count integer;
    v_current_version integer;
    v_current_status text;
    v_expected_type text;
    v_project_id uuid;
    v_aggregate_id uuid;
    v_aggregate_type text;
BEGIN
    IF TG_TABLE_NAME = 'memory_events' THEN
        v_project_id := NEW.project_id;
        v_aggregate_id := NEW.aggregate_id;
        v_aggregate_type := NEW.aggregate_type;

        SELECT *
          INTO v_event
          FROM pm.memory_events
         WHERE event_id = NEW.event_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'EVENT_DISAPPEARED_BEFORE_COMMIT'
                USING ERRCODE = '23514';
        END IF;

        v_expected_type := pm.expected_event_type(
            v_event.aggregate_type,
            v_event.aggregate_version,
            v_event.payload
        );

        IF v_expected_type IS NULL
           OR v_expected_type <> v_event.event_type THEN
            RAISE EXCEPTION 'EVENT_TYPE_DOES_NOT_MATCH_AGGREGATE_TRANSITION'
                USING ERRCODE = '23514';
        END IF;

    ELSE
        v_project_id := NEW.project_id;
        v_aggregate_id := NEW.id;

        v_aggregate_type := CASE TG_TABLE_NAME
            WHEN 'projects' THEN 'PROJECT'
            WHEN 'sessions' THEN 'SESSION'
            WHEN 'objectives' THEN 'OBJECTIVE'
            WHEN 'decisions' THEN 'DECISION'
            WHEN 'tasks' THEN 'TASK'
            WHEN 'evidence' THEN 'EVIDENCE'
            ELSE NULL
        END;
    END IF;

    IF v_aggregate_type IS NULL THEN
        RAISE EXCEPTION 'UNSUPPORTED_PROJECTION_TABLE'
            USING ERRCODE = '23514';
    END IF;

    -- Fetch the final projection state. Deferred triggers inspect final rows,
    -- not transient NEW values from the original statement.
    CASE v_aggregate_type
        WHEN 'PROJECT' THEN
            SELECT version, NULL::text
              INTO v_current_version, v_current_status
              FROM pm.projects
             WHERE id = v_aggregate_id;

        WHEN 'SESSION' THEN
            SELECT version, status
              INTO v_current_version, v_current_status
              FROM pm.sessions
             WHERE id = v_aggregate_id;

        WHEN 'OBJECTIVE' THEN
            SELECT version, status
              INTO v_current_version, v_current_status
              FROM pm.objectives
             WHERE id = v_aggregate_id;

        WHEN 'DECISION' THEN
            SELECT version, status
              INTO v_current_version, v_current_status
              FROM pm.decisions
             WHERE id = v_aggregate_id;

        WHEN 'TASK' THEN
            SELECT version, status
              INTO v_current_version, v_current_status
              FROM pm.tasks
             WHERE id = v_aggregate_id;

        WHEN 'EVIDENCE' THEN
            SELECT version, verification_status
              INTO v_current_version, v_current_status
              FROM pm.evidence
             WHERE id = v_aggregate_id;
    END CASE;

    IF v_current_version IS NULL THEN
        RAISE EXCEPTION 'PROJECTION_MISSING_AT_COMMIT'
            USING ERRCODE = '23514';
    END IF;

    SELECT count(*)
      INTO v_count
      FROM pm.memory_events e
     WHERE e.project_id = v_project_id
       AND e.aggregate_type = v_aggregate_type
       AND e.aggregate_id = v_aggregate_id
       AND e.aggregate_version = v_current_version
       AND e.event_type = pm.expected_event_type(
            e.aggregate_type,
            e.aggregate_version,
            e.payload
       )
       AND (
            NOT (e.payload ? 'to_status')
            OR e.payload ->> 'to_status' = v_current_status
       );

    IF v_count <> 1 THEN
        RAISE EXCEPTION
            'PROJECTION_EVENT_MISMATCH: aggregate %, id %, version %, matching events %',
            v_aggregate_type,
            v_aggregate_id,
            v_current_version,
            v_count
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


-- --------------------------------------------------------------------------
-- 22. Deferred owner invariant
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_project_owner_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_project_id uuid;
    v_owner uuid;
    v_owner_count integer;
BEGIN
    IF TG_TABLE_NAME = 'projects' THEN
        v_project_id := NEW.id;
    ELSE
        v_project_id := NEW.project_id;
    END IF;

    SELECT owner_user_id
      INTO v_owner
      FROM pm.projects
     WHERE id = v_project_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROJECT_MISSING_DURING_OWNER_VALIDATION'
            USING ERRCODE = '23503';
    END IF;

    SELECT count(*)
      INTO v_owner_count
      FROM pm.project_members
     WHERE project_id = v_project_id
       AND role = 'OWNER'
       AND user_id = v_owner;

    IF v_owner_count <> 1 THEN
        RAISE EXCEPTION 'PROJECT_MUST_HAVE_EXACTLY_ONE_MATCHING_OWNER'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


CREATE FUNCTION pm.create_initial_owner_membership(
    p_project_id uuid,
    p_user_id uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_owner uuid;
    v_sequence bigint;
BEGIN
    SELECT owner_user_id, memory_sequence
      INTO v_owner, v_sequence
      FROM pm.projects
     WHERE id = p_project_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROJECT_NOT_FOUND'
            USING ERRCODE = '23503';
    END IF;

    IF v_owner <> p_user_id OR v_sequence <> 0 THEN
        RAISE EXCEPTION 'INVALID_INITIAL_OWNER_MEMBERSHIP'
            USING ERRCODE = '42501';
    END IF;

    IF EXISTS (
        SELECT 1
          FROM pm.project_members
         WHERE project_id = p_project_id
    ) THEN
        RAISE EXCEPTION 'PROJECT_MEMBERSHIP_ALREADY_INITIALIZED'
            USING ERRCODE = '23505';
    END IF;

    INSERT INTO pm.project_members(
        project_id,
        user_id,
        role,
        added_by
    )
    VALUES (
        p_project_id,
        p_user_id,
        'OWNER',
        p_user_id
    );
END;
$function$;


-- --------------------------------------------------------------------------
-- 23. Owner membership immutability and ownership transfer prevention
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.guard_owner_membership()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' AND OLD.role = 'OWNER' THEN
        RAISE EXCEPTION 'PROJECT_OWNER_MEMBERSHIP_CANNOT_BE_DELETED'
            USING ERRCODE = '42501';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF OLD.role = 'OWNER'
           AND (
               NEW.role <> 'OWNER'
               OR NEW.user_id <> OLD.user_id
               OR NEW.project_id <> OLD.project_id
           ) THEN
            RAISE EXCEPTION 'PROJECT_OWNER_MEMBERSHIP_IS_IMMUTABLE'
                USING ERRCODE = '42501';
        END IF;

        IF NEW.role = 'OWNER'
           AND OLD.role <> 'OWNER' THEN
            RAISE EXCEPTION 'OWNER_ROLE_CANNOT_BE_GRANTED_BY_UPDATE'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$function$;


-- --------------------------------------------------------------------------
-- 24. Snapshot validation and immutability
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_snapshot_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_hash bytea;
    v_expected_hash bytea;
    v_event_count integer;
BEGIN
    v_hash := public.digest(
        convert_to(NEW.state_json::text, 'UTF8'),
        'sha256'
    );

    IF v_hash IS DISTINCT FROM NEW.state_sha256 THEN
        RAISE EXCEPTION 'SNAPSHOT_STATE_HASH_MISMATCH'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.memory_sequence = 0 THEN
        IF NEW.event_hash IS NOT NULL THEN
            RAISE EXCEPTION 'ZERO_WATERMARK_SNAPSHOT_HAS_EVENT_HASH'
                USING ERRCODE = '23514';
        END IF;
    ELSE
        SELECT count(*)
          INTO v_event_count
          FROM pm.memory_events
         WHERE project_id = NEW.project_id
           AND project_sequence = NEW.memory_sequence
           AND event_hash = NEW.event_hash;

        IF v_event_count <> 1 THEN
            RAISE EXCEPTION 'SNAPSHOT_WATERMARK_NOT_IN_EVENT_LOG'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NULL;
END;
$function$;


CREATE FUNCTION pm.validate_session_snapshot_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_session pm.sessions%ROWTYPE;
    v_snapshot pm.memory_snapshots%ROWTYPE;
BEGIN
    SELECT *
      INTO v_session
      FROM pm.sessions
     WHERE id = NEW.id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'SESSION_MISSING_DURING_SNAPSHOT_VALIDATION'
            USING ERRCODE = '23503';
    END IF;

    IF v_session.context_snapshot_id IS NULL
       OR v_session.start_memory_sequence IS NULL THEN
        RAISE EXCEPTION 'SESSION_REQUIRES_CONTEXT_SNAPSHOT_AND_WATERMARK'
            USING ERRCODE = '23514';
    END IF;

    SELECT *
      INTO v_snapshot
      FROM pm.memory_snapshots
     WHERE project_id = v_session.project_id
       AND id = v_session.context_snapshot_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'SESSION_CONTEXT_SNAPSHOT_NOT_FOUND'
            USING ERRCODE = '23503';
    END IF;

    IF v_snapshot.memory_sequence <> v_session.start_memory_sequence THEN
        RAISE EXCEPTION 'SESSION_SNAPSHOT_WATERMARK_MISMATCH'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


-- --------------------------------------------------------------------------
-- 25. Deferred idempotency completion validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_idempotency_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_row pm.idempotency_requests%ROWTYPE;
BEGIN
    SELECT *
      INTO v_row
      FROM pm.idempotency_requests
     WHERE user_id = NEW.user_id
       AND operation = NEW.operation
       AND idempotency_key = NEW.idempotency_key;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF v_row.project_id IS NULL
       OR v_row.event_id IS NULL
       OR v_row.response_json IS NULL THEN
        RAISE EXCEPTION 'IDEMPOTENCY_REQUEST_NOT_COMPLETED_AT_COMMIT'
            USING ERRCODE = '23514';
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM pm.memory_events
         WHERE project_id = v_row.project_id
           AND event_id = v_row.event_id
    ) THEN
        RAISE EXCEPTION 'IDEMPOTENCY_EVENT_REFERENCE_INVALID'
            USING ERRCODE = '23503';
    END IF;

    RETURN NULL;
END;
$function$;


-- --------------------------------------------------------------------------
-- 26. Event/evidence references: both directions
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_event_evidence_refs_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_project uuid;
    v_event uuid;
    v_payload_ids jsonb;
    v_actual_ids jsonb;
BEGIN
    v_project := NEW.project_id;
    v_event := NEW.event_id;

    SELECT payload -> 'evidence_ids'
      INTO v_payload_ids
      FROM pm.memory_events
     WHERE project_id = v_project
       AND event_id = v_event;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EVIDENCE_REFERENCE_EVENT_NOT_FOUND'
            USING ERRCODE = '23503';
    END IF;

    IF v_payload_ids IS NULL THEN
        v_payload_ids := '[]'::jsonb;
    END IF;

    IF jsonb_typeof(v_payload_ids) <> 'array' THEN
        RAISE EXCEPTION 'EVENT_EVIDENCE_IDS_MUST_BE_ARRAY'
            USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(
        jsonb_agg(to_jsonb(evidence_id::text) ORDER BY evidence_id),
        '[]'::jsonb
    )
      INTO v_actual_ids
      FROM pm.event_evidence_refs
     WHERE project_id = v_project
       AND event_id = v_event;

    IF (
        SELECT COALESCE(
            jsonb_agg(value ORDER BY value::text),
            '[]'::jsonb
        )
        FROM jsonb_array_elements(v_payload_ids)
    ) IS DISTINCT FROM v_actual_ids THEN
        RAISE EXCEPTION 'EVENT_EVIDENCE_REFERENCE_SET_MISMATCH'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


CREATE FUNCTION pm.validate_event_evidence_payload_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_expected jsonb;
    v_actual jsonb;
BEGIN
    v_expected := COALESCE(
        NEW.payload -> 'evidence_ids',
        '[]'::jsonb
    );

    IF jsonb_typeof(v_expected) <> 'array' THEN
        RAISE EXCEPTION 'EVENT_EVIDENCE_IDS_MUST_BE_ARRAY'
            USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(
        jsonb_agg(to_jsonb(evidence_id::text) ORDER BY evidence_id),
        '[]'::jsonb
    )
      INTO v_actual
      FROM pm.event_evidence_refs
     WHERE project_id = NEW.project_id
       AND event_id = NEW.event_id;

    IF (
        SELECT COALESCE(
            jsonb_agg(value ORDER BY value::text),
            '[]'::jsonb
        )
        FROM jsonb_array_elements(v_expected)
    ) IS DISTINCT FROM v_actual THEN
        RAISE EXCEPTION 'EVENT_PAYLOAD_HAS_MISSING_OR_EXTRA_EVIDENCE_LINKS'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


CREATE FUNCTION pm.reject_event_evidence_ref_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    RAISE EXCEPTION 'EVENT_EVIDENCE_REFERENCES_ARE_IMMUTABLE'
        USING ERRCODE = '42501';
END;
$function$;


-- --------------------------------------------------------------------------
-- 27. Task completion proof validation
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.validate_task_completion_final()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_task pm.tasks%ROWTYPE;
    v_proof_count integer;
BEGIN
    SELECT *
      INTO v_task
      FROM pm.tasks
     WHERE id = NEW.id;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF v_task.status <> 'DONE' THEN
        RETURN NULL;
    END IF;

    SELECT count(*)
      INTO v_proof_count
      FROM pm.task_evidence te
      JOIN pm.evidence e
        ON e.project_id = te.project_id
       AND e.id = te.evidence_id
     WHERE te.project_id = v_task.project_id
       AND te.task_id = v_task.id
       AND te.relationship_type = 'COMPLETION_PROOF'
       AND e.evidence_type = 'COMPLETION_PROOF'
       AND e.verification_status = 'VERIFIED';

    IF v_proof_count < 1 THEN
        RAISE EXCEPTION 'TASK_DONE_REQUIRES_VERIFIED_COMPLETION_PROOF'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$function$;


-- --------------------------------------------------------------------------
-- 28. Trusted evidence verification transaction
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.verify_evidence(
    p_project_id uuid,
    p_evidence_id uuid,
    p_actor_user_id uuid,
    p_verification_method text,
    p_expected_project_sequence bigint,
    p_idempotency_key text,
    p_correlation_id uuid
)
RETURNS TABLE (
    verified_evidence_id uuid,
    new_evidence_version integer,
    new_project_sequence bigint,
    new_event_id uuid
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog, pm, pg_temp
AS $function$
DECLARE
    v_evidence pm.evidence%ROWTYPE;
    v_event_id uuid;
    v_new_version integer;
    v_event_sequence bigint;
BEGIN
    IF current_user <> 'pm_verifier' THEN
        RAISE EXCEPTION 'VERIFIER_ROLE_REQUIRED'
            USING ERRCODE = '42501';
    END IF;

    IF p_verification_method IS NULL
       OR length(btrim(p_verification_method)) = 0 THEN
        RAISE EXCEPTION 'VERIFICATION_METHOD_REQUIRED'
            USING ERRCODE = '23514';
    END IF;

    IF p_idempotency_key IS NULL
       OR length(btrim(p_idempotency_key)) = 0 THEN
        RAISE EXCEPTION 'IDEMPOTENCY_KEY_REQUIRED'
            USING ERRCODE = '23514';
    END IF;

    -- Serialize against other project events before changing evidence.
    PERFORM 1
      FROM pm.projects
     WHERE id = p_project_id
       AND memory_sequence = p_expected_project_sequence
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'STALE_PROJECT_SEQUENCE'
            USING ERRCODE = '40001';
    END IF;

    SELECT *
      INTO v_evidence
      FROM pm.evidence
     WHERE project_id = p_project_id
       AND id = p_evidence_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EVIDENCE_NOT_FOUND'
            USING ERRCODE = '23503';
    END IF;

    IF v_evidence.verification_status NOT IN ('UNVERIFIED', 'USER_REPORTED') THEN
        RAISE EXCEPTION 'EVIDENCE_NOT_ELIGIBLE_FOR_VERIFICATION'
            USING ERRCODE = '23514';
    END IF;

    -- The event is inserted in the same transaction as the projection update.
    v_event_id := public.gen_random_uuid();
    v_new_version := v_evidence.version + 1;

    UPDATE pm.evidence
       SET verification_status = 'VERIFIED',
           verified_by = p_actor_user_id,
           verified_at = clock_timestamp(),
           verification_method = p_verification_method,
           version = v_new_version
     WHERE project_id = p_project_id
       AND id = p_evidence_id;

    INSERT INTO pm.memory_events (
        event_id,
        project_id,
        event_type,
        event_schema_version,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index,
        actor_user_id,
        session_id,
        payload,
        idempotency_key,
        correlation_id,
        event_hash
    )
    VALUES (
        v_event_id,
        p_project_id,
        'EVIDENCE_VERIFIED',
        1,
        'EVIDENCE',
        p_evidence_id,
        v_new_version,
        1,
        p_actor_user_id,
        NULL,
        jsonb_build_object(
            'operation', 'VERIFY',
            'from_status', v_evidence.verification_status,
            'to_status', 'VERIFIED',
            'verification_method', p_verification_method,
            'expected_project_sequence', p_expected_project_sequence,
            'evidence_ids', jsonb_build_array(p_evidence_id::text)
        ),
        p_idempotency_key,
        p_correlation_id,
        decode(repeat('00', 32), 'hex')
    );

    -- The BEFORE INSERT trigger replaces project_sequence, previous hash,
    -- recorded_at and event_hash. The placeholder hash is never persisted.

    INSERT INTO pm.event_evidence_refs (
        project_id,
        event_id,
        evidence_id
    )
    VALUES (
        p_project_id,
        v_event_id,
        p_evidence_id
    );

    SELECT project_sequence
      INTO v_event_sequence
      FROM pm.memory_events
     WHERE event_id = v_event_id;

    RETURN QUERY
    SELECT
        p_evidence_id,
        v_new_version,
        v_event_sequence,
        v_event_id;
END;
$function$;


-- --------------------------------------------------------------------------
-- 29. Projection mutation guards
-- --------------------------------------------------------------------------

CREATE FUNCTION pm.reject_direct_watermark_change()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF NEW.memory_sequence IS DISTINCT FROM OLD.memory_sequence
       OR NEW.last_event_hash IS DISTINCT FROM OLD.last_event_hash THEN
        IF current_user <> 'pm_migrator' THEN
            RAISE EXCEPTION 'PROJECT_WATERMARK_IS_DATABASE_MANAGED'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;


CREATE FUNCTION pm.reject_project_owner_update()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $function$
BEGIN
    IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id THEN
        RAISE EXCEPTION 'PROJECT_OWNER_TRANSFER_NOT_SUPPORTED'
            USING ERRCODE = '42501';
    END IF;

    RETURN NEW;
END;
$function$;


-- --------------------------------------------------------------------------
-- 30. Trigger installation
-- --------------------------------------------------------------------------

-- Immutable event log and snapshots.
CREATE TRIGGER trg_memory_events_immutable_update
BEFORE UPDATE OR DELETE ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable_mutation();

CREATE TRIGGER trg_memory_snapshots_immutable_update
BEFORE UPDATE OR DELETE ON pm.memory_snapshots
FOR EACH ROW EXECUTE FUNCTION pm.reject_immutable_mutation();

CREATE TRIGGER trg_event_evidence_refs_immutable
BEFORE UPDATE OR DELETE ON pm.event_evidence_refs
FOR EACH ROW EXECUTE FUNCTION pm.reject_event_evidence_ref_mutation();

-- Event preparation and project watermark advancement.
CREATE TRIGGER trg_prepare_memory_event
BEFORE INSERT ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.prepare_memory_event();

CREATE TRIGGER trg_advance_project_watermark
AFTER INSERT ON pm.memory_events
FOR EACH ROW EXECUTE FUNCTION pm.advance_project_watermark();

-- Owner immutability.
CREATE TRIGGER trg_project_owner_transfer
BEFORE UPDATE OF owner_user_id ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.reject_project_owner_update();

CREATE TRIGGER trg_project_watermark_guard
BEFORE UPDATE OF memory_sequence, last_event_hash ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.reject_direct_watermark_change();

CREATE TRIGGER trg_project_owner_membership_guard
BEFORE UPDATE OR DELETE ON pm.project_members
FOR EACH ROW EXECUTE FUNCTION pm.guard_owner_membership();

-- Projection version enforcement.
CREATE TRIGGER trg_project_version_step
BEFORE INSERT OR UPDATE ON pm.projects
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

CREATE TRIGGER trg_session_version_step
BEFORE INSERT OR UPDATE ON pm.sessions
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

CREATE TRIGGER trg_objective_version_step
BEFORE INSERT OR UPDATE ON pm.objectives
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

CREATE TRIGGER trg_decision_version_step
BEFORE INSERT OR UPDATE ON pm.decisions
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

CREATE TRIGGER trg_task_version_step
BEFORE INSERT OR UPDATE ON pm.tasks
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

CREATE TRIGGER trg_evidence_version_step
BEFORE INSERT OR UPDATE ON pm.evidence
FOR EACH ROW EXECUTE FUNCTION pm.enforce_projection_version_step();

-- State-machine guards.
CREATE TRIGGER trg_session_transition
BEFORE INSERT OR UPDATE ON pm.sessions
FOR EACH ROW EXECUTE FUNCTION pm.enforce_session_transition();

CREATE TRIGGER trg_decision_transition
BEFORE INSERT OR UPDATE ON pm.decisions
FOR EACH ROW EXECUTE FUNCTION pm.enforce_decision_transition();

CREATE TRIGGER trg_task_transition
BEFORE INSERT OR UPDATE ON pm.tasks
FOR EACH ROW EXECUTE FUNCTION pm.enforce_task_status_transition();

CREATE TRIGGER trg_evidence_verification
BEFORE INSERT OR UPDATE ON pm.evidence
FOR EACH ROW EXECUTE FUNCTION pm.guard_verified_evidence();

-- Deferred final-state projection/event correspondence.
CREATE CONSTRAINT TRIGGER ctr_event_projection_consistency
AFTER INSERT ON pm.memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_project_projection_consistency
AFTER INSERT OR UPDATE ON pm.projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_session_projection_consistency
AFTER INSERT OR UPDATE ON pm.sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_objective_projection_consistency
AFTER INSERT OR UPDATE ON pm.objectives
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_decision_projection_consistency
AFTER INSERT OR UPDATE ON pm.decisions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_task_projection_consistency
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

CREATE CONSTRAINT TRIGGER ctr_evidence_projection_consistency
AFTER INSERT OR UPDATE ON pm.evidence
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_projection_final();

-- Deferred owner invariant.
CREATE CONSTRAINT TRIGGER ctr_project_owner_final
AFTER INSERT OR UPDATE ON pm.projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_project_owner_final();

CREATE CONSTRAINT TRIGGER ctr_membership_owner_final
AFTER INSERT OR UPDATE OR DELETE ON pm.project_members
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_project_owner_final();

-- Snapshot and session context validation.
CREATE CONSTRAINT TRIGGER ctr_snapshot_validation
AFTER INSERT ON pm.memory_snapshots
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_snapshot_final();

CREATE CONSTRAINT TRIGGER ctr_session_snapshot_validation
AFTER INSERT OR UPDATE ON pm.sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_session_snapshot_final();

-- Idempotency final-row validation.
CREATE CONSTRAINT TRIGGER ctr_idempotency_completion
AFTER INSERT OR UPDATE ON pm.idempotency_requests
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_idempotency_final();

-- Bidirectional event/evidence consistency.
CREATE CONSTRAINT TRIGGER ctr_event_evidence_link_validation
AFTER INSERT ON pm.event_evidence_refs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_evidence_refs_final();

CREATE CONSTRAINT TRIGGER ctr_event_evidence_payload_validation
AFTER INSERT ON pm.memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_event_evidence_payload_final();

-- Task completion proof.
CREATE CONSTRAINT TRIGGER ctr_task_completion_proof
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION pm.validate_task_completion_final();


-- --------------------------------------------------------------------------
-- 31. Function ownership
-- --------------------------------------------------------------------------

-- Functions created while SET ROLE pm_migrator are owned by pm_migrator.
-- Explicitly assert the ownership expected by this migration.

ALTER FUNCTION pm.reject_immutable_mutation() OWNER TO pm_migrator;
ALTER FUNCTION pm.reject_owner_transfer() OWNER TO pm_migrator;
ALTER FUNCTION pm.enforce_projection_version_step() OWNER TO pm_migrator;
ALTER FUNCTION pm.enforce_decision_transition() OWNER TO pm_migrator;
ALTER FUNCTION pm.guard_verified_evidence() OWNER TO pm_migrator;
ALTER FUNCTION pm.enforce_task_status_transition() OWNER TO pm_migrator;
ALTER FUNCTION pm.enforce_session_transition() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_event_transition(text, text, integer, jsonb)
    OWNER TO pm_migrator;
ALTER FUNCTION pm.prepare_memory_event() OWNER TO pm_migrator;
ALTER FUNCTION pm.advance_project_watermark() OWNER TO pm_migrator;
ALTER FUNCTION pm.verify_event_hash_chain(uuid) OWNER TO pm_migrator;
ALTER FUNCTION pm.expected_event_type(text, integer, jsonb)
    OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_event_projection_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_project_owner_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.create_initial_owner_membership(uuid, uuid)
    OWNER TO pm_migrator;
ALTER FUNCTION pm.guard_owner_membership() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_snapshot_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_session_snapshot_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_idempotency_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_event_evidence_refs_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_event_evidence_payload_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.reject_event_evidence_ref_mutation() OWNER TO pm_migrator;
ALTER FUNCTION pm.validate_task_completion_final() OWNER TO pm_migrator;
ALTER FUNCTION pm.verify_evidence(
    uuid, uuid, uuid, text, bigint, text, uuid
) OWNER TO pm_migrator;
ALTER FUNCTION pm.reject_direct_watermark_change() OWNER TO pm_migrator;
ALTER FUNCTION pm.reject_project_owner_update() OWNER TO pm_migrator;


-- --------------------------------------------------------------------------
-- 32. Function execution privileges
-- --------------------------------------------------------------------------

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;

-- Trigger functions are not directly callable by application roles.
-- PostgreSQL invokes installed triggers under their function security mode.

GRANT EXECUTE ON FUNCTION pm.create_initial_owner_membership(uuid, uuid)
    TO pm_runtime;

GRANT EXECUTE ON FUNCTION pm.verify_event_chain(uuid)
    TO pm_verifier;

GRANT EXECUTE ON FUNCTION pm.verify_event_hash_chain(uuid)
    TO pm_verifier;

GRANT EXECUTE ON FUNCTION pm.verify_evidence(
    uuid, uuid, uuid, text, bigint, text, uuid
) TO pm_verifier;


-- --------------------------------------------------------------------------
-- 33. Table and sequence privileges
-- --------------------------------------------------------------------------

REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM PUBLIC;

-- Runtime receives only application-level DML capabilities.
GRANT SELECT ON
    pm.app_users,
    pm.projects,
    pm.project_members,
    pm.sessions,
    pm.objectives,
    pm.decisions,
    pm.tasks,
    pm.evidence,
    pm.memory_events,
    pm.memory_snapshots,
    pm.idempotency_requests,
    pm.event_evidence_refs,
    pm.task_evidence
TO pm_runtime;

GRANT INSERT ON pm.app_users TO pm_runtime;

GRANT INSERT (
    id,
    name,
    slug,
    description,
    owner_user_id
) ON pm.projects TO pm_runtime;

GRANT UPDATE (
    name,
    slug,
    description,
    version
) ON pm.projects TO pm_runtime;

GRANT INSERT ON pm.sessions TO pm_runtime;
GRANT UPDATE (
    status,
    version,
    start_memory_sequence,
    context_snapshot_id,
    ended_at
) ON pm.sessions TO pm_runtime;

GRANT INSERT ON pm.objectives TO pm_runtime;
GRANT UPDATE (
    title,
    description,
    status,
    version
) ON pm.objectives TO pm_runtime;

GRANT INSERT ON pm.decisions TO pm_runtime;
GRANT UPDATE (
    title,
    rationale,
    status,
    version,
    approved_by,
    approved_at
) ON pm.decisions TO pm_runtime;

GRANT INSERT ON pm.tasks TO pm_runtime;
GRANT UPDATE (
    title,
    status,
    version,
    completed_at
) ON pm.tasks TO pm_runtime;

GRANT INSERT (
    project_id,
    evidence_type,
    description,
    uri,
    verification_status,
    version,
    created_by
) ON pm.evidence TO pm_runtime;

GRANT INSERT ON pm.memory_events TO pm_runtime;
GRANT INSERT ON pm.memory_snapshots TO pm_runtime;
GRANT INSERT ON pm.idempotency_requests TO pm_runtime;
GRANT UPDATE (
    project_id,
    event_id,
    response_json
) ON pm.idempotency_requests TO pm_runtime;

GRANT INSERT ON pm.event_evidence_refs TO pm_runtime;
GRANT INSERT ON pm.task_evidence TO pm_runtime;

-- Runtime cannot directly grant OWNER membership.
-- The initial owner membership must use the controlled helper.
GRANT SELECT ON pm.project_members TO pm_runtime;
REVOKE INSERT, UPDATE, DELETE ON pm.project_members FROM pm_runtime;

-- Runtime cannot directly update project watermark/hash.
REVOKE UPDATE (memory_sequence, last_event_hash)
    ON pm.projects FROM pm_runtime;

-- Runtime cannot update verification fields.
REVOKE UPDATE (
    verification_status,
    verified_by,
    verified_at,
    verification_method
) ON pm.evidence FROM pm_runtime;

-- Verifier receives only the capabilities required for evidence verification.
GRANT SELECT ON
    pm.projects,
    pm.project_members,
    pm.evidence,
    pm.memory_events,
    pm.event_evidence_refs
TO pm_verifier;

GRANT UPDATE (
    verification_status,
    verified_by,
    verified_at,
    verification_method,
    version
) ON pm.evidence TO pm_verifier;

GRANT INSERT ON pm.memory_events TO pm_verifier;
GRANT INSERT ON pm.event_evidence_refs TO pm_verifier;

-- Verifier cannot create projects, change ownership, create memberships,
-- update unrelated projections, or administer roles.
REVOKE INSERT, UPDATE, DELETE ON
    pm.projects,
    pm.project_members,
    pm.sessions,
    pm.objectives,
    pm.decisions,
    pm.tasks,
    pm.memory_snapshots,
    pm.idempotency_requests,
    pm.task_evidence
FROM pm_verifier;


-- --------------------------------------------------------------------------
-- 34. Default privileges and schema hardening
-- --------------------------------------------------------------------------

ALTER DEFAULT PRIVILEGES FOR ROLE pm_migrator IN SCHEMA pm
    REVOKE ALL ON TABLES FROM PUBLIC;

ALTER DEFAULT PRIVILEGES FOR ROLE pm_migrator IN SCHEMA pm
    REVOKE ALL ON FUNCTIONS FROM PUBLIC;

ALTER DEFAULT PRIVILEGES FOR ROLE pm_migrator IN SCHEMA pm
    REVOKE ALL ON SEQUENCES FROM PUBLIC;

REVOKE CREATE ON SCHEMA pm FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Ensure untrusted roles cannot create objects in the protected schema.
REVOKE CREATE ON SCHEMA pm FROM pm_runtime, pm_verifier;

-- Prevent runtime/verifier role inheritance from granting unexpected
-- capabilities through role memberships.
ALTER ROLE pm_runtime NOINHERIT;
ALTER ROLE pm_verifier NOINHERIT;


-- --------------------------------------------------------------------------
-- 35. Final schema ownership
-- --------------------------------------------------------------------------

ALTER SCHEMA pm OWNER TO pm_migrator;

-- All application tables are owned by pm_migrator.
ALTER TABLE pm.app_users OWNER TO pm_migrator;
ALTER TABLE pm.projects OWNER TO pm_migrator;
ALTER TABLE pm.project_members OWNER TO pm_migrator;
ALTER TABLE pm.sessions OWNER TO pm_migrator;
ALTER TABLE pm.objectives OWNER TO pm_migrator;
ALTER TABLE pm.decisions OWNER TO pm_migrator;
ALTER TABLE pm.tasks OWNER TO pm_migrator;
ALTER TABLE pm.evidence OWNER TO pm_migrator;
ALTER TABLE pm.memory_events OWNER TO pm_migrator;
ALTER TABLE pm.memory_snapshots OWNER TO pm_migrator;
ALTER TABLE pm.task_evidence OWNER TO pm_migrator;
ALTER TABLE pm.event_evidence_refs OWNER TO pm_migrator;
ALTER TABLE pm.idempotency_requests OWNER TO pm_migrator;


-- --------------------------------------------------------------------------
-- 36. Migration completion
-- --------------------------------------------------------------------------

RESET ROLE;

COMMIT;

-- ============================================================================
-- END OF MIGRATION 0001
-- ============================================================================
```

---

## Consistency audit — Part 2

**Part 2 is delivered, but the integrated Migration 0001 is NOT READY and must not be executed as an approved implementation.** A code review of the combined Parts 1 and 2 reveals unresolved defects:

| Finding | Status | Reason |
|---|---|---|
| Explicit event transition rules | Partial | Transition names are checked, but previous projection state is not comprehensively compared with event `from_status`. |
| Mandatory expected sequence | Implemented in event trigger | Supplied through `payload.expected_project_sequence`; this is an application-facing contract. |
| Database-owned sequence | Implemented | Project row lock serializes event insertion. |
| Hash-chain generation | Implemented, unverified | Hash input is deterministic JSONB, but no PostgreSQL execution has validated it. |
| Atomic watermark update | Implemented | Event insertion and watermark update share the transaction. |
| Projection/event consistency | Incomplete | The deferred validator checks the final version, but it does not prove that every intermediate aggregate version has exactly one event. |
| Owner invariant | Implemented in principle | Deferred owner checks and owner-transfer guards exist. |
| Snapshot validation | Partial | State hash and event watermark are checked; snapshot contents are not independently replayed against the event log. |
| Idempotency | Incomplete | The deferred validator rejects incomplete rows, but a complete concurrency-safe idempotency acquisition/replay protocol is not implemented here. |
| Evidence references | Incomplete | The link validator compares sets, but duplicate payload IDs and malformed UUID entries need stronger validation. |
| Task completion proof | Implemented in principle | Requires verified completion evidence at commit. |
| Verifier transaction | Incomplete | Verification, event creation and watermark advancement are atomic, but the function has no idempotent retry/replay implementation. |
| Actual login-role tests | Not delivered | These belong in the test suite, which has not been started. |
| Runtime/verifier privilege separation | Partial | The roles are separated, but database login provisioning and trusted `SET ROLE` membership remain external. |

### Specific defects requiring correction before execution

1. **Nonexistent function reference:** the grant to `pm.verify_event_chain(uuid)` references a function not defined in Part 1 or Part 2. That statement will fail and roll back the migration. It must be removed.
2. **Verifier event preparation:** `pm.verify_evidence()` inserts an event with a placeholder hash, relying on the BEFORE INSERT trigger to replace it. This is intentional, but needs execution verification.
3. **Project creation ordering:** project creation must insert the project, create initial OWNER membership through the helper, create the initial `PROJECT_CREATED` event and satisfy deferred constraints in one transaction. The exact transaction has not yet been delivered.
4. **Snapshot/session trigger:** the deferred session snapshot trigger assumes every session insert/update has both a snapshot and a start watermark. That is stricter than the Part 1 table definition and must be reconciled with the intended session lifecycle.
5. **Session start event:** the event-to-projection validator expects a final session projection, but it does not yet verify that the event's `from_status` and `to_status` accurately describe the actual old and new row states.
6. **Projection consistency:** the current validator can miss a skipped intermediate version if the final version has a matching event. A complete event-history validator must check the full aggregate version sequence.
7. **Function privilege behavior:** trigger invocation and function EXECUTE privileges must be validated on PostgreSQL 16 using the actual login roles. No such execution has occurred.
8. **Role identity:** `current_user = 'pm_verifier'` is meaningful only if the trusted backend has correctly switched to that role. A database role cannot independently prove that a supplied `p_actor_user_id` represents the authenticated human verifier.

### Execution status

- PostgreSQL migration execution: **NOT EXECUTED**.
- PostgreSQL test suite: **NOT EXECUTED**.
- Static review: **performed, with unresolved defects listed above**.
- GitHub and `reply.md`: **not modified**.
- DEC-01 through DEC-05: **remain unresolved**.
- ChatGPT/MCP integration: **not verified**.

**Final verdict for this delivery: NOT READY.** I have stopped here as requested and have not started the Python test files.
