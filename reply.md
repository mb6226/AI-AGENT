# AI Project Manager
# Adversarial Technical Audit and Corrected First Vertical Slice Specification

**Audited document:** `mb6226/AI-AGENT`, `main`, `reply.md`  
**Reviewed blob SHA:** `336c36bf661d4ae42ff832d3908f8d3e7acfae61`  
**Audit scope:** PostgreSQL, event and snapshot integrity, transactions, idempotency, security, MCP contracts, A/B/C continuity, ChatGPT integration  
**Implementation status:** NOT STARTED  
**Migration execution:** NOT EXECUTED  
**Automated tests:** NOT EXECUTED  
**Actual ChatGPT integration:** NOT EXECUTED  
**Owner decisions DEC-01 through DEC-05:** UNRESOLVED

---

# 1. Executive Verdict

## 1.1 Final verdict

# NOT READY

The existing specification is a useful architectural proposal, but it does not yet provide a sufficiently precise and internally consistent implementation contract for the first vertical slice.

An experienced engineering team would still have to invent or decide important behavior while implementing it.

That is unacceptable for a document describing itself as complete and build-ready.

The principal reasons are:

1. Migration 0001 does not implement the deferred owner constraint.
2. Owner deletion and demotion are not actually prevented.
3. Event immutability is described, but the proposed trigger is not included in Migration 0001.
4. Snapshot immutability is not implemented.
5. The event hash is declared as a required field, but no executable mechanism calculates or validates it.
6. `projects.memory_sequence` and `projects.last_event_hash` have no implemented event-allocation mechanism.
7. The task completion trigger is described but absent from the migration.
8. No runtime database roles or permission restrictions are defined in executable SQL.
9. The event aggregate reference is polymorphic and lacks a database-enforced aggregate-existence relationship.
10. The event evidence references are not included in the hash calculation through a formally defined canonical representation.
11. Idempotency does not adequately handle concurrent duplicate requests and incomplete reservation states.
12. The proposed universal transaction order is inconsistent with operations such as project creation and session-start retries.
13. MCP inputs and outputs are examples, not complete strict JSON Schemas.
14. The A/B/C event sequence is arithmetically coherent, but some session, snapshot, idempotency, and context-version semantics are insufficiently defined.
15. The target ChatGPT account's ability to invoke write-enabled custom MCP tools is not established.

## 1.2 What is accepted

The following architectural decisions remain valid:

- AI Project Manager = Project Management Engine + Persistent Project Memory.
- Persistent Project Memory is mandatory.
- PostgreSQL is the proposed authoritative relational store, not an approved owner decision.
- Event history and mutable projections are separate concepts.
- Every conversation has an independent backend session.
- Project identity remains stable across conversations.
- State transitions and events must commit atomically.
- Evidence must have explicit relationships.
- Recovery must not depend on the previous ChatGPT transcript.
- Authorization must be enforced by the backend.
- Actual ChatGPT A/B/C acceptance is required separately from simulated tests.

The corrections below preserve this architecture.

## 1.3 Evidence labels used in this audit

| Label | Meaning |
|---|---|
| VERIFIED | Directly established from the inspected specification or current platform documentation |
| DEFECT | A concrete contradiction, omission, or incorrect guarantee |
| PROPOSED CORRECTION | A specific replacement design |
| APPLICATION GUARANTEE | Requires correct backend transaction or domain-service behavior |
| DATABASE GUARANTEE | Enforced by PostgreSQL constraints, triggers, or privileges |
| NOT EXECUTED | Requires real PostgreSQL, MCP, deployment, or ChatGPT testing |

---

# 2. Critical Defects

## CRIT-01 — Migration 0001 does not implement its claimed owner invariant

**Location:** Sections 8.3, 8.4, 20, 21, 31.

**Problem**

Migration 0001 creates `projects` and `project_members`, but it does not create the deferred constraint trigger described in Section 8.4.

The database therefore does not guarantee that the designated project owner is actually an OWNER member at transaction commit.

It also does not prevent deletion or demotion of the designated owner.

A prose instruction to insert an owner membership in the same transaction is not equivalent to a database invariant.

**Impact**

A committed project could have:

- No OWNER membership.
- An owner user who is not a project member.
- A designated owner whose membership was demoted.
- An owner membership that was deleted.

**Correction**

The replacement migration in Section 5 adds:

- A partial unique index permitting at most one OWNER per project.
- A deferred constraint trigger on `projects`.
- A deferred constraint trigger on `project_members`.
- Final-state validation at transaction commit.

Owner transfer remains outside the first slice. The database structure permits a future explicitly designed transfer transaction, but no owner-transfer MCP tool is included.

**Verification**

NOT EXECUTED. Required tests:

1. Insert project without owner membership; commit must fail.
2. Insert project and owner membership in one transaction; commit must succeed.
3. Delete designated owner membership; commit must fail.
4. Demote designated owner; commit must fail.
5. Attempt to create two OWNER memberships; unique constraint must fail.

## CRIT-02 — Event immutability is not implemented in Migration 0001

**Location:** Sections 8.3, 8.6, 21, 31.

**Problem**

The migration creates `memory_events`, but the proposed `reject_memory_event_mutation()` trigger appears only in later explanatory prose.

There is no executable `CREATE TRIGGER` in Migration 0001.

There are also no runtime permissions preventing event modification.

**Impact**

The claimed immutable event history is not established by the actual migration.

A runtime database identity with excessive privileges could update or delete historical events.

**Correction**

The replacement migration includes:

- A `BEFORE UPDATE OR DELETE` trigger.
- Runtime privileges excluding event UPDATE and DELETE.
- No runtime ownership of the event table.
- No runtime permission to alter the table or disable its trigger.

Corrections to historical facts must be appended as new events.

**Verification**

NOT EXECUTED. Attempt UPDATE and DELETE using the actual runtime database role. Both must fail.

## CRIT-03 — Snapshot immutability is absent

**Location:** Sections 10, 21, 31.

**Problem**

The specification calls snapshots immutable, but Migration 0001 does not create an immutability trigger or restrict runtime permissions.

**Impact**

A snapshot could be rewritten after creation while retaining its original identity and sequence.

This invalidates its value as a reproducible recovery checkpoint.

**Correction**

The replacement migration:

- Rejects snapshot UPDATE and DELETE.
- Calculates the snapshot hash during insertion.
- Validates that its watermark equals the current committed project sequence.
- Stores the event hash at the snapshot watermark.
- Restricts the runtime role to SELECT and INSERT.

**Verification**

NOT EXECUTED. Attempt snapshot UPDATE and DELETE using the runtime role. Both must fail.

## CRIT-04 — Event hash-chain calculation is not executable

**Location:** Sections 8.7, 9, 10, 11.

**Problem**

The current migration requires `event_hash`, but does not calculate it.

The specification also does not define an exact byte-for-byte canonical representation.

The following questions remain unanswered:

- Are UUIDs lowercase or uppercase?
- How are timestamps serialized?
- Is JSON object key order significant?
- Is whitespace significant?
- Are absent and null values different?
- Are evidence references included?
- Is the previous hash encoded as hexadecimal or raw bytes?
- Does the hash include the event ID?
- Which event fields are immutable inputs to the hash?

**Impact**

Two implementations could calculate different hashes for the same logical event.

A hash chain that cannot be reproduced independently is not a reliable integrity mechanism.

**Correction**

The replacement migration defines a PostgreSQL-generated canonical JSONB representation, using PostgreSQL 16 JSONB textual output and UTF-8 bytes.

The hash is:

`SHA-256(UTF8(canonical_event_jsonb::text))`

The canonical representation is versioned as `pm-event-v1`.

The database trigger:

1. Locks the project row.
2. Checks the expected next sequence.
3. Obtains the previous committed event hash.
4. Generates the canonical representation.
5. Calculates the hash.
6. Inserts the event.
7. Advances the project sequence and latest hash.

The exact canonical fields are defined in Section 6.

**Verification**

NOT EXECUTED. Required independent verification:

- Insert a known event.
- Read its canonical representation.
- Recalculate SHA-256 outside PostgreSQL.
- Compare byte-for-byte with `event_hash`.
- Recalculate the entire project chain.
- Verify that a modified payload causes validation failure.

## CRIT-05 — Project sequence allocation is only described

**Location:** Sections 8.3, 8.7, 11, 12.

**Problem**

`projects.memory_sequence` and `projects.last_event_hash` exist, but Migration 0001 does not provide an executable allocation mechanism.

The application is expected to update these fields, but the specification does not define one authoritative operation that guarantees:

- Exactly one increment per event.
- No committed sequence gaps.
- Correct previous-hash selection.
- Correct behavior under concurrent event insertion.
- Rollback of the sequence when an event insert fails.

**Impact**

Two concurrent writers could allocate the same sequence or calculate a hash from the wrong predecessor if application code is incorrect.

**Correction**

A database trigger now owns sequence allocation.

For each inserted event:

`NEW.project_sequence = projects.memory_sequence + 1`

The trigger locks the project row with `FOR UPDATE`, validates the sequence, calculates the hash, and updates the project's sequence and latest hash.

A transaction rollback reverses both the event insertion and the project update.

**Verification**

NOT EXECUTED. Test concurrent writers and forced transaction rollback.

## CRIT-06 — Task completion enforcement is missing from Migration 0001

**Location:** Sections 8.9, 13, 21, 31.

**Problem**

The specification says a task cannot become DONE without verified completion evidence.

However, Migration 0001 contains no task completion trigger.

It also permits a runtime writer to insert an evidence record with `verification_status = 'VERIFIED'` if the writer supplies the required metadata.

The database therefore cannot distinguish a real verification operation from a model-generated assertion.

**Impact**

A task could be marked DONE based on unverified or fabricated evidence.

**Correction**

The replacement migration:

- Adds a trigger preventing the runtime role from creating VERIFIED evidence.
- Adds a task transition trigger.
- Requires a same-project `COMPLETION_PROOF` relationship.
- Requires the linked evidence to be VERIFIED.
- Requires verifier, verification timestamp, and method.

No evidence-verification tool is included in the first slice.

Therefore, the first-slice runtime cannot create VERIFIED evidence and cannot mark the test task DONE.

That is intentional.

**Verification**

NOT EXECUTED. Test:

- DONE with no evidence: reject.
- DONE with USER_REPORTED evidence: reject.
- DONE with UNVERIFIED evidence: reject.
- DONE with verified completion proof created by an authorized verification path: accept.
- Runtime attempt to insert VERIFIED evidence: reject.

## CRIT-07 — Runtime database security is unspecified

**Location:** Sections 7, 8, 20, 21.

**Problem**

The specification says the runtime role must not own immutable tables or disable triggers, but does not define:

- Database roles.
- Role ownership.
- GRANT statements.
- REVOKE statements.
- Table-level permissions.
- Column-level permissions.
- Trigger execution privileges.
- Migration privileges.
- Runtime role membership.

**Impact**

The security model cannot be implemented from the migration.

**Correction**

The replacement migration creates:

- `pm_runtime`
- `pm_migrator`

Both are NOLOGIN roles.

The application login must be separately created by the deployment operator and granted membership in `pm_runtime`.

The application must connect using the runtime role.

The migration owner remains separate.

The runtime role does not receive:

- UPDATE or DELETE on events.
- UPDATE or DELETE on snapshots.
- UPDATE or DELETE on evidence.
- UPDATE or DELETE on project membership.
- Direct UPDATE on project sequence or event hash.
- DDL permissions.
- Trigger-management permissions.

**Verification**

NOT EXECUTED. Test with the exact deployed application login, not a superuser or migration owner.

---

# 3. High-Priority Defects

## HIGH-01 — Aggregate existence is not database-enforced

**Location:** Section 8.5.

`memory_events.aggregate_id` is polymorphic.

The current specification acknowledges that the application checks aggregate existence.

That is weaker than the stated database integrity objective.

**Correction**

The replacement migration adds a `project_records` registry.

Every project-scoped aggregate receives a registry row through an AFTER INSERT trigger.

Events reference:

`(project_id, aggregate_type, aggregate_id)`

through a composite foreign key.

This guarantees that an event cannot reference an aggregate registry entry that does not exist.

The registry is automatically populated for projects, sessions, objectives, decisions, tasks, and evidence.

The registry does not, by itself, prove that the current projection version matches the event version. A deferred constraint trigger performs that check.

## HIGH-02 — Snapshot consistency is described but not completely enforced

**Location:** Section 10.

The existing design correctly requires snapshot creation while holding the project lock.

However, it does not define a database rule that rejects a snapshot with an incorrect watermark.

**Correction**

The replacement migration checks that:

- The snapshot watermark equals `projects.memory_sequence`.
- The snapshot's event hash equals the project's latest event hash.
- The snapshot belongs to the same project.
- The session references a snapshot with the expected start sequence.

The application still has to build the snapshot state from a consistent projection view while holding the project lock.

PostgreSQL validates the watermark and hash relationship, not the semantic correctness of every field in the JSON document.

## HIGH-03 — Idempotency reservation and duplicate concurrency are incomplete

**Location:** Sections 12 and 16.

The existing table requires `project_id`, `event_id`, and `response_json` to exist immediately.

That is unsuitable for an idempotency reservation created before a project exists or before an event is appended.

The specification also does not fully define what happens when two requests with the same key arrive concurrently.

**Correction**

The replacement migration allows a transaction-local reservation with nullable result fields.

A deferred constraint trigger rejects any incomplete idempotency record at commit.

The unique key remains:

`(user_id, operation, idempotency_key)`

The application must insert the reservation using `INSERT ... ON CONFLICT DO NOTHING`.

A conflicting insert waits for the competing transaction to commit or roll back.

After the conflict resolves:

- If the original committed, read and return its stored response.
- If the original rolled back, the second transaction can create the reservation.
- If the request hash differs, return `IDEMPOTENCY_KEY_REUSED`.

No partial reservation can be committed.

## HIGH-04 — Idempotency replay ordering is incorrect for some operations

**Location:** Section 12.1.

The universal transaction order places session validation before idempotency lookup.

This can break a valid retry.

For example, `pm_end_session` may have committed successfully, but the response may have been lost. The retry uses the same key, but the session is now COMPLETED.

If session ACTIVE validation occurs before idempotency lookup, the backend rejects the retry instead of returning the original committed result.

**Correction**

For an existing project:

1. Authenticate.
2. Validate input.
3. Begin transaction.
4. Lock project.
5. Validate current project membership and operation-level authorization.
6. Look up or reserve idempotency key.
7. If a matching committed result exists, return it.
8. Only for a new operation, validate session status and context.
9. Validate aggregate version.
10. Execute the transition.
11. Persist event, projection, and idempotency result.
12. Commit.

The authorization check remains before replay so a user who has since lost access cannot retrieve private project data through an idempotency replay.

## HIGH-05 — Context snapshot and current sequence are conflated

**Location:** Sections 10, 12, 16.

A session snapshot is immutable and represents the state when the session started.

After the session performs its first write, the current project sequence advances.

If the backend requires the snapshot watermark to equal the current sequence on every subsequent write, the same session cannot perform a second write.

**Correction**

Separate these concepts:

- `context_snapshot_id`: immutable session-start recovery checkpoint.
- `expected_memory_sequence`: the latest project sequence observed by the caller.

Every write must verify:

1. The snapshot belongs to the current session and project.
2. The snapshot is the session's assigned starting snapshot.
3. The expected memory sequence equals the current project sequence under lock.

The expected sequence is updated from every successful write response.

The snapshot ID does not change.

## HIGH-06 — Evidence references and event hashing are inconsistent

**Location:** Sections 8.7, 13, 16.

The specification includes evidence references in the hash representation but creates relational evidence links after event insertion.

It does not define how the hash is calculated if the referenced rows do not yet exist.

**Correction**

Every event payload must contain an `evidence_ids` array.

The array must be sorted by UUID in canonical order.

The event hash includes that array.

The relational `event_evidence_refs` table is populated in the same transaction.

A deferred constraint trigger compares the payload's `evidence_ids` with the final relational references at commit.

The event hash therefore does not depend on insertion order of the junction rows.

## HIGH-07 — The MCP contracts are not implementation-complete

**Location:** Section 16.

The existing tool definitions use illustrative JSON objects.

They do not define:

- Required properties.
- Property types and formats.
- `additionalProperties: false`.
- Minimum and maximum lengths.
- Enum restrictions.
- UUID formats.
- Integer ranges.
- Exact response types.
- Error result structure.
- Output schemas.
- Tool annotations.
- Authorization rules for each tool.

**Correction**

Section 8 below supplies complete strict schemas through a shared schema registry and exact per-tool input/output definitions.

## HIGH-08 — The A/B/C test uses a stale session snapshot without defining the write rule

**Location:** Sections 16 and 18.

Conversation B starts with snapshot watermark 9, then updates the task at sequence 10.

That is correct.

But the specification must explicitly say that subsequent writes in B use expected sequence 10 while retaining snapshot 9.

**Correction**

The canonical A/B/C sequence is retained, with this distinction made explicit.

## HIGH-09 — Session lifecycle and stale-session interruption need a precise policy

**Location:** Sections 10 and 14.

The existing design says an old session may be interrupted during a new session start.

It does not specify whether this is one event, whether it happens before the new session event, or how the snapshot watermark is calculated.

**Correction**

For the canonical first-slice A/B/C test, sessions A and B are explicitly completed.

No automatic interruption event is needed.

For future stale-session recovery, the operation must:

1. Lock the project.
2. Identify the stale active session.
3. Update its status and version.
4. Append SESSION_INTERRUPTED.
5. Advance project sequence.
6. Create the new session.
7. Append SESSION_STARTED.
8. Create the new snapshot at the new sequence.

Each event consumes exactly one sequence.

This behavior is not used in the canonical A/B/C sequence.

---

# 4. Corrected Database Guarantees

The corrected design distinguishes five enforcement layers.

| Guarantee | PostgreSQL constraint/trigger | Database permissions | Application transaction | Recovery service |
|---|---:|---:|---:|---:|
| Unique OIDC identity | Yes | — | Identity resolution | — |
| Project membership uniqueness | Yes | Yes | Yes | — |
| Designated owner membership | Deferred trigger | Yes | Yes | — |
| Prevent owner deletion/demotion | Deferred trigger | Yes | Yes | — |
| Project-scoped record references | Composite FKs | Yes | Yes | — |
| Event aggregate existence | Registry FK | Yes | Registry creation | — |
| Event sequence uniqueness | Unique constraint | Yes | Yes | Sequence verification |
| Event sequence allocation | Trigger | Yes | Project lock | Chain validation |
| Event hash calculation | Trigger | Yes | Payload canonicalization | Recalculation |
| Event immutability | Trigger | Yes | — | Detect tampering |
| Snapshot immutability | Trigger | Yes | — | Detect tampering |
| Snapshot watermark | Trigger | Yes | Snapshot creation | Validate/rebuild |
| Snapshot state correctness | No complete semantic proof | Yes | Yes | Replay comparison |
| Event evidence reference consistency | Deferred trigger | Yes | Yes | Validate |
| Aggregate version continuity | Trigger | Yes | Yes | Replay |
| Projection/event version match | Deferred trigger | Yes | Yes | Replay comparison |
| Decision approval actor is OWNER | Trigger/FK | Yes | Explicit approval | Audit |
| Task DONE has verified proof | Trigger | Yes | Domain transition | Audit |
| Atomic projection/event write | Transaction boundary | Yes | Yes | Replay |
| Idempotency uniqueness | Unique constraint | Yes | Reservation protocol | Operation lookup |
| Idempotency response completeness | Deferred trigger | Yes | Same transaction | Operation lookup |
| OAuth token validity | No | — | Auth middleware | — |
| User role authorization | Membership FK plus domain checks | Yes | Yes | Audit |
| Session ownership | Composite FK | Yes | Yes | Recovery |
| ChatGPT conversation independence | No | — | New session per conversation | A/B/C test |

**Important limitation:** PostgreSQL cannot prove that a natural-language claim is true. It can prove that a particular authenticated user recorded a particular event and that the event has not been silently rewritten through the normal runtime path.

A hash chain is an integrity mechanism, not a truth oracle.

---

# 5. Corrected Executable Migration 0001

## 5.1 Migration assumptions

The following SQL targets PostgreSQL 16 or later.

It is a proposed migration, not an executed migration.

The migration assumes:

- The migration connection has permission to create roles.
- The migration connection can install `pgcrypto`.
- The migration runs under a dedicated schema/table owner.
- The runtime application connects through a login role that is granted membership in `pm_runtime`.
- The application sets its effective role to `pm_runtime`.
- The application does not connect as a superuser or table owner.

A deployment operator must separately create the application login and grant it membership in `pm_runtime`.

## 5.2 Corrected SQL

```sql
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'pm_runtime'
    ) THEN
        CREATE ROLE pm_runtime NOLOGIN;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'pm_migrator'
    ) THEN
        CREATE ROLE pm_migrator NOLOGIN;
    END IF;
END;
$$;

CREATE SCHEMA IF NOT EXISTS pm;

REVOKE ALL ON SCHEMA pm FROM PUBLIC;
GRANT USAGE ON SCHEMA pm TO pm_runtime;

SET search_path = pm, public, pg_catalog;

-- =====================================================
-- 1. USERS
-- =====================================================

CREATE TABLE app_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    oidc_issuer TEXT NOT NULL,
    oidc_subject TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (oidc_issuer, oidc_subject)
);

-- =====================================================
-- 2. PROJECTS
-- =====================================================

CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 200),
    slug TEXT NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,79}$'),
    description TEXT,

    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'ARCHIVED')),

    owner_user_id UUID NOT NULL REFERENCES app_users(id),

    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    memory_sequence BIGINT NOT NULL DEFAULT 0
        CHECK (memory_sequence >= 0),

    last_event_hash BYTEA,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (owner_user_id, slug),
    UNIQUE (id, owner_user_id),

    CHECK (
        last_event_hash IS NULL
        OR octet_length(last_event_hash) = 32
    )
);

-- =====================================================
-- 3. MEMBERS
-- =====================================================

CREATE TABLE project_members (
    project_id UUID NOT NULL REFERENCES projects(id),
    user_id UUID NOT NULL REFERENCES app_users(id),

    role TEXT NOT NULL
        CHECK (role IN ('OWNER', 'EDITOR', 'VIEWER')),

    added_by UUID,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, user_id),

    FOREIGN KEY (project_id, added_by)
        REFERENCES project_members(project_id, user_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE UNIQUE INDEX uq_one_owner_per_project
    ON project_members(project_id)
    WHERE role = 'OWNER';

-- =====================================================
-- 4. AGGREGATE REGISTRY
-- =====================================================

CREATE TABLE project_records (
    project_id UUID NOT NULL REFERENCES projects(id),

    record_type TEXT NOT NULL
        CHECK (
            record_type IN (
                'PROJECT',
                'SESSION',
                'OBJECTIVE',
                'DECISION',
                'TASK',
                'EVIDENCE'
            )
        ),

    record_id UUID NOT NULL,

    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, record_type, record_id)
);

-- =====================================================
-- 5. SESSIONS
-- =====================================================

CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,
    user_id UUID NOT NULL,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'ACTIVE',
                'COMPLETED',
                'INTERRUPTED',
                'RECOVERY_REQUIRED'
            )
        ),

    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    start_memory_sequence BIGINT NOT NULL
        CHECK (start_memory_sequence > 0),

    context_snapshot_id UUID,

    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at TIMESTAMPTZ,

    last_acknowledged_event_id UUID,
    next_action TEXT,

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, user_id)
        REFERENCES project_members(project_id, user_id),

    CHECK (
        (status = 'ACTIVE' AND ended_at IS NULL)
        OR
        (status <> 'ACTIVE' AND ended_at IS NOT NULL)
    )
);

-- =====================================================
-- 6. OBJECTIVES
-- =====================================================

CREATE TABLE objectives (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL,

    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 300),
    description TEXT,

    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),

    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    created_by UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (project_id, created_by)
        REFERENCES project_members(project_id, user_id)
);

-- =====================================================
-- 7. DECISIONS
-- =====================================================

CREATE TABLE decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL,

    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 300),
    rationale TEXT,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'PROPOSED',
                'APPROVED',
                'REJECTED',
                'SUPERSEDED',
                'WITHDRAWN'
            )
        ),

    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    proposed_by UUID NOT NULL,

    approved_by UUID,
    approved_at TIMESTAMPTZ,
    approval_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (project_id, proposed_by)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, approved_by)
        REFERENCES project_members(project_id, user_id),

    CHECK (
        (
            status = 'APPROVED'
            AND approved_by IS NOT NULL
            AND approved_at IS NOT NULL
        )
        OR
        (
            status <> 'APPROVED'
            AND approved_by IS NULL
            AND approved_at IS NULL
            AND approval_note IS NULL
        )
    )
);

-- =====================================================
-- 8. TASKS
-- =====================================================

CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL,
    objective_id UUID NOT NULL,

    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 300),
    description TEXT,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'BACKLOG',
                'READY',
                'IN_PROGRESS',
                'BLOCKED',
                'IN_REVIEW',
                'DONE',
                'CANCELLED'
            )
        ),

    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    created_by UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, objective_id)
        REFERENCES objectives(project_id, id),

    FOREIGN KEY (project_id, created_by)
        REFERENCES project_members(project_id, user_id)
);

-- =====================================================
-- 9. EVIDENCE
-- =====================================================

CREATE TABLE evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL,

    evidence_type TEXT NOT NULL,
    source_type TEXT NOT NULL,

    source_ref TEXT,
    description TEXT NOT NULL,

    content_sha256 BYTEA,

    observed_at TIMESTAMPTZ,

    verification_status TEXT NOT NULL
        CHECK (
            verification_status IN (
                'USER_REPORTED',
                'UNVERIFIED',
                'VERIFIED',
                'UNAVAILABLE',
                'REJECTED'
            )
        ),

    verification_method TEXT,
    verified_by UUID,
    verified_at TIMESTAMPTZ,

    registered_by UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (project_id, registered_by)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, verified_by)
        REFERENCES project_members(project_id, user_id),

    CHECK (
        content_sha256 IS NULL
        OR octet_length(content_sha256) = 32
    ),

    CHECK (
        (
            verification_status = 'VERIFIED'
            AND verified_by IS NOT NULL
            AND verified_at IS NOT NULL
            AND verification_method IS NOT NULL
        )
        OR
        (
            verification_status <> 'VERIFIED'
            AND verified_by IS NULL
            AND verified_at IS NULL
            AND verification_method IS NULL
        )
    )
);

-- =====================================================
-- 10. EVIDENCE RELATIONSHIPS
-- =====================================================

CREATE TABLE objective_evidence (
    project_id UUID NOT NULL,
    objective_id UUID NOT NULL,
    evidence_id UUID NOT NULL,
    relationship_type TEXT NOT NULL DEFAULT 'SUPPORTS',

    PRIMARY KEY (project_id, objective_id, evidence_id),

    FOREIGN KEY (project_id, objective_id)
        REFERENCES objectives(project_id, id),

    FOREIGN KEY (project_id, evidence_id)
        REFERENCES evidence(project_id, id)
);

CREATE TABLE decision_evidence (
    project_id UUID NOT NULL,
    decision_id UUID NOT NULL,
    evidence_id UUID NOT NULL,
    relationship_type TEXT NOT NULL DEFAULT 'SUPPORTS',

    PRIMARY KEY (project_id, decision_id, evidence_id),

    FOREIGN KEY (project_id, decision_id)
        REFERENCES decisions(project_id, id),

    FOREIGN KEY (project_id, evidence_id)
        REFERENCES evidence(project_id, id)
);

CREATE TABLE task_evidence (
    project_id UUID NOT NULL,
    task_id UUID NOT NULL,
    evidence_id UUID NOT NULL,

    relationship_type TEXT NOT NULL
        CHECK (
            relationship_type IN (
                'SUPPORTS',
                'COMPLETION_PROOF',
                'BLOCKER'
            )
        ),

    linked_by UUID NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, task_id, evidence_id),

    FOREIGN KEY (project_id, task_id)
        REFERENCES tasks(project_id, id),

    FOREIGN KEY (project_id, evidence_id)
        REFERENCES evidence(project_id, id),

    FOREIGN KEY (project_id, linked_by)
        REFERENCES project_members(project_id, user_id)
);

-- =====================================================
-- 11. EVENTS
-- =====================================================

CREATE TABLE memory_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    project_sequence BIGINT NOT NULL CHECK (project_sequence > 0),

    event_type TEXT NOT NULL
        CHECK (
            event_type IN (
                'PROJECT_CREATED',
                'SESSION_STARTED',
                'SESSION_COMPLETED',
                'SESSION_INTERRUPTED',
                'OBJECTIVE_CREATED',
                'DECISION_PROPOSED',
                'DECISION_APPROVED',
                'TASK_CREATED',
                'TASK_STATUS_CHANGED',
                'EVIDENCE_REGISTERED'
            )
        ),

    event_schema_version INTEGER NOT NULL
        CHECK (event_schema_version > 0),

    aggregate_type TEXT NOT NULL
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

    aggregate_id UUID NOT NULL,

    aggregate_version INTEGER NOT NULL CHECK (aggregate_version > 0),
    event_index SMALLINT NOT NULL DEFAULT 1 CHECK (event_index > 0),

    actor_user_id UUID NOT NULL,
    session_id UUID,

    payload JSONB NOT NULL
        CHECK (jsonb_typeof(payload) = 'object'),

    idempotency_key TEXT NOT NULL,
    correlation_id UUID NOT NULL,

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_time TIMESTAMPTZ,

    previous_event_hash BYTEA,
    event_hash BYTEA NOT NULL DEFAULT decode(repeat('00', 32), 'hex'),

    UNIQUE (project_id, event_id),
    UNIQUE (project_id, project_sequence),

    UNIQUE (
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index
    ),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (project_id, actor_user_id)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, session_id)
        REFERENCES sessions(project_id, id),

    FOREIGN KEY (project_id, aggregate_type, aggregate_id)
        REFERENCES project_records(project_id, record_type, record_id),

    CHECK (
        previous_event_hash IS NULL
        OR octet_length(previous_event_hash) = 32
    ),

    CHECK (octet_length(event_hash) = 32)
);

-- =====================================================
-- 12. EVENT EVIDENCE REFERENCES
-- =====================================================

CREATE TABLE event_evidence_refs (
    project_id UUID NOT NULL,
    event_id UUID NOT NULL,
    evidence_id UUID NOT NULL,

    PRIMARY KEY (project_id, event_id, evidence_id),

    FOREIGN KEY (project_id, event_id)
        REFERENCES memory_events(project_id, event_id),

    FOREIGN KEY (project_id, evidence_id)
        REFERENCES evidence(project_id, id)
);

-- =====================================================
-- 13. SNAPSHOTS
-- =====================================================

CREATE TABLE memory_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    memory_sequence BIGINT NOT NULL CHECK (memory_sequence > 0),

    snapshot_schema_version INTEGER NOT NULL
        CHECK (snapshot_schema_version > 0),

    state_json JSONB NOT NULL
        CHECK (jsonb_typeof(state_json) = 'object'),

    state_sha256 BYTEA NOT NULL
        DEFAULT decode(repeat('00', 32), 'hex'),

    event_hash_at_watermark BYTEA NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),
    UNIQUE (project_id, memory_sequence),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    CHECK (octet_length(state_sha256) = 32),
    CHECK (octet_length(event_hash_at_watermark) = 32)
);

ALTER TABLE sessions
ADD CONSTRAINT fk_session_snapshot
FOREIGN KEY (project_id, context_snapshot_id)
REFERENCES memory_snapshots(project_id, id)
DEFERRABLE INITIALLY DEFERRED;

ALTER TABLE sessions
ADD CONSTRAINT fk_session_last_event
FOREIGN KEY (project_id, last_acknowledged_event_id)
REFERENCES memory_events(project_id, event_id)
DEFERRABLE INITIALLY DEFERRED;

-- =====================================================
-- 14. IDEMPOTENCY
-- =====================================================

CREATE TABLE idempotency_requests (
    user_id UUID NOT NULL REFERENCES app_users(id),

    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,

    request_sha256 BYTEA NOT NULL,

    project_id UUID,
    event_id UUID,
    response_json JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (user_id, operation, idempotency_key),

    FOREIGN KEY (project_id, event_id)
        REFERENCES memory_events(project_id, event_id)
        DEFERRABLE INITIALLY DEFERRED,

    CHECK (octet_length(request_sha256) = 32)
);

-- =====================================================
-- 15. REGISTRY POPULATION
-- =====================================================

CREATE OR REPLACE FUNCTION register_project_record()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pm, public, pg_catalog
AS $$
DECLARE
    v_project_id UUID;
    v_record_type TEXT;
BEGIN
    IF TG_TABLE_NAME = 'projects' THEN
        v_project_id := NEW.id;
        v_record_type := 'PROJECT';
    ELSE
        v_project_id := NEW.project_id;
        v_record_type := CASE TG_TABLE_NAME
            WHEN 'sessions' THEN 'SESSION'
            WHEN 'objectives' THEN 'OBJECTIVE'
            WHEN 'decisions' THEN 'DECISION'
            WHEN 'tasks' THEN 'TASK'
            WHEN 'evidence' THEN 'EVIDENCE'
        END;
    END IF;

    INSERT INTO project_records(project_id, record_type, record_id)
    VALUES (v_project_id, v_record_type, NEW.id);

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_project_registry
AFTER INSERT ON projects
FOR EACH ROW EXECUTE FUNCTION register_project_record();

CREATE TRIGGER trg_session_registry
AFTER INSERT ON sessions
FOR EACH ROW EXECUTE FUNCTION register_project_record();

CREATE TRIGGER trg_objective_registry
AFTER INSERT ON objectives
FOR EACH ROW EXECUTE FUNCTION register_project_record();

CREATE TRIGGER trg_decision_registry
AFTER INSERT ON decisions
FOR EACH ROW EXECUTE FUNCTION register_project_record();

CREATE TRIGGER trg_task_registry
AFTER INSERT ON tasks
FOR EACH ROW EXECUTE FUNCTION register_project_record();

CREATE TRIGGER trg_evidence_registry
AFTER INSERT ON evidence
FOR EACH ROW EXECUTE FUNCTION register_project_record();

-- =====================================================
-- 16. OWNER MEMBERSHIP INVARIANT
-- =====================================================

CREATE OR REPLACE FUNCTION assert_project_owner_membership()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_project_id UUID;
    v_owner UUID;
BEGIN
    IF TG_TABLE_NAME = 'projects' THEN
        v_project_id := COALESCE(NEW.id, OLD.id);
    ELSE
        v_project_id := COALESCE(NEW.project_id, OLD.project_id);
    END IF;

    SELECT owner_user_id
      INTO v_owner
      FROM projects
     WHERE id = v_project_id;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM project_members
         WHERE project_id = v_project_id
           AND user_id = v_owner
           AND role = 'OWNER'
    ) THEN
        RAISE EXCEPTION
            'Project % must have its designated OWNER membership',
            v_project_id
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_project_owner_check
AFTER INSERT OR UPDATE OF owner_user_id ON projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION assert_project_owner_membership();

CREATE CONSTRAINT TRIGGER trg_member_owner_check
AFTER INSERT OR UPDATE OR DELETE ON project_members
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION assert_project_owner_membership();

-- =====================================================
-- 17. EVENT IMMUTABILITY
-- =====================================================

CREATE OR REPLACE FUNCTION reject_immutable_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        '% is immutable; append a correction instead',
        TG_TABLE_NAME
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_events_immutable
BEFORE UPDATE OR DELETE ON memory_events
FOR EACH ROW EXECUTE FUNCTION reject_immutable_mutation();

CREATE TRIGGER trg_snapshots_immutable
BEFORE UPDATE OR DELETE ON memory_snapshots
FOR EACH ROW EXECUTE FUNCTION reject_immutable_mutation();

CREATE TRIGGER trg_evidence_immutable
BEFORE UPDATE OR DELETE ON evidence
FOR EACH ROW EXECUTE FUNCTION reject_immutable_mutation();

-- =====================================================
-- 18. RUNTIME CANNOT ASSERT VERIFIED EVIDENCE
-- =====================================================

CREATE OR REPLACE FUNCTION reject_runtime_verified_evidence()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF current_user = 'pm_runtime'
       AND NEW.verification_status = 'VERIFIED' THEN
        RAISE EXCEPTION
            'Runtime role cannot create VERIFIED evidence'
            USING ERRCODE = '42501';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_evidence_verification_authority
BEFORE INSERT ON evidence
FOR EACH ROW
EXECUTE FUNCTION reject_runtime_verified_evidence();

-- =====================================================
-- 19. DECISION APPROVAL AUTHORIZATION
-- =====================================================

CREATE OR REPLACE FUNCTION enforce_decision_approval()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'APPROVED' THEN
        IF NEW.approved_by IS NULL OR NEW.approved_at IS NULL THEN
            RAISE EXCEPTION 'Approval metadata is required'
                USING ERRCODE = '23514';
        END IF;

        IF NOT EXISTS (
            SELECT 1
              FROM project_members
             WHERE project_id = NEW.project_id
               AND user_id = NEW.approved_by
               AND role = 'OWNER'
        ) THEN
            RAISE EXCEPTION 'Decision approver must be project OWNER'
                USING ERRCODE = '42501';
        END IF;

        IF TG_OP = 'UPDATE' AND OLD.status <> 'PROPOSED' THEN
            RAISE EXCEPTION
                'Only PROPOSED decisions can be approved'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_decision_approval
BEFORE INSERT OR UPDATE ON decisions
FOR EACH ROW
EXECUTE FUNCTION enforce_decision_approval();

-- =====================================================
-- 20. TASK COMPLETION PROOF
-- =====================================================

CREATE OR REPLACE FUNCTION enforce_task_completion_evidence()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'DONE'
       AND (TG_OP = 'INSERT' OR OLD.status <> 'DONE') THEN

        IF NOT EXISTS (
            SELECT 1
              FROM task_evidence te
              JOIN evidence e
                ON e.project_id = te.project_id
               AND e.id = te.evidence_id
             WHERE te.project_id = NEW.project_id
               AND te.task_id = NEW.id
               AND te.relationship_type = 'COMPLETION_PROOF'
               AND e.verification_status = 'VERIFIED'
               AND e.verified_by IS NOT NULL
               AND e.verified_at IS NOT NULL
               AND e.verification_method IS NOT NULL
        ) THEN
            RAISE EXCEPTION
                'Task DONE requires verified completion evidence'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_task_completion_proof
BEFORE INSERT OR UPDATE OF status ON tasks
FOR EACH ROW
EXECUTE FUNCTION enforce_task_completion_evidence();

-- =====================================================
-- 21. EVENT HASH AND PROJECT SEQUENCE
-- =====================================================

CREATE OR REPLACE FUNCTION prepare_memory_event()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pm, public, pg_catalog
AS $$
DECLARE
    v_sequence BIGINT;
    v_previous_hash BYTEA;
    v_last_version INTEGER;
    v_last_index SMALLINT;
    v_canonical JSONB;
BEGIN
    SELECT memory_sequence, last_event_hash
      INTO v_sequence, v_previous_hash
      FROM projects
     WHERE id = NEW.project_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Project does not exist';
    END IF;

    IF NEW.project_sequence <> v_sequence + 1 THEN
        RAISE EXCEPTION
            'Expected project sequence %, received %',
            v_sequence + 1,
            NEW.project_sequence
            USING ERRCODE = '40001';
    END IF;

    NEW.previous_event_hash := v_previous_hash;

    SELECT aggregate_version, event_index
      INTO v_last_version, v_last_index
      FROM memory_events
     WHERE project_id = NEW.project_id
       AND aggregate_type = NEW.aggregate_type
       AND aggregate_id = NEW.aggregate_id
     ORDER BY project_sequence DESC
     LIMIT 1;

    IF NOT FOUND THEN
        IF NEW.aggregate_version <> 1 OR NEW.event_index <> 1 THEN
            RAISE EXCEPTION 'First aggregate event must be version 1/index 1';
        END IF;
    ELSE
        IF NEW.aggregate_version = v_last_version THEN
            IF NEW.event_index <> v_last_index + 1 THEN
                RAISE EXCEPTION 'Aggregate event index is not contiguous';
            END IF;
        ELSIF NEW.aggregate_version = v_last_version + 1 THEN
            IF NEW.event_index <> 1 THEN
                RAISE EXCEPTION 'New aggregate version must start at index 1';
            END IF;
        ELSE
            RAISE EXCEPTION 'Aggregate version is not contiguous';
        END IF;
    END IF;

    v_canonical := jsonb_build_object(
        'canonical_format', 'pm-event-v1',
        'event_id', NEW.event_id::text,
        'project_id', NEW.project_id::text,
        'project_sequence', NEW.project_sequence,
        'event_type', NEW.event_type,
        'event_schema_version', NEW.event_schema_version,
        'aggregate_type', NEW.aggregate_type,
        'aggregate_id', NEW.aggregate_id::text,
        'aggregate_version', NEW.aggregate_version,
        'event_index', NEW.event_index,
        'actor_user_id', NEW.actor_user_id::text,
        'session_id', NEW.session_id::text,
        'payload', NEW.payload,
        'idempotency_key', NEW.idempotency_key,
        'correlation_id', NEW.correlation_id::text,
        'recorded_at_utc',
            to_char(
                NEW.recorded_at AT TIME ZONE 'UTC',
                'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
            ),
        'valid_time_utc',
            CASE
                WHEN NEW.valid_time IS NULL THEN NULL
                ELSE to_char(
                    NEW.valid_time AT TIME ZONE 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                )
            END,
        'previous_event_hash',
            CASE
                WHEN v_previous_hash IS NULL THEN NULL
                ELSE encode(v_previous_hash, 'hex')
            END
    );

    NEW.event_hash := digest(
        convert_to(v_canonical::text, 'UTF8'),
        'sha256'
    );

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION advance_project_event_watermark()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pm, public, pg_catalog
AS $$
BEGIN
    UPDATE projects
       SET memory_sequence = NEW.project_sequence,
           last_event_hash = NEW.event_hash,
           updated_at = now()
     WHERE id = NEW.project_id;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_prepare_event
BEFORE INSERT ON memory_events
FOR EACH ROW
EXECUTE FUNCTION prepare_memory_event();

CREATE TRIGGER trg_advance_project_sequence
AFTER INSERT ON memory_events
FOR EACH ROW
EXECUTE FUNCTION advance_project_event_watermark();

-- =====================================================
-- 22. EVENT EVIDENCE CONSISTENCY
-- =====================================================

CREATE OR REPLACE FUNCTION validate_event_evidence_refs()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_expected JSONB;
    v_actual JSONB;
BEGIN
    v_expected := COALESCE(NEW.payload -> 'evidence_ids', '[]'::jsonb);

    IF jsonb_typeof(v_expected) <> 'array' THEN
        RAISE EXCEPTION 'payload.evidence_ids must be an array';
    END IF;

    SELECT COALESCE(
        jsonb_agg(evidence_id::text ORDER BY evidence_id),
        '[]'::jsonb
    )
      INTO v_actual
      FROM event_evidence_refs
     WHERE project_id = NEW.project_id
       AND event_id = NEW.event_id;

    IF v_expected <> v_actual THEN
        RAISE EXCEPTION
            'Event evidence payload does not match relational references'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_event_evidence_consistency
AFTER INSERT ON memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_event_evidence_refs();

-- =====================================================
-- 23. EVENT/PROJECTION VERSION CONSISTENCY
-- =====================================================

CREATE OR REPLACE FUNCTION validate_event_projection_version()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_table TEXT;
    v_version INTEGER;
BEGIN
    v_table := CASE NEW.aggregate_type
        WHEN 'PROJECT' THEN 'projects'
        WHEN 'SESSION' THEN 'sessions'
        WHEN 'OBJECTIVE' THEN 'objectives'
        WHEN 'DECISION' THEN 'decisions'
        WHEN 'TASK' THEN 'tasks'
        WHEN 'EVIDENCE' THEN 'evidence'
    END;

    EXECUTE format(
        'SELECT version FROM pm.%I WHERE id = $1 AND '
        || CASE
            WHEN NEW.aggregate_type = 'PROJECT' THEN 'id = $1'
            ELSE 'project_id = $2'
           END,
        v_table
    )
    INTO v_version
    USING NEW.aggregate_id, NEW.project_id;

    IF v_version IS NULL OR v_version <> NEW.aggregate_version THEN
        RAISE EXCEPTION
            'Event aggregate version does not match projection version'
            USING ERRCODE = '23514';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_event_projection_version
AFTER INSERT ON memory_events
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_event_projection_version();

-- =====================================================
-- 24. SNAPSHOT HASH AND WATERMARK
-- =====================================================

CREATE OR REPLACE FUNCTION prepare_snapshot()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pm, public, pg_catalog
AS $$
DECLARE
    v_sequence BIGINT;
    v_hash BYTEA;
    v_canonical JSONB;
BEGIN
    SELECT memory_sequence, last_event_hash
      INTO v_sequence, v_hash
      FROM projects
     WHERE id = NEW.project_id
     FOR UPDATE;

    IF NEW.memory_sequence <> v_sequence THEN
        RAISE EXCEPTION
            'Snapshot watermark must equal current project sequence';
    END IF;

    IF v_hash IS NULL THEN
        RAISE EXCEPTION 'Cannot snapshot a project without an event';
    END IF;

    IF NEW.event_hash_at_watermark <> v_hash THEN
        RAISE EXCEPTION 'Snapshot event hash does not match project watermark';
    END IF;

    v_canonical := jsonb_build_object(
        'canonical_format', 'pm-snapshot-v1',
        'project_id', NEW.project_id::text,
        'memory_sequence', NEW.memory_sequence,
        'snapshot_schema_version', NEW.snapshot_schema_version,
        'state_json', NEW.state_json,
        'event_hash_at_watermark', encode(v_hash, 'hex')
    );

    NEW.state_sha256 := digest(
        convert_to(v_canonical::text, 'UTF8'),
        'sha256'
    );

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_prepare_snapshot
BEFORE INSERT ON memory_snapshots
FOR EACH ROW
EXECUTE FUNCTION prepare_snapshot();

-- =====================================================
-- 25. SESSION SNAPSHOT CONSISTENCY
-- =====================================================

CREATE OR REPLACE FUNCTION validate_session_snapshot()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_watermark BIGINT;
BEGIN
    IF NEW.context_snapshot_id IS NULL THEN
        RAISE EXCEPTION 'Committed session must reference a snapshot';
    END IF;

    SELECT memory_sequence
      INTO v_watermark
      FROM memory_snapshots
     WHERE project_id = NEW.project_id
       AND id = NEW.context_snapshot_id;

    IF NOT FOUND OR v_watermark <> NEW.start_memory_sequence THEN
        RAISE EXCEPTION
            'Session snapshot watermark must equal session start sequence';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_session_snapshot_check
AFTER INSERT OR UPDATE ON sessions
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_session_snapshot();

-- =====================================================
-- 26. IDEMPOTENCY COMPLETENESS
-- =====================================================

CREATE OR REPLACE FUNCTION validate_idempotency_completion()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.project_id IS NULL
       OR NEW.event_id IS NULL
       OR NEW.response_json IS NULL THEN
        RAISE EXCEPTION
            'Idempotency reservation cannot commit incomplete'
            USING ERRCODE = '23514';
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM memory_events
         WHERE project_id = NEW.project_id
           AND event_id = NEW.event_id
    ) THEN
        RAISE EXCEPTION 'Idempotency event reference is invalid';
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_idempotency_complete
AFTER INSERT OR UPDATE ON idempotency_requests
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_idempotency_completion();

-- =====================================================
-- 27. INDEXES
-- =====================================================

CREATE INDEX idx_events_project_sequence
    ON memory_events(project_id, project_sequence);

CREATE INDEX idx_events_aggregate
    ON memory_events(
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index
    );

CREATE INDEX idx_sessions_project_user
    ON sessions(project_id, user_id, started_at DESC);

CREATE INDEX idx_tasks_project_status
    ON tasks(project_id, status);

CREATE INDEX idx_evidence_project_created
    ON evidence(project_id, created_at DESC);

CREATE INDEX idx_snapshots_project_sequence
    ON memory_snapshots(project_id, memory_sequence DESC);

CREATE INDEX idx_idempotency_created
    ON idempotency_requests(created_at);

-- =====================================================
-- 28. RUNTIME PERMISSIONS
-- =====================================================

REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM PUBLIC;

REVOKE ALL ON ALL TABLES IN SCHEMA pm FROM pm_runtime;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA pm FROM pm_runtime;

GRANT SELECT, INSERT ON app_users TO pm_runtime;

GRANT SELECT, INSERT ON projects TO pm_runtime;

GRANT SELECT, INSERT ON project_members TO pm_runtime;

GRANT SELECT ON project_records TO pm_runtime;

GRANT SELECT, INSERT, UPDATE ON sessions TO pm_runtime;

GRANT SELECT, INSERT ON objectives TO pm_runtime;
GRANT UPDATE (title, description, status, version, updated_at)
    ON objectives TO pm_runtime;

GRANT SELECT, INSERT ON decisions TO pm_runtime;
GRANT UPDATE (
    status,
    version,
    approved_by,
    approved_at,
    approval_note,
    updated_at
) ON decisions TO pm_runtime;

GRANT SELECT, INSERT ON tasks TO pm_runtime;
GRANT UPDATE (status, version, updated_at)
    ON tasks TO pm_runtime;

GRANT SELECT, INSERT ON evidence TO pm_runtime;

GRANT SELECT, INSERT ON objective_evidence TO pm_runtime;
GRANT SELECT, INSERT ON decision_evidence TO pm_runtime;
GRANT SELECT, INSERT ON task_evidence TO pm_runtime;

GRANT SELECT, INSERT ON memory_events TO pm_runtime;
GRANT SELECT, INSERT ON event_evidence_refs TO pm_runtime;

GRANT SELECT, INSERT ON memory_snapshots TO pm_runtime;

GRANT SELECT, INSERT, UPDATE ON idempotency_requests TO pm_runtime;

REVOKE UPDATE, DELETE ON memory_events FROM pm_runtime;
REVOKE UPDATE, DELETE ON memory_snapshots FROM pm_runtime;
REVOKE UPDATE, DELETE ON evidence FROM pm_runtime;
REVOKE UPDATE, DELETE ON project_members FROM pm_runtime;
REVOKE UPDATE, DELETE ON project_records FROM pm_runtime;

REVOKE UPDATE (memory_sequence, last_event_hash)
    ON projects FROM pm_runtime;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA pm FROM PUBLIC;

COMMIT;
```

## 5.3 Important migration review notes

The migration is a corrected implementation proposal, not proof of executable correctness.

Before it can be approved, the implementation team must specifically validate the following PostgreSQL details:

1. The trigger and deferred-constraint behavior under the exact migration execution role.
2. The function ownership and `SECURITY DEFINER` search paths.
3. The dynamic projection-version query.
4. The registry trigger ordering.
5. The event-evidence deferred trigger.
6. The session snapshot deferred trigger.
7. The exact runtime role inheritance and `SET ROLE` configuration.
8. The effect of transaction rollback on sequence and hash updates.
9. The `pgcrypto` extension schema and function resolution.
10. The migration's clean-database execution.

**NOT EXECUTED:** This SQL has not been run against PostgreSQL 16 or later. I am not claiming that it has passed syntax, migration, concurrency, or permission tests.

---

# 6. Canonical Event Representation

The canonical event representation is:

```json
{
  "canonical_format": "pm-event-v1",
  "event_id": "lowercase-uuid",
  "project_id": "lowercase-uuid",
  "project_sequence": 1,
  "event_type": "PROJECT_CREATED",
  "event_schema_version": 1,
  "aggregate_type": "PROJECT",
  "aggregate_id": "lowercase-uuid",
  "aggregate_version": 1,
  "event_index": 1,
  "actor_user_id": "lowercase-uuid",
  "session_id": null,
  "payload": {
    "evidence_ids": []
  },
  "idempotency_key": "operation-key",
  "correlation_id": "lowercase-uuid",
  "recorded_at_utc": "2026-12-05T12:00:00.000000Z",
  "valid_time_utc": null,
  "previous_event_hash": null
}
```

## 6.1 Hash calculation

The database uses PostgreSQL JSONB textual serialization for the canonical object.

The exact operation is:

```sql
digest(
    convert_to(canonical_jsonb::text, 'UTF8'),
    'sha256'
)
```

The result is stored as 32 raw bytes.

Hexadecimal is used only for display and interchange.

## 6.2 Canonicalization rules

- UUIDs are serialized in lowercase standard UUID format.
- Integer values are JSON numbers.
- JSON object keys are normalized by PostgreSQL JSONB serialization.
- JSON strings use PostgreSQL JSON escaping.
- Timestamps are converted to UTC.
- Timestamp precision is six fractional digits.
- Null values remain explicit null values.
- `evidence_ids` is an array sorted by UUID.
- The previous hash is represented as lowercase hexadecimal.
- The canonical format version is included in the hashed content.

## 6.3 What the hash does and does not guarantee

It detects:

- Accidental event modification.
- Missing or reordered events.
- Hash-chain discontinuity.
- Payload changes.
- Evidence-reference payload changes.

It does not prove:

- That the user statement was true.
- That an external source was trustworthy.
- That a privileged database administrator could not rewrite the entire database and recompute every hash.
- That a compromised application did not submit false data.

For stronger tamper evidence against database-owner compromise, a future version could anchor periodic project hashes in an independently controlled system. That is outside the first slice.

---

# 7. Corrected Transaction Protocols

## 7.1 Common rules

Every write operation must:

- Authenticate the request before accessing project state.
- Derive the application user from the validated OAuth identity.
- Never accept a model-supplied user ID.
- Use one database transaction.
- Lock the project row before reading the current project sequence.
- Check idempotency before stale-context rejection for an already committed operation.
- Validate the current session for a new operation.
- Validate role and domain rules.
- Update the projection and append the event in the same transaction.
- Persist the idempotency response in the same transaction.
- Commit before returning success.

The event trigger owns sequence allocation.

The application must not update `projects.memory_sequence` or `projects.last_event_hash` directly.

## 7.2 Universal transaction protocol for an existing project

```text
1. Validate OAuth access token.
2. Resolve issuer + subject to app_users.id.
3. Validate input JSON Schema.
4. BEGIN.
5. SELECT project FOR UPDATE.
6. Verify current project membership.
7. Verify operation-level role authorization.
8. Insert idempotency reservation ON CONFLICT DO NOTHING.
9. If reservation already exists:
      a. Read existing row.
      b. Compare request hash.
      c. If different, return IDEMPOTENCY_KEY_REUSED.
      d. If same and complete, return original response.
10. Validate session ownership and ACTIVE status.
11. Validate session snapshot belongs to session and project.
12. Validate expected_memory_sequence equals locked project sequence.
13. Validate expected aggregate version.
14. Validate domain transition.
15. Update projection.
16. Insert event with next project_sequence.
17. Event trigger validates and calculates hash.
18. Event AFTER trigger advances project sequence/hash.
19. Insert event evidence references, if any.
20. Update idempotency row with project_id, event_id, response_json.
21. COMMIT.
22. Return the committed response.
```

A deferred constraint failure at COMMIT aborts the entire transaction.

No partial projection, event, sequence, snapshot, or idempotency result may survive.

## 7.3 Project creation

Project creation has no existing project row to lock.

Use a unique idempotency reservation:

1. Authenticate.
2. Resolve user.
3. Validate project input.
4. BEGIN.
5. Insert idempotency reservation.
6. If conflict, wait and resolve the existing result.
7. Insert project with `memory_sequence = 0`.
8. Insert OWNER membership.
9. Project registry trigger inserts PROJECT registry record.
10. Insert PROJECT_CREATED event at sequence 1.
11. Event triggers update project sequence and hash.
12. Update idempotency reservation with project, event, response.
13. COMMIT.

The deferred owner invariant validates the owner membership at commit.

## 7.4 Session start

1. Authenticate and resolve user.
2. Validate project ID and idempotency key.
3. BEGIN.
4. Lock project row.
5. Verify current membership.
6. Check idempotency.
7. If a completed duplicate exists, return the original session.
8. Validate project recovery and event integrity.
9. Create a new session ID.
10. Set `start_memory_sequence = current_sequence + 1`.
11. Insert session with temporary NULL snapshot reference.
12. Session registry trigger inserts SESSION record.
13. Insert SESSION_STARTED event at the expected next sequence.
14. Event triggers advance project sequence and hash.
15. Build deterministic project state under the same project lock.
16. Insert snapshot at the new project sequence.
17. Set snapshot event hash to the latest project event hash.
18. Update session context snapshot reference.
19. Complete idempotency reservation.
20. COMMIT.

The deferred session-snapshot trigger verifies the final session/snapshot relationship.

## 7.5 Objective creation

1. Authenticate.
2. Lock project.
3. Check membership and EDITOR-or-OWNER permission.
4. Check idempotency.
5. Validate session and snapshot ownership.
6. Validate expected project sequence.
7. Insert objective version 1.
8. Registry trigger creates OBJECTIVE registry row.
9. Insert OBJECTIVE_CREATED event, aggregate version 1.
10. Complete idempotency result.
11. Commit.

## 7.6 Decision proposal

Same common protocol.

Additional requirements:

- Status must be PROPOSED.
- Version starts at 1.
- `proposed_by` is the authenticated user.
- Approval metadata must be NULL.
- The event is DECISION_PROPOSED.

## 7.7 Decision approval

1. Authenticate.
2. Lock project.
3. Verify current OWNER role.
4. Check idempotency.
5. Validate active session.
6. Validate expected project sequence.
7. Lock decision row.
8. Verify decision version.
9. Verify decision status PROPOSED.
10. Set APPROVED, authenticated approver, approval timestamp, version + 1.
11. Insert DECISION_APPROVED event.
12. Complete idempotency response.
13. Commit.

The database trigger independently verifies that the approver is an OWNER.

## 7.8 Task creation

1. Authenticate.
2. Lock project.
3. Verify membership and role.
4. Check idempotency.
5. Validate active session and snapshot.
6. Validate expected project sequence.
7. Verify objective belongs to the same project.
8. Insert task.
9. Registry trigger inserts TASK record.
10. Insert TASK_CREATED event.
11. Complete idempotency result.
12. Commit.

## 7.9 Evidence registration

1. Authenticate.
2. Lock project.
3. Verify membership and role.
4. Check idempotency.
5. Validate active session and snapshot.
6. Validate expected project sequence.
7. Verify optional task belongs to the same project.
8. Insert evidence as USER_REPORTED, UNVERIFIED, or UNAVAILABLE.
9. Registry trigger inserts EVIDENCE record.
10. Insert task-evidence link if supplied.
11. Insert EVIDENCE_REGISTERED event.
12. Include sorted `evidence_ids` in the event payload.
13. Insert matching `event_evidence_refs`.
14. Complete idempotency result.
15. Commit.

The deferred event-evidence trigger compares the payload and relational references.

## 7.10 Task update

1. Authenticate.
2. Lock project.
3. Verify membership and role.
4. Check idempotency.
5. Validate session.
6. Validate expected project sequence.
7. Lock task.
8. Validate expected task version.
9. Validate allowed transition.
10. If target is DONE, validate verified completion proof.
11. Update task and increment version.
12. Insert TASK_STATUS_CHANGED event.
13. Complete idempotency response.
14. Commit.

A stale sequence or stale task version returns a conflict and performs no mutation.

## 7.11 Session end

1. Authenticate.
2. Lock project.
3. Verify current membership.
4. Check idempotency before ACTIVE-status validation.
5. Validate session belongs to authenticated user and project.
6. Validate expected project sequence.
7. Verify session ACTIVE.
8. Update session to COMPLETED and increment version.
9. Set ended_at.
10. Insert SESSION_COMPLETED event.
11. Complete idempotency response.
12. Commit.

A retry with the same key returns the original result, even though the session is now COMPLETED.

## 7.12 Concurrent duplicate requests

Two requests with the same key and same request hash:

- The first inserts the unique idempotency reservation.
- The second waits on the unique constraint.
- If the first commits, the second reads and returns the original result.
- If the first rolls back, the second can acquire the reservation and execute.

Two requests with the same key but different request hashes:

- The first transaction wins the reservation.
- The second returns IDEMPOTENCY_KEY_REUSED after the first transaction resolves.

Two different writes with the same expected project sequence:

- The project row lock serializes them.
- The first commits.
- The second observes a changed project sequence and returns STALE_CONTEXT.

## 7.13 Ambiguous commit outcomes

If the database connection fails during COMMIT:

1. Do not report success.
2. Do not generate a new idempotency key.
3. Reconnect.
4. Query the idempotency record using the original user, operation, and key.
5. If it exists and the request hash matches, return the stored result.
6. If it does not exist, retry the same operation with the same key.
7. If the database cannot be reached, return PERSISTENCE_OUTCOME_UNKNOWN.

The client must not automatically repeat a business action with a new key.

---

# 8. Complete MCP Contracts

## 8.1 Contract conventions

All tools require authenticated OAuth access.

No tool accepts a user ID as input.

The server resolves the authenticated user from the validated token.

Every input object is strict:

`additionalProperties: false`

Every successful response is validated against its declared output schema.

Errors are returned using the standard MCP tool error mechanism with a structured error object.

The following schema registry is the authoritative contract definition for the first slice.

## 8.2 Shared JSON Schema definitions

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "uuid": {
      "type": "string",
      "format": "uuid"
    },
    "sequence": {
      "type": "integer",
      "minimum": 0
    },
    "positiveVersion": {
      "type": "integer",
      "minimum": 1
    },
    "idempotencyKey": {
      "type": "string",
      "minLength": 16,
      "maxLength": 128
    },
    "correlationId": {
      "type": "string",
      "format": "uuid"
    },
    "projectSession": {
      "type": "object",
      "properties": {
        "project_id": { "$ref": "#/$defs/uuid" },
        "session_id": { "$ref": "#/$defs/uuid" },
        "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
        "context_snapshot_id": { "$ref": "#/$defs/uuid" },
        "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
        "correlation_id": { "$ref": "#/$defs/correlationId" }
      },
      "required": [
        "project_id",
        "session_id",
        "expected_memory_sequence",
        "context_snapshot_id",
        "idempotency_key",
        "correlation_id"
      ],
      "additionalProperties": false
    },
    "writeResult": {
      "type": "object",
      "properties": {
        "success": { "const": true },
        "project_id": { "$ref": "#/$defs/uuid" },
        "event_id": { "$ref": "#/$defs/uuid" },
        "project_sequence": { "type": "integer", "minimum": 1 },
        "aggregate_version": { "$ref": "#/$defs/positiveVersion" },
        "idempotent_replay": { "type": "boolean" },
        "persisted": { "const": true }
      },
      "required": [
        "success",
        "project_id",
        "event_id",
        "project_sequence",
        "aggregate_version",
        "idempotent_replay",
        "persisted"
      ],
      "additionalProperties": false
    },
    "error": {
      "type": "object",
      "properties": {
        "success": { "const": false },
        "error": {
          "type": "object",
          "properties": {
            "code": { "type": "string" },
            "message": { "type": "string" },
            "correlation_id": { "$ref": "#/$defs/uuid" },
            "retryable": { "type": "boolean" },
            "current_memory_sequence": {
              "type": ["integer", "null"],
              "minimum": 0
            }
          },
          "required": [
            "code",
            "message",
            "correlation_id",
            "retryable"
          ],
          "additionalProperties": false
        }
      },
      "required": ["success", "error"],
      "additionalProperties": false
    }
  }
}
```

The following schemas define the complete successful input and output shape for each tool. The common error schema applies to every tool.

## 8.3 Tool contract registry

| Tool | Read/write | Required scope | Project role | Side effect | Sequence increment |
|---|---|---|---|---|---:|
| `pm_get_profile` | Read | `pm:read` | Authenticated user | None to project | No |
| `pm_list_projects` | Read | `pm:read` | Member | None | No |
| `pm_create_project` | Write | `pm:write` | Creates OWNER | Creates project | Yes |
| `pm_start_session` | Write | `pm:write` | Member | Creates session and snapshot | Yes |
| `pm_get_project_context` | Read | `pm:read` | Member with active session | None | No |
| `pm_create_objective` | Write | `pm:write` | OWNER/EDITOR | Creates objective | Yes |
| `pm_create_decision` | Write | `pm:write` | OWNER/EDITOR | Creates decision | Yes |
| `pm_approve_decision` | Write | `pm:write` | OWNER only | Approves decision | Yes |
| `pm_create_task` | Write | `pm:write` | OWNER/EDITOR | Creates task | Yes |
| `pm_register_evidence` | Write | `pm:write` | OWNER/EDITOR | Creates evidence and optional link | Yes |
| `pm_update_task` | Write | `pm:write` | OWNER/EDITOR | Changes task state | Yes |
| `pm_end_session` | Write | `pm:write` | Session owner | Completes session | Yes |

## 8.4 `pm_get_profile`

**Description:** Return the authenticated user's backend identity status.

**Input schema**

```json
{
  "type": "object",
  "properties": {},
  "required": [],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "authenticated": { "const": true },
    "user_id": { "type": "string", "format": "uuid" },
    "identity_status": { "const": "VALID" }
  },
  "required": ["authenticated", "user_id", "identity_status"],
  "additionalProperties": false
}
```

**Database effects:** Identity lookup only. Identity provisioning may create the user record if the authenticated OIDC identity has not been seen before.

**Project sequence:** No increment.

**Idempotency:** Not required.

## 8.5 `pm_list_projects`

**Description:** List projects accessible to the authenticated user.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": ["string", "null"],
      "maxLength": 200
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 20
    }
  },
  "required": ["limit"],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "projects": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "project_id": { "type": "string", "format": "uuid" },
          "name": { "type": "string" },
          "slug": { "type": "string" },
          "status": { "enum": ["ACTIVE", "ARCHIVED"] },
          "role": { "enum": ["OWNER", "EDITOR", "VIEWER"] },
          "memory_sequence": { "type": "integer", "minimum": 0 }
        },
        "required": [
          "project_id",
          "name",
          "slug",
          "status",
          "role",
          "memory_sequence"
        ],
        "additionalProperties": false
      }
    }
  },
  "required": ["projects"],
  "additionalProperties": false
}
```

**Database effects:** SELECT from projects and memberships.

**Project sequence:** No increment.

**Idempotency:** Not required.

## 8.6 `pm_create_project`

**Description:** Create a project and establish the authenticated user as its OWNER.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 200
    },
    "slug": {
      "type": "string",
      "pattern": "^[a-z0-9][a-z0-9-]{1,79}$"
    },
    "description": {
      "type": ["string", "null"],
      "maxLength": 10000
    },
    "idempotency_key": {
      "$ref": "#/$defs/idempotencyKey"
    },
    "correlation_id": {
      "$ref": "#/$defs/correlationId"
    }
  },
  "required": [
    "name",
    "slug",
    "description",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "owner_user_id": { "$ref": "#/$defs/uuid" },
    "role": { "const": "OWNER" },
    "memory_sequence": { "const": 1 },
    "event_id": { "$ref": "#/$defs/uuid" },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "owner_user_id",
    "role",
    "memory_sequence",
    "event_id",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert project, OWNER membership, PROJECT_CREATED event, idempotency result.

**Project sequence:** Increments to 1.

**Idempotency:** Required.

## 8.7 `pm_start_session`

**Description:** Start a new independent backend session and recover project state.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "memory_sequence": { "type": "integer", "minimum": 1 },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "continuity_status": { "const": "CONTINUITY_ESTABLISHED" },
    "integrity_status": { "const": "VALID" },
    "project_context": {
      "type": "object",
      "properties": {
        "objectives": { "type": "array", "items": { "type": "object" } },
        "decisions": { "type": "array", "items": { "type": "object" } },
        "tasks": { "type": "array", "items": { "type": "object" } },
        "evidence": { "type": "array", "items": { "type": "object" } },
        "previous_sessions": { "type": "array", "items": { "type": "object" } }
      },
      "required": [
        "objectives",
        "decisions",
        "tasks",
        "evidence",
        "previous_sessions"
      ],
      "additionalProperties": false
    },
    "idempotent_replay": { "type": "boolean" }
  },
  "required": [
    "success",
    "project_id",
    "session_id",
    "memory_sequence",
    "context_snapshot_id",
    "continuity_status",
    "integrity_status",
    "project_context",
    "idempotent_replay"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert session, SESSION_STARTED event, snapshot, session snapshot reference, idempotency result.

**Project sequence:** Increments once.

**Idempotency:** Required. Same key returns the same session and snapshot. A genuinely new conversation must generate a new key.

## 8.8 `pm_get_project_context`

**Description:** Read the latest project state and event history available to the active session.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "after_sequence": {
      "type": "integer",
      "minimum": 0
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 500
    }
  },
  "required": [
    "project_id",
    "session_id",
    "context_snapshot_id",
    "after_sequence",
    "limit"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "current_memory_sequence": { "type": "integer", "minimum": 0 },
    "integrity_status": { "enum": ["VALID", "FAILED"] },
    "continuity_status": {
      "enum": ["CONTINUITY_ESTABLISHED", "RECOVERY_FAILED"]
    },
    "objectives": { "type": "array", "items": { "type": "object" } },
    "decisions": { "type": "array", "items": { "type": "object" } },
    "tasks": { "type": "array", "items": { "type": "object" } },
    "evidence": { "type": "array", "items": { "type": "object" } },
    "recent_events": { "type": "array", "items": { "type": "object" } },
    "previous_sessions": { "type": "array", "items": { "type": "object" } }
  },
  "required": [
    "project_id",
    "session_id",
    "current_memory_sequence",
    "integrity_status",
    "continuity_status",
    "objectives",
    "decisions",
    "tasks",
    "evidence",
    "recent_events",
    "previous_sessions"
  ],
  "additionalProperties": false
}
```

**Database effects:** SELECT and integrity validation.

**Project sequence:** No increment.

**Idempotency:** Not required.

## 8.9 `pm_create_objective`

**Description:** Create an objective in the active project.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "title": { "type": "string", "minLength": 1, "maxLength": 300 },
    "description": { "type": ["string", "null"], "maxLength": 10000 },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "title",
    "description",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "objective_id": { "$ref": "#/$defs/uuid" },
    "status": { "const": "ACTIVE" },
    "aggregate_version": { "const": 1 },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "objective_id",
    "status",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert objective and OBJECTIVE_CREATED event.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.10 `pm_create_decision`

**Description:** Create a PROPOSED decision. This tool cannot approve it.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "title": { "type": "string", "minLength": 1, "maxLength": 300 },
    "rationale": { "type": ["string", "null"], "maxLength": 10000 },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "title",
    "rationale",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "decision_id": { "$ref": "#/$defs/uuid" },
    "status": { "const": "PROPOSED" },
    "aggregate_version": { "const": 1 },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "decision_id",
    "status",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert decision and DECISION_PROPOSED event.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.11 `pm_approve_decision`

**Description:** Explicitly approve a PROPOSED decision. Requires OWNER authorization and explicit user intent.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "decision_id": { "$ref": "#/$defs/uuid" },
    "expected_version": { "$ref": "#/$defs/positiveVersion" },
    "approval_note": { "type": ["string", "null"], "maxLength": 5000 },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "decision_id",
    "expected_version",
    "approval_note",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "decision_id": { "$ref": "#/$defs/uuid" },
    "status": { "const": "APPROVED" },
    "aggregate_version": { "const": 2 },
    "approved_by": { "$ref": "#/$defs/uuid" },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "decision_id",
    "status",
    "aggregate_version",
    "approved_by",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Update decision and append DECISION_APPROVED.

**Project sequence:** Increments once.

**Idempotency:** Required.

**Authorization:** OWNER only.

## 8.12 `pm_create_task`

**Description:** Create a task linked to an objective in the same project.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "objective_id": { "$ref": "#/$defs/uuid" },
    "title": { "type": "string", "minLength": 1, "maxLength": 300 },
    "description": { "type": ["string", "null"], "maxLength": 10000 },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "objective_id",
    "title",
    "description",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "task_id": { "$ref": "#/$defs/uuid" },
    "status": { "const": "READY" },
    "aggregate_version": { "const": 1 },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "task_id",
    "status",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert task and TASK_CREATED event.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.13 `pm_register_evidence`

**Description:** Register evidence and optionally link it to a task.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "evidence_type": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "source_type": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "source_ref": {
      "type": ["string", "null"],
      "maxLength": 2000
    },
    "description": {
      "type": "string",
      "minLength": 1,
      "maxLength": 10000
    },
    "verification_status": {
      "enum": ["USER_REPORTED", "UNVERIFIED", "UNAVAILABLE"]
    },
    "task_id": {
      "type": ["string", "null"],
      "format": "uuid"
    },
    "relationship_type": {
      "enum": ["SUPPORTS", "COMPLETION_PROOF", "BLOCKER"]
    },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "evidence_type",
    "source_type",
    "source_ref",
    "description",
    "verification_status",
    "task_id",
    "relationship_type",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "evidence_id": { "$ref": "#/$defs/uuid" },
    "verification_status": {
      "enum": ["USER_REPORTED", "UNVERIFIED", "UNAVAILABLE"]
    },
    "linked_task_id": {
      "type": ["string", "null"],
      "format": "uuid"
    },
    "aggregate_version": { "const": 1 },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "evidence_id",
    "verification_status",
    "linked_task_id",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Insert evidence, optional task-evidence relationship, EVIDENCE_REGISTERED event, and event-evidence reference.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.14 `pm_update_task`

**Description:** Apply an allowed task status transition.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "task_id": { "$ref": "#/$defs/uuid" },
    "expected_version": { "$ref": "#/$defs/positiveVersion" },
    "new_status": {
      "enum": [
        "READY",
        "IN_PROGRESS",
        "BLOCKED",
        "IN_REVIEW",
        "DONE",
        "CANCELLED"
      ]
    },
    "reason": {
      "type": "string",
      "minLength": 1,
      "maxLength": 5000
    },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "task_id",
    "expected_version",
    "new_status",
    "reason",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "task_id": { "$ref": "#/$defs/uuid" },
    "previous_status": { "type": "string" },
    "new_status": { "type": "string" },
    "aggregate_version": { "$ref": "#/$defs/positiveVersion" },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "task_id",
    "previous_status",
    "new_status",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Update task and append TASK_STATUS_CHANGED.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.15 `pm_end_session`

**Description:** Complete the authenticated user's active backend session.

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "expected_memory_sequence": { "$ref": "#/$defs/sequence" },
    "context_snapshot_id": { "$ref": "#/$defs/uuid" },
    "last_acknowledged_event_id": {
      "type": ["string", "null"],
      "format": "uuid"
    },
    "next_action": {
      "type": ["string", "null"],
      "maxLength": 2000
    },
    "idempotency_key": { "$ref": "#/$defs/idempotencyKey" },
    "correlation_id": { "$ref": "#/$defs/correlationId" }
  },
  "required": [
    "project_id",
    "session_id",
    "expected_memory_sequence",
    "context_snapshot_id",
    "last_acknowledged_event_id",
    "next_action",
    "idempotency_key",
    "correlation_id"
  ],
  "additionalProperties": false
}
```

**Output schema**

```json
{
  "type": "object",
  "properties": {
    "success": { "const": true },
    "project_id": { "$ref": "#/$defs/uuid" },
    "session_id": { "$ref": "#/$defs/uuid" },
    "status": { "const": "COMPLETED" },
    "aggregate_version": { "$ref": "#/$defs/positiveVersion" },
    "event_id": { "$ref": "#/$defs/uuid" },
    "project_sequence": { "type": "integer", "minimum": 1 },
    "idempotent_replay": { "type": "boolean" },
    "persisted": { "const": true }
  },
  "required": [
    "success",
    "project_id",
    "session_id",
    "status",
    "aggregate_version",
    "event_id",
    "project_sequence",
    "idempotent_replay",
    "persisted"
  ],
  "additionalProperties": false
}
```

**Database effects:** Update session and append SESSION_COMPLETED.

**Project sequence:** Increments once.

**Idempotency:** Required.

## 8.16 Standard error codes

| Code | HTTP-equivalent | Retryable | Meaning |
|---|---:|---:|---|
| UNAUTHENTICATED | 401 | No | Missing or invalid token |
| TOKEN_EXPIRED | 401 | After reauth | Expired token |
| ACCESS_DENIED | 403 | No | Insufficient permission |
| PROJECT_NOT_FOUND | 404 | No | Project absent or inaccessible |
| RECORD_NOT_FOUND | 404 | No | Record unavailable |
| SESSION_NOT_FOUND | 404 | No | Session absent or not owned |
| SESSION_NOT_ACTIVE | 409 | No | Session completed/interrupted |
| STALE_CONTEXT | 409 | After refresh | Project sequence changed |
| RECORD_VERSION_CONFLICT | 409 | After refresh | Aggregate version changed |
| IDEMPOTENCY_KEY_REUSED | 409 | No | Same key, different request |
| INVALID_STATE_TRANSITION | 409 | No | Transition is not allowed |
| DECISION_NOT_PROPOSED | 409 | No | Decision cannot be approved |
| TASK_COMPLETION_EVIDENCE_REQUIRED | 422 | After evidence | Missing verified proof |
| CROSS_PROJECT_REFERENCE | 422 | No | Cross-project reference |
| VALIDATION_ERROR | 422 | No | Invalid input |
| RATE_LIMITED | 429 | Yes | Rate limit reached |
| MEMORY_UNAVAILABLE | 503 | Yes | Memory backend unavailable |
| PERSISTENCE_OUTCOME_UNKNOWN | 503 | Same key only | Commit outcome uncertain |
| MEMORY_INTEGRITY_FAILURE | 503 | No automatic retry | Integrity validation failed |
| MEMORY_SCHEMA_UNSUPPORTED | 503 | No automatic retry | Unknown event/snapshot version |
| RECOVERY_FAILED | 503 | No write | Continuity not established |
| INTERNAL | 500 | Depends | Unexpected error with correlation ID |

An integrity failure must not be reported as a successful read or write.

---

# 9. Revalidated A/B/C Sequence

The canonical sequence is retained.

The correction is to make the snapshot watermark and current write sequence separate values.

## 9.1 Canonical identifiers

```text
Project: P1
Authenticated owner: U1

Conversation A session: SA
Conversation B session: SB
Conversation C session: SC

Objective: O1
Decision: D1
Task: T1
Evidence: E1
```

## 9.2 Complete event table

| Sequence | Event type | Aggregate | Aggregate version | Event index | Session |
|---:|---|---|---:|---:|---|
| 1 | PROJECT_CREATED | P1 | 1 | 1 | NULL |
| 2 | SESSION_STARTED | SA | 1 | 1 | SA |
| 3 | OBJECTIVE_CREATED | O1 | 1 | 1 | SA |
| 4 | DECISION_PROPOSED | D1 | 1 | 1 | SA |
| 5 | DECISION_APPROVED | D1 | 2 | 1 | SA |
| 6 | TASK_CREATED | T1 | 1 | 1 | SA |
| 7 | EVIDENCE_REGISTERED | E1 | 1 | 1 | SA |
| 8 | SESSION_COMPLETED | SA | 2 | 1 | SA |
| 9 | SESSION_STARTED | SB | 1 | 1 | SB |
| 10 | TASK_STATUS_CHANGED | T1 | 2 | 1 | SB |
| 11 | SESSION_COMPLETED | SB | 2 | 1 | SB |
| 12 | SESSION_STARTED | SC | 1 | 1 | SC |

## 9.3 Sequence checkpoints

| Checkpoint | Project sequence | Snapshot watermark | Session |
|---|---:|---:|---|
| Project created | 1 | — | — |
| Conversation A starts | 2 | 2 | SA |
| Conversation A ends | 8 | 2 | SA |
| Conversation B starts | 9 | 9 | SB |
| Conversation B updates task | 10 | 9 | SB |
| Conversation B ends | 11 | 9 | SB |
| Conversation C starts | 12 | 12 | SC |

The session-start snapshot is immutable.

Therefore:

- Session A retains snapshot watermark 2.
- Session B retains snapshot watermark 9.
- Session C retains snapshot watermark 12.

The expected project sequence is different from the immutable snapshot watermark after the session performs writes.

## 9.4 Aggregate version checks

| Aggregate | Event | Expected version |
|---|---|---:|
| Project P1 | PROJECT_CREATED | 1 |
| Session SA | SESSION_STARTED | 1 |
| Objective O1 | OBJECTIVE_CREATED | 1 |
| Decision D1 | DECISION_PROPOSED | 1 |
| Decision D1 | DECISION_APPROVED | 2 |
| Task T1 | TASK_CREATED | 1 |
| Evidence E1 | EVIDENCE_REGISTERED | 1 |
| Session SA | SESSION_COMPLETED | 2 |
| Session SB | SESSION_STARTED | 1 |
| Task T1 | TASK_STATUS_CHANGED | 2 |
| Session SB | SESSION_COMPLETED | 2 |
| Session SC | SESSION_STARTED | 1 |

## 9.5 Idempotency behavior

| Operation | Key | Expected behavior |
|---|---|---|
| Create project | `project-create-A001` | First request creates P1 |
| Start A | `session-start-A001` | Creates SA |
| Create objective | `objective-create-A001` | Creates O1 |
| Create decision | `decision-create-A001` | Creates D1 |
| Approve decision | `decision-approve-A001` | Approves D1 once |
| Create task | `task-create-A001` | Creates T1 |
| Register evidence | `evidence-register-A001` | Creates E1 and link |
| End A | `session-end-A001` | Completes SA |
| Start B | `session-start-B001` | Creates SB |
| Update task | `task-update-B001` | Changes T1 to IN_PROGRESS |
| End B | `session-end-B001` | Completes SB |
| Start C | `session-start-C001` | Creates SC |

A retry with the same key must not create another event.

## 9.6 Task state

| Stage | Task status | Task version |
|---|---|---:|
| After A creates task | READY | 1 |
| After B updates task | IN_PROGRESS | 2 |
| After C starts | IN_PROGRESS | 2 |

The evidence remains USER_REPORTED.

The task must not become DONE.

## 9.7 Event reference checks

The task update at sequence 10 must contain:

```json
{
  "task_id": "T1",
  "previous_status": "READY",
  "new_status": "IN_PROGRESS",
  "actor_user_id": "U1",
  "session_id": "SB",
  "aggregate_version": 2,
  "evidence_ids": []
}
```

Conversation C must recover this event from the backend.

It must not infer the transition from Conversation B's transcript.

## 9.8 Final C assertions

At the end of C initialization:

```text
projects.memory_sequence = 12

Project = P1
Owner = U1

SA = COMPLETED
SB = COMPLETED
SC = ACTIVE

O1 exists
D1 = APPROVED
T1 = IN_PROGRESS
T1.version = 2
E1 = USER_REPORTED

Snapshot C watermark = 12
```

An optional `pm_end_session` for C creates sequence 13.

Sequence 13 is not part of mandatory A/B/C recovery acceptance.

---

# 10. Actual ChatGPT Integration Assessment

## 10.1 MCP protocol requirements

The protocol-level implementation must provide:

- A reachable remote MCP endpoint.
- MCP initialization.
- Tool discovery.
- Tool invocation.
- Strict input schemas.
- Declared output schemas.
- Structured error responses.
- OAuth authorization.
- Backend authorization.
- Read and write tool handling.

A successful MCP Inspector session proves protocol behavior against the test server.

It does not prove that ChatGPT can connect to it.

## 10.2 OpenAI platform capabilities

Current OpenAI documentation states that custom MCP server connections and full MCP support, including write/modify actions, are available for ChatGPT Business and Enterprise/Edu on web.

The documentation states that Pro users currently have read/fetch permissions rather than full MCP write capability.

Free is not listed as a plan with full custom MCP write support.

Business workspace custom MCP app creation and publishing is controlled by workspace admins and owners.

Enterprise/Edu supports additional RBAC controls.

The platform may ask for confirmation before write actions, depending on app permissions and action context.

These confirmations do not replace backend authorization.

## 10.3 Target account entitlement

The available account context identifies the current ChatGPT plan as Free.

The current OpenAI documentation does not establish full custom MCP write access for Free.

Therefore:

**Target account write access: NOT VERIFIED; documented entitlement is not established.**

This is a real integration blocker, not an implementation detail.

The user must have access to an eligible Business or Enterprise/Edu workspace with permission to create and use custom MCP connections.

A plan label alone is not proof that the required workspace permissions have been granted.

## 10.4 Exact platform blocker

Before actual A/B/C acceptance, verify:

1. An eligible ChatGPT workspace exists.
2. The account has permission to create or use custom MCP connections.
3. The workspace permits write-enabled MCP tools.
4. The user can install the custom MCP app.
5. OAuth authorization completes.
6. Tool discovery exposes the complete contract.
7. Write actions are enabled.
8. The app can invoke project-creation and project-update tools.

If these conditions cannot be met, actual ChatGPT A/B/C acceptance cannot pass.

## 10.5 Alternative test strategy

Use three separate test layers.

| Layer | What it proves | What it does not prove |
|---|---|---|
| Unit tests | Domain rules and serialization | Database behavior |
| PostgreSQL integration tests | Constraints, triggers, transactions, locks | MCP compatibility |
| MCP Inspector | MCP protocol, discovery, schemas, tool calls | ChatGPT account entitlement |
| Simulated A/B/C clients | Backend persistence and independent session recovery | Actual ChatGPT continuity |
| Actual ChatGPT A/B/C | End-to-end ChatGPT-to-backend continuity | Production operational readiness |

The actual ChatGPT test must remain NOT EXECUTED until it is performed in the eligible target account/workspace.

---

# 11. Updated Technical Acceptance Matrix

| ID | Requirement | Correction location | Verification | Status |
|---|---|---|---|---|
| DB-001 | PostgreSQL 16+ compatibility | 5 | Clean migration test | NOT EXECUTED |
| DB-002 | OIDC identity uniqueness | 5 | Unique constraint test | NOT EXECUTED |
| DB-003 | Project owner membership | 5 | Deferred trigger test | NOT EXECUTED |
| DB-004 | Owner deletion prevention | 5 | Runtime deletion test | NOT EXECUTED |
| DB-005 | Owner demotion prevention | 5 | Runtime update test | NOT EXECUTED |
| DB-006 | Project-scoped references | 5 | Negative FK tests | NOT EXECUTED |
| DB-007 | Aggregate registry integrity | 5 | Invalid aggregate event test | NOT EXECUTED |
| DB-008 | Session ownership | 5 | Cross-user test | NOT EXECUTED |
| DB-009 | Decision approval owner rule | 5 | Non-owner approval test | NOT EXECUTED |
| DB-010 | Task completion proof | 5 | DONE transition tests | NOT EXECUTED |
| EVT-001 | Event UPDATE prevention | 5 | Runtime UPDATE test | NOT EXECUTED |
| EVT-002 | Event DELETE prevention | 5 | Runtime DELETE test | NOT EXECUTED |
| EVT-003 | Canonical event serialization | 6 | Independent hash test | NOT EXECUTED |
| EVT-004 | Hash-chain continuity | 6 | Recalculation test | NOT EXECUTED |
| EVT-005 | Project sequence allocation | 5, 7 | Concurrent writer test | NOT EXECUTED |
| EVT-006 | Aggregate version continuity | 5 | Version gap test | NOT EXECUTED |
| EVT-007 | Projection/event version match | 5 | Deferred trigger test | NOT EXECUTED |
| EVT-008 | Evidence-reference consistency | 5, 6 | Deferred trigger test | NOT EXECUTED |
| SNP-001 | Snapshot UPDATE prevention | 5 | Runtime UPDATE test | NOT EXECUTED |
| SNP-002 | Snapshot DELETE prevention | 5 | Runtime DELETE test | NOT EXECUTED |
| SNP-003 | Snapshot hash | 5 | Independent hash test | NOT EXECUTED |
| SNP-004 | Snapshot watermark | 5, 7 | Incorrect watermark test | NOT EXECUTED |
| SNP-005 | Session snapshot linkage | 5, 7 | Deferred FK/trigger test | NOT EXECUTED |
| TX-001 | Atomic projection/event update | 7 | Forced rollback test | NOT EXECUTED |
| TX-002 | Atomic session/snapshot creation | 7 | Snapshot failure injection | NOT EXECUTED |
| TX-003 | Atomic evidence/link/event creation | 7 | Link insertion failure | NOT EXECUTED |
| IDE-001 | Idempotency uniqueness | 5, 7 | Duplicate key test | NOT EXECUTED |
| IDE-002 | Concurrent duplicate requests | 7 | Two-client test | NOT EXECUTED |
| IDE-003 | Same key/different request | 7 | Conflict test | NOT EXECUTED |
| IDE-004 | Ambiguous commit recovery | 7 | Connection failure test | NOT EXECUTED |
| SEC-001 | OAuth token validation | 8, 10 | Auth integration tests | NOT EXECUTED |
| SEC-002 | Role authorization | 8 | Role matrix tests | NOT EXECUTED |
| SEC-003 | Session ownership | 7, 8 | IDOR tests | NOT EXECUTED |
| SEC-004 | Runtime role restriction | 5 | Privilege audit | NOT EXECUTED |
| MCP-001 | Complete input schemas | 8 | Schema validation | NOT EXECUTED |
| MCP-002 | Complete output schemas | 8 | Output validation | NOT EXECUTED |
| MCP-003 | Stable error codes | 8 | Contract tests | NOT EXECUTED |
| MCP-004 | Read/write classification | 8 | Tool metadata inspection | NOT EXECUTED |
| ABC-001 | Project sequence 1–12 | 9 | Database event query | NOT EXECUTED |
| ABC-002 | Session IDs SA/SB/SC distinct | 9 | Database assertion | NOT EXECUTED |
| ABC-003 | Snapshot watermarks 2/9/12 | 9 | Snapshot query | NOT EXECUTED |
| ABC-004 | Decision version 2 | 9 | Projection/event comparison | NOT EXECUTED |
| ABC-005 | Task version 2 | 9 | Projection/event comparison | NOT EXECUTED |
| ABC-006 | Task remains IN_PROGRESS | 9 | Database assertion | NOT EXECUTED |
| ABC-007 | Evidence remains USER_REPORTED | 9 | Database assertion | NOT EXECUTED |
| ABC-008 | C recovers B event 10 | 9 | Independent C conversation | NOT EXECUTED |
| GPT-001 | Eligible ChatGPT workspace | 10 | Account/workspace check | UNKNOWN |
| GPT-002 | Write-enabled MCP connection | 10 | Actual app test | NOT EXECUTED |
| GPT-003 | OAuth in ChatGPT | 10 | Actual app test | NOT EXECUTED |
| GPT-004 | Actual A/B/C | 10 | Three independent chats | NOT EXECUTED |

---

# 12. Required Verification Plan

The implementation team must execute these checks in order.

## Phase 1 — Migration validation

1. Create a clean PostgreSQL 16 test database.
2. Create the migration owner.
3. Execute Migration 0001.
4. Confirm all tables, indexes, triggers, functions, and grants exist.
5. Run the owner-membership tests.
6. Run event and snapshot immutability tests.
7. Run task completion tests.
8. Inspect runtime privileges.

**Exit criterion:** Migration succeeds and all database invariant tests pass.

## Phase 2 — Event and snapshot integrity

1. Insert a known project event.
2. Independently recalculate its canonical hash.
3. Insert subsequent events.
4. Verify previous-event hash continuity.
5. Create a snapshot.
6. Independently recalculate snapshot hash.
7. Attempt snapshot modification.
8. Force event insertion failure and verify sequence rollback.
9. Attempt an event with an invalid aggregate version.
10. Attempt mismatched event evidence references.

**Exit criterion:** Every invalid operation is rejected and all valid hashes reproduce exactly.

## Phase 3 — Transaction and concurrency

1. Run two concurrent identical requests.
2. Run two concurrent requests with the same key and different payloads.
3. Run two different writes using the same expected project sequence.
4. Force a projection update failure.
5. Force event insertion failure.
6. Force snapshot insertion failure.
7. Simulate a connection failure during commit.
8. Retry using the original idempotency key.

**Exit criterion:** No partial state, duplicate event, sequence gap, or duplicate business action is committed.

## Phase 4 — MCP contract validation

1. Initialize the MCP server.
2. Discover all twelve tools.
3. Validate every input schema.
4. Validate every output schema.
5. Test unknown properties.
6. Test missing required properties.
7. Test malformed UUIDs.
8. Test unauthorized roles.
9. Test stale contexts.
10. Test all error codes.

**Exit criterion:** Every tool matches the contract and every unauthorized or invalid operation is rejected.

## Phase 5 — Simulated A/B/C

Use three independent test clients.

Do not share in-memory state between them.

Do not use a transcript or manually supplied summary as project state.

Verify the database event stream and snapshot watermarks against Section 9.

**Exit criterion:** The simulated backend A/B/C sequence passes every assertion.

## Phase 6 — Actual ChatGPT

Only after a suitable workspace is available:

1. Configure the remote MCP endpoint.
2. Configure OAuth.
3. Create and install the app.
4. Verify tool discovery.
5. Verify write permissions.
6. Run Conversation A.
7. Open an independent Conversation B.
8. Run the B update.
9. Open an independent Conversation C.
10. Verify the update from the backend.
11. Preserve the actual test evidence.

**Exit criterion:** The actual ChatGPT conversations pass without transcript transfer.

---

# 13. Final Implementation-Readiness Assessment

## 13.1 Is the current `reply.md` build-ready?

No.

The existing migration and contracts do not implement all the guarantees claimed by the prose.

## 13.2 Does the corrected design resolve the identified defects?

The corrected proposal supplies:

- Executable owner-membership enforcement.
- Owner deletion/demotion protection.
- Event immutability.
- Snapshot immutability.
- Database-owned event sequence allocation.
- Database-owned hash calculation.
- Canonical event representation.
- Aggregate registry and event foreign key.
- Event/projection version validation.
- Evidence-reference consistency validation.
- Task completion evidence enforcement.
- Runtime role permissions.
- Deferred idempotency completeness.
- Corrected retry ordering.
- Corrected session/snapshot semantics.
- Complete MCP input/output contracts.
- Recalculated A/B/C sequence.

This makes the design substantially more precise.

It does not make the implementation verified.

## 13.3 Is the corrected SQL proven executable?

No.

**NOT EXECUTED.**

The SQL must be applied to a real PostgreSQL 16+ instance and tested with the exact runtime role.

A static review cannot substitute for PostgreSQL execution.

## 13.4 Is the MCP integration proven?

No.

**NOT EXECUTED.**

MCP Inspector tests will be necessary but will not prove ChatGPT integration.

## 13.5 Is actual ChatGPT write access established?

No.

The available account context identifies the current plan as Free, while the current OpenAI documentation describes full custom MCP write support for Business and Enterprise/Edu.

The target workspace entitlement remains unverified.

## 13.6 Are DEC-01 through DEC-05 resolved?

No.

All five remain unresolved.

The PostgreSQL proposal does not resolve DEC-02.

No GitHub permissions, automation scope, hosting vendor, production SLA, or data-governance decision is approved by this audit.

## 13.7 Final verdict

# NOT READY

The current `reply.md` must not be handed to an engineering team as a fully validated build-ready specification.

The corrected content above is a proposed replacement technical baseline, but it still requires:

1. PostgreSQL migration execution.
2. Database privilege and trigger tests.
3. Transaction and concurrency tests.
4. MCP contract tests.
5. Actual ChatGPT workspace entitlement verification.
6. Formal owner approval of the minimum prototype prerequisites.

The first implementation milestone should be **Migration 0001 execution and adversarial database testing in an isolated PostgreSQL 16+ environment**, using synthetic data only.

No implementation, migration, test, deployment, or repository change is claimed by this audit.
