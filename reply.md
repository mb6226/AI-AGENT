
# AI Project Manager
# Independent PostgreSQL Database Correctness Audit

**Repository:** `mb6226/AI-AGENT`  
**Branch:** `main`  
**Reviewed file:** `reply.md`  
**Reviewed blob:** `336c36bf661d4ae42ff832d3908f8d3e7acfae61`  
**Target database:** PostgreSQL 16+  
**Implementation status:** NOT STARTED  
**Migration execution:** NOT EXECUTED  
**Database tests:** NOT EXECUTED  
**Owner decisions DEC-01 through DEC-05:** UNRESOLVED

---

# 1. Executive Verdict

## Final verdict: NOT READY

The current `reply.md` is not yet a technically reliable PostgreSQL implementation specification.

The two suspected deferred-trigger defects are real:

1. The deferred idempotency trigger can reject a transaction even after the reservation has been completed.
2. The deferred session-snapshot trigger can reject a transaction even after the session has received a valid snapshot.

Both functions validate the `NEW` row image captured by the original triggering operation. They do not automatically replace that row image with the final committed version of the row.

There are also additional database-level defects:

- Evidence projections do not contain the `version` column required by the event/projection trigger.
- Event sequence allocation is not actually performed by PostgreSQL; the application must supply the next sequence.
- Event-evidence consistency is not rechecked when a reference row is inserted after the event.
- The task completion trigger does not check the evidence's `evidence_type`.
- Projection updates without corresponding events are not rejected.
- The runtime role can insert project memberships and project rows without a database-enforced relationship to the authenticated actor.
- `pm_migrator` is created but not established as the owner of the migration objects.
- Security-definer functions use a search path containing `public`, rather than a narrowly controlled search path.
- Default privileges for future functions and tables are not established.
- The migration does not provide a complete executable database test suite.
- The current design does not establish a controlled first-slice mechanism for creating VERIFIED evidence.

These are not merely documentation issues. Some can cause valid transactions to fail; others permit states that contradict the architecture.

## 1.1 Architecture preserved

The accepted product boundary remains:

**AI Project Manager = Project Management Engine + Persistent Project Memory.**

The corrections below preserve:

- Persistent Project Memory as the authoritative source of project continuity.
- Independent backend sessions for separate ChatGPT conversations.
- Stable project identity.
- Immutable event history.
- Mutable projections.
- Atomic projection/event transactions.
- Evidence relationships.
- Idempotent writes.
- Backend-enforced authorization.

Conversation summaries are not a replacement for Persistent Project Memory.

## 1.2 Evidence labels

| Label | Meaning |
|---|---|
| VERIFIED | Directly established from the inspected `reply.md` or official PostgreSQL documentation |
| DEFECT | A concrete SQL, transaction, integrity, or security problem |
| CORRECTION | Proposed exact SQL or protocol replacement |
| APPLICATION GUARANTEE | Depends on correct backend transaction and domain logic |
| DATABASE GUARANTEE | Enforced by PostgreSQL |
| NOT EXECUTED | Requires real PostgreSQL or integration execution |

---

# 2. Defect Register

## CRIT-01 — Deferred idempotency trigger validates the original incomplete row

**Affected SQL:** `validate_idempotency_completion()`  
**Affected trigger:** `trg_idempotency_complete`  
**Affected section:** Migration 0001, Section 26

### Problem

The current function reads:

```sql
IF NEW.project_id IS NULL
   OR NEW.event_id IS NULL
   OR NEW.response_json IS NULL THEN
    RAISE EXCEPTION
        'Idempotency reservation cannot commit';
END IF;
```

The intended transaction is:

1. Insert an incomplete reservation.
2. Perform the business operation.
3. Update the reservation with the result.
4. Commit.

The deferred trigger created by the original INSERT is still a pending trigger event.

At deferred execution, its `NEW` value is the row image associated with that INSERT. It is not automatically replaced with the later UPDATE image.

Consequently, the original INSERT-trigger event can see:

```text
project_id = NULL
event_id = NULL
response_json = NULL
```

and reject the transaction.

The fact that the final table row is complete does not make the original `NEW` record complete.

### Impact

A valid project creation or other reservation-based write can fail at COMMIT.

### Correction

The deferred function must use the immutable primary-key values from the triggering row only to identify the record.

It must then query the current table state by primary key.

The exact corrected function is in Section 3.1.

### Verification

NOT EXECUTED.

Required tests:

- Incomplete INSERT followed by successful UPDATE and COMMIT.
- Incomplete INSERT without UPDATE and COMMIT.
- INSERT followed by UPDATE followed by ROLLBACK.
- Concurrent duplicate reservation.

---

## CRIT-02 — Deferred session-snapshot trigger validates the original NULL snapshot

**Affected SQL:** `validate_session_snapshot()`  
**Affected trigger:** `trg_session_snapshot_check`  
**Affected section:** Migration 0001, Section 25

### Problem

The session-start transaction intentionally performs:

```sql
INSERT INTO sessions (..., context_snapshot_id)
VALUES (..., NULL);
```

It then creates the SESSION_STARTED event, inserts the snapshot, and updates the session.

The existing deferred function reads:

```sql
IF NEW.context_snapshot_id IS NULL THEN
    RAISE EXCEPTION
        'Committed session must reference a snapshot';
END IF;
```

The deferred trigger event generated by the initial INSERT can still contain the original NULL value.

Therefore, the transaction can fail even though the final session row contains a valid snapshot ID.

### Impact

The intended session-start protocol is not reliably committable.

### Correction

The deferred function must query the final session row using the session primary key and validate that final state.

The corrected function is in Section 3.2.

### Verification

NOT EXECUTED.

Required tests:

- Insert session with NULL snapshot, then update it to a valid snapshot; COMMIT must succeed.
- Insert session with NULL snapshot and do not update it; COMMIT must fail.
- Update session to a snapshot belonging to another project; COMMIT must fail.
- Update session to a snapshot with the wrong watermark; COMMIT must fail.

---

## CRIT-03 — `evidence` lacks the `version` column required by the event trigger

**Affected SQL:** `validate_event_projection_version()`  
**Affected table:** `evidence`  
**Affected section:** Migration 0001, Sections 9 and 23

### Problem

The event/projection trigger executes:

```sql
SELECT version
FROM pm.evidence
WHERE id = $1
  AND project_id = $2;
```

However, the current `evidence` table does not define a `version` column.

The `EVIDENCE_REGISTERED` event therefore reaches a deferred trigger that attempts to query a nonexistent column.

### Impact

Evidence registration can fail at COMMIT.

This directly affects the canonical A/B/C sequence, which requires an evidence event at project sequence 7.

### Correction

Add:

```sql
ALTER TABLE pm.evidence
ADD COLUMN version INTEGER NOT NULL DEFAULT 1
CHECK (version > 0);
```

For a clean Migration 0001, include the column directly in the original `CREATE TABLE evidence`.

Evidence is immutable in the first slice, so its initial version remains 1.

### Verification

NOT EXECUTED.

Create evidence, append `EVIDENCE_REGISTERED`, and verify that the deferred projection-version check succeeds.

---

## CRIT-04 — Project sequence is validated, not allocated, by the database

**Affected SQL:** `prepare_memory_event()`  
**Affected section:** Migration 0001, Section 21

### Problem

The current trigger checks:

```sql
IF NEW.project_sequence <> v_sequence + 1 THEN
    RAISE EXCEPTION ...;
END IF;
```

It does not assign the sequence.

The application must calculate and supply it.

That contradicts the claim that PostgreSQL owns sequence allocation.

### Impact

The application remains responsible for a critical integrity invariant.

A future code path that calculates sequence incorrectly will fail, but the database is not the actual allocator.

### Correction

The BEFORE INSERT trigger must:

1. Lock the project row.
2. Read its committed sequence and hash.
3. Calculate the next sequence.
4. Assign `NEW.project_sequence`.
5. Calculate the event hash.
6. Return the completed event row.

The application must omit `project_sequence` from its INSERT.

The corrected function is in Section 3.3.

### Verification

NOT EXECUTED.

Insert two events without specifying `project_sequence`. They must receive consecutive values.

Rollback the second event. The project sequence and latest hash must revert.

---

## CRIT-05 — Event-evidence consistency is not enforced on later reference insertion

**Affected SQL:** `validate_event_evidence_refs()`  
**Affected table:** `event_evidence_refs`  
**Affected section:** Migration 0001, Section 22

### Problem

The current deferred trigger is attached only to:

```sql
AFTER INSERT ON memory_events
```

It validates the references visible when that deferred trigger executes.

However, `pm_runtime` is allowed to insert into `event_evidence_refs`.

A later transaction could add a reference to an already committed event without firing the event's consistency trigger.

### Impact

The relational evidence references can diverge from the event payload.

### Correction

Add:

- A deferred consistency trigger on INSERT to `event_evidence_refs`.
- An immutability trigger for UPDATE and DELETE on `event_evidence_refs`.
- A rule that event evidence references are created in the same transaction as the event.

The consistency function must always query the final event payload and the final relational reference set.

### Verification

NOT EXECUTED.

Attempt to insert an extra reference after the event has committed. The transaction must fail.

---

## CRIT-06 — Task completion does not check `evidence_type`

**Affected SQL:** `enforce_task_completion_evidence()`  
**Affected tables:** `tasks`, `task_evidence`, `evidence`  
**Affected section:** Migration 0001, Section 20

### Problem

The trigger checks:

- Relationship type `COMPLETION_PROOF`.
- Verification status `VERIFIED`.
- Verifier identity.
- Verification timestamp.
- Verification method.

It does not check:

```sql
evidence.evidence_type = 'COMPLETION_PROOF'
```

The evidence table also allows arbitrary text for `evidence_type`.

### Impact

A VERIFIED evidence item of an unrelated type could satisfy the completion condition.

### Correction

Define an allowed evidence-type set and require both:

```text
task_evidence.relationship_type = COMPLETION_PROOF
evidence.evidence_type = COMPLETION_PROOF
```

The corrected predicate is in Section 3.4.

### Verification

NOT EXECUTED.

A VERIFIED evidence record of another evidence type must not permit task completion.

---

## CRIT-07 — Projection changes without events can commit

**Affected tables:** `projects`, `sessions`, `objectives`, `decisions`, `tasks`, `evidence`  
**Affected section:** Migration 0001, Section 23

### Problem

The current deferred trigger validates the relationship:

```text
event → projection
```

It does not validate the reverse relationship:

```text
projection mutation → event
```

For example, the runtime role can update a task's status and version without inserting a corresponding event.

The event/projection trigger will not run because no event was inserted.

### Impact

Persistent Project Memory can become inconsistent:

- Projection says task is IN_PROGRESS.
- Event history still says task is READY.

A future recovery operation could replay the event stream and reconstruct a different task state.

### Correction

Add deferred projection-validation triggers to every mutable aggregate table.

For each changed aggregate, the deferred function must verify that:

1. A corresponding event exists.
2. The latest event's aggregate version equals the final projection version.
3. The aggregate belongs to the same project.
4. The aggregate's registered type and ID are correct.

Also enforce that business-field updates increment the aggregate version exactly once.

The project sequence/hash update performed by the event trigger is a system-field update and must not increment the project aggregate version.

### Verification

NOT EXECUTED.

Attempt to update task status without an event. COMMIT must fail.

Update task status and append the matching event in one transaction. COMMIT must succeed.

---

## CRIT-08 — Runtime role can create project memberships without a controlled authorization boundary

**Affected SQL:** Runtime GRANTs on `projects` and `project_members`  
**Affected section:** Migration 0001, Section 28

### Problem

The runtime role has:

```sql
GRANT SELECT, INSERT ON projects TO pm_runtime;
GRANT SELECT, INSERT ON project_members TO pm_runtime;
```

The database verifies that referenced rows exist.

It does not establish that the inserted owner or member corresponds to the authenticated OIDC actor.

A direct SQL path could create a membership for another user or assign a project owner unrelated to the authenticated request.

### Impact

The database schema alone does not establish the identity-to-membership authorization boundary.

### Correction

The application must derive the actor from the validated OAuth identity.

For stronger database isolation, direct membership writes should be restricted to a dedicated project-bootstrap operation, rather than exposed as general table INSERT privileges.

A future hardened implementation should expose narrowly scoped database functions or a service-only write boundary.

At minimum:

- The runtime application must not accept actor IDs from model input.
- Project owner ID must be derived from the validated backend identity.
- Membership creation must be performed only by authorized domain services.
- The database login must not be a superuser or table owner.

This remains partly an application guarantee.

### Verification

NOT EXECUTED.

Run negative authorization tests using the actual application login and authenticated test identities.

---

## CRIT-09 — `pm_migrator` is created but not established as the owner

**Affected SQL:** Role creation and object creation  
**Affected section:** Migration 0001, Sections 5 and 28

### Problem

The migration creates `pm_migrator`, but does not:

- Transfer schema ownership to it.
- Create tables as that role.
- Establish it as owner of security-definer functions.
- Establish default privileges for future objects.

Objects are owned by whichever role actually executes the DDL.

### Impact

The intended privilege separation is not established.

The migration connection may remain the effective owner of every object and security-definer function.

### Correction

Use a bootstrap administrator to:

1. Create or normalize the NOLOGIN roles.
2. Grant the migration login membership in `pm_migrator`.
3. Create the schema with `pm_migrator` as owner.
4. Execute the migration under `SET ROLE pm_migrator`.

The security-definer functions must be owned by a dedicated non-superuser role.

### Verification

NOT EXECUTED.

Inspect `pg_class.relowner`, `pg_proc.proowner`, and `pg_namespace.nspowner`.

---

## CRIT-10 — Security-definer search paths are too broad

**Affected functions:**

- `register_project_record()`
- `prepare_memory_event()`
- `advance_project_event_watermark()`
- `prepare_snapshot()`

**Affected section:** Migration 0001

### Problem

The functions use:

```sql
SET search_path = pm, public, pg_catalog
```

The `public` schema is not an appropriate untrusted search-path dependency for security-definer code.

### Impact

If an untrusted role can create objects in a schema on the search path, object resolution can be subverted.

### Correction

Use:

```sql
SET search_path = pg_catalog, pm, pg_temp
```

Ensure:

- `pm` is not writable by the runtime role.
- `pg_temp` is last.
- Extension functions are schema-qualified.
- Security-definer functions are owned by a non-superuser role.

### Verification

NOT EXECUTED.

Inspect function definitions and attempt object-shadowing tests using an unprivileged role.

---

## CRIT-11 — Owner transfer is not actually prohibited

**Affected tables:** `projects`, `project_members`  
**Affected sections:** Migration 0001, Sections 16 and 28

### Problem

The deferred owner-membership invariant validates the final owner membership.

A transaction that deletes the old owner, inserts a new OWNER, and updates `projects.owner_user_id` can satisfy the invariant.

The specification says owner transfer is outside the first slice, but the database invariant does not prohibit it.

### Impact

The actual database capability exceeds the declared first-slice behavior.

### Correction

Add a BEFORE UPDATE trigger rejecting any change to `projects.owner_user_id`.

Owner transfer must require a future explicit migration and authorization design.

The runtime role must have no permission to update `owner_user_id`.

### Verification

NOT EXECUTED.

Attempt to change `owner_user_id`; the transaction must fail.

---

## HIGH-01 — Idempotency response is not bound to the exact final event response

**Affected table:** `idempotency_requests`

The deferred completeness trigger checks that an event exists.

It does not establish that:

- The event belongs to the same authenticated user.
- The event carries the same idempotency key.
- The response JSON identifies the same project and event.
- The response's project sequence matches the event.

Correction: validate these relationships in the final-row deferred check and in the application response builder.

## HIGH-02 — Session/event actor ownership is not enforced

The current event foreign key validates project membership:

```sql
FOREIGN KEY (project_id, actor_user_id)
REFERENCES project_members(project_id, user_id)
```

It does not prove that `actor_user_id` owns the referenced `session_id`.

Add a composite session uniqueness constraint and a composite event foreign key:

```sql
UNIQUE (project_id, id, user_id)
```

and:

```sql
FOREIGN KEY (project_id, session_id, actor_user_id)
REFERENCES sessions(project_id, id, user_id)
```

This must permit NULL session IDs for project bootstrap events.

## HIGH-03 — Decision INSERT can directly create APPROVED decisions

The current approval trigger restricts UPDATE from non-PROPOSED states, but does not prevent an INSERT directly in APPROVED state.

Correction: require every newly inserted decision to begin as PROPOSED. Approval must be a separate UPDATE operation with owner verification.

## HIGH-04 — Hash-chain and snapshot hashes are not independent proof of semantic correctness

The database calculates hashes, but it does not prove that snapshot JSON accurately represents the projections or that recorded facts are true.

Correction: preserve replay-based recovery validation and compare reconstructed projections against snapshot state. Never treat a valid hash as proof that a claim is true.

---

# 3. Exact SQL Corrections

The following SQL is a correction set for the current Migration 0001.

It is not a claim that the complete migration has been executed.

For a clean implementation, these changes must be integrated into the original migration before its first execution. Do not apply them as an ad hoc production patch.

## 3.1 Correct idempotency deferred validation

Replace `validate_idempotency_completion()` with:

```sql
CREATE OR REPLACE FUNCTION pm.validate_idempotency_completion()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_project_id UUID;
    v_event_id UUID;
    v_response JSONB;
    v_request_hash BYTEA;
BEGIN
    /*
     * NEW is used only to identify the row.
     * It is NOT treated as the final row image.
     */
    SELECT
        project_id,
        event_id,
        response_json,
        request_sha256
    INTO
        v_project_id,
        v_event_id,
        v_response,
        v_request_hash
    FROM pm.idempotency_requests
    WHERE user_id = NEW.user_id
      AND operation = NEW.operation
      AND idempotency_key = NEW.idempotency_key;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Idempotency record disappeared before commit'
            USING ERRCODE = '23514';
    END IF;

    IF v_project_id IS NULL
       OR v_event_id IS NULL
       OR v_response IS NULL THEN
        RAISE EXCEPTION
            'Idempotency reservation cannot commit incomplete'
            USING ERRCODE = '23514';
    END IF;

    IF octet_length(v_request_hash) <> 32 THEN
        RAISE EXCEPTION
            'Invalid idempotency request hash'
            USING ERRCODE = '23514';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pm.memory_events e
        WHERE e.project_id = v_project_id
          AND e.event_id = v_event_id
          AND e.actor_user_id = NEW.user_id
          AND e.idempotency_key = NEW.idempotency_key
    ) THEN
        RAISE EXCEPTION
            'Idempotency record does not reference its operation event'
            USING ERRCODE = '23514';
    END IF;

    IF v_response ->> 'project_id' IS DISTINCT FROM v_project_id::text
       OR v_response ->> 'event_id' IS DISTINCT FROM v_event_id::text
       OR v_response ->> 'persisted' IS DISTINCT FROM 'true' THEN
        RAISE EXCEPTION
            'Idempotency response does not match persisted event'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$$;
```

Keep the deferred trigger:

```sql
DROP TRIGGER IF EXISTS trg_idempotency_complete
ON pm.idempotency_requests;

CREATE CONSTRAINT TRIGGER trg_idempotency_complete
AFTER INSERT OR UPDATE ON pm.idempotency_requests
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pm.validate_idempotency_completion();
```

### Exact semantics

For an INSERT followed by an UPDATE:

- The INSERT queues a deferred trigger event.
- The UPDATE queues another deferred trigger event.
- Both executions use the original row's primary key to locate the record.
- Both executions query the final row from `idempotency_requests`.
- Both therefore validate the completed reservation.
- If the final reservation remains incomplete, COMMIT fails.

The function must not use `NEW.project_id`, `NEW.event_id`, or `NEW.response_json` as the final state.

---

## 3.2 Correct session snapshot deferred validation

Replace `validate_session_snapshot()` with:

```sql
CREATE OR REPLACE FUNCTION pm.validate_session_snapshot()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
DECLARE
    v_project_id UUID;
    v_snapshot_id UUID;
    v_start_sequence BIGINT;
    v_snapshot_sequence BIGINT;
    v_session_status TEXT;
BEGIN
    /*
     * Re-read the final row.
     * Do not validate NEW.context_snapshot_id from the
     * original INSERT event.
     */
    SELECT
        project_id,
        context_snapshot_id,
        start_memory_sequence,
        status
    INTO
        v_project_id,
        v_snapshot_id,
        v_start_sequence,
        v_session_status
    FROM pm.sessions
    WHERE id = NEW.id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Session disappeared before commit'
            USING ERRCODE = '23514';
    END IF;

    IF v_snapshot_id IS NULL THEN
        RAISE EXCEPTION
            'Committed session must reference a snapshot'
            USING ERRCODE = '23514';
    END IF;

    SELECT memory_sequence
    INTO v_snapshot_sequence
    FROM pm.memory_snapshots
    WHERE project_id = v_project_id
      AND id = v_snapshot_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Session snapshot does not exist in the same project'
            USING ERRCODE = '23503';
    END IF;

    IF v_snapshot_sequence <> v_start_sequence THEN
        RAISE EXCEPTION
            'Session snapshot watermark does not equal start sequence'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$$;
```

Keep:

```sql
DROP TRIGGER IF EXISTS trg_session_snapshot_check
ON pm.sessions;

CREATE CONSTRAINT TRIGGER trg_session_snapshot_check
AFTER INSERT OR UPDATE ON pm.sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pm.validate_session_snapshot();
```

### Exact semantics

A session inserted with a NULL snapshot is permitted temporarily.

At COMMIT:

- The original INSERT-trigger event runs.
- The function reads the final session row.
- It finds the snapshot ID assigned by the later UPDATE.
- It validates the final snapshot relationship.

The UPDATE-trigger event also validates the same final row.

An uncompleted session cannot commit.

---

## 3.3 Database-owned project sequence allocation

Replace the current sequence validation block inside `prepare_memory_event()` with:

```sql
SELECT memory_sequence, last_event_hash
INTO v_sequence, v_previous_hash
FROM pm.projects
WHERE id = NEW.project_id
FOR UPDATE;

IF NOT FOUND THEN
    RAISE EXCEPTION
        'Project does not exist'
        USING ERRCODE = '23503';
END IF;

IF NEW.project_sequence IS NOT NULL
   AND NEW.project_sequence <> v_sequence + 1 THEN
    RAISE EXCEPTION
        'Supplied sequence conflicts with database sequence'
        USING ERRCODE = '40001';
END IF;

/*
 * The database is the allocator.
 * Application INSERT statements omit project_sequence.
 */
NEW.project_sequence := v_sequence + 1;

NEW.previous_event_hash := v_previous_hash;
```

The `project_sequence` column remains NOT NULL.

PostgreSQL executes BEFORE INSERT triggers before checking the final NOT NULL constraint on the row, so the trigger can populate the omitted value.

The application must not calculate or supply the sequence.

The existing AFTER INSERT trigger remains responsible for updating:

```sql
projects.memory_sequence
projects.last_event_hash
```

inside the same transaction.

### Required project consistency constraint

Add:

```sql
ALTER TABLE pm.projects
ADD CONSTRAINT ck_project_sequence_hash_consistency
CHECK (
    (
        memory_sequence = 0
        AND last_event_hash IS NULL
    )
    OR
    (
        memory_sequence > 0
        AND last_event_hash IS NOT NULL
        AND octet_length(last_event_hash) = 32
    )
);
```

For a clean migration, include this check in the original table definition.

---

## 3.4 Evidence version and completion-proof type

The evidence table must include:

```sql
version INTEGER NOT NULL DEFAULT 1
    CHECK (version > 0)
```

Add a controlled evidence-type constraint:

```sql
ALTER TABLE pm.evidence
ADD CONSTRAINT ck_evidence_type
CHECK (
    evidence_type IN (
        'COMPLETION_PROOF',
        'DECISION_SUPPORT',
        'REFERENCE',
        'OTHER'
    )
);
```

Replace the task completion predicate with:

```sql
IF NOT EXISTS (
    SELECT 1
    FROM pm.task_evidence te
    JOIN pm.evidence e
      ON e.project_id = te.project_id
     AND e.id = te.evidence_id
    WHERE te.project_id = NEW.project_id
      AND te.task_id = NEW.id
      AND te.relationship_type = 'COMPLETION_PROOF'
      AND e.evidence_type = 'COMPLETION_PROOF'
      AND e.verification_status = 'VERIFIED'
      AND e.verified_by IS NOT NULL
      AND e.verified_at IS NOT NULL
      AND e.verification_method IS NOT NULL
) THEN
    RAISE EXCEPTION
        'DONE requires VERIFIED COMPLETION_PROOF evidence'
        USING ERRCODE = '23514';
END IF;
```

The database must also retain the existing check constraint requiring verification metadata for VERIFIED evidence.

---

## 3.5 Event-evidence consistency must cover both tables

Keep the existing event consistency trigger.

Add a deferred trigger to the relationship table:

```sql
CREATE CONSTRAINT TRIGGER trg_event_evidence_ref_consistency
AFTER INSERT ON pm.event_evidence_refs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pm.validate_event_evidence_refs();
```

The function must be adjusted so that it obtains the event identity from the final event row:

```sql
SELECT payload
INTO v_payload
FROM pm.memory_events
WHERE project_id = NEW.project_id
  AND event_id = NEW.event_id;
```

Then compare the final payload array with the final relationship rows.

Also prevent reference mutation:

```sql
CREATE TRIGGER trg_event_evidence_refs_immutable
BEFORE UPDATE OR DELETE ON pm.event_evidence_refs
FOR EACH ROW
EXECUTE FUNCTION pm.reject_immutable_mutation();
```

This prevents a post-commit relationship change from silently diverging from the event payload.

---

## 3.6 Prohibit owner transfer in the first slice

Add:

```sql
CREATE OR REPLACE FUNCTION pm.reject_owner_transfer()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    IF NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id THEN
        RAISE EXCEPTION
            'Owner transfer is not supported in the first vertical slice'
            USING ERRCODE = '42501';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_project_owner_immutable
BEFORE UPDATE OF owner_user_id ON pm.projects
FOR EACH ROW
EXECUTE FUNCTION pm.reject_owner_transfer();
```

Owner transfer is prohibited until a separately reviewed migration and authorization workflow are approved.

---

## 3.7 Enforce session actor ownership

Add to sessions:

```sql
ALTER TABLE pm.sessions
ADD CONSTRAINT uq_session_project_id_user
UNIQUE (project_id, id, user_id);
```

Add to events:

```sql
ALTER TABLE pm.memory_events
ADD CONSTRAINT fk_event_session_actor
FOREIGN KEY (project_id, session_id, actor_user_id)
REFERENCES pm.sessions(project_id, id, user_id)
DEFERRABLE INITIALLY DEFERRED;
```

The existing `(project_id, session_id)` foreign key can be retained or replaced by this stronger relationship.

When `session_id` is NULL, the composite FK does not require a session. This permits PROJECT_CREATED.

For non-NULL sessions, the event actor must be the session owner.

---

## 3.8 Decision creation must begin in PROPOSED

Add:

```sql
CREATE OR REPLACE FUNCTION pm.enforce_decision_initial_state()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, pm, pg_temp
AS $$
BEGIN
    IF TG_OP = 'INSERT' AND NEW.status <> 'PROPOSED' THEN
        RAISE EXCEPTION
            'New decisions must start as PROPOSED'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_decision_initial_state
BEFORE INSERT ON pm.decisions
FOR EACH ROW
EXECUTE FUNCTION pm.enforce_decision_initial_state();
```

Approval remains a separate owner-authorized UPDATE.

---

## 3.9 Projection changes must have matching events

The current event-to-projection trigger is necessary but insufficient.

Add a deferred reverse validation for mutable aggregate projections.

The required rule is:

```text
At COMMIT, every inserted or business-updated aggregate must have
a latest event whose aggregate_version equals the final projection version.
```

The function must support:

| Aggregate | Projection table |
|---|---|
| PROJECT | projects |
| SESSION | sessions |
| OBJECTIVE | objectives |
| DECISION | decisions |
| TASK | tasks |
| EVIDENCE | evidence |

For each aggregate table, create a deferred constraint trigger:

```sql
CREATE CONSTRAINT TRIGGER trg_task_has_matching_event
AFTER INSERT OR UPDATE ON pm.tasks
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pm.assert_projection_has_matching_event();
```

Equivalent triggers are required for projects, sessions, objectives, decisions, and evidence.

The function must query the final projection row and latest event row by aggregate identity. It must not depend on a stale NEW image for mutable fields.

**Important:** this is a required migration addition, not an already verified function in the current repository.

The implementation must also distinguish system updates to `projects.memory_sequence` and `projects.last_event_hash` from business updates to the project aggregate.

---

# 4. Corrected Project-Creation Transaction

This is the canonical transaction after the corrected event-sequence trigger and corrected idempotency trigger have been integrated.

The example uses synthetic data.

It is a proposed test transaction. It has not been executed.

```sql
BEGIN;

-- 1. Create a synthetic authenticated user.
INSERT INTO pm.app_users (
    oidc_issuer,
    oidc_subject,
    email
)
VALUES (
    'https://identity.example.test',
    'synthetic-owner-001',
    'owner@example.test'
)
RETURNING id \gset

-- 2. Reserve the idempotency key.
INSERT INTO pm.idempotency_requests (
    user_id,
    operation,
    idempotency_key,
    request_sha256
)
VALUES (
    :'id',
    'pm_create_project',
    'project-create-test-000001',
    decode(repeat('11', 32), 'hex')
);

-- 3. Create the project.
INSERT INTO pm.projects (
    name,
    slug,
    description,
    owner_user_id,
    memory_sequence
)
VALUES (
    'Synthetic Project',
    'synthetic-project',
    'PostgreSQL integrity test',
    :'id',
    0
)
RETURNING id \gset

-- 4. Establish the initial OWNER membership.
INSERT INTO pm.project_members (
    project_id,
    user_id,
    role,
    added_by
)
VALUES (
    :'id',
    :'id',
    'OWNER',
    NULL
);

-- The project registry trigger must already have registered PROJECT.

-- 5. Append PROJECT_CREATED.
-- Do not supply project_sequence.
-- The database trigger allocates sequence 1.

INSERT INTO pm.memory_events (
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
    correlation_id
)
VALUES (
    :'id',
    'PROJECT_CREATED',
    1,
    'PROJECT',
    :'id',
    1,
    1,
    :'id',
    NULL,
    jsonb_build_object(
        'name', 'Synthetic Project',
        'slug', 'synthetic-project',
        'evidence_ids', '[]'::jsonb
    ),
    'project-create-test-000001',
    gen_random_uuid()
)
RETURNING event_id \gset

-- 6. Complete the reservation.
UPDATE pm.idempotency_requests
SET
    project_id = :'id',
    event_id = :'event_id',
    response_json = jsonb_build_object(
        'success', true,
        'project_id', :'id',
        'event_id', :'event_id',
        'project_sequence', 1,
        'aggregate_version', 1,
        'persisted', true
    )
WHERE user_id = :'id'
  AND operation = 'pm_create_project'
  AND idempotency_key = 'project-create-test-000001';

-- 7. Commit.
COMMIT;
```

### Expected committed state

| Item | Expected value |
|---|---|
| Project row | 1 |
| Owner membership | 1 |
| PROJECT registry record | 1 |
| PROJECT_CREATED event | 1 |
| Project sequence | 1 |
| Project aggregate version | 1 |
| Event previous hash | NULL |
| Event hash | 32-byte SHA-256 |
| Project latest hash | Same as event hash |
| Idempotency row | Complete |
| Idempotency event reference | PROJECT_CREATED event |

### Important implementation note

The example uses `\gset`, which is a `psql` meta-command. It is not executable as-is through a generic SQL driver.

A backend implementation must use bound parameters and retain returned IDs within the transaction.

The SQL is a test-harness illustration, not application source code.

---

# 5. Deferred Trigger Verification Tests

These tests isolate the two suspected defects.

They are intentionally small and use temporary tables so that the trigger semantics can be tested independently from the full domain schema.

They are proposed tests and have NOT been executed.

## 5.1 Idempotency successful commit

```sql
BEGIN;

CREATE TEMP TABLE test_idempotency (
    user_id UUID NOT NULL,
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    project_id UUID,
    event_id UUID,
    response_json JSONB,
    PRIMARY KEY (user_id, operation, idempotency_key)
);

CREATE OR REPLACE FUNCTION pg_temp.check_final_idempotency()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_project UUID;
    v_event UUID;
    v_response JSONB;
BEGIN
    SELECT project_id, event_id, response_json
    INTO v_project, v_event, v_response
    FROM test_idempotency
    WHERE user_id = NEW.user_id
      AND operation = NEW.operation
      AND idempotency_key = NEW.idempotency_key;

    IF NOT FOUND
       OR v_project IS NULL
       OR v_event IS NULL
       OR v_response IS NULL THEN
        RAISE EXCEPTION 'Incomplete final idempotency row';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER test_idempotency_final_state
AFTER INSERT OR UPDATE ON test_idempotency
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pg_temp.check_final_idempotency();

INSERT INTO test_idempotency (
    user_id,
    operation,
    idempotency_key
)
VALUES (
    gen_random_uuid(),
    'pm_create_project',
    'test-idempotency-key-001'
);

UPDATE test_idempotency
SET
    project_id = gen_random_uuid(),
    event_id = gen_random_uuid(),
    response_json = '{"persisted":true}'::jsonb
WHERE operation = 'pm_create_project'
  AND idempotency_key = 'test-idempotency-key-001';

COMMIT;
```

**Expected result:** COMMIT succeeds.

Both queued deferred trigger events query the final row.

## 5.2 Idempotency incomplete reservation must fail

```sql
BEGIN;

INSERT INTO test_idempotency (
    user_id,
    operation,
    idempotency_key
)
VALUES (
    gen_random_uuid(),
    'pm_create_project',
    'test-idempotency-key-incomplete'
);

COMMIT;
```

**Expected result:** COMMIT fails with an incomplete-reservation constraint error.

The transaction must leave no committed reservation.

## 5.3 Idempotency rollback

```sql
BEGIN;

INSERT INTO test_idempotency (
    user_id,
    operation,
    idempotency_key
)
VALUES (
    gen_random_uuid(),
    'pm_create_project',
    'test-idempotency-key-rollback'
);

ROLLBACK;
```

**Expected result:** No row exists after rollback.

## 5.4 Session snapshot successful commit

```sql
BEGIN;

CREATE TEMP TABLE test_snapshots (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,
    memory_sequence BIGINT NOT NULL
);

CREATE TEMP TABLE test_sessions (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,
    context_snapshot_id UUID,
    start_memory_sequence BIGINT NOT NULL
);

CREATE OR REPLACE FUNCTION pg_temp.check_final_session_snapshot()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_project UUID;
    v_snapshot UUID;
    v_start BIGINT;
    v_snapshot_sequence BIGINT;
BEGIN
    SELECT project_id, context_snapshot_id, start_memory_sequence
    INTO v_project, v_snapshot, v_start
    FROM test_sessions
    WHERE id = NEW.id;

    IF NOT FOUND OR v_snapshot IS NULL THEN
        RAISE EXCEPTION 'Session has no final snapshot';
    END IF;

    SELECT memory_sequence
    INTO v_snapshot_sequence
    FROM test_snapshots
    WHERE id = v_snapshot
      AND project_id = v_project;

    IF NOT FOUND OR v_snapshot_sequence <> v_start THEN
        RAISE EXCEPTION 'Invalid session snapshot';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER test_session_snapshot_final_state
AFTER INSERT OR UPDATE ON test_sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION pg_temp.check_final_session_snapshot();

INSERT INTO test_sessions (
    id,
    project_id,
    context_snapshot_id,
    start_memory_sequence
)
VALUES (
    '10000000-0000-0000-0000-000000000001',
    '20000000-0000-0000-0000-000000000001',
    NULL,
    9
);

INSERT INTO test_snapshots (
    id,
    project_id,
    memory_sequence
)
VALUES (
    '30000000-0000-0000-0000-000000000001',
    '20000000-0000-0000-0000-000000000001',
    9
);

UPDATE test_sessions
SET context_snapshot_id =
    '30000000-0000-0000-0000-000000000001'
WHERE id = '10000000-0000-0000-0000-000000000001';

COMMIT;
```

**Expected result:** COMMIT succeeds.

## 5.5 Session snapshot invalid watermark

Repeat the previous test but create the snapshot at sequence 8 while the session's `start_memory_sequence` is 9.

**Expected result:** COMMIT fails.

## 5.6 Session snapshot missing

Insert the session with NULL snapshot and do not perform the UPDATE.

**Expected result:** COMMIT fails.

---

# 6. Owner Membership Verification Matrix

The current owner invariant is useful but must be supplemented by explicit transfer prohibition.

| Test | Expected result | Enforcement |
|---|---|---|
| Project inserted without owner membership | Reject at COMMIT | Deferred constraint trigger |
| Project and owner membership inserted in same transaction | Accept | Deferred constraint trigger |
| Owner membership has role EDITOR | Reject at COMMIT | Deferred constraint trigger |
| Owner membership deleted | Reject at COMMIT | Deferred constraint trigger |
| Owner membership demoted | Reject at COMMIT | Deferred constraint trigger |
| Second OWNER inserted | Reject immediately | Partial unique index |
| Owner ID changed | Reject immediately | Owner immutability trigger |
| Runtime deletes membership | Reject | Database privilege |
| Runtime demotes membership | Reject | Database privilege |
| Owner transfer through a future migration | Not supported in first slice | Explicit prohibition |

## 6.1 Important owner-trigger semantics

The existing owner function is correctly structured in one important respect: it queries the current project owner and membership state rather than trying to validate only the triggering membership row's role.

That approach should be retained.

However, the trigger does not prohibit owner transfer by itself.

The explicit owner immutability trigger is required.

---

# 7. Event, Snapshot, and Projection Integrity

## 7.1 Enforcement responsibilities

| Invariant | PostgreSQL constraint | Trigger | Permissions | Application | Recovery |
|---|---:|---:|---:|---:|---:|
| Unique project sequence | Yes | — | — | — | Validate |
| Sequence allocation | — | Yes | Protect project columns | — | Recalculate |
| Hash calculation | — | Yes | Protect event table | — | Recalculate |
| Event immutability | — | Yes | Yes | — | Detect tampering |
| Snapshot immutability | — | Yes | Yes | — | Detect tampering |
| Snapshot watermark | — | Yes | — | Create under project lock | Validate |
| Snapshot semantic correctness | No | No complete proof | — | Build consistently | Replay/compare |
| Aggregate registry existence | Yes | Registry creation | Protect registry | — | Validate |
| Aggregate version continuity | — | Yes | Protect version columns | — | Replay |
| Projection-to-event correspondence | — | Required deferred trigger | Restrict direct DML | Atomic transaction | Replay |
| Event evidence correspondence | FKs | Deferred checks | Restrict changes | Insert both atomically | Validate |
| Event actor owns session | Composite FK | — | — | Actor from token | Audit |
| Event truthfulness | No | No | No | Evidence controls | External verification |

## 7.2 Event hash canonicalization

The current `pm-event-v1` approach can be retained if the canonicalization contract is made exact and versioned.

The event hash must be calculated from the database-generated event row after:

- Event ID is finalized.
- Project sequence is allocated.
- Previous event hash is obtained.
- Event timestamps are finalized.
- Payload is finalized.

The hashed representation must include:

- Canonical format version.
- Event ID.
- Project ID.
- Project sequence.
- Event type.
- Event schema version.
- Aggregate type and ID.
- Aggregate version and event index.
- Actor ID.
- Session ID.
- Payload.
- Idempotency key.
- Correlation ID.
- Recorded time in UTC.
- Valid time in UTC.
- Previous event hash.

The hash must not depend on the insertion order of relational evidence-reference rows.

The evidence IDs in the payload must be sorted and the final relational reference set must match the payload.

### Important limitation

PostgreSQL JSONB textual serialization is the actual byte representation used by the current design.

If a future PostgreSQL major-version upgrade changes serialization behavior, the project must run compatibility tests against known event-hash fixtures before the upgrade is accepted.

A hash chain detects unauthorized or accidental changes to the recorded sequence under the assumed trust boundary. It does not prove the truth of a recorded statement.

## 7.3 Snapshot integrity

The current snapshot trigger correctly checks:

- Project existence.
- Current memory sequence.
- Current latest event hash.
- Snapshot hash calculation.

It does not prove that `state_json` semantically equals the projection state.

That remains an application and recovery-service responsibility.

The recovery service must:

1. Load the snapshot.
2. Validate its hash.
3. Validate its event watermark.
4. Load subsequent events.
5. Replay them deterministically.
6. Compare the reconstructed state with current projections.
7. Refuse writes if integrity validation fails.

---

# 8. Task Completion Evidence Tests

The first slice intentionally has no evidence-verification MCP tool.

Therefore, runtime-created evidence must remain:

- USER_REPORTED,
- UNVERIFIED, or
- UNAVAILABLE.

The runtime role must not create VERIFIED evidence.

A privileged verification process may be added later, but it is not part of this first slice.

## 8.1 Required cases

| Case | Expected result |
|---|---|
| Task DONE without evidence | Reject |
| Task DONE with UNVERIFIED evidence | Reject |
| Task DONE with USER_REPORTED evidence | Reject |
| Task DONE with VERIFIED evidence of unrelated type | Reject |
| Task DONE with VERIFIED COMPLETION_PROOF linked as COMPLETION_PROOF | Accept, if created by authorized verification path |
| Evidence belongs to another project | Reject by composite FK |
| VERIFIED evidence missing verifier | Reject by CHECK |
| VERIFIED evidence missing timestamp | Reject by CHECK |
| VERIFIED evidence missing verification method | Reject by CHECK |
| Runtime inserts VERIFIED evidence | Reject |
| Runtime updates existing evidence | Reject |
| Runtime deletes evidence | Reject |
| Runtime changes an evidence link | Reject |
| Runtime registers replacement evidence | Allowed as a new record; old evidence remains immutable |

## 8.2 Cross-project relationship test

A task in project P1 must not reference evidence from project P2.

The composite FK:

```sql
FOREIGN KEY (project_id, evidence_id)
REFERENCES evidence(project_id, id)
```

must reject that relationship.

A valid evidence UUID alone is insufficient. The project ID must match.

## 8.3 Verification authority limitation

The current first slice has no dedicated evidence-verification operation.

Therefore, the positive test for a verified completion proof must be run only under a controlled privileged test role.

That test does not authorize the runtime role to create verified evidence.

---

# 9. Transaction Verification Matrix

All write operations must commit their database transaction before the MCP server returns a success result.

A response with:

```json
{
  "success": true,
  "persisted": true
}
```

must never be returned before COMMIT succeeds.

| Operation | Project lock | Idempotency | Session validation | Projection | Event | Snapshot | Sequence |
|---|---|---|---|---|---|---|---:|
| `pm_create_project` | No existing project row | Before project insert | Not applicable | Create project/member | PROJECT_CREATED | No | +1 |
| `pm_start_session` | Yes | Before session validation on replay | Creates new session | Create session | SESSION_STARTED | Yes | +1 |
| `pm_create_objective` | Yes | Required | Active owned session | Create objective | OBJECTIVE_CREATED | No | +1 |
| `pm_create_decision` | Yes | Required | Active owned session | Create PROPOSED decision | DECISION_PROPOSED | No | +1 |
| `pm_approve_decision` | Yes | Required | Active owned session | Update decision/version | DECISION_APPROVED | No | +1 |
| `pm_create_task` | Yes | Required | Active owned session | Create task | TASK_CREATED | No | +1 |
| `pm_register_evidence` | Yes | Required | Active owned session | Create evidence and link | EVIDENCE_REGISTERED | No | +1 |
| `pm_update_task` | Yes | Required | Active owned session | Update task/version | TASK_STATUS_CHANGED | No | +1 |
| `pm_end_session` | Yes | Required | Replay before ACTIVE rejection | Complete session/version | SESSION_COMPLETED | No | +1 |

## 9.1 Transaction ordering

For an existing project:

1. Validate OAuth token.
2. Resolve issuer and subject to internal user ID.
3. Validate the complete MCP input schema.
4. Begin transaction.
5. Lock project row `FOR UPDATE`.
6. Verify current membership and operation authorization.
7. Reserve or look up idempotency key.
8. If an identical completed operation exists, return its stored result after the read transaction completes.
9. If the key exists with a different request hash, reject.
10. For a new operation, validate session ownership and status.
11. Validate snapshot ownership.
12. Validate expected project sequence.
13. Validate aggregate version.
14. Validate domain transition.
15. Update projection.
16. Insert event; database allocates sequence and hash.
17. Insert event evidence references.
18. Complete idempotency result.
19. Run deferred constraints at COMMIT.
20. Commit.
21. Return success.

Authorization must precede idempotent replay so a user who has lost project access cannot retrieve private project data through a previous idempotency key.

The session ACTIVE check must follow idempotency replay. Otherwise, a successful `pm_end_session` whose response was lost cannot be retried successfully.

## 9.2 Concurrent duplicate requests

Two transactions using the same:

```text
(user_id, operation, idempotency_key)
```

must serialize through the unique constraint.

### Same request hash

- First transaction reserves the key.
- Second transaction waits.
- If the first commits, the second reads the final response and returns it.
- If the first rolls back, the second can acquire the reservation and perform the operation.

### Different request hash

- First committed reservation wins.
- Second transaction returns `IDEMPOTENCY_KEY_REUSED`.
- No second event is inserted.

### Isolation level

Use READ COMMITTED for the initial implementation.

If SERIALIZABLE is later selected, serialization failures must be handled explicitly and the original idempotency key retained.

## 9.3 Ambiguous commit outcome

If the database connection fails during COMMIT:

1. Do not return success.
2. Preserve the original idempotency key.
3. Reconnect.
4. Query the idempotency record.
5. If the completed matching record exists, return the original result.
6. If it does not exist, retry the same operation with the same key.
7. If the database is unavailable, return `PERSISTENCE_OUTCOME_UNKNOWN`.

Never retry the business operation with a newly generated idempotency key after an ambiguous commit.

---

# 10. Transaction-Level Integration Test Matrix

The following are required integration tests.

They must be executed in an isolated PostgreSQL 16+ database using synthetic records.

| Test | Initial state | Operations | Expected result |
|---|---|---|---|
| 1. Project creation | No project | Create user, reserve key, project, owner, event, complete key | Commit; sequence 1 |
| 2. Session start | Project at sequence 1 | Session insert, event, snapshot, session update | Commit; sequence 2; snapshot watermark 2 |
| 3. Objective creation | Active session at sequence 2 | Insert objective and event | Commit; sequence 3 |
| 4. Decision proposal | Objective exists | Insert PROPOSED decision and event | Commit; sequence 4 |
| 5. Decision approval | Decision PROPOSED/version 1 | Owner approval and event | Commit; sequence 5; version 2 |
| 6. Task creation | Objective exists | Insert READY task and event | Commit; sequence 6 |
| 7. Evidence registration | Task READY | Insert USER_REPORTED evidence, link, event, reference | Commit; sequence 7 |
| 8. Task completion | USER_REPORTED evidence only | Set task DONE | Reject; no sequence increment |
| 9. Session completion | Session ACTIVE | Complete session and append event | Commit; sequence 8 |
| 10. Duplicate request | Operation already committed | Retry same key and same hash | Return original response; no new event |
| 11. Key reuse | Key already committed | Same key, different hash | Reject; no mutation |
| 12. Concurrent writes | Two clients observe same sequence | Both attempt different writes | One commits; other gets stale context |
| 13. Forced rollback | New valid write | Insert projection/event then force exception | No partial state; no sequence change |
| 14. Ambiguous commit | Commit response lost | Reconnect and query original key | Return stored result or retry same key |

## 10.1 Required rollback assertions

For every failed write:

```text
No projection change
No committed event
No committed event evidence reference
No sequence increment
No latest hash change
No completed idempotency response
No committed partial snapshot
```

A reservation inserted in a transaction that rolls back must also disappear.

## 10.2 Concurrent stale-context assertions

Suppose both clients read project sequence 6.

Client A commits sequence 7.

Client B must not commit an event based on expected sequence 6.

Client B must receive `STALE_CONTEXT`.

No second event at sequence 7 may be committed.

---

# 11. PostgreSQL Test Harness

## 11.1 Environment

| Component | Requirement |
|---|---|
| Database | PostgreSQL 16+ |
| Required extension | `pgcrypto` |
| Data | Synthetic only |
| Runtime role | `pm_runtime`, NOLOGIN |
| Migration owner | `pm_migrator`, NOLOGIN |
| Test operator | Separate privileged test login |
| Application login | Separate login granted membership in `pm_runtime` |
| Database | Dedicated disposable test database |

## 11.2 Migration execution

The migration must run only against a newly created test database.

Example commands:

```bash
createdb pm_database_test

psql \
  --set ON_ERROR_STOP=1 \
  --dbname pm_database_test \
  --file migration_0001.sql
```

This is an instruction for future execution.

It has not been run.

## 11.3 Required catalog checks

After migration, verify:

```sql
SELECT version();

SELECT extname, extversion
FROM pg_extension
WHERE extname = 'pgcrypto';

SELECT schemaname, tablename, tableowner
FROM pg_tables
WHERE schemaname = 'pm'
ORDER BY tablename;

SELECT
    n.nspname,
    c.relname,
    t.tgname,
    t.tgenabled
FROM pg_trigger t
JOIN pg_class c ON c.oid = t.tgrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'pm'
  AND NOT t.tgisinternal
ORDER BY c.relname, t.tgname;

SELECT
    n.nspname,
    p.proname,
    pg_get_userbyid(p.proowner) AS function_owner,
    p.prosecdef,
    p.proconfig
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'pm'
ORDER BY p.proname;

SELECT
    rolname,
    rolsuper,
    rolcreaterole,
    rolcreatedb,
    rolcanlogin,
    rolbypassrls
FROM pg_roles
WHERE rolname IN ('pm_runtime', 'pm_migrator');
```

## 11.4 Runtime privilege checks

Connect using the actual application login and execute:

```sql
SET ROLE pm_runtime;

SELECT current_user;

SELECT has_table_privilege(
    current_user,
    'pm.memory_events',
    'UPDATE'
);

SELECT has_table_privilege(
    current_user,
    'pm.memory_events',
    'DELETE'
);

SELECT has_table_privilege(
    current_user,
    'pm.memory_snapshots',
    'UPDATE'
);

SELECT has_table_privilege(
    current_user,
    'pm.evidence',
    'DELETE'
);

SELECT has_table_privilege(
    current_user,
    'pm.project_members',
    'UPDATE'
);
```

Expected results:

- `current_user` is `pm_runtime`.
- All listed mutation privileges return false.

Also test that runtime cannot:

- Disable triggers.
- Alter tables.
- Change function definitions.
- Change schema ownership.
- Change project sequence/hash directly.
- Insert VERIFIED evidence.

## 11.5 Test execution

The implementation team should use either:

- `psql` scripts with `ON_ERROR_STOP=1`, or
- Automated integration tests using a real PostgreSQL 16+ instance, such as Testcontainers.

The test suite must not run with a superuser connection for tests intended to validate runtime restrictions.

## 11.6 Cleanup

Only the disposable test database may be dropped:

```bash
dropdb pm_database_test
```

Never use the cleanup command against an existing or production database.

## 11.7 Expected output

A successful future test run must produce explicit results similar to:

```text
PASS migration_clean_install
PASS deferred_idempotency_final_row
PASS deferred_session_snapshot_final_row
PASS owner_membership_invariant
PASS owner_transfer_prohibited
PASS event_immutability
PASS snapshot_immutability
PASS event_sequence_continuity
PASS aggregate_version_continuity
PASS event_hash_chain
PASS snapshot_hash
PASS event_evidence_consistency
PASS task_completion_requires_verified_proof
PASS runtime_cannot_create_verified_evidence
PASS runtime_privilege_restrictions
PASS duplicate_idempotency
PASS idempotency_key_reuse_rejected
PASS concurrent_stale_context
PASS transaction_rollback
PASS ambiguous_commit_recovery
```

This is the expected output format, not a report of tests that have passed.

---

# 12. MCP Layer Reconciliation

The MCP layer must not report a successful write before the database transaction has committed.

## 12.1 Required mappings

| MCP tool | Database transaction | Important database checks | Success response timing |
|---|---|---|---|
| `pm_create_project` | Project + OWNER + PROJECT_CREATED + idempotency | Owner deferred trigger, event hash, sequence, idempotency final-state trigger | After COMMIT |
| `pm_start_session` | Session + SESSION_STARTED + snapshot + idempotency | Session snapshot final-state trigger, snapshot watermark, event hash | After COMMIT |
| `pm_create_objective` | Objective + OBJECTIVE_CREATED + idempotency | Registry, projection/event version | After COMMIT |
| `pm_create_decision` | Decision + DECISION_PROPOSED + idempotency | Initial PROPOSED state, registry, projection/event version | After COMMIT |
| `pm_approve_decision` | Decision update + DECISION_APPROVED + idempotency | Owner authorization, version, projection/event version | After COMMIT |
| `pm_create_task` | Task + TASK_CREATED + idempotency | Objective composite FK, registry, version | After COMMIT |
| `pm_register_evidence` | Evidence + optional task link + event + refs + idempotency | Evidence version, same-project FK, event/ref consistency | After COMMIT |
| `pm_update_task` | Task update + TASK_STATUS_CHANGED + idempotency | State transition, expected version, completion proof if DONE | After COMMIT |
| `pm_end_session` | Session completion + SESSION_COMPLETED + idempotency | Session owner, replay ordering, version | After COMMIT |

## 12.2 Stable errors

The server must translate database errors into stable application-level codes.

| Database/application condition | MCP error |
|---|---|
| Missing or invalid OAuth token | `UNAUTHENTICATED` |
| User not authorized | `ACCESS_DENIED` |
| Project absent or inaccessible | `PROJECT_NOT_FOUND` |
| Session not owned | `SESSION_NOT_FOUND` |
| Session completed | `SESSION_NOT_ACTIVE` |
| Expected sequence mismatch | `STALE_CONTEXT` |
| Aggregate version mismatch | `RECORD_VERSION_CONFLICT` |
| Same idempotency key, different request | `IDEMPOTENCY_KEY_REUSED` |
| Invalid state transition | `INVALID_STATE_TRANSITION` |
| Missing verified completion proof | `TASK_COMPLETION_EVIDENCE_REQUIRED` |
| Invalid cross-project reference | `CROSS_PROJECT_REFERENCE` |
| Deferred database invariant failure | `PERSISTENCE_CONSTRAINT_FAILED` |
| Unknown commit outcome | `PERSISTENCE_OUTCOME_UNKNOWN` |
| Event/hash integrity failure | `MEMORY_INTEGRITY_FAILURE` |
| Database unavailable | `MEMORY_UNAVAILABLE` |

Raw SQL errors and internal database details must not be exposed to the model.

## 12.3 Retry rules

- Retry an identical write only with the original idempotency key.
- Do not retry an operation with a new key after an ambiguous commit.
- Do not retry `STALE_CONTEXT` without refreshing project context.
- Do not retry `MEMORY_INTEGRITY_FAILURE` as an ordinary write.
- Do not return success based on an INSERT response before COMMIT.

---

# 13. Remaining Database Risks

The following issues are not resolved merely by the SQL corrections above.

## 13.1 Projection write boundary

The current runtime role has direct table-write privileges.

The strongest design is to make the application domain service the only ordinary writer and to add deferred projection/event correspondence validation.

A future database API boundary using narrowly scoped stored functions could reduce direct-DML exposure further.

## 13.2 Database identity versus OIDC identity

PostgreSQL does not independently validate the ChatGPT OAuth identity.

The backend must validate the token and map:

```text
(issuer, subject) → app_users.id
```

The model must never supply the actor identity.

## 13.3 Snapshot semantic correctness

The database can validate:

- Snapshot project.
- Snapshot sequence.
- Event hash at watermark.
- Snapshot content hash.
- Snapshot immutability.

It cannot prove that every field in `state_json` represents the exact projection state.

That requires deterministic snapshot construction and replay comparison.

## 13.4 Event truthfulness

A valid event hash proves only that the stored bytes match the calculated hash chain.

It does not prove that the recorded statement is true.

Evidence provenance and verification remain separate requirements.

## 13.5 First-slice completion policy

Because the first slice has no evidence-verification tool:

- Runtime evidence remains unverified or user-reported.
- The canonical task must remain READY or IN_PROGRESS.
- Task DONE must fail.

This is consistent with the A/B/C scenario.

## 13.6 Migration ownership

The complete migration must be reconstructed and reviewed with a dedicated object owner.

Creating `pm_migrator` without using it is insufficient.

## 13.7 Migration test execution

All proposed SQL remains NOT EXECUTED.

Only a real PostgreSQL 16+ clean-install test can establish:

- Syntax correctness.
- Trigger behavior.
- Deferred constraint behavior.
- Permission correctness.
- Transaction rollback behavior.
- Concurrent-write behavior.

---

# 14. Final Readiness Assessment

## 14.1 Are the two deferred-trigger defects resolved by the current repository version?

No.

The current functions read `NEW` fields that may represent incomplete original INSERT images.

They require the final-row lookup corrections in Sections 3.1 and 3.2.

## 14.2 Is the current Migration 0001 internally complete?

No.

The missing evidence version column is a direct runtime defect.

The event sequence allocator, event-reference validation, projection/event reverse validation, security-definer ownership, and privilege boundaries also require correction.

## 14.3 Can the current session-start transaction be accepted as reliable?

No.

The deferred session-snapshot trigger can reject the original NULL snapshot image.

## 14.4 Can the current idempotency protocol be accepted as reliable?

No.

The deferred idempotency trigger can reject the original incomplete reservation image.

## 14.5 Is the corrected SQL proven executable?

No.

**NOT EXECUTED.**

No PostgreSQL migration or test has been run in this audit.

## 14.6 Are DEC-01 through DEC-05 resolved?

No.

All five remain UNRESOLVED.

The PostgreSQL proposal does not constitute approval of DEC-02.

## 14.7 Final verdict

# NOT READY

The current `reply.md` still contains concrete database-level correctness defects.

The minimum required next technical milestone is:

**Produce one integrated Migration 0001 revision containing the deferred-trigger final-row corrections, evidence-version correction, database-owned sequence allocation, event-reference validation, projection/event reverse validation, owner-transfer prohibition, and corrected role ownership/security configuration. Then execute it against a disposable PostgreSQL 16+ database and run the adversarial test suite using the actual runtime role.**

Until that work is completed and evidenced, the architecture must not be described as PostgreSQL-validated or ready for formal implementation review.

No repository changes, commits, migrations, tests, deployments, or owner decisions are claimed.
