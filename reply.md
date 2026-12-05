# Test 16 — Integrated PostgreSQL Implementation Proof Assessment

**Repository:** `mb6226/AI-AGENT`  
**Branch:** `main`  
**Reviewed file:** `reply.md`  
**Target:** PostgreSQL 16+  
**Migration execution:** NOT EXECUTED  
**Verification suite execution:** NOT EXECUTED  
**DEC-01 through DEC-05:** UNRESOLVED  
**Repository modifications:** NONE

# 1. Executive Summary

## Final verdict: NOT READY

Test 15 identified concrete database defects. Test 16 requires more than incorporating SQL corrections into a document: it requires one integrated migration, a test suite exercising that migration, and actual PostgreSQL execution.

I cannot establish that proof in the current execution environment.

The following distinction is important:

| Deliverable | Current status |
|---|---|
| Defect analysis | Completed in Test 15 |
| Corrected database design | Partially specified |
| Complete integrated Migration 0001 | Not established |
| Complete executable verification suite | Not established |
| PostgreSQL 16+ clean installation | NOT EXECUTED |
| Runtime-role verification | NOT EXECUTED |
| Concurrent transaction tests | NOT EXECUTED |
| Ambiguous-commit recovery test | NOT EXECUTED |
| MCP integration verification | NOT EXECUTED |

A collection of corrected SQL fragments is not a migration.

A collection of expected test results is not an executed test suite.

The database foundation must remain unapproved.

# 2. Updated Defect Register

The following register consolidates the defects identified in Test 15 and the additional implementation-proof requirements in Test 16.

| ID | Severity | Defect | Required resolution | Status |
|---|---|---|---|---|
| CRIT-01 | Critical | Deferred idempotency trigger validates the original INSERT image | Query final row by immutable primary key | Specified; not executed |
| CRIT-02 | Critical | Deferred session trigger validates original NULL snapshot | Query final session row at deferred execution | Specified; not executed |
| CRIT-03 | Critical | Evidence projection lacks required version | Include version in original table definition | Specified; not executed |
| CRIT-04 | Critical | Application supplies project sequence | Allocate sequence in BEFORE INSERT event trigger | Specified; not executed |
| CRIT-05 | Critical | Event-evidence consistency only checked from event insertion | Validate event and relationship-table changes | Incomplete |
| CRIT-06 | Critical | Task completion does not require evidence type COMPLETION_PROOF | Validate type, relationship, status and verification metadata | Specified; not executed |
| CRIT-07 | Critical | Projection changes can commit without events | Deferred reverse projection/event validation | Incomplete |
| CRIT-08 | Critical | Runtime authorization boundary is not established | Restrict direct DML and establish trusted actor mapping | Incomplete |
| CRIT-09 | Critical | Migration role is not established as object owner | Bootstrap roles and execute DDL under migration owner | Specified; not executed |
| CRIT-10 | Critical | Security-definer search path is unsafe | Use trusted schemas only; put `pg_temp` last | Specified; not executed |
| CRIT-11 | Critical | Owner transfer is possible | Immutable owner field and restricted permissions | Specified; not executed |
| HIGH-01 | High | Idempotency response is not fully bound to its event | Validate actor, operation, key, project and event | Incomplete |
| HIGH-02 | High | Session actor is not bound to event actor | Composite foreign key | Specified; not executed |
| HIGH-03 | High | Decision can be inserted directly as APPROVED | Require PROPOSED initial state | Specified; not executed |
| HIGH-04 | High | Hash validity can be mistaken for semantic correctness | Replay and compare reconstructed state | Design limitation |

## Additional implementation blockers

### BLOCKER-16-01 — No integrated migration has been established

The corrections from Test 15 are not, by themselves, a complete Migration 0001.

A complete migration must establish dependency order and ownership for every object, including:

- Schemas and extensions.
- Roles and schema ownership.
- All aggregate tables.
- All composite foreign keys.
- Event and snapshot tables.
- Idempotency tables.
- Event-evidence relationships.
- Every trigger function.
- Every trigger.
- Runtime grants and revocations.
- Function ownership and default privileges.

The existence of a function in a proposal does not establish that its referenced tables, columns, indexes and constraints exist in the correct order.

**Required evidence:** a single clean-install migration file, followed by a successful PostgreSQL installation.

### BLOCKER-16-02 — Projection/event correspondence is not fully specified

The previous correction requires reverse validation, but a complete implementation must also handle:

- Project system-field changes caused by event insertion.
- Session snapshot assignment after SESSION_STARTED.
- Session start watermark assignment.
- Aggregate business updates.
- Aggregate version increments.
- Initial aggregate creation.
- Event insertion without a projection mutation.
- Projection mutation without an event.

A generic trigger cannot safely assume that every UPDATE is a business update. Project sequence/hash updates and session snapshot initialization are system operations.

The migration must explicitly distinguish those operations.

### BLOCKER-16-03 — Database identity is not OIDC identity

PostgreSQL cannot independently establish that a supplied `user_id` belongs to the OAuth identity authenticated by the MCP server.

The backend must validate the token and map:

`(issuer, subject) → app_users.id`

The model must never supply the actor ID.

A shared runtime database role does not automatically make the database aware of the authenticated ChatGPT user.

This is an application security boundary, not a guarantee that can be obtained merely by adding a foreign key.

### BLOCKER-16-04 — Concurrency and ambiguous commit require an integration harness

A single SQL transaction script cannot prove:

- Two concurrent duplicate idempotency requests.
- Two independent stale-context writes.
- Connection loss during COMMIT.
- Recovery after an ambiguous commit result.

These tests require separate database connections. Ambiguous-commit recovery additionally requires a controlled way to interrupt or discard the client connection around COMMIT.

### BLOCKER-16-05 — Actual execution environment unavailable

The current environment does not provide:

- `psql`
- PostgreSQL server binaries
- `initdb`
- Docker
- Podman

Consequently, a disposable PostgreSQL 16+ instance cannot be created here.

No migration or test execution is claimed.

# 3. Complete Migration 0001 SQL

## Status: NOT ISSUED AS A VERIFIED IMPLEMENTATION

I am deliberately not presenting the previous correction snippets as a complete migration.

Doing so would repeat the exact failure Test 16 is intended to prevent: describing disconnected SQL as an integrated executable implementation.

A migration submitted for implementation review must satisfy all of the following before it can be accepted:

### 3.1 Required object inventory

| Object category | Required objects |
|---|---|
| Schema | `pm` |
| Extensions | `pgcrypto` |
| Roles | `pm_migrator`, `pm_runtime`, controlled verification role |
| Identity | `app_users` |
| Projects | `projects`, `project_members` |
| Sessions | `sessions` |
| Aggregates | `objectives`, `decisions`, `tasks`, `evidence` |
| Events | `memory_events` |
| Snapshots | `memory_snapshots` |
| Idempotency | `idempotency_requests` |
| Evidence relationships | `task_evidence`, `event_evidence_refs` |
| Event functions | Sequence allocation, hashing, project watermark advancement |
| Integrity functions | Event/projection, projection/event, owner and evidence validation |
| Deferred functions | Final-row idempotency and session-snapshot validation |
| Security functions | Owner-transfer rejection, immutable mutation rejection |
| Permissions | Explicit grants, revocations and default privileges |

### 3.2 Required event transaction behavior

For every event:

1. Lock the project row.
2. Verify the expected project sequence.
3. Allocate the next sequence inside PostgreSQL.
4. Obtain the previous event hash.
5. Calculate the new event hash.
6. Insert the event.
7. Update the project's sequence and latest hash in the same transaction.
8. Validate event-to-projection correspondence.
9. Validate projection-to-event correspondence.
10. Validate evidence references.
11. Validate idempotency completion.
12. Commit.

The application must not be the sequence allocator.

### 3.3 Required deferred-trigger behavior

The idempotency and session-snapshot functions must query final table state.

They must not use mutable fields from the original triggering `NEW` row image as the final committed state.

PostgreSQL supports deferred constraint triggers that execute at transaction end. Their behavior and timing must be tested against the actual migration. See the official [PostgreSQL 16 CREATE TRIGGER documentation](https://www.postgresql.org/docs/16/sql-createtrigger.html).

### 3.4 Required security-definer behavior

Every security-definer function must:

- Have an explicitly controlled owner.
- Use schema-qualified object references.
- Exclude untrusted writable schemas from `search_path`.
- Put `pg_temp` last.
- Have PUBLIC execution revoked.
- Have execution granted only to the required role.

The migration must not rely on the role that happens to execute the DDL becoming the permanent owner.

PostgreSQL's security guidance explicitly warns about unsafe search paths and default PUBLIC function execution privileges. See [PostgreSQL 16 CREATE FUNCTION](https://www.postgresql.org/docs/16/sql-createfunction.html).

**Migration 0001 is not yet demonstrated to meet these conditions as one integrated artifact.**

# 4. Complete Executable Test Suite

## Status: NOT ISSUED AS A VERIFIED TEST SUITE

The following is the mandatory test inventory. It is not a claim that the tests have been executed.

| Test | Initial state | Required operation | Expected result |
|---|---|---|---|
| 1. Clean installation | Empty disposable database | Execute Migration 0001 | All objects created; no errors |
| 2. Project creation | Authenticated synthetic user | Create project, owner, event and idempotency result | One atomic commit |
| 3. Owner membership | Project without owner membership | Commit | Rejected |
| 4. Owner transfer | Existing project | Change owner ID | Rejected |
| 5. Idempotency success | Empty reservation | Insert incomplete, then complete | Commit succeeds |
| 6. Incomplete idempotency | Empty reservation | Insert without completion | Commit rejected |
| 7. Idempotency rollback | Empty reservation | Insert then rollback | No reservation remains |
| 8. Temporary NULL session snapshot | New session | Insert NULL, then assign snapshot | Allowed within transaction |
| 9. Valid final snapshot | Matching snapshot | Commit session | Commit succeeds |
| 10. Invalid watermark | Snapshot at wrong sequence | Commit session | Rejected |
| 11. Missing snapshot | Session with NULL final snapshot | Commit | Rejected |
| 12. Sequence allocation | Project at sequence N | Insert event without sequence | Event receives N+1 |
| 13. Hash chain | Existing event | Insert next event | Previous hash matches prior event |
| 14. Event immutability | Existing event | UPDATE or DELETE | Rejected |
| 15. Snapshot immutability | Existing snapshot | UPDATE or DELETE | Rejected |
| 16. Evidence version | New evidence | Register evidence and event | Version 1; matching event |
| 17. Event-evidence consistency | Event with evidence IDs | Insert mismatched references | Rejected |
| 18. Projection/event consistency | Existing task | Change task without event | Commit rejected |
| 19. Completion without proof | READY task | Set DONE | Rejected |
| 20. Runtime VERIFIED restriction | Runtime role | Insert VERIFIED evidence | Rejected |
| 21. Session actor ownership | Session owned by user A | Insert event with user B | Rejected |
| 22. Decision initial state | New decision | Insert APPROVED | Rejected |
| 23. Runtime privileges | Runtime role | Attempt protected DML and DDL | Rejected |
| 24. Duplicate idempotency | Completed operation | Retry same key and hash | Original result; no new event |
| 25. Idempotency key reuse | Existing key | Retry with different hash | Rejected |
| 26. Concurrent stale writes | Two clients at same sequence | Commit both writes | One succeeds; one rejected |
| 27. Atomic rollback | Valid operation | Force failure before COMMIT | No partial state |
| 28. Ambiguous commit | Connection lost around COMMIT | Retry original key | Original result or safe retry |

## 4.1 Required test execution modes

The suite must be divided into three categories.

**Category A — Single-connection database tests**

Tests 1–23 and 27.

**Category B — Multi-connection concurrency tests**

Tests 24–26.

These require independent database sessions. A single `psql` session is insufficient.

**Category C — Network failure recovery**

Test 28.

This requires a controlled connection interruption around COMMIT. It cannot be honestly represented by a simple SQL assertion.

## 4.2 Required test output

The test runner must produce:

- PostgreSQL server version.
- Migration start and end status.
- Test name.
- PASS or FAIL.
- SQLSTATE for expected failures.
- Unexpected SQL errors.
- Runtime database role.
- Final database consistency checks.

No test should be marked PASS merely because an expected error was written in a test description.

# 5. Corrected Project-Creation Transaction

The previous identifier-overwrite defect is corrected below.

This is a transaction illustration using the table and column names from the existing design. It is **not proof that an integrated migration containing these objects has been installed**.

The authenticated `user_id` must come from the backend's validated identity mapping. In this example, the synthetic user is created only to make the test self-contained.

```sql
\set ON_ERROR_STOP on

BEGIN;

-- ---------------------------------------------------------
-- 1. Create a synthetic identity for this database test.
-- Production must use an existing authenticated user.
-- ---------------------------------------------------------

INSERT INTO pm.app_users (
    oidc_issuer,
    oidc_subject,
    email
)
VALUES (
    'https://identity.example.test',
    'test16-owner-001',
    'test16-owner@example.test'
)
RETURNING id AS user_id
\gset

-- ---------------------------------------------------------
-- 2. Reserve the idempotency key.
-- ---------------------------------------------------------

INSERT INTO pm.idempotency_requests (
    user_id,
    operation,
    idempotency_key,
    request_sha256
)
VALUES (
    :'user_id',
    'pm_create_project',
    'test16-project-create-001',
    decode(repeat('11', 32), 'hex')
);

-- ---------------------------------------------------------
-- 3. Create the project.
-- ---------------------------------------------------------

INSERT INTO pm.projects (
    name,
    slug,
    description,
    owner_user_id,
    memory_sequence
)
VALUES (
    'Test 16 Synthetic Project',
    'test16-synthetic-project',
    'Disposable PostgreSQL integration test',
    :'user_id',
    0
)
RETURNING id AS project_id
\gset

-- ---------------------------------------------------------
-- 4. Create OWNER membership for the same user.
-- ---------------------------------------------------------

INSERT INTO pm.project_members (
    project_id,
    user_id,
    role,
    added_by
)
VALUES (
    :'project_id',
    :'user_id',
    'OWNER',
    :'user_id'
);

-- ---------------------------------------------------------
-- 5. Append PROJECT_CREATED.
-- project_sequence is deliberately omitted.
-- PostgreSQL must allocate sequence 1.
-- ---------------------------------------------------------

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
    :'project_id',
    'PROJECT_CREATED',
    1,
    'PROJECT',
    :'project_id',
    1,
    1,
    :'user_id',
    NULL,
    jsonb_build_object(
        'name', 'Test 16 Synthetic Project',
        'slug', 'test16-synthetic-project',
        'evidence_ids', '[]'::jsonb
    ),
    'test16-project-create-001',
    gen_random_uuid()
)
RETURNING event_id
\gset

-- ---------------------------------------------------------
-- 6. Complete the reservation using the distinct IDs.
-- ---------------------------------------------------------

UPDATE pm.idempotency_requests
SET
    project_id = :'project_id',
    event_id = :'event_id',
    response_json = jsonb_build_object(
        'success', true,
        'persisted', true,
        'user_id', :'user_id',
        'project_id', :'project_id',
        'event_id', :'event_id',
        'project_sequence', 1
    )
WHERE user_id = :'user_id'
  AND operation = 'pm_create_project'
  AND idempotency_key = 'test16-project-create-001';

-- ---------------------------------------------------------
-- 7. Verify identities before commit.
-- ---------------------------------------------------------

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pm.projects p
        JOIN pm.project_members m
          ON m.project_id = p.id
         AND m.user_id = p.owner_user_id
        WHERE p.slug = 'test16-synthetic-project'
          AND m.role = 'OWNER'
    ) THEN
        RAISE EXCEPTION 'PROJECT_OWNER_MEMBERSHIP_MISMATCH';
    END IF;
END;
$$;

-- ---------------------------------------------------------
-- 8. Commit.
-- Deferred constraints must pass here.
-- ---------------------------------------------------------

COMMIT;
```

## Expected committed state

| Invariant | Expected value |
|---|---|
| Project owner | `user_id` |
| OWNER membership user | Same `user_id` |
| Project event actor | Same `user_id` |
| Event project | `project_id` |
| Event aggregate ID | `project_id` |
| Idempotency user | `user_id` |
| Idempotency project | `project_id` |
| Idempotency event | `event_id` |
| Project sequence | 1 |
| Project latest hash | Hash of PROJECT_CREATED |
| Event previous hash | NULL |
| Idempotency response | Complete and matching |

**Execution status:** NOT EXECUTED.

# 6. Transaction-Level Verification Matrix

| MCP operation | Authorization | Idempotency | Projection mutation | Event | Snapshot | Deferred checks | Success response |
|---|---|---|---|---|---|---|---|
| `pm_create_project` | Authenticated actor becomes owner | Required | Project and OWNER membership | PROJECT_CREATED | No | Owner, event, idempotency | After COMMIT |
| `pm_start_session` | Project member; actor owns session | Required | New ACTIVE session | SESSION_STARTED | Yes | Final snapshot, watermark, event | After COMMIT |
| `pm_create_objective` | Authorized active session | Required | New objective | OBJECTIVE_CREATED | No | Projection/event | After COMMIT |
| `pm_create_decision` | Authorized active session | Required | New PROPOSED decision | DECISION_PROPOSED | No | Initial state, projection/event | After COMMIT |
| `pm_approve_decision` | OWNER authorization | Required | Decision version increment | DECISION_APPROVED | No | Approval and projection/event | After COMMIT |
| `pm_create_task` | Authorized active session | Required | New READY task | TASK_CREATED | No | Projection/event | After COMMIT |
| `pm_register_evidence` | Authorized active session | Required | New evidence and optional task link | EVIDENCE_REGISTERED | No | Evidence references, version | After COMMIT |
| `pm_update_task` | Authorized active session | Required | Task status/version | TASK_STATUS_CHANGED | No | State transition and completion proof | After COMMIT |
| `pm_end_session` | Session owner | Required | Session becomes COMPLETED | SESSION_COMPLETED | No | Session and projection/event | After COMMIT |

## Mandatory write ordering

1. Validate OAuth identity in the backend.
2. Resolve the internal user ID.
3. Validate MCP input.
4. Begin transaction.
5. Lock the project row.
6. Check membership and authorization.
7. Resolve or reserve idempotency.
8. Return an existing matching result if the operation already committed.
9. Reject key reuse with a different request hash.
10. Validate session ownership and status.
11. Validate expected project sequence.
12. Validate aggregate version.
13. Apply projection mutation.
14. Insert the event.
15. Insert event-evidence references.
16. Complete the idempotency response.
17. Run deferred checks.
18. COMMIT.
19. Only then return success to ChatGPT.

A successful SQL INSERT is not a successful MCP operation.

A successful MCP write means the database transaction committed.

# 7. Runtime Security Verification

## 7.1 Required security matrix

| Runtime attempt | Required result | Enforcement category |
|---|---|---|
| UPDATE memory event | Denied | Database privilege and immutable trigger |
| DELETE memory event | Denied | Database privilege and immutable trigger |
| UPDATE snapshot | Denied | Database privilege and immutable trigger |
| DELETE snapshot | Denied | Database privilege and immutable trigger |
| Change project sequence | Denied | Column privilege and trigger |
| Change latest event hash | Denied | Column privilege and trigger |
| Insert arbitrary OWNER membership | Denied | Restricted membership write boundary |
| Transfer project owner | Denied | Owner immutability trigger |
| Insert VERIFIED evidence | Denied | Role-aware database trigger and privileges |
| Complete task without proof | Denied | Database completion trigger |
| Alter migration tables | Denied | Object ownership and DDL privileges |
| Replace integrity function | Denied | Function ownership and schema privileges |
| Disable integrity triggers | Denied | No table ownership or superuser privileges |

## 7.2 Important security distinction

The following are database-enforceable:

- Event immutability.
- Snapshot immutability.
- Project sequence/hash protection.
- Owner transfer prohibition.
- Foreign-key relationships.
- Deferred integrity constraints.
- Runtime DDL restrictions.
- Runtime inability to create VERIFIED evidence, provided the actual connection uses the restricted runtime role.

The following require backend guarantees:

- Validating the ChatGPT/OAuth token.
- Mapping issuer and subject to an internal user.
- Ensuring the model cannot choose the actor identity.
- Returning success only after COMMIT.
- Handling ambiguous commit outcomes.
- Enforcing the intended application authorization policy.

A shared PostgreSQL runtime role does not independently authenticate each ChatGPT user.

## 7.3 Required catalog verification

The eventual test runner must inspect:

```sql
SELECT version();

SELECT
    rolname,
    rolsuper,
    rolcreaterole,
    rolcreatedb,
    rolcanlogin,
    rolbypassrls
FROM pg_roles
WHERE rolname IN (
    'pm_runtime',
    'pm_migrator'
);

SELECT
    n.nspname,
    c.relname,
    pg_get_userbyid(c.relowner) AS object_owner
FROM pg_class c
JOIN pg_namespace n
  ON n.oid = c.relnamespace
WHERE n.nspname = 'pm'
ORDER BY c.relname;

SELECT
    p.proname,
    pg_get_userbyid(p.proowner) AS function_owner,
    p.prosecdef,
    p.proconfig
FROM pg_proc p
JOIN pg_namespace n
  ON n.oid = p.pronamespace
WHERE n.nspname = 'pm'
ORDER BY p.proname;

SELECT
    n.nspname,
    c.relname,
    t.tgname,
    t.tgenabled
FROM pg_trigger t
JOIN pg_class c
  ON c.oid = t.tgrelid
JOIN pg_namespace n
  ON n.oid = c.relnamespace
WHERE n.nspname = 'pm'
  AND NOT t.tgisinternal
ORDER BY c.relname, t.tgname;
```

These checks have not been run.

# 8. MCP-to-Database Transaction Mapping

| MCP tool | Actor | Database operation | Authorization | Idempotency | Snapshot | Commit requirement |
|---|---|---|---|---|---|---|
| `pm_create_project` | Validated user | Create project, membership and event | Actor becomes owner | Required | No | Commit before response |
| `pm_start_session` | Project member | Create session and event | Member access; session belongs to actor | Required | Create after event | Commit before response |
| `pm_create_objective` | Session owner | Insert objective and event | Active owned session | Required | No | Commit before response |
| `pm_create_decision` | Session owner | Insert PROPOSED decision and event | Active owned session | Required | No | Commit before response |
| `pm_approve_decision` | Project OWNER | Update decision and event | Owner-only | Required | No | Commit before response |
| `pm_create_task` | Session owner | Insert task and event | Active owned session | Required | No | Commit before response |
| `pm_register_evidence` | Session owner | Insert evidence, links and event | Active owned session | Required | No | Commit before response |
| `pm_update_task` | Session owner | Update task and event | Valid state transition | Required | No | Commit before response |
| `pm_end_session` | Session owner | Complete session and event | Session owner | Required | No | Commit before response |

## Required response behavior

The MCP server must not return:

```json
{
  "success": true,
  "persisted": true
}
```

until COMMIT has succeeded.

If COMMIT outcome is unknown:

```json
{
  "success": false,
  "error": "PERSISTENCE_OUTCOME_UNKNOWN",
  "retryable": true
}
```

The retry must use the original idempotency key.

It must not create a new key and repeat the business operation.

# 9. Actual PostgreSQL Execution Results

## NOT EXECUTED

No PostgreSQL migration or verification test was run.

No PostgreSQL version or successful command output is available.

The execution environment check found no available:

- `psql`
- PostgreSQL server binary
- `initdb`
- Docker
- Podman

Therefore, I cannot report:

- Successful clean migration installation.
- Successful trigger creation.
- Successful deferred-trigger behavior.
- Successful role/ownership configuration.
- Successful runtime privilege tests.
- Successful concurrent idempotency tests.
- Successful stale-context tests.
- Successful ambiguous-commit recovery.

No successful test output is fabricated.

# 10. Remaining Risks and Limitations

## 10.1 PostgreSQL execution

This is the immediate blocker.

The migration must be executed in a disposable PostgreSQL 16+ environment before any implementation-readiness claim.

## 10.2 Projection/event correctness

A complete migration must test both directions:

- Every event corresponds to the final projection version.
- Every projection mutation has a corresponding event.

Checking only event-to-projection correspondence is insufficient.

## 10.3 Actor authorization

The database cannot independently validate the ChatGPT OAuth identity.

The backend must own the identity mapping and must never trust an actor ID supplied by the model.

## 10.4 VERIFIED evidence

The first slice has no evidence-verification MCP operation.

Therefore:

- Runtime-created evidence must remain unverified or user-reported.
- Runtime must not create VERIFIED evidence.
- A task must not become DONE without VERIFIED COMPLETION_PROOF.
- The positive verification path must remain a separately authorized capability.

## 10.5 Snapshot semantic correctness

A valid snapshot hash proves that the stored snapshot bytes match the calculated hash.

It does not prove that the snapshot represents the actual projections.

The recovery process must replay events and compare reconstructed state with the stored projections.

## 10.6 Concurrency

The unique idempotency key constraint and project-row lock must be tested using independent database connections.

A sequential test cannot prove concurrent correctness.

## 10.7 Ambiguous commit

The recovery path must be tested with a real connection interruption around COMMIT.

A normal rollback test is not a substitute.

## 10.8 Owner decisions

DEC-01, DEC-02, DEC-03, DEC-04 and DEC-05 remain UNRESOLVED.

This assessment does not approve PostgreSQL under DEC-02 or resolve any other owner decision.

## 10.9 ChatGPT integration

No actual ChatGPT MCP connection, OAuth flow, write invocation or persistent cross-conversation recovery has been tested as part of Test 16.

Database correctness and ChatGPT integration are separate verification milestones.

# 11. Final Implementation-Readiness Verdict

# NOT READY

The Test 16 acceptance criteria have not been met.

The database design has meaningful corrections from Test 15, but there is no verified integrated Migration 0001 and no executed PostgreSQL verification suite.

The next acceptance gate is:

1. Produce one complete migration file.
2. Produce one test runner using that exact migration.
3. Install it into a clean disposable PostgreSQL 16+ database.
4. Run all single-connection tests.
5. Run concurrency tests with independent connections.
6. Run ambiguous-commit recovery through a controlled connection interruption.
7. Run all security tests using the actual application runtime login and role.
8. Record the PostgreSQL version and raw test output.
9. Reconcile every failure before requesting another review.

Until those steps succeed, the PostgreSQL persistence foundation must not be described as implemented, verified, or ready for controlled implementation review.

**No repository files were modified. No migration was executed. No tests are claimed as passed. DEC-01 through DEC-05 remain unresolved.**
