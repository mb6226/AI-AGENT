# AI Project Manager
# Focused Technical Correction to Corrected Technical Architecture v0.2

**Document status:** DESIGN CORRECTION — NOT IMPLEMENTED  
**Architecture approval:** NOT APPROVED  
**Implementation status:** NOT VERIFIED  
**Scope:** Event consistency, database integrity, health persistence, scheduling, agent contracts, worker fencing, approval/execution consistency, historical reconstruction, and final consistency audit.

---

# A. Defect-by-Defect Resolution Matrix

The following matrix defines what this correction changes, where the correction belongs, and how it must be tested.

| ID | Defect | Correction incorporated | Architecture section | Acceptance test | Remaining limitation |
|---|---|---|---|---|---|
| COR-01 | Aggregate-version uniqueness conflicts with multiple events per transition | One aggregate version per committed state transition; multiple events are ordered by `event_index` within that version | C | AT-EVT-01, AT-EVT-02 | Database-specific transaction and sequence implementation must be validated |
| COR-02 | Project-scoped foreign keys do not consistently prevent cross-project references | Every referenced project-scoped entity has `UNIQUE(project_id,id)`; relationships use composite foreign keys | B | AT-DB-01 | Some external-provider references cannot be protected by relational foreign keys |
| COR-03 | Project-to-baseline relationship is incomplete | Project's current baseline uses a composite FK to a baseline belonging to the same project | B | AT-DB-02 | Baseline activation policy remains a domain rule |
| COR-04 | Health assessments lack a complete persistent and historical model | Immutable assessment snapshots, evidence links, ruleset versions, baseline references, and append-only overrides | D | AT-HLT-01, AT-HLT-02 | Historical accuracy depends on preserving all referenced inputs and rulesets |
| COR-05 | Scheduling does not define a complete temporal solver | Calendar-aware temporal constraint model, feasibility rules, cycle evaluation, and separate POC/production scopes | E | AT-SCH-01 through AT-SCH-05 | Production solver and calendar semantics require implementation benchmarking |
| COR-06 | Agent schemas are insufficiently strict | Versioned JSON Schemas with typed nested objects, operation-specific payloads, and cross-field validation | F | AT-AGT-01 through AT-AGT-04 | JSON Schema alone cannot enforce authorization or database-dependent validity |
| COR-07 | Worker leases do not prevent stale workers from writing | Monotonically increasing fencing tokens, compare-and-swap updates, and centralized external dispatch | G | AT-WRK-01 through AT-WRK-04 | A provider call already dispatched cannot necessarily be cancelled |
| COR-08 | Approval consumption and external execution are not transactionally coherent | Approval is bound to one immutable operation; it is consumed atomically with durable dispatch intent | H | AT-APR-01 through AT-APR-05 | External provider outcomes can remain ambiguous until reconciled |
| COR-09 | Historical reconstruction lacks an exact algorithm | Aggregate event order, global recorded position, valid-time facts, correction events, and deterministic replay | I | AT-HIS-01 through AT-HIS-04 | Cross-system facts are only as complete as their recorded provenance |
| COR-10 | The previous design may imply stronger guarantees than external providers support | Explicit local versus external idempotency boundaries; no assumption of GitHub exactly-once execution | G, H, K | AT-EXT-01, AT-EXT-02 | Provider-specific conditional writes and read-back capabilities vary |

**Resolution classification**

- **Design corrected:** The proposed model is sufficiently precise to implement and test.
- **Implementation verified:** Requires actual code and test evidence. None is claimed here.
- **Owner-dependent:** Requires a decision under DEC-01 through DEC-05.
- **Residual technical risk:** Remains explicitly identified in Section K.

---

# B. Corrected Database Constraints

## B1. Database reference assumptions

The following constraints use PostgreSQL-style SQL as a concrete reference notation.

This is not a decision to adopt PostgreSQL. DEC-02 remains unresolved.

If another database is selected, it must provide equivalent guarantees for:

- Composite foreign keys.
- Unique and check constraints.
- Transactional state mutation and event insertion.
- Atomic compare-and-swap updates.
- Durable transaction commits.
- Appropriate locking or serializable/optimistic concurrency.
- Append-only or equivalently protected event records.

If the selected database cannot provide a required guarantee, the architecture must be revised before implementation.

## B2. Mandatory project-scoped identity rule

Every project-scoped entity has:

```sql
project_id UUID NOT NULL,
id         UUID NOT NULL,

PRIMARY KEY (id),
UNIQUE (project_id, id),

FOREIGN KEY (project_id)
    REFERENCES projects(id)
    ON DELETE RESTRICT
```

The additional `UNIQUE(project_id,id)` is mandatory even though `id` is already globally unique.

It permits composite foreign keys that make cross-project references impossible at the database level.

A globally unique UUID is not a substitute for project-scoped referential integrity.

## B3. Project-scoped table audit

The following inventory covers the core project-scoped tables in the architecture.

For every table listed, unless explicitly identified as global:

1. `project_id` is `NOT NULL`.
2. `id` is the primary key.
3. `UNIQUE(project_id,id)` exists.
4. Every reference to another project-scoped row uses a composite foreign key.
5. The referenced row must belong to the same `project_id`.

| Table | Required composite identity | Project-scoped references |
|---|---|---|
| objectives | `(project_id,id)` | Project |
| deliverables | `(project_id,id)` | Objective |
| milestones | `(project_id,id)` | Project |
| tasks | `(project_id,id)` | Milestone, optional parent task |
| milestone_tasks | `(project_id,id)` or composite natural key | Milestone and task |
| task_dependencies | `(project_id,id)` | Predecessor task and successor task |
| acceptance_criteria | `(project_id,id)` | Task, milestone, deliverable, or other explicitly modelled target |
| evidence_artifacts | `(project_id,id)` | Project |
| evidence_observations | `(project_id,id)` | Evidence artifact |
| claims | `(project_id,id)` | Project |
| claim_revisions | `(project_id,id)` | Claim |
| claim_evidence_links | `(project_id,id)` | Claim revision and evidence observation |
| criterion_evaluations | `(project_id,id)` | Acceptance criterion and claim revision/evidence references |
| risks | `(project_id,id)` | Project |
| issues | `(project_id,id)` | Project; optional linked risk |
| decisions | `(project_id,id)` | Project |
| approvals | `(project_id,id)` | External operation or other explicitly typed target |
| external_operations | `(project_id,id)` | Project; approval |
| external_resources | `(project_id,id)` | Project; external operation where applicable |
| agent_executions | `(project_id,id)` | Project |
| agent_messages | `(project_id,id)` | Agent execution |
| domain_events | `(project_id,id)` | Project; aggregate reference through explicit aggregate model |
| outbox_events | `(project_id,id)` | Domain event |
| inbox_events | `(project_id,id)` | Project; consumer identity |
| reports | `(project_id,id)` | Project |
| report_items | `(project_id,id)` | Report and explicitly typed source entity |
| schedule_calendars | `(project_id,id)` | Project |
| schedule_calendar_versions | `(project_id,id)` | Schedule calendar |
| schedule_baselines | `(project_id,id)` | Project |
| schedule_revisions | `(project_id,id)` | Project and optional baseline |
| health_assessments | `(project_id,id)` | Project and optional baseline |
| health_assessment_evidence | `(project_id,id)` or composite key | Health assessment and evidence observation |
| health_overrides | `(project_id,id)` | Project and health assessment |

**Important:** The inventory does not make all references safe automatically. Each relationship must have the corresponding composite foreign key defined below.

## B4. Exact composite foreign-key pattern

For example, a task referencing a milestone:

```sql
ALTER TABLE milestones
    ADD CONSTRAINT uq_milestones_project_id
    UNIQUE (project_id, id);

ALTER TABLE tasks
    ADD CONSTRAINT fk_tasks_milestone_same_project
    FOREIGN KEY (project_id, milestone_id)
    REFERENCES milestones(project_id, id)
    ON DELETE RESTRICT;
```

For a task dependency:

```sql
ALTER TABLE tasks
    ADD CONSTRAINT uq_tasks_project_id
    UNIQUE (project_id, id);

ALTER TABLE task_dependencies
    ADD CONSTRAINT fk_dependency_predecessor_same_project
    FOREIGN KEY (project_id, predecessor_task_id)
    REFERENCES tasks(project_id, id)
    ON DELETE RESTRICT;

ALTER TABLE task_dependencies
    ADD CONSTRAINT fk_dependency_successor_same_project
    FOREIGN KEY (project_id, successor_task_id)
    REFERENCES tasks(project_id, id)
    ON DELETE RESTRICT;

ALTER TABLE task_dependencies
    ADD CONSTRAINT ck_dependency_distinct_tasks
    CHECK (predecessor_task_id <> successor_task_id);
```

For a claim revision:

```sql
ALTER TABLE claims
    ADD CONSTRAINT uq_claims_project_id
    UNIQUE (project_id, id);

ALTER TABLE claim_revisions
    ADD CONSTRAINT fk_claim_revision_same_project
    FOREIGN KEY (project_id, claim_id)
    REFERENCES claims(project_id, id)
    ON DELETE RESTRICT;
```

For evidence links:

```sql
ALTER TABLE claim_revisions
    ADD CONSTRAINT uq_claim_revisions_project_id
    UNIQUE (project_id, id);

ALTER TABLE evidence_observations
    ADD CONSTRAINT uq_evidence_observations_project_id
    UNIQUE (project_id, id);

ALTER TABLE claim_evidence_links
    ADD CONSTRAINT fk_claim_link_revision_same_project
    FOREIGN KEY (project_id, claim_revision_id)
    REFERENCES claim_revisions(project_id, id)
    ON DELETE RESTRICT;

ALTER TABLE claim_evidence_links
    ADD CONSTRAINT fk_claim_link_observation_same_project
    FOREIGN KEY (project_id, evidence_observation_id)
    REFERENCES evidence_observations(project_id, id)
    ON DELETE RESTRICT;
```

Equivalent composite constraints are mandatory for all other project-scoped relationships.

## B5. Correct project-to-baseline relationship

A project must not point to a baseline belonging to another project.

The relationship is:

- One project has zero or more schedule baselines.
- A project has zero or one current baseline.
- Each baseline belongs to exactly one project.
- A current baseline must be a baseline of the same project.

Reference DDL:

```sql
CREATE TABLE schedule_baselines (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,
    baseline_number BIGINT NOT NULL,
    status TEXT NOT NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,

    UNIQUE (project_id, id),
    UNIQUE (project_id, baseline_number),

    FOREIGN KEY (project_id)
        REFERENCES projects(id)
        ON DELETE RESTRICT,

    CHECK (
        status IN (
            'DRAFT',
            'APPROVED',
            'SUPERSEDED',
            'CANCELLED'
        )
    )
);
```

The project contains:

```sql
ALTER TABLE projects
    ADD COLUMN current_baseline_id UUID NULL;

ALTER TABLE projects
    ADD CONSTRAINT fk_project_current_baseline_same_project
    FOREIGN KEY (id, current_baseline_id)
    REFERENCES schedule_baselines(project_id, id)
    DEFERRABLE INITIALLY DEFERRED;
```

The project/baseline relationship is cyclic at the schema level because the project points to a baseline that points back to its project.

The deferred constraint permits the transaction to create a project, create its baseline, and assign that baseline before commit.

A baseline may be set as current only if its status is `APPROVED`. This is a domain invariant enforced by the baseline-activation service and a database trigger or equivalent database-enforced mechanism if the chosen database supports it safely.

The project must never reference a baseline belonging to another project.

## B6. Remaining relationships that require application-level validation

Some relationships cannot be made safe using ordinary foreign keys alone.

These must be identified rather than disguised as database guarantees.

| Relationship | Database protection | Additional validation |
|---|---|---|
| Agent proposal to a target entity of one of several types | Prefer separate typed proposal tables or explicit nullable FKs | Validate operation-specific target and project scope |
| Report item to a source of several possible types | Use typed source link tables or separate FKs | Validate supported source type and snapshot version |
| Domain event to a polymorphic aggregate | Use an aggregate registry table or typed aggregate tables | Validate aggregate type and expected version |
| External resource to a remote GitHub object | Local project FK only | Verify repository allowlist and remote identity |
| User actor to project membership | Membership FK where applicable | Recheck membership and permission at execution |
| Evidence observation to a remote source | Local evidence FK only | Verify source provenance and retrieval status |
| Calendar compatibility across tasks | Calendar FKs | Solver validates time zone, working-time, and lag semantics |
| Semantic validity of a claim-evidence relationship | Composite FKs | Evidence evaluator checks whether the evidence supports the claim |
| Approval policy compliance | FK to approval and operation | Execution-time authorization and policy-version validation |

**Polymorphic-reference rule:** Core project data must not depend on unconstrained `(entity_type, entity_id)` columns for referential integrity.

Where a true polymorphic relationship is required, use a shared `project_entities` registry with a unique `(project_id, entity_type, entity_id)` key and foreign keys from the registry to the concrete entity tables. The registry must be maintained in the same transaction as the concrete entity.

## B7. Delete and retention behavior

Default behavior:

- Projects: soft-delete or enter a controlled archival state; no direct cascade deletion.
- Tasks, milestones, decisions, risks, issues: soft deletion or cancellation with audit history.
- Evidence artifacts and observations: immutable; deletion only through a governed retention/purge process.
- Claims and claim revisions: append-only revisions; no in-place historical rewrite.
- Domain events: append-only.
- Outbox and inbox records: retained according to operational replay and audit requirements.
- Approvals: never cascade-delete.
- External operations: never cascade-delete.
- Reports: immutable snapshots or explicitly versioned revisions.
- Baselines: immutable after approval; supersede rather than edit.
- Health assessments and overrides: append-only.

A purge operation must record:

- Authorized actor.
- Legal or policy basis.
- Scope.
- Retention-policy version.
- Purge timestamp.
- Affected identifiers.
- Whether audit evidence was retained or irreversibly anonymized.

Database foreign keys use `RESTRICT` for protected records. Cascading deletion is not permitted for audit, evidence, approval, external-operation, or event history.

## B8. Essential indexes

At minimum:

```sql
CREATE INDEX ix_tasks_project_status
    ON tasks(project_id, status);

CREATE INDEX ix_tasks_project_assignee
    ON tasks(project_id, assignee_user_id);

CREATE INDEX ix_tasks_project_due
    ON tasks(project_id, due_at);

CREATE INDEX ix_dependencies_project_predecessor
    ON task_dependencies(project_id, predecessor_task_id);

CREATE INDEX ix_dependencies_project_successor
    ON task_dependencies(project_id, successor_task_id);

CREATE INDEX ix_events_aggregate_order
    ON domain_events(
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index
    );

CREATE INDEX ix_events_recorded_position
    ON domain_events(recorded_position);

CREATE INDEX ix_outbox_pending
    ON outbox_events(status, next_attempt_at);

CREATE INDEX ix_inbox_consumer_event
    ON inbox_events(consumer_name, event_id);

CREATE INDEX ix_health_project_time
    ON health_assessments(project_id, recorded_at);

CREATE INDEX ix_health_override_project_time
    ON health_overrides(project_id, recorded_at);

CREATE INDEX ix_external_ops_project_status
    ON external_operations(project_id, status);

CREATE INDEX ix_agent_execution_lease
    ON agent_executions(status, lease_expires_at);

CREATE INDEX ix_approvals_project_status_expiry
    ON approvals(project_id, status, expires_at);
```

Additional indexes must be derived from observed query plans rather than added indiscriminately.

**Acceptance tests**

- AT-DB-01: Attempt every core cross-project relationship. The database must reject each invalid insert/update.
- AT-DB-02: Attempt to assign another project's baseline as current. The database must reject it.
- AT-DB-03: Verify all project-scoped tables have the required composite identity.
- AT-DB-04: Verify protected records cannot be deleted through cascade behavior.

---

# C. Corrected Event Model

## C1. One aggregate version per committed transition

The previous ambiguity is resolved by adopting this rule:

> One successful aggregate state transition increments the aggregate version exactly once. That transition may emit one or more domain events. All events emitted by that transition share the same aggregate version and receive a unique event index.

Example:

A task changes from `IN_PROGRESS` to `IN_REVIEW`.

The transaction may emit:

1. `TaskStatusChanged`
2. `TaskReviewRequested`
3. `AcceptanceEvaluationRequested`

All three events use:

```text
aggregate_version = 12
event_index       = 1, 2, 3
```

The next successful transition uses aggregate version 13.

There is no unique constraint on `(aggregate_id, aggregate_version)` alone.

## C2. Exact event constraints

Conceptual schema:

```sql
CREATE TABLE domain_events (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,

    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_index INTEGER NOT NULL,

    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,

    actor_id UUID,
    valid_time TIMESTAMPTZ NOT NULL,
    recorded_time TIMESTAMPTZ NOT NULL,
    recorded_position BIGINT NOT NULL,

    correlation_id UUID NOT NULL,
    causation_id UUID,

    payload JSONB NOT NULL,
    payload_hash TEXT NOT NULL,

    UNIQUE (
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index
    ),

    UNIQUE (recorded_position),

    CHECK (aggregate_version > 0),
    CHECK (event_index > 0),
    CHECK (schema_version > 0),

    FOREIGN KEY (project_id)
        REFERENCES projects(id)
        ON DELETE RESTRICT
);
```

If an aggregate registry is used, replace the unconstrained aggregate reference with a composite FK to the registry.

The event table must not be updated or deleted by ordinary application roles.

## C3. Aggregate version rules

For an aggregate currently at version `N`:

1. A command must provide `expected_version = N`.
2. The domain service validates the command and its preconditions.
3. The service applies the transition.
4. The aggregate version becomes `N+1`.
5. One or more events are assigned `(N+1, event_index)`.
6. The aggregate update, events, and outbox rows commit atomically.
7. If another transaction has already changed the aggregate, the command fails with a concurrency conflict.

A no-op command does not increment the version unless it records a meaningful domain fact as an explicit event.

## C4. Exact transaction boundary

One database transaction must contain:

```text
BEGIN

1. Lock or compare-and-swap the aggregate at expected version.
2. Validate the current state and transition preconditions.
3. Validate actor and project scope.
4. Apply the aggregate state mutation.
5. Increment aggregate version once.
6. Insert all domain events for the transition.
7. Insert one outbox row for each publishable event.
8. Insert associated audit records, if separate.
9. Commit.

COMMIT
```

If any step fails, the whole transaction rolls back.

It is prohibited to:

- Commit the task update and then separately write its event.
- Write the event and later attempt to update the task.
- Publish a message before the transaction commits.
- Assume an in-memory callback is a durable event.

## C5. Transactional outbox

Outbox identity:

```text
outbox_event_id
project_id
domain_event_id
status
attempt_count
next_attempt_at
published_at
last_error
```

Constraints:

```sql
UNIQUE (project_id, domain_event_id)
```

The outbox publisher:

1. Claims pending rows using a safe row-locking mechanism.
2. Publishes the event.
3. Marks it published only after the broker confirms acceptance.
4. Retries transient failures.
5. Does not delete the original domain event.

A crash after publishing but before marking the row published can cause duplicate delivery. This is expected.

## C6. Consumer inbox and deduplication

Each consumer maintains:

```text
consumer_name
event_id
received_at
processed_at
processing_status
result_reference
```

Constraint:

```sql
UNIQUE (consumer_name, event_id)
```

Consumer transaction:

```text
BEGIN

1. Insert inbox record.
2. If duplicate, stop without repeating effects.
3. Validate event schema and project scope.
4. Apply local projection or domain reaction.
5. Mark inbox record processed.

COMMIT
```

If processing fails, the inbox record remains retryable according to its state.

The consumer's business effect and processed marker must commit atomically.

## C7. Recorded position and event ordering

Each event has:

- `aggregate_version`: version of the aggregate transition.
- `event_index`: ordering within that transition.
- `recorded_position`: global committed event position.
- `recorded_time`: database-recorded time.
- `valid_time`: time the fact is asserted to apply in the real/project domain.

A global `recorded_position` must be allocated transactionally.

A reference implementation can use a locked event-clock row:

```text
BEGIN
  lock event_clock
  increment event_clock.position
  allocate position to event batch
  insert events
COMMIT
```

The lock is held until commit. This serializes global event-position allocation and provides a deterministic committed order.

This is simple and correct but may become a throughput bottleneck. A database-specific commit-order mechanism may replace it only if it preserves the same reconstruction guarantees.

---

# D. Project Health Persistence Model

## D1. Health assessment is an immutable record

Health must not exist only as a mutable `projects.health_status` field.

The project may expose a cached current health value, but the authoritative record is an immutable health assessment.

A health assessment must preserve:

- Health state.
- Assessment time.
- Recorded time.
- Ruleset identifier and version.
- Baseline reference.
- Schedule revision reference.
- Input snapshot.
- Input snapshot hash.
- Explanation.
- Triggering evidence.
- Calculation result.
- Any uncertainty or missing inputs.
- Actor or process that initiated the calculation.

## D2. Health assessment schema

Conceptual table:

```sql
CREATE TABLE health_assessments (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,

    assessment_number BIGINT NOT NULL,

    health_status TEXT NOT NULL,

    ruleset_id TEXT NOT NULL,
    ruleset_version TEXT NOT NULL,

    baseline_id UUID,
    schedule_revision_id UUID,

    input_snapshot JSONB NOT NULL,
    input_snapshot_hash TEXT NOT NULL,

    explanation JSONB NOT NULL,
    uncertainty_summary JSONB NOT NULL,

    calculated_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,

    triggering_event_id UUID,
    initiated_by TEXT NOT NULL,

    UNIQUE(project_id, id),
    UNIQUE(project_id, assessment_number),

    FOREIGN KEY(project_id)
        REFERENCES projects(id)
        ON DELETE RESTRICT,

    FOREIGN KEY(project_id, baseline_id)
        REFERENCES schedule_baselines(project_id, id)
        ON DELETE RESTRICT,

    FOREIGN KEY(project_id, schedule_revision_id)
        REFERENCES schedule_revisions(project_id, id)
        ON DELETE RESTRICT,

    CHECK (
        health_status IN (
            'ON_TRACK',
            'AT_RISK',
            'OFF_TRACK',
            'UNKNOWN'
        )
    )
);
```

The input snapshot must contain the exact values used by the assessment, not merely references to mutable current rows.

The hash must be calculated over a canonical serialization.

## D3. Triggering evidence

Use an explicit join table:

```text
health_assessment_evidence
- id
- project_id
- health_assessment_id
- evidence_observation_id
- contribution
- explanation
```

Required constraints:

```sql
UNIQUE (
    project_id,
    health_assessment_id,
    evidence_observation_id
)
```

Composite foreign keys must reference both the health assessment and the evidence observation using the same project ID.

`contribution` identifies whether the observation:

- Supports a health conclusion.
- Contradicts a health conclusion.
- Explains uncertainty.
- Indicates a blocker.
- Indicates a recovered condition.

## D4. Health override history

An override must not rewrite an assessment.

Use an append-only `health_overrides` table:

```text
id
project_id
health_assessment_id
previous_override_id
requested_status
reason
scope
actor_id
authorized_by
created_at
expires_at
revoked_at
revocation_reason
```

The override record must preserve:

- Original computed status.
- Requested override status.
- Reason.
- Scope.
- Requesting actor.
- Authorizing actor.
- Creation and expiry times.
- Revocation information.
- Applicable policy version.

A separate current-override projection may be maintained for efficient reads.

A new override creates a new record. Revocation creates an event and updates the projection; it does not delete the historical override.

## D5. Health event sequence

Examples:

- `HealthAssessmentCreated`
- `HealthOverrideRequested`
- `HealthOverrideAuthorized`
- `HealthOverrideRevoked`
- `HealthAssessmentSuperseded`

Every event is recorded using the event model in Section C.

## D6. Historical health reconstruction

To reconstruct health at a given point:

1. Select the relevant health assessment by recorded position/time.
2. Load its immutable input snapshot.
3. Verify its snapshot hash.
4. Load the referenced ruleset version.
5. Load the referenced baseline and schedule revision, if still available.
6. Load the linked evidence observations.
7. Reproduce the computed result.
8. Separately apply any valid override that was known at the requested recorded-time cutoff.

A later override must not appear in an earlier historical report.

**Acceptance tests**

- AT-HLT-01: Reproduce a stored assessment from its snapshot and ruleset version.
- AT-HLT-02: Add, revoke, and supersede an override without changing prior assessment records.
- AT-HLT-03: Reconstruct health as known before and after a late-arriving evidence observation.

---

# E. Scheduling Algorithm Specification

## E1. Scheduling model

Each task has:

- Start variable `S_i`.
- Finish variable `F_i`.
- Duration `D_i`.
- Calendar identifier.
- Calendar version.
- Time-zone identifier.
- Optional earliest-start and latest-finish constraints.

For a task using calendar `C_i`:

```text
F_i = C_i(S_i, D_i)
```

`C_i` advances from the start instant, accumulating the required working duration according to the selected calendar version.

A calendar must define:

- IANA time-zone identifier.
- Working weekdays.
- Working intervals.
- Holidays.
- Exceptions.
- Effective date range.
- Calendar version.
- Treatment of ambiguous and nonexistent local times during daylight-saving transitions.

The system stores absolute instants in UTC but evaluates working time in the task's calendar zone.

## E2. Dependency definitions

Let:

- `S_A` = predecessor start.
- `F_A` = predecessor finish.
- `S_B` = successor start.
- `F_B` = successor finish.
- `L` = signed lag.
- `C_L` = calendar used to interpret lag.

Positive lag means waiting time.

Negative lag means permitted overlap or lead.

The dependency constraints are:

| Type | Constraint |
|---|---|
| FS | `S_B >= F_A + L` |
| SS | `S_B >= S_A + L` |
| FF | `F_B >= F_A + L` |
| SF | `F_B >= S_A + L` |

The dependency record must explicitly identify:

```text
predecessor_task_id
successor_task_id
dependency_type
lag_value
lag_unit
lag_calendar_id
lag_calendar_version
```

Lag is not allowed to be interpreted implicitly using whichever task calendar happens to be convenient.

## E3. Numerical examples

The examples use a common continuous elapsed-time calendar for clarity.

### FS example

Task A:

```text
Start: 09:00
Duration: 4 hours
Finish: 13:00
```

Task B has an FS dependency with a positive 2-hour lag.

```text
S_B >= 13:00 + 2 hours
S_B >= 15:00
```

Earliest valid start for B is 15:00.

### SS example

Task A starts at 09:00.

Task B has an SS dependency with a negative 1-hour lag.

```text
S_B >= 09:00 - 1 hour
S_B >= 08:00
```

B may start at 08:00, before A starts, if its other constraints permit it.

### FF example

Task A finishes at 17:00.

Task B has an FF dependency with a positive 3-hour lag.

```text
F_B >= 17:00 + 3 hours
F_B >= 20:00
```

B must finish no earlier than 20:00.

Its start is calculated from its own duration and calendar.

### SF example

Task A starts at 10:00.

Task B has an SF dependency with a negative 2-hour lag.

```text
F_B >= 10:00 - 2 hours
F_B >= 08:00
```

B may finish at 08:00, subject to its own start, duration, and calendar constraints.

## E4. Multiple predecessors

A successor with several dependencies must satisfy all incoming constraints.

For task B:

```text
S_B >= F_A + 2 hours
S_B >= S_C - 1 hour
F_B >= F_D + 3 hours
```

The solver must find one schedule satisfying all constraints.

It must not select only the predecessor that appears most important.

## E5. Temporal feasibility and cycles

A directed dependency cycle is not automatically infeasible.

Feasibility depends on the combined temporal constraints.

For a simplified fixed-duration, elapsed-time model, represent every lower-bound constraint as:

```text
x_v >= x_u + w
```

A cycle is feasible if the sum of its lower-bound weights is less than or equal to zero.

A cycle with a positive total lower-bound weight is infeasible.

Equivalently, transform each lower-bound constraint into an upper-bound difference constraint:

```text
x_u - x_v <= -w
```

The resulting constraint graph is infeasible if it contains a negative-weight cycle.

The sign convention must be consistent throughout the implementation.

### Feasible cyclic example 1

Assume:

```text
A duration = 2 hours
B duration = 1 hour
```

Constraints:

```text
A FS -> B, lag 0:
S_B >= S_A + 2

B SS -> A, lag -3:
S_A >= S_B - 3
```

Combined:

```text
S_A + 2 <= S_B <= S_A + 3
```

A feasible solution exists:

```text
S_A = 09:00
S_B = 11:00
```

The cycle is feasible.

### Feasible cyclic example 2

Constraints:

```text
A SS -> B, lag +1:
S_B >= S_A + 1

B SS -> A, lag -1:
S_A >= S_B - 1
```

Combined:

```text
S_B = S_A + 1
```

A feasible solution exists:

```text
S_A = 09:00
S_B = 10:00
```

The cycle is feasible.

### Infeasible cyclic example 1

Constraints:

```text
A SS -> B, lag +2:
S_B >= S_A + 2

B SS -> A, lag -1:
S_A >= S_B - 1
```

Combining:

```text
S_A >= S_A + 1
```

This is impossible.

The cycle is infeasible.

### Infeasible cyclic example 2

Assume:

```text
A duration = 2 hours
B duration = 1 hour
```

Constraints:

```text
A FS -> B, lag +1:
S_B >= S_A + 3

B FF -> A, lag 0:
F_A >= F_B
```

Since:

```text
F_A = S_A + 2
F_B = S_B + 1
```

The second constraint requires:

```text
S_A + 2 >= S_B + 1
S_B <= S_A + 1
```

But the first constraint requires:

```text
S_B >= S_A + 3
```

No solution exists.

The cycle is infeasible.

## E6. Calendar-aware production solver

The simplified difference-constraint model is not sufficient for arbitrary working calendars.

A production solver must use integer UTC time variables and explicit calendar constraints.

The abstract model is:

```text
S_i ∈ valid planning horizon
F_i = calendar_finish(
    calendar_version_i,
    S_i,
    duration_i
)

For every dependency:
    enforce the appropriate FS/SS/FF/SF inequality.

For every task:
    enforce calendar and availability constraints.

For every milestone/baseline:
    enforce approved scheduling bounds.
```

A constraint-programming or SMT solver may be used, but the technology choice remains subject to DEC-02.

The solver must:

1. Convert all temporal values to a common absolute time representation.
2. Preserve each task's own calendar and time zone.
3. Apply calendar-specific duration accumulation.
4. Apply lag using the explicitly selected lag calendar.
5. Account for daylight-saving transitions.
6. Evaluate all incoming and outgoing constraints.
7. Determine whether a satisfying assignment exists.
8. If feasible, produce a schedule and explain constraint slack.
9. If infeasible, return a minimal or reduced conflicting constraint set where supported.

A solver must not silently convert working durations into elapsed durations.

## E7. Initial POC restrictions

The first proof of concept must deliberately use a restricted model:

- One project.
- One shared calendar.
- One time zone.
- Fixed task durations.
- Integer-minute precision.
- No resource leveling.
- No task splitting.
- No external calendar synchronization.
- All four dependency types supported.
- Signed elapsed-time lag.
- Explicit planning horizon.
- Cycle feasibility evaluated, not rejected solely because a graph cycle exists.

The POC must reject unsupported calendar configurations rather than approximating them.

## E8. Production requirements

Production scheduling must support:

- Multiple calendars.
- Different task time zones.
- Holidays and exceptions.
- Working-time lag.
- Calendar versioning.
- DST ambiguity handling.
- Missing durations.
- Multiple predecessors.
- Constraint propagation.
- Temporal feasibility.
- Baseline/forecast separation.
- Infeasibility explanations.
- Schedule revision history.
- Concurrent schedule updates.

## E9. Missing duration behavior

A missing duration must not be treated as zero.

The solver must return:

```text
schedule_status = INCOMPLETE
reason = MISSING_DURATION
affected_task_ids = [...]
affected_constraints = [...]
```

Downstream calculated dates must be marked dependent on incomplete input.

A user or agent must explicitly supply or approve an estimate before the schedule can be treated as complete.

## E10. Forward and backward passes

For a feasible, fixed-duration precedence network:

- Forward pass calculates earliest feasible starts and finishes.
- Backward pass calculates latest permissible starts and finishes relative to a target finish.
- Float is the difference between latest and earliest permissible timing.

For generalized dependencies and multiple calendars, these calculations must be performed over the constraint model, not by assuming every dependency is FS.

The solver must identify:

- Earliest start/finish.
- Latest start/finish.
- Total float where defined.
- Negative float.
- Binding constraints.
- Infeasible constraints.
- Unscheduled tasks.
- Missing input dependencies.

## E11. Critical path limitations

A simple textbook critical-path calculation is valid only for a restricted fixed-duration precedence model.

It is not automatically valid for:

- Multiple calendars.
- Generalized SS/FF/SF dependencies.
- Resource constraints.
- Task splitting.
- Nonlinear or uncertain durations.
- External constraints.
- Complex calendar-specific lag.

The architecture must not claim a mathematically exact critical path if the selected solver only produces an approximation.

## E12. Baselines and forecasts

A baseline is immutable after approval.

A forecast is a calculated schedule revision based on current inputs.

Required records:

```text
schedule_baselines
schedule_revisions
schedule_revision_inputs
schedule_revision_results
```

Each revision records:

- Dependency graph version.
- Task duration version.
- Calendar versions.
- Baseline ID.
- Solver version.
- Solver parameters.
- Input snapshot hash.
- Calculation timestamp.
- Output snapshot.
- Feasibility result.

A concurrent update must fail if the input schedule revision has changed since calculation.

**Acceptance tests**

- AT-SCH-01: Validate all four dependency equations.
- AT-SCH-02: Reproduce both feasible cyclic examples.
- AT-SCH-03: Reject both infeasible cyclic examples.
- AT-SCH-04: Verify missing duration produces `INCOMPLETE`, not a zero-duration task.
- AT-SCH-05: Verify a concurrent schedule update cannot silently overwrite a newer revision.
- AT-SCH-06: Verify DST and calendar-specific calculations in production scheduling tests before enabling multiple calendars.

---

# F. Strict Agent Contract Specifications

## F1. Contract versioning

Every agent message must contain:

```text
schema_version
contract_type
execution_id
request_id
project_id
correlation_id
```

The runtime must:

1. Read the declared schema version.
2. Load the exact approved schema version.
3. Validate the entire input or output against that schema.
4. Reject unsupported major versions.
5. Permit only explicitly compatible minor versions.
6. Validate cross-field and database-dependent rules separately.
7. Record schema version and validator version in the execution record.

A schema change that alters required fields, meaning, or authorization semantics requires a new major version.

Unknown fields are rejected unless the schema explicitly allows an extension field.

## F2. Common agent input schema

The following is a Draft 2020-12 JSON Schema.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/agent-input-1.0.json",
  "title": "CommonAgentInput",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "contract_type",
    "execution_id",
    "request_id",
    "project_id",
    "agent_type",
    "task_type",
    "context_snapshot_id",
    "policy_version",
    "capabilities",
    "input",
    "deadline",
    "correlation_id"
  ],
  "properties": {
    "schema_version": {
      "const": "1.0"
    },
    "contract_type": {
      "const": "agent_input"
    },
    "execution_id": {
      "type": "string",
      "format": "uuid"
    },
    "request_id": {
      "type": "string",
      "format": "uuid"
    },
    "project_id": {
      "type": "string",
      "format": "uuid"
    },
    "agent_type": {
      "type": "string",
      "enum": [
        "planning",
        "scheduling",
        "evidence",
        "risk",
        "reporting",
        "github_analysis"
      ]
    },
    "task_type": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "context_snapshot_id": {
      "type": "string",
      "format": "uuid"
    },
    "policy_version": {
      "type": "string",
      "minLength": 1
    },
    "capabilities": {
      "type": "array",
      "items": {
        "type": "string",
        "enum": [
          "read_project",
          "read_tasks",
          "read_evidence",
          "read_schedule",
          "propose_task_change",
          "propose_evidence",
          "propose_schedule_change",
          "propose_risk",
          "propose_decision",
          "prepare_report"
        ]
      },
      "uniqueItems": true
    },
    "input": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "objective",
        "parameters"
      ],
      "properties": {
        "objective": {
          "type": "string",
          "minLength": 1,
          "maxLength": 4000
        },
        "parameters": {
          "type": "object"
        },
        "entity_ids": {
          "type": "array",
          "items": {
            "type": "string",
            "format": "uuid"
          },
          "uniqueItems": true
        }
      }
    },
    "deadline": {
      "type": "string",
      "format": "date-time"
    },
    "correlation_id": {
      "type": "string",
      "format": "uuid"
    }
  }
}
```

The `parameters` object must be validated against a task-specific schema selected by `agent_type` and `task_type`. It is not a general escape hatch for arbitrary input.

## F3. Common agent output schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/agent-output-1.0.json",
  "title": "CommonAgentOutput",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "contract_type",
    "execution_id",
    "agent_type",
    "result_status",
    "proposals",
    "observations",
    "uncertainties",
    "conflicts",
    "warnings",
    "requires_human_review"
  ],
  "properties": {
    "schema_version": {
      "const": "1.0"
    },
    "contract_type": {
      "const": "agent_output"
    },
    "execution_id": {
      "type": "string",
      "format": "uuid"
    },
    "agent_type": {
      "type": "string"
    },
    "result_status": {
      "type": "string",
      "enum": [
        "SUCCEEDED",
        "PARTIAL",
        "FAILED",
        "CANCELLED"
      ]
    },
    "proposals": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/proposal"
      }
    },
    "observations": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/observation"
      }
    },
    "uncertainties": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "description",
          "impact"
        ],
        "properties": {
          "description": {
            "type": "string"
          },
          "impact": {
            "type": "string",
            "enum": [
              "LOW",
              "MEDIUM",
              "HIGH",
              "CRITICAL"
            ]
          }
        }
      }
    },
    "conflicts": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "description",
          "entity_ids"
        ],
        "properties": {
          "description": {
            "type": "string"
          },
          "entity_ids": {
            "type": "array",
            "items": {
              "type": "string",
              "format": "uuid"
            }
          }
        }
      }
    },
    "warnings": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "reasoning_summary": {
      "type": "string",
      "maxLength": 8000
    },
    "requires_human_review": {
      "type": "boolean"
    }
  },
  "$defs": {
    "proposal": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "proposal_id",
        "proposal_type",
        "target",
        "payload",
        "expected_version",
        "evidence_references",
        "risk_level"
      ],
      "properties": {
        "proposal_id": {
          "type": "string",
          "format": "uuid"
        },
        "proposal_type": {
          "type": "string",
          "enum": [
            "domain_change",
            "evidence",
            "schedule"
          ]
        },
        "target": {
          "type": "object",
          "additionalProperties": false,
          "required": [
            "entity_type",
            "entity_id"
          ],
          "properties": {
            "entity_type": {
              "type": "string"
            },
            "entity_id": {
              "type": "string",
              "format": "uuid"
            }
          }
        },
        "payload": {
          "type": "object"
        },
        "expected_version": {
          "type": "integer",
          "minimum": 1
        },
        "evidence_references": {
          "type": "array",
          "items": {
            "type": "string",
            "format": "uuid"
          },
          "uniqueItems": true
        },
        "risk_level": {
          "type": "string",
          "enum": [
            "LOW",
            "MEDIUM",
            "HIGH",
            "CRITICAL"
          ]
        }
      }
    },
    "observation": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "observation_type",
        "description",
        "source_reference"
      ],
      "properties": {
        "observation_type": {
          "type": "string"
        },
        "description": {
          "type": "string"
        },
        "source_reference": {
          "type": "string",
          "maxLength": 2000
        }
      }
    }
  }
}
```

## F4. Operation-specific proposal payloads

A common envelope is not enough. Each proposal type must use its own schema.

### Domain-change proposal

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DomainChangePayload",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "operation",
    "entity_type",
    "entity_id",
    "expected_version",
    "changes"
  ],
  "properties": {
    "operation": {
      "type": "string",
      "enum": [
        "CREATE",
        "UPDATE",
        "TRANSITION",
        "CANCEL"
      ]
    },
    "entity_type": {
      "type": "string",
      "enum": [
        "task",
        "milestone",
        "risk",
        "issue",
        "decision"
      ]
    },
    "entity_id": {
      "type": [
        "string",
        "null"
      ],
      "format": "uuid"
    },
    "expected_version": {
      "type": [
        "integer",
        "null"
      ],
      "minimum": 1
    },
    "changes": {
      "type": "object",
      "minProperties": 1
    },
    "reason": {
      "type": "string",
      "minLength": 1,
      "maxLength": 2000
    }
  }
}
```

The domain service must validate the `changes` object against the selected entity's exact update schema. It must not accept arbitrary column names.

### Evidence proposal

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "EvidenceProposal",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "source_type",
    "source_reference",
    "observed_at",
    "observation_type",
    "content_hash",
    "claim_revision_ids"
  ],
  "properties": {
    "source_type": {
      "type": "string",
      "enum": [
        "github",
        "document",
        "user_statement",
        "system_observation",
        "external_service"
      ]
    },
    "source_reference": {
      "type": "string",
      "minLength": 1,
      "maxLength": 2000
    },
    "observed_at": {
      "type": "string",
      "format": "date-time"
    },
    "observation_type": {
      "type": "string",
      "enum": [
        "supports",
        "contradicts",
        "context",
        "completion"
      ]
    },
    "content_hash": {
      "type": "string",
      "pattern": "^[a-fA-F0-9]{64}$"
    },
    "claim_revision_ids": {
      "type": "array",
      "items": {
        "type": "string",
        "format": "uuid"
      },
      "uniqueItems": true
    }
  }
}
```

The evidence service must independently retrieve or verify the source where possible. An agent's assertion that evidence exists does not make the evidence verified.

### Scheduling proposal

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SchedulingProposal",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "base_schedule_revision_id",
    "changes",
    "solver_version"
  ],
  "properties": {
    "base_schedule_revision_id": {
      "type": "string",
      "format": "uuid"
    },
    "solver_version": {
      "type": "string",
      "minLength": 1
    },
    "changes": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "task_id",
          "expected_task_version"
        ],
        "properties": {
          "task_id": {
            "type": "string",
            "format": "uuid"
          },
          "expected_task_version": {
            "type": "integer",
            "minimum": 1
          },
          "duration_minutes": {
            "type": "integer",
            "minimum": 1
          },
          "calendar_id": {
            "type": "string",
            "format": "uuid"
          },
          "earliest_start": {
            "type": "string",
            "format": "date-time"
          },
          "latest_finish": {
            "type": "string",
            "format": "date-time"
          }
        }
      }
    }
  }
}
```

The solver must recalculate the entire affected constraint network. It must not accept proposed dates as proof of feasibility.

### Execution request

An execution request is not an agent's authority to perform an external write. It is a request to the controlled execution service.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ExecutionRequest",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "operation_id",
    "project_id",
    "operation_type",
    "payload_hash",
    "expected_operation_version",
    "idempotency_key",
    "requested_by",
    "policy_version"
  ],
  "properties": {
    "schema_version": {
      "const": "1.0"
    },
    "operation_id": {
      "type": "string",
      "format": "uuid"
    },
    "project_id": {
      "type": "string",
      "format": "uuid"
    },
    "operation_type": {
      "type": "string",
      "enum": [
        "github_create_issue",
        "github_update_issue",
        "github_create_pull_request",
        "github_update_pull_request",
        "github_comment"
      ]
    },
    "payload_hash": {
      "type": "string",
      "pattern": "^[a-fA-F0-9]{64}$"
    },
    "expected_operation_version": {
      "type": "integer",
      "minimum": 1
    },
    "idempotency_key": {
      "type": "string",
      "minLength": 16,
      "maxLength": 200
    },
    "requested_by": {
      "type": "string",
      "format": "uuid"
    },
    "policy_version": {
      "type": "string"
    },
    "approval_id": {
      "type": [
        "string",
        "null"
      ],
      "format": "uuid"
    }
  }
}
```

The list of operation types is a proposed initial set, not an approved GitHub permission policy.

## F5. Cross-field validation

JSON Schema validation is necessary but insufficient.

The application must additionally verify:

- `execution_id` exists and belongs to the supplied project.
- `agent_type` is allowed to perform the requested task type.
- `capabilities` are a subset of the capabilities granted by the policy.
- Every referenced entity exists and belongs to the project.
- Every expected entity version matches the current version.
- The proposal target type matches the operation type.
- CREATE has no existing target ID where the operation requires a new entity.
- UPDATE and TRANSITION have an existing target ID and expected version.
- Evidence references point to evidence observations, not merely artifact IDs.
- Schedule proposals reference the current schedule revision.
- Scheduling changes are feasible under the selected solver.
- An execution request references a durable external-operation record.
- An approval, where required, is bound to the exact operation and payload.
- No agent capability is interpreted as external-write authorization.

## F6. Rejection behavior

| Condition | Result |
|---|---|
| Unsupported schema version | Reject; do not execute |
| Invalid JSON Schema | Reject; record validation failure |
| Invalid cross-field combination | Reject; return validation errors |
| Unauthorized capability | Reject; record policy violation |
| Cross-project reference | Reject; database and service validation |
| Stale expected version | Reject as `STALE_PROPOSAL`; agent must regenerate |
| Evidence source unavailable | Preserve as unverified/insufficient; do not upgrade classification |
| Scheduling infeasible | Reject proposal; return conflicting constraints |
| Invalid approval | Reject before dispatch |
| Unknown operation type | Reject; no fallback operation |

**Acceptance tests**

- AT-AGT-01: Reject unknown schema versions and unknown properties.
- AT-AGT-02: Reject malformed nested proposal payloads.
- AT-AGT-03: Reject a valid schema proposal with an unauthorized capability.
- AT-AGT-04: Reject a stale proposal after its target entity version changes.

---

# G. Worker Fencing and Recovery Protocol

## G1. Lease alone is insufficient

A lease expiry does not prove that the original worker has stopped.

A worker may pause, lose connectivity, resume late, and attempt to write after another worker has acquired the execution.

Therefore, the execution manager must use a monotonically increasing fencing token.

## G2. Required execution fields

Each agent execution record contains:

```text
id
project_id
status
execution_version
lease_owner
lease_expires_at
fencing_token
heartbeat_at
attempt_number
idempotency_key
input_snapshot_id
output_reference
started_at
completed_at
```

`fencing_token` is a monotonically increasing integer.

## G3. Lease acquisition

When a worker acquires an execution:

1. Begin a transaction.
2. Lock the execution row or use compare-and-swap.
3. Confirm that the execution is eligible for acquisition.
4. Confirm the prior lease has expired or been released.
5. Increment `fencing_token`.
6. Assign the new worker identity.
7. Set the lease expiry.
8. Increment the attempt number.
9. Commit.

Example:

```text
Worker A acquires execution:
fencing_token = 41

Worker A pauses.

Lease expires.

Worker B acquires execution:
fencing_token = 42
```

Worker A's token is now stale.

## G4. Every write must prove its fencing token

All execution-result writes must include:

```sql
UPDATE agent_executions
SET output_reference = :output_reference,
    status = :new_status
WHERE id = :execution_id
  AND fencing_token = :worker_fencing_token
  AND lease_owner = :worker_id
  AND lease_expires_at > CURRENT_TIMESTAMP;
```

The update must affect exactly one row.

If it affects zero rows, the worker has lost authority and must discard its result.

Domain services must perform the same fencing validation before accepting any state-changing proposal associated with that execution.

Workers must not possess direct database credentials that allow bypassing this rule.

## G5. Preventing stale external writes

Fencing tokens protect local writes only if every write path checks them.

External calls require an additional boundary:

- Workers cannot hold unrestricted GitHub credentials.
- Workers submit a durable execution request to a controlled dispatcher.
- The dispatcher checks the current fencing token and operation state immediately before dispatch.
- The dispatcher records the dispatch intent transactionally.
- Only the dispatcher can use the integration credentials.

A worker that loses its lease cannot independently call GitHub because it has no provider credentials.

If a provider request was already sent before the lease expired, it may still complete. The system cannot reliably cancel an already-dispatched remote request.

The dispatcher must therefore reconcile the provider outcome before retrying.

## G6. Late results

If an expired worker returns after another worker has acquired the execution:

- Reject its output write.
- Preserve diagnostic output in an isolated attempt record if permitted.
- Mark it `LATE_RESULT_REJECTED`.
- Do not merge its proposals automatically.
- Do not allow it to alter the active execution status.
- Do not allow it to initiate external operations.

A late result may be used as evidence for human review, but it is not an authoritative execution result.

## G7. Duplicate workers

Two workers may receive the same queue message.

The execution manager must ensure:

- Only one current fencing token is authoritative.
- A duplicate worker cannot commit a result using an old token.
- Duplicate execution attempts use the same execution idempotency key.
- Side-effect-free computation may be repeated.
- Protected domain mutations are idempotent and version-checked.
- External writes are dispatched only through the durable operation protocol.

## G8. Recovery

After process termination:

1. Expired leases become eligible for recovery.
2. A new worker acquires a higher fencing token.
3. The new worker loads the immutable input snapshot.
4. It checks whether the prior attempt produced a durable result.
5. It checks whether an external operation was already dispatched.
6. It resumes, reconciles, or restarts based on the durable state.
7. It never assumes that a timeout means the prior attempt had no effect.

**Acceptance tests**

- AT-WRK-01: Worker A loses its lease; Worker B acquires a higher token; A's later write is rejected.
- AT-WRK-02: Duplicate queue delivery cannot produce two accepted execution results.
- AT-WRK-03: A stale worker cannot call GitHub directly.
- AT-WRK-04: Late output is retained only as non-authoritative diagnostic material.

---

# H. Approval and External-Operation Consistency Protocol

## H1. Approval binds to one exact operation

An approval must include:

```text
approval_id
project_id
operation_id
operation_type
target_provider
target_resource
payload_hash
requester_id
approver_id
policy_version
requested_at
expires_at
status
```

The payload hash must cover a canonical serialization of:

- Provider.
- Repository or target resource.
- Operation type.
- Operation parameters.
- Requested changes.
- Relevant policy context.

A changed payload requires a new approval.

An approval is not a general permission to perform similar operations.

## H2. Approval state model

```text
PENDING
  -> APPROVED
  -> REJECTED
  -> EXPIRED
  -> CANCELLED

APPROVED
  -> CONSUMED
  -> REVOKED
  -> EXPIRED
```

`CONSUMED` is terminal for the approval's initial dispatch authorization.

An already-consumed approval may remain associated with the same operation during recovery and reconciliation. It cannot authorize a different operation or changed payload.

## H3. Exact consumption point

The approval becomes `CONSUMED` at the instant the system commits the durable dispatch intent for the approved external operation.

This is one local database transaction:

```text
BEGIN

1. Lock approval.
2. Lock external operation.
3. Verify approval is APPROVED.
4. Verify approval has not expired.
5. Verify approval is not revoked.
6. Verify requester/approver identities and policy.
7. Verify self-approval rules.
8. Recalculate and verify the canonical payload hash.
9. Verify operation target and type.
10. Verify operation expected version.
11. Verify no dispatch intent already exists for a different operation.
12. Change approval to CONSUMED.
13. Bind approval to operation_id.
14. Change operation to EXECUTING.
15. Insert durable dispatch-intent/outbox record.
16. Increment operation version.
17. Insert domain events.

COMMIT
```

Only after commit may the dispatcher attempt the remote call.

This provides atomicity between local approval consumption and durable intent creation.

It does not provide a distributed transaction with GitHub.

## H4. Approval expiry

Before the first dispatch intent:

- An expired approval cannot be consumed.
- A revoked approval cannot be consumed.
- A changed payload cannot reuse the approval.
- A changed target cannot reuse the approval.
- A changed policy version requires reauthorization where the policy demands it.

After the dispatch intent has committed:

- Expiry does not erase the already-authorized operation.
- Recovery may continue for that same operation and payload.
- A new operation cannot reuse the consumed approval.
- A changed payload requires a new operation and a new approval.

## H5. Failed operations

If the remote provider definitively rejects the request without applying the change:

- Record `FAILED`.
- Preserve provider response and request metadata.
- Do not return the approval to `APPROVED`.
- Any new operation requires a new approval.

If the provider outcome is ambiguous:

- Record `UNVERIFIED`.
- Do not create a second external operation.
- Do not issue a new write until reconciliation determines the outcome or an authorized recovery policy explicitly permits it.
- The consumed approval remains bound to the original operation.

If the provider confirms success:

- Record `SUCCEEDED`.
- Perform read-back verification.
- Mark the operation verified only when the remote state matches the approved intended state.

## H6. Idempotency boundaries

The architecture must distinguish:

**Local idempotency**

- Unique operation id.
- Unique operation idempotency key within the relevant project/provider scope.
- Unique dispatch-intent identity.
- Inbox deduplication.
- Conditional operation-state transitions.
- Payload hash binding.

**External idempotency**

Do not assume GitHub provides a general idempotency key for all write operations.

Unless a particular API operation demonstrably supports a documented idempotency mechanism, the system must treat remote writes as potentially non-idempotent.

A retry must first reconcile the remote state.

## H7. External-operation state protocol

```text
REQUESTED
  -> AWAITING_APPROVAL
  -> AUTHORIZED
  -> EXECUTING
  -> SUCCEEDED
  -> FAILED
  -> PARTIALLY_SUCCEEDED
  -> UNVERIFIED
  -> RECONCILING
```

The exact allowed transitions are:

| Current | Target | Condition |
|---|---|---|
| REQUESTED | AWAITING_APPROVAL | Policy requires approval |
| REQUESTED | AUTHORIZED | Policy explicitly permits no approval |
| AWAITING_APPROVAL | AUTHORIZED | Valid approval granted |
| AWAITING_APPROVAL | FAILED | Approval rejected or invalidated |
| AUTHORIZED | EXECUTING | Dispatch-intent transaction commits |
| AUTHORIZED | FAILED | Pre-dispatch validation fails |
| EXECUTING | SUCCEEDED | Provider success and read-back verification |
| EXECUTING | FAILED | Definitive provider failure with no applied effect |
| EXECUTING | PARTIALLY_SUCCEEDED | Some effects confirmed, others not |
| EXECUTING | UNVERIFIED | Timeout or ambiguous provider outcome |
| UNVERIFIED | RECONCILING | Reconciliation starts |
| RECONCILING | SUCCEEDED | Remote state confirms intended result |
| RECONCILING | FAILED | Remote state confirms no effect and operation is closed |
| RECONCILING | PARTIALLY_SUCCEEDED | Partial remote effect confirmed |
| RECONCILING | UNVERIFIED | Outcome remains ambiguous |

## H8. Read-back verification

After a provider response:

1. Store the provider response and resource identifier.
2. Fetch the remote resource using the appropriate read API.
3. Compare the observed resource with the approved desired state.
4. Record the observed provider version, timestamp, or ETag if available.
5. Mark `SUCCEEDED` only if the required state is confirmed.
6. Otherwise mark `PARTIALLY_SUCCEEDED` or `UNVERIFIED`.

If another actor changes the resource between the write and read-back:

- Record the concurrent change.
- Do not overwrite it automatically.
- Reconcile against the latest provider state.
- Require a new proposal and approval if a new write is needed.

**Acceptance tests**

- AT-APR-01: An approval cannot be reused for a different payload.
- AT-APR-02: Concurrent dispatch attempts cannot consume the same approval for two operations.
- AT-APR-03: A crash after dispatch-intent commit cannot create a second operation.
- AT-APR-04: An ambiguous timeout produces `UNVERIFIED`, not an automatic retry.
- AT-APR-05: A provider-side concurrent change is detected by read-back reconciliation.

---

# I. Historical Reconstruction Algorithm

## I1. Two different historical questions

The system must distinguish:

**Question 1 — What did the system know at recorded time T?**

This uses only information recorded by T.

**Question 2 — What does the system now believe was true at valid time V?**

This may include facts recorded after V that assert they applied to V.

These are not equivalent.

## I2. Required temporal fields

Every domain event includes:

```text
valid_time
recorded_time
recorded_position
aggregate_version
event_index
```

Where applicable, facts also include:

```text
valid_from
valid_to
supersedes_fact_id
correction_reason
```

- `valid_time` describes when the fact applies in the project domain.
- `recorded_time` describes when the system recorded it.
- `recorded_position` gives deterministic committed event ordering.
- `aggregate_version` orders aggregate transitions.
- `event_index` orders multiple events within one transition.

## I3. Event ordering

For one aggregate:

```text
aggregate_version ASC,
event_index ASC
```

For global replay:

```text
recorded_position ASC
```

The system must not sort aggregate state transitions by `valid_time`.

A late-arriving fact may have an earlier valid time but a later recorded position.

## I4. Reconstruction algorithm

To reconstruct a project's recorded state at cutoff `T`:

1. Identify the latest consistent snapshot whose recorded position is not later than the cutoff.
2. Verify the snapshot's schema version and hash.
3. Load all domain events after the snapshot position and up to the requested cutoff position/time.
4. Sort by recorded position.
5. Validate each event schema.
6. Validate aggregate version continuity.
7. Validate event index ordering within each aggregate transition.
8. Apply each event using its versioned reducer.
9. Preserve corrections and supersession links.
10. Produce the reconstructed state and its evidence/provenance references.
11. Record the reconstruction algorithm version and input cutoff.

If a snapshot is invalid, replay from an earlier valid snapshot or from the beginning of retained history.

A snapshot is an optimization, not an authoritative replacement for the event log.

## I5. Valid-time reconstruction

To answer:

"What did the system know at recorded time T about what was true at valid time V?"

The system must:

1. Restrict facts to those recorded at or before T.
2. Reconstruct the applicable fact history using recorded event order.
3. Apply corrections and supersession relationships known by T.
4. Select the fact or facts whose valid interval includes V.
5. Preserve conflicting facts if the evidence does not justify choosing one.
6. Return the evidence and correction history supporting the result.

The system must not use a correction recorded after T when answering what it knew at T.

## I6. Late-arriving facts and corrections

Suppose a user reports on 10 December that a task was actually completed on 7 December.

The system records:

```text
valid_time   = 7 December
recorded_time = 10 December
```

The fact does not appear in a reconstruction of system knowledge on 8 December.

It may appear in a reconstruction of current knowledge about 7 December.

A correction must create a new event or fact revision. It must not overwrite the original event.

## I7. Worked example

Assume:

| Event | Valid time | Recorded time | Meaning |
|---|---|---|---|
| E1 | 1 Dec | 1 Dec | Task entered `IN_PROGRESS` |
| E2 | 5 Dec | 5 Dec | Task entered `IN_REVIEW` |
| E3 | 7 Dec | 10 Dec | User reports task was actually completed on 7 Dec |
| E4 | 9 Dec | 11 Dec | Reviewer rejects the completion evidence |

### Question A

What did the system know on 8 December about the task?

Replay only events recorded by 8 December:

```text
E1
E2
```

Result:

```text
Task = IN_REVIEW
```

E3 is excluded because it was not recorded until 10 December.

### Question B

What does the system currently know about 7 December?

Replay through 11 December:

```text
E1
E2
E3
E4
```

The user reported completion effective 7 December, but the reviewer rejected the evidence on 11 December.

The system must preserve both facts:

- The completion was asserted as valid from 7 December.
- The evidence was subsequently rejected.

The system must not silently rewrite history to say the task was conclusively completed on 7 December.

The correct current evaluation depends on the completion policy and the evidence evaluation.

## I8. Historical reports

Every historical report must state:

```text
valid_time_cutoff
recorded_time_cutoff
recorded_position_cutoff
snapshot_id
reconstruction_algorithm_version
ruleset_versions
evidence_cutoff
```

A report that omits its knowledge cutoff must not be presented as a faithful historical reconstruction.

**Acceptance tests**

- AT-HIS-01: Reconstruct a state from a snapshot plus subsequent events and compare it with a full replay.
- AT-HIS-02: Verify that a late-arriving fact does not appear in an earlier recorded-time reconstruction.
- AT-HIS-03: Verify that a correction creates a new historical fact and does not overwrite the original.
- AT-HIS-04: Verify deterministic replay when several events share an aggregate version.

---

# J. Updated Implementation-Readiness Assessment

Design completeness and implementation readiness are different assessments.

This correction improves design precision. It does not demonstrate that the implementation is ready or that any component works.

| Component | Classification | Reason |
|---|---|---|
| Aggregate event versioning | READY FOR POC | Exact version/event-index rule and transaction boundary defined |
| Transactional outbox/inbox | READY FOR POC | Duplicate delivery and deduplication semantics defined |
| Project composite foreign keys | READY FOR IMPLEMENTATION | Concrete constraints and relationship rules defined; schema still needs migration design |
| Project-to-baseline relationship | READY FOR IMPLEMENTATION | Same-project composite FK defined |
| Evidence/claim model | READY FOR IMPLEMENTATION | Existing v0.2 model can use the corrected project-scoped constraints and immutable history |
| Health assessment persistence | READY FOR IMPLEMENTATION | Immutable snapshot and override history defined |
| Restricted scheduling POC | READY FOR POC | Single-calendar restrictions and solver behavior defined |
| Production multi-calendar scheduling | BLOCKED BY TECHNICAL DESIGN | Solver performance, calendar edge cases, and infeasibility explanation need a deeper implementation design |
| Agent schema validation | READY FOR POC | Strict versioned contracts and cross-field checks defined |
| Agent authorization | READY FOR IMPLEMENTATION | Permission boundary and rejection rules defined; implementation must enforce them |
| Worker fencing | READY FOR POC | Monotonic fencing and conditional writes defined |
| External-operation approval protocol | READY FOR POC | Approval consumption and durable dispatch intent defined |
| GitHub write integration | BLOCKED BY OWNER DECISION | DEC-04 determines initial permissions and approval policy |
| Production credential hosting | BLOCKED BY OWNER DECISION | DEC-02 determines hosting and secret-management environment |
| User membership and roles | BLOCKED BY OWNER DECISION | DEC-03 determines single/multi-user and role model |
| ChatGPT/standalone interface | BLOCKED BY OWNER DECISION | DEC-01 |
| Background monitoring and service levels | BLOCKED BY OWNER DECISION | DEC-05 |
| Historical event reconstruction | READY FOR POC | Deterministic recorded ordering and bitemporal query model defined |
| Production global event ordering | BLOCKED BY TECHNICAL DESIGN | Global position serialization and throughput must be benchmarked |
| Retention and deletion implementation | BLOCKED BY OWNER DECISION | Retention and privacy requirements are part of DEC-03 |
| Resource leveling | DEFERRED | Not necessary for the first useful POC |
| Advanced multi-project scheduling | DEFERRED | Depends on later product scope and scheduling requirements |

## J1. Smallest useful vertical-slice POC

The POC should validate the highest-risk guarantees in one end-to-end workflow.

**Scenario: Create a task, evaluate evidence, schedule it, and safely authorize one external operation.**

Scope:

1. Create one project.
2. Create two tasks.
3. Create one dependency between them.
4. Create an acceptance criterion.
5. Record an evidence artifact and observation.
6. Create a claim revision and link the observation.
7. Evaluate the acceptance criterion.
8. Attempt a task completion transition.
9. Record the state change and multiple domain events in one transaction.
10. Publish events through the outbox.
11. Process them through an idempotent inbox.
12. Run the restricted single-calendar scheduling solver.
13. Create a simulated external operation.
14. Request and approve the operation.
15. Consume the approval and create a durable dispatch intent atomically.
16. Simulate an ambiguous timeout.
17. Reconcile the operation without issuing a duplicate write.
18. Reconstruct the historical task state before and after a late-arriving evidence fact.

The first POC should use a simulated provider adapter unless DEC-04 explicitly authorizes real GitHub write integration.

## J2. Measurable POC acceptance criteria

| Test ID | Acceptance criterion | Required evidence |
|---|---|---|
| POC-01 | Aggregate version increments once per transition, even when three events are emitted | Database rows showing one aggregate version and event indexes 1–3 |
| POC-02 | State mutation and events are atomic | Forced failure proves neither state nor events commit partially |
| POC-03 | Duplicate event delivery produces one consumer effect | Inbox uniqueness and consumer result |
| POC-04 | Cross-project task dependency is rejected by the database | Failed insert with FK violation |
| POC-05 | Cross-project baseline assignment is rejected | Failed update with FK violation |
| POC-06 | Health assessment can be reproduced from its snapshot | Reproduction output and matching hash/result |
| POC-07 | Both feasible cycles are accepted and both infeasible cycles are rejected | Solver inputs and outputs |
| POC-08 | Missing duration is reported as incomplete | Solver result identifying affected tasks |
| POC-09 | Invalid, unauthorized, and stale proposals are rejected | Validation and authorization records |
| POC-10 | Stale worker cannot commit after a newer fencing token is issued | Worker A rejected after Worker B acquisition |
| POC-11 | Approval cannot authorize a different payload or operation | Rejected reuse attempt |
| POC-12 | Ambiguous external timeout does not trigger an automatic duplicate write | Operation history and reconciliation result |
| POC-13 | Late-arriving fact is excluded from an earlier knowledge-time query | Two historical reconstruction outputs |
| POC-14 | Full replay and snapshot-plus-replay produce identical state | Deterministic comparison result |

No test is considered passed until executed against an implementation and its evidence is retained.

---

# K. Remaining Unresolved Technical Risks

The following issues remain open even after this correction.

## K1. Database-specific event ordering

The global `recorded_position` approach is precise but may serialize writes through a single event-clock row.

Before production, benchmark:

- Concurrent project updates.
- Event insertion throughput.
- Lock wait time.
- Outbox throughput.
- Historical replay performance.

A replacement must preserve deterministic committed ordering.

## K2. Calendar solver complexity

A general calendar-aware solver can become expensive with:

- Large task graphs.
- Multiple time zones.
- Many calendar exceptions.
- Generalized dependencies.
- Tight scheduling windows.
- Resource constraints.

The production design needs performance targets and solver benchmarks before approval.

## K3. External provider ambiguity

A provider timeout may leave the system unable to prove whether a write happened.

The safe default is `UNVERIFIED`, followed by reconciliation.

Some provider operations may not expose enough information to determine the outcome immediately. These operations may require manual resolution.

## K4. Fencing cannot cancel a dispatched remote request

Fencing prevents stale local writes and prevents workers from independently initiating new writes.

It cannot revoke a remote request that was already sent and accepted by a provider.

The operation protocol must therefore reconcile any request that may have crossed the external boundary.

## K5. Historical truth depends on evidence retention

Bitemporal reconstruction is only as complete as the preserved events, source observations, rulesets, and snapshots.

If a source is deleted or becomes inaccessible, the system must preserve the observation and provenance it originally recorded, subject to applicable retention rules.

## K6. JSON Schema is not authorization

A proposal may be structurally valid but still be:

- Unauthorized.
- Stale.
- Cross-project.
- Inconsistent with current state.
- Unsupported by policy.
- Based on invalid evidence.

All these conditions require runtime validation beyond schema validation.

## K7. Audit immutability needs operational controls

Append-only application logic is not sufficient if administrators can alter the database directly.

Production protection requires:

- Restricted database roles.
- Separate audit-writer permissions.
- Backups and integrity checks.
- Controlled administrative access.
- Potential external audit anchoring if the threat model requires stronger tamper evidence.

## K8. Migration safety

The architecture still needs a migration plan for:

- Introducing composite unique constraints.
- Replacing existing unconstrained references.
- Backfilling project IDs.
- Detecting cross-project data contamination.
- Creating event indexes and positions.
- Migrating old event formats.
- Verifying historical replay after migration.

No migration should be applied until existing data has been audited.

---

# L. Final Consistency Audit

The following consistency rules are mandatory across the architecture.

| Area | Consistency rule |
|---|---|
| Aggregate versioning | One version increment per transition; multiple events ordered by event index |
| Event uniqueness | Unique `(project_id, aggregate_type, aggregate_id, aggregate_version, event_index)` |
| Project isolation | All core project-scoped relationships use composite project foreign keys |
| Baselines | A project can reference only its own baseline |
| Health | Assessments and overrides are append-only historical records |
| Scheduling | Cycles are evaluated by temporal feasibility, not rejected solely by graph topology |
| Calendars | Task duration and dependency lag each have explicit calendar semantics |
| Agents | Agents propose; domain services validate and apply |
| Worker safety | Every worker write checks the current fencing token |
| External writes | Only the controlled dispatcher holds provider credentials |
| Approval | Approval is consumed with durable dispatch-intent creation |
| Retries | Ambiguous remote outcomes are reconciled before another write |
| Historical replay | Recorded order governs knowledge history; valid time governs when facts apply |
| Snapshots | Snapshots accelerate replay but do not replace the event history |
| Evidence | New evidence and corrections create new records; prior evidence is not silently rewritten |

## L1. Remaining blockers

The following remain technical blockers to production implementation:

1. Production calendar-aware solver benchmarking and formal performance envelope.
2. Database-specific global event ordering implementation and throughput validation.
3. Migration and backfill strategy against actual persisted data.
4. Provider-specific reconciliation behavior for each permitted external write operation.
5. Operational audit protection and backup/restore verification.

The following remain owner-decision blockers:

- Product interface and operating model.
- Technology stack and hosting environment.
- User model and data governance.
- GitHub integration permissions and approval policy.
- Automation scope and operational service levels.

## L2. Final verdict

**Design correction status:** The nine requested defect areas now have explicit proposed designs and acceptance tests.

**Design completeness:** Improved, but not fully production-complete. The remaining technical blockers above are material.

**POC readiness:** CONDITIONAL — a restricted vertical slice can be built without making production claims.

**Production implementation readiness:** NOT READY.

**Architecture approval:** NOT APPROVED.

No implementation or test execution is claimed.

---

# M. Defect Resolution Acceptance Register

| Correction | Minimum evidence required before calling it verified |
|---|---|
| COR-01 Event version consistency | Database constraint tests and concurrent transition tests |
| COR-02 Cross-project referential integrity | Automated negative FK tests for every project-scoped relationship |
| COR-03 Baseline isolation | Database test proving cross-project baseline assignment fails |
| COR-04 Health persistence | Snapshot reproduction and historical override tests |
| COR-05 Scheduling | Solver tests for all dependency types, cyclic examples, calendar edge cases, and missing durations |
| COR-06 Agent contracts | Schema conformance, cross-field, authorization, and stale-version tests |
| COR-07 Worker fencing | Concurrent worker and late-result tests |
| COR-08 Approval/execution | Concurrent approval consumption, crash recovery, timeout, and reconciliation tests |
| COR-09 Historical reconstruction | Snapshot replay, late fact, correction, and knowledge-time tests |
| COR-10 External idempotency boundaries | Provider-specific integration tests and duplicate-write prevention tests |

A design statement, schema document, or successful unit test alone does not establish that the corresponding production guarantee has been achieved.

---

# N. Exactly Five Unresolved Owner Decisions

These decisions remain unchanged from Charter v0.1. No answer is assumed or selected.

### DEC-01 Product Interface and Operating Model

Determine whether the product will operate through ChatGPT, a standalone application, or both.

Conditional architecture:

- ChatGPT-only: interface and session orchestration are provided through the ChatGPT integration model.
- Standalone: the system requires its own authenticated application interface.
- Both: shared domain services and authorization must support multiple clients.

### DEC-02 Technology Stack and Hosting Environment

Determine the backend, database, queue, AI provider, hosting, and deployment environment.

Conditional architecture:

- A relational database with composite FK and transactional guarantees is required.
- The reference SQL in this correction uses PostgreSQL-style notation.
- The event clock, lease acquisition, queue, and solver must be mapped to the selected infrastructure.
- No specific technology is approved by this document.

### DEC-03 User Model, Roles, and Data Governance

Determine whether the initial product is single-user or multi-user and define roles, privacy, retention, recovery, and isolation requirements.

Conditional architecture:

- Single-user: membership and authorization may be simpler, but project isolation remains mandatory.
- Multi-user: membership, role, actor identity, and authorization checks are required at every domain and integration boundary.
- Retention and purge policies must be finalized before production data is stored.

### DEC-04 GitHub Integration Permissions and Approval Policy

Determine whether GitHub integration is initially read-only or includes authorized writes, and which operations require human approval.

Conditional architecture:

- Read-only: provider write dispatch remains disabled.
- Authorized writes: only approved operation types may pass through the controlled dispatcher.
- Protected writes require exact payload-bound approvals and execution-time revalidation.
- The POC can use a simulated provider until real write authorization is decided.

### DEC-05 Automation Scope and Operational Service Levels

Determine background monitoring, autonomy, concurrent project support, performance, availability, recovery, monitoring, and incident-response expectations.

Conditional architecture:

- Manual execution: jobs run only when requested.
- Background execution: requires durable scheduling, worker supervision, leases, fencing, monitoring, and recovery.
- Higher availability requirements require deployment and recovery designs appropriate to the approved service levels.

---

# Final Architecture Position

This correction establishes a coherent technical direction for the nine identified defect areas.

It does not establish that the system has been implemented, that the design has passed tests, or that production readiness has been achieved.

The next valid engineering gate is a constrained POC implementing the event transaction, project isolation, health snapshot, restricted temporal solver, strict agent validation, worker fencing, and simulated approval-controlled external operation.

Only observable implementation evidence from that POC can justify changing the readiness assessment.
