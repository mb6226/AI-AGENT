# AI Project Manager
# Corrected Technical Architecture v0.2

**Document status:** PROPOSED — NOT APPROVED  
**Version:** 0.2  
**Supersedes:** Proposed Technical Architecture v0.1, as a design proposal only  
**Review basis:** Independent Technical Architecture Review v0.1  
**Project Charter:** v0.1 — DRAFT, NOT APPROVED  
**Repository:** `mb6226/AI-AGENT`  
**Implementation status:** NOT STARTED / NOT VERIFIED  
**Architecture approval:** PENDING PROJECT OWNER DECISION  
**External modifications:** NONE

---

# Document conventions and evidence classification

This document distinguishes five information classes:

| Classification | Meaning |
|---|---|
| VERIFIED | Directly supported by inspected evidence or an executed verification. |
| USER_REPORTED | Explicitly stated by the project owner but not independently verified. |
| ASSUMPTION | A temporary design assumption that must be validated. |
| UNKNOWN | Information not established by available evidence. |
| PROPOSED | A design decision recommended by this architecture but not yet approved. |

The following classifications apply:

- **VERIFIED:** The earlier repository inspection found `mb6226/AI-AGENT` to be an empty Git repository at that inspection time.
- **USER_REPORTED:** The owner wants an AI Project Manager covering planning, task and milestone management, dependencies, progress, risks, decisions, reporting, and GitHub integration.
- **UNKNOWN:** The final product interface, technology stack, hosting environment, user model, data governance policy, GitHub permission policy, automation scope, budget, deadline, and service levels.
- **PROPOSED:** The architecture, data model, contracts, workflows, security controls, and acceptance tests specified below.

A design requirement is not an implementation result. A test definition is not evidence that a test passed.

---

# A. Executive architecture summary

## A1. Architecture objective

Build an evidence-driven project-management system that can:

1. Represent projects, objectives, deliverables, milestones, tasks, dependencies, risks, issues, and decisions.
2. Maintain explicit, auditable state transitions.
3. Distinguish reported progress from independently supported completion.
4. Store evidence separately from claims and evaluations.
5. Calculate schedules using explicit dependency and calendar semantics.
6. Coordinate AI agents through validated proposals rather than unrestricted database writes.
7. Require authorization for protected operations.
8. Execute external operations through durable, recoverable operation records.
9. Reconstruct what the system knew and what was valid at a historical time.
10. Produce reports whose claims can be traced to evidence, rules, and source records.

## A2. Core architectural principle

**Agents propose. Domain services validate. Approval services authorize. Execution services perform. Evidence and events record what happened.**

No general-purpose AI agent may directly mutate protected project-management tables or directly execute a protected GitHub write.

An agent-generated recommendation is not a state change.

An approval is not proof of successful execution.

An API success response is not, by itself, proof that the intended external state was achieved.

A task marked DONE must satisfy its mandatory completion criteria using valid, relevant evidence.

## A3. Corrected architecture layers

| Layer | Responsibility |
|---|---|
| Interface and API | Accept user commands, display state, collect approvals, expose reports. |
| Identity and Authorization | Authenticate actors and authorize every project-scoped operation. |
| Orchestration | Coordinate workflows and specialized agents. |
| Agent Execution Manager | Manage bounded, versioned, retryable agent executions. |
| Domain Services | Validate and apply project, task, milestone, risk, issue, and decision changes. |
| Evidence Registry | Store immutable artifacts and observations, versioned claims, evidence links, and evaluations. |
| Scheduling Engine | Validate dependencies, calendars, baselines, forecasts, and schedule feasibility. |
| Approval Engine | Bind approvals to exact operation payloads and policy versions. |
| External Operation Executor | Perform authorized GitHub or other external operations. |
| Event and Audit Services | Persist domain events, outbox records, inbox deduplication, and audit history. |
| Reporting Service | Generate traceable reports from consistent historical snapshots. |
| Infrastructure Adapters | Database, queue, object storage, AI provider, GitHub, monitoring, and backup integrations. |

## A4. Architecture approval status

The v0.2 design addresses the 16 critical and high findings from the independent review at design level.

This does not establish that:

- the design has been implemented;
- the proposed database constraints have been executed;
- the scheduling algorithm has been validated;
- external-operation recovery has been tested;
- security controls have been independently assessed;
- performance or operational targets have been met.

**Architecture approval remains the project owner's decision.**

---

# B. Corrected component architecture

## B1. Component responsibilities and write permissions

| Component | Reads | Writes | Must not do |
|---|---|---|---|
| Interface/API | Authorized project data | User commands and approval requests | Bypass domain validation |
| Orchestrator | Project snapshots, agent results, events | Execution requests and workflow records | Directly modify protected domain entities |
| Agent Execution Manager | Agent jobs and context snapshots | Agent execution lifecycle and messages | Treat an agent response as an authorized mutation |
| Planning Agent | Project context and constraints | Planning proposals | Write tasks or milestones directly |
| Progress Agent | Tasks, criteria, evidence, events | Progress and evidence proposals | Declare completion without domain validation |
| Risk Agent | Project events and evidence | Risk and issue proposals | Silently close or downgrade blockers |
| Decision Agent | Decision records and project context | Decision proposals | Make owner-reserved decisions |
| Scheduling Agent | Tasks, dependencies, calendars | Schedule proposals | Commit baselines without authorization |
| Evidence Registry | Evidence, claims, observations | Evidence and evaluation records | Rewrite historical evidence |
| Domain Services | Validated project state | Domain entities and domain events | Accept unvalidated agent output |
| Scheduling Engine | Schedule inputs | Schedule calculations and forecasts | Treat missing durations as zero |
| Approval Engine | Actor, policy, payload, approval records | Approval state and approval events | Authorize a changed payload |
| External Operation Executor | Approved operation and provider state | External resources and operation records | Execute without fresh authorization |
| Event Publisher | Outbox records | Queue messages | Assume publication occurs exactly once |
| Event Consumers | Queue messages and inbox | Consumer-specific state | Process duplicate events as new commands |
| Reporting Service | Versioned snapshots and evidence | Report records and report items | Present unsupported conclusions as facts |

## B2. Command and query separation

The architecture uses a logical command/query separation.

**Queries** return authorized, versioned information.

**Commands** request a domain transition.

A command must contain:

- command ID;
- project ID;
- actor identity;
- target entity ID;
- expected entity version;
- requested operation;
- request timestamp;
- correlation ID;
- relevant evidence references;
- approval reference, where required.

A command is rejected if its expected version is stale, its actor is unauthorized, its evidence is invalid, or its transition preconditions fail.

## B3. Protected write boundary

Only domain services may modify protected project-management aggregates.

Only the approval service may change approval state.

Only the external-operation executor may execute approved external operations.

Agents receive read access to authorized snapshots and permission to submit proposals. They do not receive general database credentials or unrestricted network credentials.

## B4. Conditional infrastructure alternatives

The following are interface-level architectural contracts, not owner decisions:

| Concern | Conditional alternatives |
|---|---|
| Database | Relational database with transactions and foreign keys; if a selected store cannot enforce required constraints, an equivalent consistency layer must be demonstrated before approval. |
| Queue | Managed message broker or database-backed queue. Both must support durable delivery or a recoverable polling mechanism. |
| Object storage | Versioned object storage or immutable content-addressed storage. |
| Deployment | Hosted service, self-hosted service, or platform-native application, subject to DEC-01 and DEC-02. |
| User identity | Single-user identity model or multi-user identity and membership model, subject to DEC-03. |
| GitHub integration | Read-only or explicitly authorized writes, subject to DEC-04. |
| Background execution | Scheduled workers or event-triggered workers, subject to DEC-05. |

A selected technology must satisfy the invariants in this document. The document does not approve a particular vendor or stack.

---

# C. Complete core data model

## C1. Data-model conventions

The following is a logical relational model with PostgreSQL-style reference types.

**This is a proposed schema specification, not executed DDL.**

Reference types:

- `UUID`: globally unique identifier.
- `TEXT`: variable-length text.
- `VARCHAR(n)`: bounded text.
- `BOOLEAN`: true/false.
- `INTEGER`: integer.
- `BIGINT`: large integer.
- `NUMERIC(p,s)`: fixed-precision numeric value.
- `DATE`: calendar date.
- `TIMESTAMPTZ`: timestamp with time zone.
- `JSON`: structured document.
- `JSONB`: indexed structured document in a compatible relational implementation.
- `BYTEA`: binary content or hash, where applicable.

Unless otherwise stated, every mutable aggregate table has:

- `id UUID PRIMARY KEY`;
- `created_at TIMESTAMPTZ NOT NULL`;
- `updated_at TIMESTAMPTZ NOT NULL`;
- `version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1)`.

All timestamps are stored as instants with explicit time-zone semantics. Calendar-local dates and working-time calculations additionally preserve their calendar and time-zone identifiers.

### Project isolation rule

Every project-owned record carries `project_id`.

Relationships between project-owned entities use composite foreign keys:

`FOREIGN KEY (project_id, related_id) REFERENCES related_table(project_id, id)`

Each referenced parent table must declare:

`UNIQUE(project_id, id)`

This prevents an entity in project A from referencing an entity in project B.

For multi-tenant deployment, a future tenant identifier must be added to all project-scoped keys and authorization checks. That extension depends on DEC-03. It must not be approximated by relying on UUID unpredictability.

## C2. Identity and project tables

### `users`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| external_identity_issuer | TEXT | Yes | |
| external_subject_id | TEXT | Yes | |
| display_name | VARCHAR(200) | No | |
| email | VARCHAR(320) | Yes | |
| account_status | VARCHAR(20) | No | ACTIVE, DISABLED, INVITED |
| created_at | TIMESTAMPTZ | No | |
| updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Unique constraints:

- `UNIQUE(external_identity_issuer, external_subject_id)` when both are non-null.
- Email uniqueness is not assumed unless the identity model requires it.

### `projects`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| name | VARCHAR(200) | No | |
| description | TEXT | Yes | |
| lifecycle_state | VARCHAR(24) | No | Project lifecycle enum |
| delivery_health | VARCHAR(20) | No | Health enum |
| health_ruleset_version | VARCHAR(40) | Yes | |
| baseline_id | UUID | Yes | FK to project baseline, added after baseline table creation |
| owner_user_id | UUID | Yes | FK users |
| timezone | VARCHAR(100) | No | Valid IANA time-zone identifier |
| archived_at | TIMESTAMPTZ | Yes | |
| created_at | TIMESTAMPTZ | No | |
| updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Constraints:

- `UNIQUE(id)` and `UNIQUE(id, owner_user_id)` are not substitutes for membership authorization.
- `lifecycle_state` and `delivery_health` are independently maintained.
- `delivery_health = UNKNOWN` is the initial default.
- `baseline_id` must reference a baseline belonging to the same project.

### `project_memberships`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| project_id | UUID | No | FK projects |
| user_id | UUID | No | FK users |
| role | VARCHAR(30) | No | Project role enum |
| membership_state | VARCHAR(20) | No | ACTIVE, SUSPENDED, REVOKED |
| granted_by_user_id | UUID | Yes | FK users |
| granted_at | TIMESTAMPTZ | No | |
| revoked_at | TIMESTAMPTZ | Yes | |
| version | BIGINT | No | `>= 1` |

Primary key: `(project_id, user_id)`.

A membership change is an audited domain operation.

The actual role catalogue and permission mapping depend on DEC-03.

## C3. Planning and work-management tables

### `objectives`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| title | VARCHAR(300) | No | |
| description | TEXT | Yes | |
| status | VARCHAR(20) | No | PROPOSED, ACTIVE, ACHIEVED, CANCELLED |
| target_metric | JSONB | Yes | Structured measurable target |
| due_date | DATE | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Unique: `UNIQUE(project_id, id)`.

### `deliverables`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| objective_id | UUID | Yes | Composite FK objectives |
| title | VARCHAR(300) | No | |
| description | TEXT | Yes | |
| status | VARCHAR(20) | No | PROPOSED, IN_PROGRESS, IN_REVIEW, ACCEPTED, REJECTED, CANCELLED |
| acceptance_policy_id | UUID | Yes | FK acceptance policies |
| accepted_at | TIMESTAMPTZ | Yes | |
| accepted_by_user_id | UUID | Yes | FK users |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

### `milestones`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| title | VARCHAR(300) | No | |
| description | TEXT | Yes | |
| state | VARCHAR(20) | No | Milestone state enum |
| start_date | DATE | Yes | |
| target_date | DATE | Yes | |
| acceptance_policy_id | UUID | Yes | FK acceptance policies |
| completion_policy_version | INTEGER | No | `>= 1` |
| completed_at | TIMESTAMPTZ | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Constraints:

- `CHECK(target_date IS NULL OR start_date IS NULL OR target_date >= start_date)`.
- `UNIQUE(project_id, id)`.

### `tasks`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| title | VARCHAR(300) | No | |
| description | TEXT | Yes | |
| state | VARCHAR(20) | No | Task state enum |
| priority | VARCHAR(5) | No | P0, P1, P2, P3 |
| owner_user_id | UUID | Yes | FK users |
| duration_minutes | INTEGER | Yes | Must be `> 0` when present |
| estimate_type | VARCHAR(20) | No | UNKNOWN, ESTIMATED, COMMITTED, ACTUAL |
| earliest_start | TIMESTAMPTZ | Yes | |
| planned_start | TIMESTAMPTZ | Yes | |
| planned_finish | TIMESTAMPTZ | Yes | |
| actual_start | TIMESTAMPTZ | Yes | |
| actual_finish | TIMESTAMPTZ | Yes | |
| completion_policy_version | INTEGER | No | `>= 1` |
| cancelled_at | TIMESTAMPTZ | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Constraints:

- `CHECK(duration_minutes IS NULL OR duration_minutes > 0)`.
- `CHECK(planned_finish IS NULL OR planned_start IS NULL OR planned_finish >= planned_start)` only where the chosen duration convention permits zero elapsed finish for a milestone-like task. Otherwise the scheduling engine enforces strictly positive duration.
- `UNIQUE(project_id, id)`.

### `milestone_tasks`

This join table resolves the task/milestone cardinality explicitly.

| Column | Type | Null | Constraints |
|---|---|---:|---|
| project_id | UUID | No | |
| milestone_id | UUID | No | Composite FK milestones |
| task_id | UUID | No | Composite FK tasks |
| is_required | BOOLEAN | No | |
| completion_weight | NUMERIC(8,4) | No | `>= 0` |
| created_at | TIMESTAMPTZ | No | |

Primary key: `(project_id, milestone_id, task_id)`.

A task may belong to multiple milestones. A milestone may contain multiple tasks.

A milestone's completion policy explicitly determines whether all required tasks, a weighted threshold, or an explicitly approved alternative is required. No empty-child-list shortcut may declare completion.

### `task_dependencies`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| predecessor_task_id | UUID | No | Composite FK tasks |
| successor_task_id | UUID | No | Composite FK tasks |
| dependency_type | VARCHAR(2) | No | FS, SS, FF, SF |
| lag_value | NUMERIC(12,2) | No | Signed |
| lag_unit | VARCHAR(15) | No | MINUTE, HOUR, DAY, WORKING_DAY |
| calendar_id | UUID | Yes | Composite FK calendars |
| created_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Constraints:

- `CHECK(predecessor_task_id <> successor_task_id)`.
- `UNIQUE(project_id, predecessor_task_id, successor_task_id, dependency_type)`.
- Negative lag is permitted and means lead.
- Multiple dependency types between the same task pair may be allowed only if the schedule model explicitly supports them; otherwise enforce a single active constraint per pair. The initial POC should enforce one active dependency per pair to reduce ambiguity.

## C4. Acceptance policy and evidence tables

### `acceptance_policies`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| name | VARCHAR(200) | No | |
| policy_version | INTEGER | No | `>= 1` |
| completion_mode | VARCHAR(20) | No | ALL_REQUIRED, WEIGHTED_THRESHOLD, EXPLICIT_REVIEW |
| threshold | NUMERIC(8,4) | Yes | 0–1 |
| requires_human_review | BOOLEAN | No | |
| active_from | TIMESTAMPTZ | No | |
| retired_at | TIMESTAMPTZ | Yes | |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, name, policy_version)`.

Policy versions are immutable once referenced by an evaluation.

### `acceptance_criteria`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| policy_id | UUID | No | Composite FK acceptance_policies |
| criterion_key | VARCHAR(100) | No | |
| description | TEXT | No | |
| is_mandatory | BOOLEAN | No | |
| evidence_requirement | JSONB | No | Typed requirement |
| evaluation_rule_version | VARCHAR(40) | No | |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, policy_id, criterion_key)`.

### `evidence_artifacts`

Represents an immutable source artifact or captured content object.

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | FK projects |
| artifact_type | VARCHAR(30) | No | FILE, URL_SNAPSHOT, API_RESPONSE, TEST_RESULT, LOG, USER_STATEMENT, OTHER |
| source_system | VARCHAR(100) | Yes | |
| source_reference | TEXT | Yes | |
| object_key | TEXT | Yes | Object-storage reference |
| content_hash_algorithm | VARCHAR(20) | No | SHA256 or approved algorithm |
| content_hash | VARCHAR(128) | No | |
| content_length | BIGINT | Yes | `>= 0` |
| media_type | VARCHAR(150) | Yes | |
| captured_at | TIMESTAMPTZ | No | |
| captured_by_actor | JSONB | No | Actor identity snapshot |
| retention_class | VARCHAR(30) | No | |
| supersedes_artifact_id | UUID | Yes | FK evidence_artifacts |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, content_hash_algorithm, content_hash, source_reference)` where the database supports the relevant null semantics; otherwise use a separate normalized deduplication key.

Artifacts are append-only. A changed source produces a new artifact, not an update to historical content.

### `evidence_observations`

Represents a specific observation made from an artifact at a particular time and under a particular method.

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| artifact_id | UUID | No | Composite FK evidence_artifacts |
| observation_type | VARCHAR(40) | No | |
| observed_at | TIMESTAMPTZ | No | |
| recorded_at | TIMESTAMPTZ | No | |
| extraction_method | VARCHAR(100) | No | |
| extractor_version | VARCHAR(80) | Yes | |
| observation_payload | JSONB | No | |
| confidence | NUMERIC(5,4) | Yes | 0–1 |
| limitations | TEXT | Yes | |
| created_at | TIMESTAMPTZ | No | |

An artifact may have many observations.

An observation is not automatically a verified claim.

### `claims`

Represents a stable proposition whose truth or support may change over time.

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| subject_type | VARCHAR(30) | No | PROJECT, TASK, MILESTONE, DELIVERABLE, RISK, ISSUE, DECISION |
| subject_id | UUID | No | Validated through explicit subject-link tables |
| claim_key | VARCHAR(150) | No | |
| created_at | TIMESTAMPTZ | No | |
| created_by_actor | JSONB | No | |

Unique: `(project_id, subject_type, subject_id, claim_key)`.

Because a polymorphic subject reference does not provide a normal foreign key, core claims must be connected using explicit typed link tables:

- `project_claim_links(project_id, claim_id, project_subject_id)`
- `task_claim_links(project_id, claim_id, task_id)`
- `milestone_claim_links(project_id, claim_id, milestone_id)`
- `deliverable_claim_links(project_id, claim_id, deliverable_id)`
- `risk_claim_links(project_id, claim_id, risk_id)`
- `issue_claim_links(project_id, claim_id, issue_id)`
- `decision_claim_links(project_id, claim_id, decision_id)`

Each table has a composite primary key and composite foreign keys to both the claim and the subject. A database constraint or domain transaction must ensure exactly one subject link exists for a claim.

The generic subject fields are descriptive metadata, not the integrity mechanism.

### `claim_revisions`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| claim_id | UUID | No | Composite FK claims |
| revision_number | INTEGER | No | `>= 1` |
| statement | TEXT | No | |
| provenance_class | VARCHAR(20) | No | VERIFIED, USER_REPORTED, ASSUMPTION, UNKNOWN, PROPOSED |
| evaluation_state | VARCHAR(20) | No | NOT_EVALUATED, SUPPORTED, CONTRADICTED, CONFLICTED, INSUFFICIENT, STALE, SUPERSEDED |
| valid_from | TIMESTAMPTZ | Yes | |
| valid_to | TIMESTAMPTZ | Yes | |
| recorded_at | TIMESTAMPTZ | No | |
| supersedes_revision_id | UUID | Yes | FK claim_revisions |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, claim_id, revision_number)`.

Provenance classification and evaluation state are separate dimensions. A USER_REPORTED claim can be supported by evidence without silently changing its provenance to VERIFIED. The system records both the source classification and the evaluation result.

### `claim_evidence_links`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| claim_revision_id | UUID | No | Composite FK claim_revisions |
| observation_id | UUID | No | Composite FK evidence_observations |
| relationship | VARCHAR(20) | No | SUPPORTS, CONTRADICTS, CONTEXT |
| rationale | TEXT | Yes | |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, claim_revision_id, observation_id, relationship)`.

### `criterion_evaluations`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| criterion_id | UUID | No | Composite FK acceptance_criteria |
| subject_type | VARCHAR(20) | No | TASK, MILESTONE, DELIVERABLE |
| subject_id | UUID | No | Explicit typed subject link required |
| result | VARCHAR(20) | No | PASS, FAIL, INSUFFICIENT, CONFLICTED, NOT_APPLICABLE |
| evaluator_type | VARCHAR(20) | No | HUMAN, RULE_ENGINE, AGENT_RECOMMENDATION |
| evaluator_reference | TEXT | Yes | |
| evaluated_at | TIMESTAMPTZ | No | |
| input_snapshot_id | UUID | Yes | |
| rule_version | VARCHAR(40) | No | |
| explanation | TEXT | No | |
| supersedes_evaluation_id | UUID | Yes | FK criterion_evaluations |
| created_at | TIMESTAMPTZ | No | |

An evaluation must have explicit typed subject links using:

- `task_criterion_evaluations(project_id, evaluation_id, task_id)`;
- `milestone_criterion_evaluations(project_id, evaluation_id, milestone_id)`;
- `deliverable_criterion_evaluations(project_id, evaluation_id, deliverable_id)`.

These tables enforce referential integrity.

A criterion evaluation references the evidence and claim revisions it used through `criterion_evaluation_inputs`:

| Column | Type | Null | Constraints |
|---|---|---:|---|
| project_id | UUID | No | |
| evaluation_id | UUID | No | Composite FK criterion_evaluations |
| claim_revision_id | UUID | Yes | Composite FK claim_revisions |
| observation_id | UUID | Yes | Composite FK evidence_observations |
| input_role | VARCHAR(20) | No | PRIMARY, SUPPORTING, CONTRADICTING, CONTEXT |

Exactly one of `claim_revision_id` or `observation_id` must be non-null per row.

**Completion invariant:** A task cannot enter DONE unless all mandatory criteria under its pinned policy version have current PASS evaluations, required evidence is valid, blocking contradictions are resolved or formally waived, and required human review is complete.

Linking evidence alone does not satisfy this invariant.

## C5. Risks, issues, and decisions

### `risks`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| title | VARCHAR(300) | No | |
| description | TEXT | No | |
| probability | VARCHAR(15) | No | LOW, MEDIUM, HIGH, UNKNOWN |
| impact | VARCHAR(15) | No | LOW, MEDIUM, HIGH, CRITICAL, UNKNOWN |
| status | VARCHAR(20) | No | OPEN, MITIGATING, ACCEPTED, MATERIALIZED, CLOSED |
| trigger_description | TEXT | Yes | |
| mitigation_plan | TEXT | Yes | |
| contingency_plan | TEXT | Yes | |
| owner_user_id | UUID | Yes | FK users |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

### `issues`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| title | VARCHAR(300) | No | |
| description | TEXT | No | |
| severity | VARCHAR(15) | No | LOW, MEDIUM, HIGH, CRITICAL |
| status | VARCHAR(20) | No | OPEN, IN_PROGRESS, BLOCKED, RESOLVED, CLOSED |
| owner_user_id | UUID | Yes | FK users |
| resolution | TEXT | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

### `decisions`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| decision_key | VARCHAR(100) | No | |
| title | VARCHAR(300) | No | |
| context | TEXT | No | |
| options | JSONB | No | |
| status | VARCHAR(20) | No | PROPOSED, PENDING, APPROVED, REJECTED, SUPERSEDED |
| decision_text | TEXT | Yes | |
| rationale | TEXT | Yes | |
| owner_user_id | UUID | Yes | FK users |
| decided_at | TIMESTAMPTZ | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Unique: `(project_id, decision_key)`.

Owner-reserved decisions cannot be auto-approved by agents.

## C6. Calendar and schedule tables

### `calendars`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| name | VARCHAR(150) | No | |
| timezone | VARCHAR(100) | No | IANA identifier |
| calendar_version | INTEGER | No | `>= 1` |
| working_rules | JSONB | No | |
| holiday_rules | JSONB | No | |
| exceptions | JSONB | No | |
| active | BOOLEAN | No | |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, name, calendar_version)`.

Calendar versions are immutable once referenced by a baseline or forecast.

### `schedule_baselines`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| baseline_number | INTEGER | No | `>= 1` |
| status | VARCHAR(20) | No | DRAFT, APPROVED, SUPERSEDED |
| source_schedule_revision | BIGINT | No | |
| calendar_versions | JSONB | No | |
| dependency_graph_hash | VARCHAR(128) | No | |
| algorithm_version | VARCHAR(40) | No | |
| approved_by_user_id | UUID | Yes | FK users |
| approved_at | TIMESTAMPTZ | Yes | |
| approval_id | UUID | Yes | FK approvals |
| created_at | TIMESTAMPTZ | No | |

Unique: `(project_id, baseline_number)`.

An approved baseline is immutable.

### `schedule_forecasts`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| forecast_number | INTEGER | No | `>= 1` |
| input_schedule_revision | BIGINT | No | |
| baseline_id | UUID | Yes | Composite FK schedule_baselines |
| calendar_versions | JSONB | No | |
| dependency_graph_hash | VARCHAR(128) | No | |
| algorithm_version | VARCHAR(40) | No | |
| feasibility_state | VARCHAR(20) | No | FEASIBLE, INFEASIBLE, INCOMPLETE |
| result_snapshot | JSONB | No | |
| calculated_at | TIMESTAMPTZ | No | |

Unique: `(project_id, forecast_number)`.

Forecasts are immutable calculation results. Recalculation creates a new forecast.

## C7. Approval and external-operation tables

### `approvals`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| operation_type | VARCHAR(80) | No | |
| target_reference | JSONB | No | |
| requester_actor | JSONB | No | |
| approver_actor | JSONB | Yes | |
| payload_hash_algorithm | VARCHAR(20) | No | |
| payload_hash | VARCHAR(128) | No | |
| policy_version | VARCHAR(40) | No | |
| state | VARCHAR(20) | No | Approval state enum |
| requested_at | TIMESTAMPTZ | No | |
| expires_at | TIMESTAMPTZ | No | |
| decided_at | TIMESTAMPTZ | Yes | |
| consumed_at | TIMESTAMPTZ | Yes | |
| rejection_reason | TEXT | Yes | |
| revocation_reason | TEXT | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Constraints:

- `expires_at > requested_at`.
- An APPROVED record must have `approver_actor` and `decided_at`.
- A CONSUMED record must have `consumed_at`.
- Payload and target are immutable after approval.

### `external_operations`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| provider | VARCHAR(40) | No | GITHUB or future provider |
| operation_type | VARCHAR(80) | No | |
| target_reference | JSONB | No | |
| request_payload | JSONB | No | |
| payload_hash | VARCHAR(128) | No | |
| idempotency_scope | VARCHAR(100) | No | Internal operation scope |
| idempotency_key | VARCHAR(200) | No | |
| state | VARCHAR(25) | No | External operation state enum |
| approval_id | UUID | Yes | Composite FK approvals |
| requested_by_actor | JSONB | No | |
| execution_attempts | INTEGER | No | `>= 0` |
| provider_resource_id | TEXT | Yes | |
| provider_version | TEXT | Yes | |
| last_provider_response | JSONB | Yes | Redacted |
| last_error_code | VARCHAR(100) | Yes | |
| next_reconciliation_at | TIMESTAMPTZ | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Unique: `(project_id, idempotency_scope, idempotency_key)`.

### `external_resources`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| provider | VARCHAR(40) | No | |
| resource_type | VARCHAR(80) | No | |
| provider_resource_id | TEXT | No | |
| last_known_provider_version | TEXT | Yes | |
| last_verified_at | TIMESTAMPTZ | Yes | |
| last_observed_state | JSONB | Yes | |
| local_entity_reference | JSONB | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |

Unique: `(project_id, provider, resource_type, provider_resource_id)`.

### `external_operation_attempts`

Stores append-only attempt history:

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `operation_id UUID NOT NULL`;
- `attempt_number INTEGER NOT NULL`;
- `started_at TIMESTAMPTZ NOT NULL`;
- `finished_at TIMESTAMPTZ NULL`;
- `request_hash VARCHAR(128) NOT NULL`;
- `result_state VARCHAR(25) NOT NULL`;
- `provider_response_reference TEXT NULL`;
- `error_class VARCHAR(80) NULL`;
- `reconciliation_result JSONB NULL`.

Unique: `(project_id, operation_id, attempt_number)`.

## C8. Agent execution and event tables

### `agent_executions`

| Column | Type | Null | Constraints |
|---|---|---:|---|
| id | UUID | No | PK |
| project_id | UUID | No | |
| execution_key | VARCHAR(200) | No | |
| agent_type | VARCHAR(80) | No | |
| task_type | VARCHAR(80) | No | |
| state | VARCHAR(20) | No | Agent execution enum |
| input_schema_version | VARCHAR(40) | No | |
| output_schema_version | VARCHAR(40) | Yes | |
| context_snapshot_id | UUID | No | |
| policy_version | VARCHAR(40) | No | |
| lease_owner | VARCHAR(150) | Yes | |
| lease_expires_at | TIMESTAMPTZ | Yes | |
| heartbeat_at | TIMESTAMPTZ | Yes | |
| attempt_count | INTEGER | No | `>= 0` |
| max_attempts | INTEGER | No | `>= 1` |
| deadline_at | TIMESTAMPTZ | No | |
| cancellation_requested_at | TIMESTAMPTZ | Yes | |
| started_at / finished_at | TIMESTAMPTZ | Yes | |
| result_status | VARCHAR(30) | Yes | |
| created_at / updated_at | TIMESTAMPTZ | No | |
| version | BIGINT | No | `>= 1` |

Unique: `(project_id, execution_key)`.

### `agent_messages`

Append-only input/output records:

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `execution_id UUID NOT NULL`;
- `direction VARCHAR(10) NOT NULL CHECK(direction IN ('INPUT','OUTPUT'))`;
- `schema_version VARCHAR(40) NOT NULL`;
- `payload JSONB NOT NULL`;
- `payload_hash VARCHAR(128) NOT NULL`;
- `created_at TIMESTAMPTZ NOT NULL`.

### `domain_events`

Append-only event log:

- `event_id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `aggregate_type VARCHAR(60) NOT NULL`;
- `aggregate_id UUID NOT NULL`;
- `aggregate_version BIGINT NOT NULL`;
- `sequence_number BIGINT NOT NULL`;
- `event_type VARCHAR(100) NOT NULL`;
- `actor_snapshot JSONB NOT NULL`;
- `valid_time TIMESTAMPTZ NOT NULL`;
- `recorded_time TIMESTAMPTZ NOT NULL`;
- `correlation_id UUID NOT NULL`;
- `causation_id UUID NULL`;
- `schema_version VARCHAR(40) NOT NULL`;
- `payload JSONB NOT NULL`.

Unique:

- `(project_id, aggregate_type, aggregate_id, aggregate_version)`;
- `(project_id, aggregate_type, aggregate_id, sequence_number)`.

### `outbox_events`

- `id UUID PRIMARY KEY`;
- `event_id UUID NOT NULL`;
- `project_id UUID NOT NULL`;
- `destination VARCHAR(100) NOT NULL`;
- `payload JSONB NOT NULL`;
- `created_at TIMESTAMPTZ NOT NULL`;
- `published_at TIMESTAMPTZ NULL`;
- `attempt_count INTEGER NOT NULL DEFAULT 0`;
- `next_attempt_at TIMESTAMPTZ NULL`;
- `last_error TEXT NULL`.

Unique: `(event_id, destination)`.

### `inbox_events`

- `consumer_name VARCHAR(100) NOT NULL`;
- `event_id UUID NOT NULL`;
- `received_at TIMESTAMPTZ NOT NULL`;
- `processed_at TIMESTAMPTZ NULL`;
- `processing_result VARCHAR(20) NOT NULL`;
- `error_reference TEXT NULL`.

Primary key: `(consumer_name, event_id)`.

### `audit_records`

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `actor_snapshot JSONB NOT NULL`;
- `action VARCHAR(100) NOT NULL`;
- `target_type VARCHAR(60) NOT NULL`;
- `target_id UUID NOT NULL`;
- `event_id UUID NULL`;
- `recorded_at TIMESTAMPTZ NOT NULL`;
- `details_redacted JSONB NOT NULL`;
- `previous_hash VARCHAR(128) NULL`;
- `record_hash VARCHAR(128) NOT NULL`;
- `external_anchor_reference TEXT NULL`.

Audit records are append-only. A hash chain stored only in the same mutable database is not sufficient to prove tamper resistance. Stronger tamper evidence requires a separately controlled storage or anchoring mechanism.

## C9. Reports and snapshots

### `context_snapshots`

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `snapshot_type VARCHAR(40) NOT NULL`;
- `aggregate_versions JSONB NOT NULL`;
- `event_watermark JSONB NOT NULL`;
- `content_hash VARCHAR(128) NOT NULL`;
- `object_key TEXT NULL`;
- `created_at TIMESTAMPTZ NOT NULL`.

Snapshots are immutable inputs to agents, reports, and historical evaluations.

### `reports`

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `report_type VARCHAR(50) NOT NULL`;
- `reporting_period_start TIMESTAMPTZ NULL`;
- `reporting_period_end TIMESTAMPTZ NULL`;
- `snapshot_id UUID NOT NULL`;
- `template_version VARCHAR(40) NOT NULL`;
- `generation_state VARCHAR(20) NOT NULL`;
- `created_at TIMESTAMPTZ NOT NULL`.

### `report_items`

- `id UUID PRIMARY KEY`;
- `project_id UUID NOT NULL`;
- `report_id UUID NOT NULL`;
- `item_type VARCHAR(40) NOT NULL`;
- `statement TEXT NOT NULL`;
- `claim_revision_id UUID NULL`;
- `event_id UUID NULL`;
- `evidence_observation_id UUID NULL`;
- `classification VARCHAR(20) NOT NULL`;
- `limitations TEXT NULL`.

A report item must reference its supporting claim, event, or evidence observation, unless explicitly classified as a recommendation or unknown.

## C10. Referential integrity, deletion, and indexing

### Foreign-key policy

- Core project relationships use composite project-scoped foreign keys.
- User identity references may be global, but project authorization is checked separately.
- Claim and criterion subjects use explicit typed link tables.
- No unrestricted polymorphic reference is accepted as the sole integrity mechanism.
- A reference to a different project is rejected.
- Deletion of a parent with historical evidence or events is restricted.

### Delete and retention behavior

| Record | Normal deletion behavior |
|---|---|
| Project | Archive or controlled cancellation; no cascading deletion of evidence/events |
| Task/milestone | Cancel or archive; preserve history |
| Evidence artifact | Immutable; retention policy governs eventual controlled purge |
| Evidence observation | Append-only; corrections create new observations |
| Claim revision | Immutable; supersede rather than overwrite |
| Evaluation | Immutable; new evaluation supersedes old |
| Approval | Preserve permanently or under approved retention policy |
| External operation | Preserve operation and attempt history |
| Agent execution | Preserve lifecycle and result metadata |
| Domain event | Append-only; no ordinary application delete |
| Outbox/inbox | Retain until safely processed, then archive according to operational policy |
| Report | Immutable snapshot; regenerate as a new report |

Legal deletion and privacy requests require a separately approved retention and erasure policy. Where personal data must be removed, the system must preserve legally permissible audit facts without retaining prohibited personal data. This policy depends on DEC-03.

### Essential indexes

At minimum:

- All project-owned tables: index on `project_id`.
- Tasks: `(project_id, state, priority)`, `(project_id, owner_user_id, state)`, `(project_id, planned_start)`.
- Milestones: `(project_id, state, target_date)`.
- Dependencies: `(project_id, predecessor_task_id)`, `(project_id, successor_task_id)`.
- Evidence artifacts: `(project_id, captured_at)`, `(project_id, content_hash)`.
- Observations: `(project_id, artifact_id, observed_at)`.
- Claims: `(project_id, claim_key)`.
- Claim revisions: `(project_id, claim_id, revision_number)`.
- Evaluations: `(project_id, criterion_id, evaluated_at)`.
- Risks/issues: `(project_id, status, severity)`.
- Decisions: `(project_id, status, decision_key)`.
- Approvals: `(project_id, state, expires_at)`.
- External operations: `(project_id, state, next_reconciliation_at)`.
- Agent executions: `(project_id, state, deadline_at)`, `(state, lease_expires_at)`.
- Events: `(project_id, aggregate_type, aggregate_id, sequence_number)`, `(project_id, recorded_time)`.
- Outbox: `(published_at, next_attempt_at)`.
- Inbox: primary key `(consumer_name, event_id)`.
- Reports: `(project_id, created_at)`.

Indexes must be validated against actual query plans and workload before production sizing.

## C11. Entity cardinalities

| Relationship | Cardinality |
|---|---|
| Project → objectives | 1:N |
| Project → tasks | 1:N |
| Project → milestones | 1:N |
| Project → risks/issues/decisions | 1:N |
| Project → memberships | 1:N |
| Objective → deliverables | 1:N or optional N:1 from deliverable |
| Milestone ↔ task | N:M through milestone_tasks |
| Task → dependencies | 1:N as predecessor and successor |
| Acceptance policy → criteria | 1:N |
| Evidence artifact → observations | 1:N |
| Claim → revisions | 1:N |
| Claim revision ↔ observations | N:M through claim_evidence_links |
| Criterion → evaluations | 1:N |
| Task/milestone/deliverable → evaluations | 1:N |
| Project → schedule baselines | 1:N |
| Project → schedule forecasts | 1:N |
| Approval → external operation | 1:N or 1:1 depending on operation policy; a single approval must never authorize an unrelated payload |
| External operation → attempts | 1:N |
| Aggregate → domain events | 1:N |
| Domain event → outbox deliveries | 1:N |
| Consumer → inbox event | N:M logically, unique per consumer/event |
| Project → reports | 1:N |

---

# D. Complete state machines

## D1. State-transition enforcement contract

Every transition is executed as a command.

A valid transition must satisfy all of the following:

1. The source state matches the current persisted state.
2. The actor is authenticated and authorized.
3. The actor has the required project scope and role.
4. The entity version matches the command's expected version.
5. All transition-specific preconditions pass.
6. Required evidence is present and valid.
7. Required approval is current and bound to the exact operation.
8. The state update, aggregate version increment, domain event, audit record, and outbox insert commit atomically.
9. If any condition fails, none of those writes is committed.

A rejected transition returns a stable error code and records a rejection event only if the rejection itself is a governed domain event. It does not partially apply the requested mutation.

## D2. Project lifecycle

States:

- PRE_IMPLEMENTATION
- ACTIVE
- PAUSED
- COMPLETED
- CANCELLED

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| PRE_IMPLEMENTATION | ACTIVE | Project owner or authorized project administrator | Charter and minimum project configuration accepted | Approved project setup record | Owner approval | ProjectActivated | Remain PRE_IMPLEMENTATION |
| PRE_IMPLEMENTATION | CANCELLED | Project owner | Cancellation reason recorded | Decision or cancellation record | Owner approval | ProjectCancelled | Remain PRE_IMPLEMENTATION |
| ACTIVE | PAUSED | Owner or authorized administrator | Pause reason and impact recorded | Pause rationale | Approval per policy | ProjectPaused | Remain ACTIVE |
| ACTIVE | COMPLETED | Owner or authorized administrator | Required deliverables accepted; completion policy passes | Completion evidence and report | Owner sign-off | ProjectCompleted | Remain ACTIVE |
| ACTIVE | CANCELLED | Owner | Cancellation reason and outstanding obligations recorded | Cancellation decision | Owner approval | ProjectCancelled | Remain ACTIVE |
| PAUSED | ACTIVE | Owner or authorized administrator | Pause blockers reviewed; work may resume | Resume assessment | Approval per policy | ProjectResumed | Remain PAUSED |
| PAUSED | CANCELLED | Owner | Cancellation reason recorded | Decision record | Owner approval | ProjectCancelled | Remain PAUSED |
| COMPLETED | ACTIVE | Owner | Reopening scope and impact defined | Reopening evidence and new scope | Explicit owner approval | ProjectReopened | Remain COMPLETED |
| CANCELLED | PRE_IMPLEMENTATION | Owner | Reinstatement is justified and prior history retained | Reinstatement decision | Explicit owner approval | ProjectReinstated | Remain CANCELLED |

No direct transition from CANCELLED to ACTIVE is permitted.

Lifecycle is not delivery health.

## D3. Project delivery health

States:

- ON_TRACK
- AT_RISK
- OFF_TRACK
- UNKNOWN

Health is derived from a versioned ruleset, approved baseline, current forecast, blockers, risk exposure, and evidence freshness.

A health record contains:

- ruleset version;
- baseline version;
- input snapshot;
- calculation timestamp;
- explanation;
- triggering events;
- actor or engine identity;
- whether it is calculated or explicitly overridden.

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| Any | UNKNOWN | Health engine or authorized administrator | Inputs missing, stale, contradictory, or calculation invalid | Input-quality record | Not required for automatic calculation; override policy applies | ProjectHealthBecameUnknown | Preserve prior health and record calculation failure |
| UNKNOWN | ON_TRACK | Health engine | Valid baseline and sufficient current inputs; no warning rule triggered | Forecast and health input snapshot | No human approval for calculation; owner policy may require review | ProjectHealthCalculated | Remain UNKNOWN |
| UNKNOWN | AT_RISK | Health engine | Valid evidence triggers warning threshold | Risk/forecast evidence | No approval for calculation | ProjectHealthCalculated | Remain UNKNOWN |
| UNKNOWN | OFF_TRACK | Health engine | Valid evidence triggers off-track threshold | Baseline variance or blocker evidence | No approval for calculation | ProjectHealthCalculated | Remain UNKNOWN |
| ON_TRACK | AT_RISK/OFF_TRACK | Health engine | New evidence changes evaluation | New input snapshot | No approval for calculation | ProjectHealthCalculated | Preserve prior value |
| AT_RISK | ON_TRACK | Health engine | Recovery criteria pass; valid baseline remains | Updated forecast and mitigation evidence | No approval for calculation | ProjectHealthCalculated | Remain AT_RISK |
| AT_RISK | OFF_TRACK | Health engine | Off-track criteria pass | Valid adverse evidence | No approval for calculation | ProjectHealthCalculated | Remain AT_RISK |
| OFF_TRACK | AT_RISK | Health engine | Recovery criteria pass but risk remains | Updated forecast and evidence | No approval for calculation | ProjectHealthCalculated | Remain OFF_TRACK |
| OFF_TRACK | ON_TRACK | Health engine | All recovery criteria pass and baseline comparison is valid | Verified recovery evidence | No approval for calculation | ProjectHealthCalculated | Remain OFF_TRACK |
| Any | Any override | Authorized owner | Override reason and expiry supplied | Explicit override record | Owner approval | ProjectHealthOverridden | Keep calculated value |

An absence of warnings is not sufficient to infer ON_TRACK.

Without a valid approved baseline, schedule-derived health remains UNKNOWN unless an independently approved non-schedule health model is explicitly defined.

## D4. Task state machine

States:

- BACKLOG
- READY
- IN_PROGRESS
- BLOCKED
- IN_REVIEW
- DONE
- CANCELLED

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| BACKLOG | READY | Owner, project administrator, authorized planner | Scope and dependencies sufficiently defined; no unresolved hard blocker | Task definition and dependency assessment | No, unless project policy requires | TaskReadied | Remain BACKLOG |
| READY | IN_PROGRESS | Assigned owner or authorized manager | Required resources available; prerequisites satisfied | Start record | No | TaskStarted | Remain READY |
| IN_PROGRESS | BLOCKED | Owner or manager | Blocker identified | Blocker evidence or explanation | No | TaskBlocked | Remain IN_PROGRESS |
| BLOCKED | READY | Owner or manager | Blocker resolved; dependencies revalidated | Resolution evidence | No | TaskUnblocked | Remain BLOCKED |
| BLOCKED | IN_PROGRESS | Owner or manager | Work can resume; blocker no longer prevents execution | Resolution or approved workaround | No | TaskResumed | Remain BLOCKED |
| IN_PROGRESS | IN_REVIEW | Assigned owner | Work claimed complete; mandatory criteria submitted for evaluation | Evidence references and completion proposal | Review authorization if required | TaskSubmittedForReview | Remain IN_PROGRESS |
| IN_REVIEW | IN_PROGRESS | Reviewer or owner | One or more criteria fail or evidence is insufficient | Review result | No | TaskReviewRejected | Remain IN_REVIEW only if review is still open; otherwise IN_PROGRESS |
| IN_REVIEW | DONE | Authorized reviewer or completion service | Every mandatory criterion passes; evidence valid; no unresolved blocking contradiction; review complete | Criterion evaluations and evidence snapshot | Human approval if policy requires | TaskCompleted | Remain IN_REVIEW |
| BACKLOG/READY/IN_PROGRESS/BLOCKED/IN_REVIEW | CANCELLED | Owner or authorized manager | Cancellation rationale and impact recorded | Decision record | Owner approval for protected scope changes | TaskCancelled | Preserve current state |
| CANCELLED | BACKLOG | Owner | Reopening rationale and current scope defined | Reopening record | Owner approval | TaskReopened | Remain CANCELLED |
| DONE | IN_PROGRESS | Owner or authorized reviewer | Evidence invalidated, scope reopened, or acceptance found defective | New contradictory evidence and reassessment | Explicit owner approval | TaskReopenedAfterCompletion | Remain DONE |

No direct transition to DONE from BACKLOG or READY is allowed.

## D5. Milestone state machine

States:

- NOT_STARTED
- IN_PROGRESS
- BLOCKED
- IN_REVIEW
- DONE
- CANCELLED

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| NOT_STARTED | IN_PROGRESS | Owner or authorized manager | Start criteria satisfied | Start record | No | MilestoneStarted | Remain NOT_STARTED |
| IN_PROGRESS | BLOCKED | Owner or manager | Blocking issue identified | Blocker record | No | MilestoneBlocked | Remain IN_PROGRESS |
| BLOCKED | IN_PROGRESS | Owner or manager | Blocker resolved or approved workaround accepted | Resolution evidence | No | MilestoneUnblocked | Remain BLOCKED |
| IN_PROGRESS | IN_REVIEW | Owner or completion service | Required tasks and deliverables submitted | Completion snapshot | Review policy | MilestoneSubmittedForReview | Remain IN_PROGRESS |
| IN_REVIEW | IN_PROGRESS | Reviewer | Required task, deliverable, or criterion fails | Review result | No | MilestoneReviewRejected | Remain IN_PROGRESS |
| IN_REVIEW | DONE | Authorized reviewer/owner | Milestone completion policy passes; required children done; required deliverables accepted; no blocking issue | Evaluation snapshot | Required sign-off | MilestoneCompleted | Remain IN_REVIEW |
| NOT_STARTED/IN_PROGRESS/BLOCKED/IN_REVIEW | CANCELLED | Owner | Cancellation impact documented | Decision record | Owner approval | MilestoneCancelled | Preserve current state |
| CANCELLED | NOT_STARTED | Owner | Reinstatement approved | Reinstatement record | Owner approval | MilestoneReinstated | Remain CANCELLED |
| DONE | IN_PROGRESS | Owner | Controlled reopening and impact assessment | New evidence or changed scope | Explicit owner approval | MilestoneReopened | Remain DONE |

A milestone with no child tasks is not automatically complete.

## D6. Approval state machine

States:

- PENDING
- APPROVED
- REJECTED
- EXPIRED
- CANCELLED
- REVOKED
- CONSUMED

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| PENDING | APPROVED | Authorized approver distinct from requester where required | Payload, target, policy, actor, and expiry are valid | Approval snapshot | The approval itself | ApprovalGranted | Remain PENDING |
| PENDING | REJECTED | Authorized approver | Rejection reason supplied | Decision record | No further approval | ApprovalRejected | Remain PENDING |
| PENDING | EXPIRED | Expiry worker | Current time exceeds expiry | Clock and approval record | No | ApprovalExpired | Remain PENDING if expiry not reached |
| PENDING | CANCELLED | Requester or authorized owner | Operation no longer needed | Cancellation reason | Policy-dependent | ApprovalCancelled | Remain PENDING |
| APPROVED | CONSUMED | Execution service | Exact payload hash, target, policy, identity, expiry, and authorization revalidated | Execution record | Previously approved approval | ApprovalConsumed | Remain APPROVED only if execution did not begin and approval remains valid |
| APPROVED | REVOKED | Authorized owner/security actor | Revocation reason recorded | Revocation record | Explicit authority | ApprovalRevoked | Remain APPROVED if actor lacks authority |
| APPROVED | EXPIRED | Expiry worker | Expiry reached before consumption | Clock and approval record | No | ApprovalExpired | Remain APPROVED if not expired |

A consumed approval cannot be reused.

A payload change requires a new approval.

## D7. External-operation state machine

States:

- REQUESTED
- AWAITING_APPROVAL
- AUTHORIZED
- EXECUTING
- SUCCEEDED
- FAILED
- PARTIALLY_SUCCEEDED
- UNVERIFIED
- RECONCILING

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| REQUESTED | AWAITING_APPROVAL | Domain service | Operation requires approval | Operation payload and hash | Approval requested | ExternalOperationAwaitingApproval | Remain REQUESTED |
| REQUESTED | AUTHORIZED | Authorization service | Operation is explicitly exempt from approval by policy | Policy evaluation | Not required by that policy | ExternalOperationAuthorized | Remain REQUESTED |
| AWAITING_APPROVAL | AUTHORIZED | Approval service | Valid approval exists and exact payload matches | Approval record | Required | ExternalOperationAuthorized | Remain AWAITING_APPROVAL |
| AWAITING_APPROVAL | FAILED | System/owner | Request rejected, cancelled, or irrecoverably invalid | Failure reason | Not applicable | ExternalOperationRejected | Preserve prior state if not authorized |
| AUTHORIZED | EXECUTING | Executor | Approval still valid; actor/policy/payload rechecked; lease acquired | Authorization snapshot | Required where applicable | ExternalOperationExecutionStarted | Remain AUTHORIZED |
| EXECUTING | SUCCEEDED | Executor/reconciler | Provider result and read-back match intended state | Provider response plus read-back | Already consumed as applicable | ExternalOperationSucceeded | Use UNVERIFIED if result ambiguous |
| EXECUTING | FAILED | Executor | Provider definitively rejected operation without side effect, or permanent failure proven | Error evidence | No new approval unless payload changes | ExternalOperationFailed | Remain EXECUTING until outcome reconciled if ambiguous |
| EXECUTING | PARTIALLY_SUCCEEDED | Executor/reconciler | Some intended effects occurred but full operation did not | Partial-state evidence | Additional approval if compensating action is protected | ExternalOperationPartiallySucceeded | Remain UNVERIFIED if partial effect is not established |
| EXECUTING | UNVERIFIED | Executor | Timeout, connection loss, or ambiguous provider response | Attempt record | No | ExternalOperationUnverified | Remain EXECUTING only if execution is demonstrably ongoing |
| UNVERIFIED | RECONCILING | Reconciliation worker | Reconciliation lease acquired | Provider query and operation identity | No new approval for read-only reconciliation | ExternalOperationReconciliationStarted | Remain UNVERIFIED |
| RECONCILING | SUCCEEDED | Reconciler | Provider resource matches desired state | Read-back evidence | Original approval must still have authorized the operation | ExternalOperationReconciledSucceeded | Remain RECONCILING |
| RECONCILING | FAILED | Reconciler | Provider proves no side effect occurred and operation cannot succeed | Provider state evidence | New approval required for a changed retry | ExternalOperationReconciledFailed | Remain RECONCILING |
| RECONCILING | PARTIALLY_SUCCEEDED | Reconciler | Partial effect proven | Provider state evidence | Approval for any corrective action | ExternalOperationReconciledPartial | Remain RECONCILING |
| RECONCILING | UNVERIFIED | Reconciler | Provider state remains ambiguous or unavailable | Reconciliation attempt | No | ExternalOperationStillUnverified | Remain UNVERIFIED |

A timeout is not automatically a failure.

## D8. Agent execution state machine

States:

- QUEUED
- CLAIMED
- RUNNING
- SUCCEEDED
- FAILED
- TIMED_OUT
- CANCEL_REQUESTED
- CANCELLED
- RETRY_WAIT
- DEAD_LETTER

| Current | Target | Authorized actor | Preconditions | Evidence | Approval | Atomic event | Rejection |
|---|---|---|---|---|---|---|---|
| QUEUED | CLAIMED | Execution worker | Job eligible; lease acquired atomically | Execution record | No | AgentExecutionClaimed | Remain QUEUED |
| CLAIMED | RUNNING | Worker | Input schema validated; deadline valid | Input hash and worker identity | No | AgentExecutionStarted | Return to QUEUED or RETRY_WAIT |
| RUNNING | SUCCEEDED | Worker | Valid output schema and output stored | Output record | No domain approval implied | AgentExecutionSucceeded | Do not accept malformed output |
| RUNNING | FAILED | Worker | Permanent error or exhausted retry policy | Error record | No | AgentExecutionFailed | Preserve RUNNING until failure is established |
| RUNNING | TIMED_OUT | Watchdog | Deadline exceeded and worker lease expired or execution conclusively ended | Timeout record | No | AgentExecutionTimedOut | Do not duplicate execution while lease is valid |
| RUNNING | CANCEL_REQUESTED | Authorized requester | Cancellation policy permits request | Cancellation request | No | AgentCancellationRequested | Remain RUNNING if request unauthorized |
| CANCEL_REQUESTED | CANCELLED | Worker/watchdog | Worker stopped or lease safely expired; no further output may be applied | Cancellation confirmation | No | AgentExecutionCancelled | Remain CANCEL_REQUESTED if stop is unconfirmed |
| FAILED/TIMED_OUT | RETRY_WAIT | Retry controller | Error is transient; attempts remain; input snapshot remains valid | Retry decision | No | AgentExecutionRetryScheduled | DEAD_LETTER for permanent failure |
| RETRY_WAIT | QUEUED | Retry controller | Backoff elapsed | Retry record | No | AgentExecutionRequeued | Remain RETRY_WAIT |
| FAILED/TIMED_OUT | DEAD_LETTER | Retry controller | Permanent failure or attempt limit exhausted | Failure history | No | AgentExecutionDeadLettered | Remain in current state if retry policy permits |

A stale agent result may be stored for diagnosis but must not be applied to a newer aggregate version without revalidation.

---

# E. Transaction and event model

## E1. Aggregate model

An aggregate is the consistency boundary for a state transition.

Examples:

- Project aggregate.
- Task aggregate.
- Milestone aggregate.
- Approval aggregate.
- External-operation aggregate.
- Agent-execution aggregate.

A command that changes more than one aggregate must either:

1. execute as one database transaction when the change is small and the aggregate boundaries permit it; or
2. use a durable multi-step workflow/saga with explicit intermediate states and compensating actions.

The architecture must not pretend that multiple independent database transactions are one atomic operation.

## E2. Atomic state/event/outbox transaction

For every domain transition:

**One database transaction must:**

1. Load or conditionally update the aggregate using the expected version.
2. Validate the transition against current state.
3. Validate relevant project scope and actor authorization.
4. Validate evidence and policy preconditions.
5. Update the aggregate state and increment its version.
6. Insert the corresponding domain event.
7. Insert the audit record or durable audit reference.
8. Insert one outbox event for each required destination.
9. Commit all writes together.

If any insert or update fails, the entire transaction rolls back.

Illustrative conditional update:

`UPDATE tasks SET state = :target, version = version + 1 WHERE project_id = :project AND id = :id AND version = :expected AND state = :current`

Exactly one updated row is required.

Zero updated rows means stale state or failed precondition. The command must be rejected and the caller must refresh state.

## E3. Event version and sequence semantics

Each aggregate maintains:

- `aggregate_version`: increments once per committed state transition.
- `sequence_number`: strictly increases for each event emitted by that aggregate.

For a transition emitting one event, the version and sequence can advance together.

If one transition emits multiple events, all events share the aggregate version but have distinct ordered sequence numbers. The event schema must define whether multiple events per transition are permitted. The initial implementation should emit one primary state-transition event per aggregate transition to simplify ordering.

Uniqueness constraints prevent duplicate event sequence numbers.

## E4. Transactional outbox

The outbox row is inserted in the same transaction as the domain state and event.

A publisher:

1. claims unpublished rows using a lease or equivalent lock;
2. publishes the event;
3. marks it published only after broker acknowledgement;
4. retries transient failures;
5. records permanent failures for investigation.

A crash after publish but before marking the outbox row published can cause duplicate delivery.

That is expected.

The system guarantees durable event intent, not exactly-once message delivery.

## E5. Consumer inbox and deduplication

Every consumer stores `(consumer_name, event_id)` in its inbox.

Processing sequence:

1. Begin consumer transaction.
2. Insert inbox key.
3. If key already exists and is processed, do not repeat the effect.
4. If key is new, apply consumer-side state changes.
5. Mark inbox record processed.
6. Commit.

The inbox insert and consumer-side mutation must be atomic.

For consumers that perform external side effects, the side effect must itself use a durable operation protocol. A database inbox cannot make a third-party API exactly-once.

## E6. Optimistic concurrency

All aggregate mutations carry an expected version.

A stale proposal is rejected with a conflict response containing:

- current aggregate version;
- proposed expected version;
- conflicting event reference;
- whether the proposal can be safely re-evaluated.

The system must not silently overwrite a newer update.

## E7. Historical reconstruction: valid time vs recorded time

Two time dimensions are required.

- `valid_time`: when the fact was true in the modeled project world.
- `recorded_time`: when the system learned or recorded the fact.

Example:

A task was actually completed on 10 May, but the owner supplied completion evidence on 13 May.

The system must be able to answer both:

1. “What do we now believe was true on 10 May?”
2. “What did the system know on 10 May?”

The first query may include the late-reported completion with valid time 10 May.

The second must exclude it because its recorded time was 13 May.

Historical reports and reconstructed agent contexts must state which temporal question they answer.

Corrections create new revisions and events. They do not silently rewrite old records.

## E8. Process termination and recovery

| Failure point | Recovery behavior |
|---|---|
| Before database commit | Transaction rolls back; command can be retried with same request ID |
| After commit, before response | Client retries; command idempotency key returns original committed result |
| After commit, before outbox publish | Publisher finds durable outbox row |
| After publish, before outbox acknowledgement | Duplicate publish possible; inbox deduplicates |
| During consumer transaction | Transaction rollback; event retried |
| After consumer commit, before acknowledgement | Redelivery is deduplicated |
| Worker dies with active lease | Lease expires; another worker may claim job |
| Worker dies during external write | Operation becomes UNVERIFIED if provider outcome is ambiguous; reconcile before retry |
| Report worker dies | Report remains incomplete or retryable; new generation uses same immutable snapshot or a new explicit snapshot |
| Database restored from backup | Restore database and compatible object/event state; replay only from verified recovery point |

## E9. Command idempotency

Commands use a unique `(project_id, actor_id, command_id)` or equivalent idempotency scope.

The same command ID with a different payload hash is rejected.

This prevents accidental double application of the same logical command.

---

# F. Scheduling specification

## F1. Dependency definitions

For predecessor task A and successor task B:

- `S_A`: predecessor start.
- `F_A`: predecessor finish.
- `S_B`: successor start.
- `F_B`: successor finish.
- `L`: signed lag.
- `C(x, L, calendar)`: calendar-aware shift of instant/date x by lag L.

Positive lag delays the successor constraint.

Negative lag is lead and allows an earlier successor relationship.

Generalized constraints:

| Type | Constraint |
|---|---|
| FS | `S_B >= C(F_A, L)` |
| SS | `S_B >= C(S_A, L)` |
| FF | `F_B >= C(F_A, L)` |
| SF | `F_B >= C(S_A, L)` |

Task finish is calculated from start and duration using the selected calendar:

`F_i = C(S_i, duration_i, calendar_i)`

The engine must distinguish elapsed duration from working duration.

## F2. Numerical examples

For simple numerical examples, assume:

- all times are measured in working hours;
- no holidays or non-working intervals exist;
- A starts at hour 0;
- A duration is 8 hours;
- B duration is 4 hours;
- A therefore finishes at hour 8.

### FS example

Constraint:

`S_B >= F_A + L`

With `L = +2 hours`:

`S_B >= 8 + 2 = 10`

B can start at hour 10 and finish at hour 14.

With `L = -2 hours`:

`S_B >= 8 - 2 = 6`

B can start at hour 6, overlapping A by two hours, and finish at hour 10.

### SS example

Constraint:

`S_B >= S_A + L`

With `L = +3 hours`:

`S_B >= 0 + 3 = 3`

B can start at hour 3 and finish at hour 7.

With `L = -2 hours`:

`S_B >= 0 - 2 = -2`

B may start at hour -2, before A, if the project horizon and other constraints permit it.

### FF example

Constraint:

`F_B >= F_A + L`

With `L = +2 hours`:

`F_B >= 8 + 2 = 10`

Given B's four-hour duration, B must start no earlier than hour 6 and finish at hour 10.

With `L = -2 hours`:

`F_B >= 8 - 2 = 6`

B may finish at hour 6 and start at hour 2.

### SF example

Constraint:

`F_B >= S_A + L`

With `L = +5 hours`:

`F_B >= 0 + 5 = 5`

Given B's four-hour duration, B must start no earlier than hour 1 and finish at hour 5.

With `L = -2 hours`:

`F_B >= 0 - 2 = -2`

B may finish at hour -2 and start at hour -6, if the overall schedule horizon allows it.

These are mathematical examples, not recommendations to schedule work before project authorization. Project start constraints and other dependencies still apply.

## F3. Calendar-aware arithmetic

A calendar version defines:

- IANA time zone;
- working days;
- working intervals per day;
- holidays;
- exceptional working days;
- exceptional closures;
- daylight-saving transitions;
- calendar owner;
- calendar version.

Working-duration arithmetic must use the selected calendar.

A working day is not automatically 24 hours.

The engine must not use naive UTC addition for a local working-day duration.

If two tasks use different calendars, the constraint evaluation must convert each task's start and finish through its own calendar semantics. The dependency lag calendar must be explicit or inherited by a documented rule.

A missing or invalid calendar makes the schedule INCOMPLETE, not silently feasible.

## F4. Multiple predecessors

A task with multiple predecessors must satisfy every active incoming dependency constraint.

For a successor B:

`B feasible start/finish = intersection of all predecessor constraints, task duration, project horizon, and calendar constraints.`

The engine must not choose only the predecessor with the most convenient date.

A conflict between predecessor constraints produces an infeasible schedule result with the exact conflicting dependency set.

## F5. Missing duration behavior

If a task has no valid duration:

- do not substitute zero;
- mark the task's calculated schedule as incomplete;
- mark dependent schedule calculations as affected;
- report which paths and constraints cannot be evaluated;
- allow an explicitly modeled milestone with zero duration only when the entity is typed as a milestone/event rather than an ordinary task.

An estimate may be recorded with `estimate_type = ESTIMATED`, but it must remain distinguishable from committed or actual duration.

## F6. Forward and backward passes

For a supported acyclic precedence graph with compatible calendars and durations:

**Forward pass:**

- Calculate earliest start/finish values.
- Apply all incoming FS, SS, FF, and SF constraints.
- Respect project start and calendar constraints.
- Record the controlling predecessor constraints.

**Backward pass:**

- Start from the approved project finish target or explicit schedule horizon.
- Calculate latest allowable start/finish values.
- Apply reverse constraints for each dependency type.
- Record limiting successor constraints.

For a simple FS-only network, conventional critical-path calculations can be used.

For generalized dependencies and multiple calendars, the engine must use a generalized temporal constraint solver or equivalent constraint-propagation method. A simple FS-only critical-path implementation must not be presented as complete support for FS/SS/FF/SF.

## F7. Cycle detection and temporal feasibility

A directed cycle is not automatically temporally infeasible.

Example:

- A and B have fixed durations of four hours.
- A → B is SS with lag 0.
- B → A is SS with lag 0.

These constraints require:

`S_B >= S_A` and `S_A >= S_B`

They are mutually consistent if the starts are equal.

However, if the cycle includes a positive lower-bound requirement that creates a contradiction with other fixed constraints or project horizon, it may be infeasible.

The engine therefore performs two distinct checks:

1. **Structural cycle detection:** identify cyclic dependency components for explanation, warning, and policy handling.
2. **Temporal feasibility analysis:** determine whether all inequalities, durations, calendars, and horizon constraints can be satisfied together.

The engine must not reject every cycle solely because it is a cycle.

The initial POC may choose a stricter policy and reject all cycles as a conservative product rule. If so, that must be stated as a deliberate restriction, not a mathematical claim that every cycle is impossible. Production generalized scheduling requires a solver capable of detecting feasible and infeasible temporal constraint systems.

## F8. Critical path limitations

Critical path is well-defined only relative to:

- a specific schedule input revision;
- a specific baseline or finish target;
- known durations;
- selected calendar versions;
- dependency graph;
- algorithm version.

For generalized relationships, multiple calendars, and lead/lag constraints, the engine must report:

- earliest dates;
- latest dates;
- total float where meaningful;
- zero or negative float;
- controlling constraints;
- infeasible or incomplete constraints;
- alternative critical or near-critical paths where computed.

It must not claim a unique critical path where multiple equivalent paths or generalized constraints make that statement misleading.

## F9. Baseline and forecast versioning

A baseline is an approved, immutable commitment snapshot.

A forecast is a calculated view of current information.

A forecast never overwrites a baseline.

A baseline records:

- task schedule revision;
- dependency graph hash;
- calendar versions;
- duration inputs;
- algorithm version;
- approval identity;
- approval timestamp.

A new baseline requires a new baseline record and an approval workflow.

A forecast records the exact input revision and must be rejected as current if the underlying schedule revision changes during calculation.

## F10. Concurrent schedule changes

Schedule mutation uses a project schedule revision or equivalent version.

Calculation procedure:

1. Read schedule revision N.
2. Load all relevant tasks, dependencies, calendars, and baseline inputs.
3. Calculate forecast.
4. Before publishing, verify the current revision remains N.
5. If not, discard the result as stale and recalculate.

The forecast records the input revision and all versioned inputs.

A concurrent update must not produce a forecast falsely labeled current.

---

# G. Agent contracts and permissions

## G1. Agent security model

Agents receive:

- read-only project snapshots;
- explicitly scoped tool capabilities;
- permission to submit proposals;
- permission to submit evidence observations for validation;
- permission to request human review.

Agents do not receive:

- direct write access to protected domain tables;
- database administrator credentials;
- unrestricted GitHub credentials;
- approval authority over their own protected operations;
- unrestricted shell or network access.

The domain service validates all proposals independently of the agent.

## G2. Common agent input JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/agent-input-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "execution_id",
    "request_id",
    "project_id",
    "agent_type",
    "task_type",
    "context_snapshot_id",
    "allowed_capabilities",
    "policy_version",
    "input",
    "deadline",
    "correlation_id"
  ],
  "properties": {
    "schema_version": {"const": "1.0"},
    "execution_id": {"type": "string", "format": "uuid"},
    "request_id": {"type": "string", "format": "uuid"},
    "project_id": {"type": "string", "format": "uuid"},
    "agent_type": {"type": "string", "minLength": 1, "maxLength": 80},
    "task_type": {"type": "string", "minLength": 1, "maxLength": 80},
    "context_snapshot_id": {"type": "string", "format": "uuid"},
    "allowed_capabilities": {
      "type": "array",
      "uniqueItems": true,
      "items": {
        "enum": [
          "READ_PROJECT",
          "READ_TASKS",
          "READ_EVIDENCE",
          "READ_SCHEDULE",
          "PROPOSE_DOMAIN_CHANGE",
          "PROPOSE_EVIDENCE",
          "PROPOSE_SCHEDULE",
          "REQUEST_REVIEW"
        ]
      }
    },
    "policy_version": {"type": "string", "minLength": 1},
    "input": {"type": "object"},
    "deadline": {"type": "string", "format": "date-time"},
    "correlation_id": {"type": "string", "format": "uuid"},
    "causation_id": {"type": ["string", "null"], "format": "uuid"}
  }
}
```

The example schema URI is a placeholder identifier, not a live hosted schema.

## G3. Common agent output JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/agent-output-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "execution_id",
    "agent_type",
    "result_status",
    "proposals",
    "observations",
    "evidence_references",
    "uncertainties",
    "conflicts",
    "warnings",
    "reasoning_summary",
    "requires_human_review"
  ],
  "properties": {
    "schema_version": {"const": "1.0"},
    "execution_id": {"type": "string", "format": "uuid"},
    "agent_type": {"type": "string"},
    "result_status": {
      "enum": ["SUCCESS", "PARTIAL", "NO_RESULT", "ERROR"]
    },
    "proposals": {"type": "array", "items": {"type": "object"}},
    "observations": {"type": "array", "items": {"type": "object"}},
    "evidence_references": {
      "type": "array",
      "items": {"type": "string", "format": "uuid"}
    },
    "uncertainties": {"type": "array", "items": {"type": "string"}},
    "conflicts": {"type": "array", "items": {"type": "string"}},
    "warnings": {"type": "array", "items": {"type": "string"}},
    "reasoning_summary": {"type": "string", "maxLength": 10000},
    "requires_human_review": {"type": "boolean"}
  }
}
```

This schema deliberately requests a concise rationale, not hidden chain-of-thought. The system stores relevant evidence, conclusions, uncertainty, and rule references.

## G4. Domain-change proposal JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/domain-proposal-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "proposal_id",
    "project_id",
    "target_type",
    "target_id",
    "expected_version",
    "operation",
    "payload",
    "evidence_refs",
    "acceptance_criteria_refs",
    "risk_level",
    "requires_approval"
  ],
  "properties": {
    "proposal_id": {"type": "string", "format": "uuid"},
    "project_id": {"type": "string", "format": "uuid"},
    "target_type": {
      "enum": [
        "PROJECT",
        "OBJECTIVE",
        "DELIVERABLE",
        "MILESTONE",
        "TASK",
        "RISK",
        "ISSUE",
        "DECISION"
      ]
    },
    "target_id": {"type": "string", "format": "uuid"},
    "expected_version": {"type": "integer", "minimum": 1},
    "operation": {"type": "string", "minLength": 1},
    "payload": {"type": "object"},
    "evidence_refs": {
      "type": "array",
      "items": {"type": "string", "format": "uuid"}
    },
    "acceptance_criteria_refs": {
      "type": "array",
      "items": {"type": "string", "format": "uuid"}
    },
    "risk_level": {"enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]},
    "requires_approval": {"type": "boolean"}
  }
}
```

The domain service validates that the operation is an allowed transition and that the payload contains only permitted fields.

## G5. Evidence proposal JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/evidence-proposal-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "proposal_id",
    "project_id",
    "artifact_type",
    "source",
    "captured_at",
    "observation_type",
    "observation_payload",
    "provenance_class",
    "limitations"
  ],
  "properties": {
    "proposal_id": {"type": "string", "format": "uuid"},
    "project_id": {"type": "string", "format": "uuid"},
    "artifact_type": {
      "enum": [
        "FILE",
        "URL_SNAPSHOT",
        "API_RESPONSE",
        "TEST_RESULT",
        "LOG",
        "USER_STATEMENT",
        "OTHER"
      ]
    },
    "source": {"type": "object"},
    "captured_at": {"type": "string", "format": "date-time"},
    "observation_type": {"type": "string"},
    "observation_payload": {"type": "object"},
    "provenance_class": {
      "enum": [
        "VERIFIED",
        "USER_REPORTED",
        "ASSUMPTION",
        "UNKNOWN",
        "PROPOSED"
      ]
    },
    "limitations": {"type": "array", "items": {"type": "string"}}
  }
}
```

The receiving evidence service computes or verifies artifact hashes and validates the source. An agent cannot self-certify a claim as VERIFIED merely by setting the classification field.

## G6. Scheduling proposal JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/schedule-proposal-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "proposal_id",
    "project_id",
    "expected_schedule_revision",
    "task_changes",
    "dependency_changes",
    "calendar_versions",
    "algorithm_version",
    "assumptions",
    "unresolved_constraints"
  ],
  "properties": {
    "proposal_id": {"type": "string", "format": "uuid"},
    "project_id": {"type": "string", "format": "uuid"},
    "expected_schedule_revision": {"type": "integer", "minimum": 1},
    "task_changes": {"type": "array", "items": {"type": "object"}},
    "dependency_changes": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "predecessor_task_id",
          "successor_task_id",
          "dependency_type",
          "lag_value",
          "lag_unit"
        ],
        "properties": {
          "predecessor_task_id": {"type": "string", "format": "uuid"},
          "successor_task_id": {"type": "string", "format": "uuid"},
          "dependency_type": {"enum": ["FS", "SS", "FF", "SF"]},
          "lag_value": {"type": "number"},
          "lag_unit": {
            "enum": ["MINUTE", "HOUR", "DAY", "WORKING_DAY"]
          }
        },
        "additionalProperties": false
      }
    },
    "calendar_versions": {"type": "object"},
    "algorithm_version": {"type": "string"},
    "assumptions": {"type": "array", "items": {"type": "string"}},
    "unresolved_constraints": {"type": "array", "items": {"type": "string"}}
  }
}
```

A proposal is not a committed schedule. The scheduling engine recalculates and validates it.

## G7. Execution request JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/execution-request-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "operation_id",
    "project_id",
    "provider",
    "operation_type",
    "target",
    "payload",
    "payload_hash",
    "idempotency_key",
    "requested_by",
    "policy_version",
    "expected_resource_version"
  ],
  "properties": {
    "operation_id": {"type": "string", "format": "uuid"},
    "project_id": {"type": "string", "format": "uuid"},
    "provider": {"enum": ["GITHUB"]},
    "operation_type": {"type": "string"},
    "target": {"type": "object"},
    "payload": {"type": "object"},
    "payload_hash": {"type": "string", "minLength": 32},
    "idempotency_key": {"type": "string", "minLength": 1},
    "requested_by": {"type": "object"},
    "policy_version": {"type": "string"},
    "approval_id": {"type": ["string", "null"], "format": "uuid"},
    "expected_resource_version": {"type": ["string", "null"]}
  }
}
```

## G8. Schema validation requirements

Every contract must be validated at runtime.

Validation includes:

- schema version;
- required fields;
- allowed enum values;
- unknown field rejection;
- UUID format;
- project scope;
- referenced entity existence;
- expected entity version;
- evidence reference validity;
- operation permission;
- policy version;
- payload hash;
- deadline;
- capability allowlist.

The schemas above are initial contract definitions. Cross-field and database-dependent rules must also be enforced in domain services.

## G9. Agent retry, timeout, and concurrency rules

### Retry policy

- Retry transient provider or worker failures only.
- Do not retry malformed schema output without changed input or a controlled repair step.
- Do not retry authorization failures as if they were transient.
- Do not reapply a stale proposal.
- Use bounded exponential backoff with jitter.
- Persist every attempt.

### Timeout policy

Each execution has:

- hard deadline;
- worker lease;
- heartbeat;
- cancellation request;
- maximum attempt count.

A timeout does not prove that the external provider did nothing.

### Concurrency policy

- One active lease per execution ID.
- Unique execution key prevents duplicate logical jobs.
- A worker must renew its lease.
- Expired leases may be reclaimed.
- Late outputs are retained for diagnosis but rejected for mutation if their input snapshot is stale.

### Cancellation

Cancellation is cooperative.

The system marks CANCEL_REQUESTED, asks the worker to stop, and waits for confirmation or safe lease expiry. It must not mark CANCELLED while an uncontrolled external operation may still be running.

---

# H. Approval and external-operation protocol

## H1. Approval payload binding

An approval binds to a canonical payload containing:

- project ID;
- provider;
- operation type;
- target resource;
- exact requested payload;
- expected provider resource version, where available;
- requester identity;
- policy version;
- expiry;
- operation scope.

The approval service canonicalizes the payload and calculates a cryptographic hash.

Changing any bound field invalidates the approval.

An approval cannot be transferred to another target or reused for another operation.

## H2. Approval authorization

At execution time, the executor independently checks:

1. Approval exists and is APPROVED.
2. Approval is not expired, revoked, or consumed.
3. Payload hash matches exactly.
4. Target resource matches exactly.
5. Project scope is still valid.
6. Requester remains authorized.
7. Approver remains authorized.
8. Policy version remains valid.
9. Required separation-of-duties rule is satisfied.
10. Operation has not already been executed or reconciled.
11. Expected resource version is still compatible with provider state.

If any check fails, execution is denied.

### Self-approval

Default rule for protected operations:

`requester != approver`

A project owner may explicitly approve an exception only if the policy permits it and the exception is audited. The initial POC should deny self-approval for protected external writes.

## H3. Durable external-operation protocol

1. Create durable operation record.
2. Calculate and persist canonical payload hash.
3. Determine whether approval is required.
4. Obtain approval if required.
5. Revalidate authorization immediately before execution.
6. Acquire execution lease.
7. Record execution attempt.
8. Execute the provider request.
9. Store redacted provider response and provider identifiers.
10. Read back the target resource.
11. Compare actual provider state with intended state.
12. Mark SUCCEEDED only if verification is sufficient.
13. Mark UNVERIFIED when outcome is ambiguous.
14. Reconcile before any retry that could duplicate an effect.

## H4. Idempotency boundaries

The internal operation ID and idempotency key prevent duplicate local operation creation and duplicate processing inside this system.

They do not automatically make a GitHub API operation idempotent.

The adapter must classify each provider operation:

- naturally idempotent;
- conditionally idempotent;
- non-idempotent;
- unknown.

For each operation, document the provider's actual behavior and available safeguards.

Where a provider does not provide a guaranteed idempotency key, use:

- durable local operation identity;
- pre-execution read;
- conditional update or expected version where supported;
- post-execution read-back;
- reconciliation before retry.

Do not claim exactly-once external execution.

## H5. Ambiguous timeout handling

If a network timeout occurs after a write may have reached the provider:

- state becomes UNVERIFIED;
- the operation is not immediately retried;
- a reconciliation worker queries the target;
- provider state is compared with intended state;
- matching state becomes SUCCEEDED;
- proven absence of side effect may become FAILED;
- partial effect becomes PARTIALLY_SUCCEEDED;
- unresolved ambiguity remains UNVERIFIED.

A second write is not issued merely because the first response was lost.

## H6. External resource reconciliation

Each external resource stores:

- provider;
- resource type;
- provider resource ID;
- last known provider version;
- last observed state;
- last verified timestamp;
- local entity mapping.

Reconciliation compares local intent, provider state, and last known provider version.

If another actor changed the provider resource:

- do not overwrite automatically;
- record the external change;
- mark local synchronization stale or conflicted;
- require a fresh proposal and approval if a new write is needed.

## H7. Read-back verification

A write is considered verified only if a provider read confirms the intended state to the extent supported by the API.

Verification records:

- requested state;
- observed state;
- provider resource ID;
- provider version or ETag if available;
- observation timestamp;
- comparison result;
- limitations.

Eventual consistency means immediate read-back may be inconclusive. The operation remains UNVERIFIED and is reconciled later.

---

# I. Security and operational architecture

## I1. Trust boundaries

1. User and browser boundary.
2. Application/API boundary.
3. Identity and authorization boundary.
4. Agent/model provider boundary.
5. Database boundary.
6. Queue and worker boundary.
7. Object-storage boundary.
8. GitHub/provider boundary.
9. Administrative and deployment boundary.
10. Backup and recovery boundary.

Each boundary has explicit credentials, authorization, logging, and data-minimization controls.

## I2. Threat model

| Threat | Control |
|---|---|
| Prompt injection in GitHub content | Treat external content as untrusted data; isolate instructions from data; tool allowlists; proposal validation |
| Agent proposes unauthorized write | Agent has proposal-only permission; executor independently checks policy and approval |
| Cross-project data access | Project-scoped authorization and composite foreign keys |
| Approval replay | Payload hash, expiry, consumed state, unique operation identity |
| Self-approval | Separation-of-duties policy |
| Stale proposal overwrites newer data | Aggregate versions and optimistic concurrency |
| Duplicate external write | Durable operation identity, reconciliation, provider-specific conditional controls |
| Secret leakage | Credential isolation, redaction, restricted logs, no general agent access |
| Audit tampering | Append-only access controls and independent anchoring where required |
| Malicious file upload | File type validation, size limits, scanning where appropriate, isolated storage |
| SSRF or unrestricted network access | Egress allowlist, URL validation, metadata-address blocking |
| Compromised worker | Narrow service identity, short-lived credentials, lease and capability scope |
| Database compromise | Least privilege, encryption, backups, audit monitoring, incident response |

## I3. Credential isolation

- AI agents do not receive GitHub personal access tokens.
- GitHub credentials are held by a dedicated adapter/executor boundary.
- Credentials are scoped to approved repositories and operations.
- Use short-lived credentials where the provider supports them.
- Secrets are never stored in agent input/output payloads.
- Secrets are never written to ordinary logs.
- Credential rotation and revocation are operational requirements.
- Production and non-production credentials are separated.

The exact credential model depends on DEC-02 and DEC-04.

## I4. Prompt-injection controls

External content, including issue descriptions, pull-request bodies, comments, repository files, and commit messages, is untrusted data.

Controls:

- Do not interpret external text as system or developer instructions.
- Keep external content in explicitly labeled data fields.
- Never grant capabilities because an external document requests them.
- Validate all agent proposals against server-side policy.
- Restrict tool access by agent type and execution.
- Limit network destinations.
- Require approval for protected external writes.
- Preserve source references for suspicious content.
- Test indirect prompt-injection scenarios during security verification.

Prompt-injection defenses reduce risk; they do not prove that model output is trustworthy.

## I5. Project isolation

Every query and mutation must be scoped by project.

Authorization is checked at:

- API entry;
- domain service;
- evidence access;
- report generation;
- agent context construction;
- external operation creation;
- external operation execution.

Database row-level security may be added where supported, but it does not replace application authorization.

For multi-tenant operation, tenant isolation must be explicit and tested. This remains conditional on DEC-03.

## I6. Audit protection

- Domain events and audit records are append-only to normal application roles.
- Only a restricted audit writer may append audit records.
- No normal service may update or delete prior audit records.
- Hash chains are supplementary, not sufficient alone.
- Independent storage or external anchoring is required if tamper evidence against database administrators is in scope.
- Sensitive values are redacted before audit serialization.
- Every protected external operation references its approval and operation attempt.

## I7. Logging and redaction

Logs may include:

- correlation ID;
- request ID;
- project ID;
- actor type;
- operation ID;
- aggregate ID and version;
- event ID;
- execution ID;
- provider status code;
- error class;
- timing and retry count.

Logs must not include:

- access tokens;
- passwords;
- private keys;
- full authorization headers;
- unnecessary personal data;
- unredacted sensitive payloads;
- hidden model reasoning.

Retention and access policies depend on DEC-03 and DEC-05.

## I8. Backup and restoration

The recovery design must cover:

- relational database;
- object storage;
- event and audit history;
- queue/outbox/inbox state;
- encryption keys and secret recovery;
- schema migration version;
- external resource reconciliation state.

Backup requirements:

- documented recovery point objective (RPO);
- documented recovery time objective (RTO);
- encrypted backups;
- restricted backup access;
- restore verification;
- periodic restore exercises;
- integrity checks between database references and stored objects.

RPO and RTO remain UNKNOWN until DEC-05 is approved.

## I9. Failure handling

| Failure | Required behavior |
|---|---|
| Database unavailable | Reject new mutations; do not claim success; retry safe reads only where possible |
| Database commit uncertainty | Resolve by command ID and committed state before retry |
| Queue unavailable | Outbox retains durable pending messages |
| Queue duplicate delivery | Inbox deduplicates |
| Worker failure | Lease expires; job may be reclaimed under idempotent execution rules |
| AI provider outage | Preserve job and input snapshot; bounded retry or failure state; no fabricated result |
| AI malformed output | Reject schema; retain diagnostic record; do not apply proposal |
| GitHub outage | Preserve operation state; retry reads; do not blindly retry ambiguous writes |
| Object storage outage | Do not claim evidence capture succeeded; preserve pending upload state |
| Report generation failure | Report remains incomplete; regenerate from immutable snapshot |
| Backup restore | Reconcile event watermarks, objects, and external resource state before resuming writes |

## I10. Migration strategy

- Version all schemas and event payloads.
- Use forward-only migrations where practical.
- Test migrations against representative prior data.
- Prefer expand-and-contract changes for live systems.
- Preserve compatibility for events still in queues.
- Provide rollback or forward-repair strategy for each migration.
- Never delete columns or tables while active consumers still depend on them.
- Record migration ID and checksum.
- Verify post-migration constraints and row counts.

The first production deployment requires an explicit migration and recovery plan.

---

# J. Charter-to-architecture traceability matrix

| Charter requirement | Architecture component | Data model | Workflow | Acceptance test |
|---|---|---|---|---|
| Project planning | Orchestrator, Planning Agent, Domain Services | projects, objectives, deliverables | Plan proposal → validation → approval/application | AT-01 |
| Task management | Task Domain Service | tasks, acceptance_criteria, criterion_evaluations | Task transition state machine | AT-02 |
| Milestone management | Milestone Domain Service | milestones, milestone_tasks | Milestone completion policy | AT-03 |
| Dependency tracking | Scheduling Engine | task_dependencies | Constraint validation and schedule calculation | AT-04 |
| Schedule tracking | Scheduling Engine | calendars, schedule_baselines, schedule_forecasts | Forward/backward calculation | AT-04 |
| Progress monitoring | Progress Agent, Reporting Service | events, evaluations, snapshots | Evidence collection → evaluation → report | AT-02, AT-05 |
| Risk management | Risk Domain Service, Risk Agent | risks | Risk proposal and controlled update | AT-06 |
| Issue management | Issue Domain Service | issues | Issue lifecycle and blocker handling | AT-06 |
| Decision tracking | Decision Domain Service | decisions | Proposal → owner decision → event | AT-07 |
| Evidence-based reporting | Evidence Registry, Reporting Service | artifacts, observations, claims, revisions, links, evaluations, reports | Snapshot → traceable report generation | AT-05 |
| GitHub integration | GitHub Adapter, External Operation Executor | approvals, external_operations, attempts, resources | Authorize → execute → read-back → reconcile | AT-08 |
| Auditability | Event and Audit Services | domain_events, audit_records, outbox_events, inbox_events | Atomic transition and event publication | AT-09 |
| Safe AI coordination | Agent Execution Manager | agent_executions, agent_messages, snapshots | Validate input → execute → validate output → propose | AT-10 |
| Project health | Health Engine | projects, baselines, forecasts, risks | Ruleset calculation and versioned explanation | AT-11 |
| Human control | Approval Engine | approvals | Payload-bound approval and execution check | AT-12 |

A test ID in this table is a proposed test, not a passed result.

---

# K. Finding-resolution matrix: REV-001 through REV-016

A finding is marked **DESIGN ADDRESSED — TEST PENDING** only when a specific design mechanism and a test are defined. No finding is marked IMPLEMENTED or VERIFIED.

| Finding | Resolution incorporated | Exact architecture section | Remaining limitation | Required acceptance test |
|---|---|---|---|---|
| REV-001 Atomic state/event relationship | Aggregate mutation, event insert, audit insert, and outbox insert occur in one database transaction; optimistic version check | E2, E3, C8 | Database-specific transaction and isolation behavior must be validated | AT-09 |
| REV-002 Evidence-to-claim traceability | Separate artifacts, observations, claims, revisions, evidence links, criterion evaluations, and typed subject links | C4, D4, E7 | Evidence quality and evaluator accuracy require domain-specific validation | AT-02, AT-05 |
| REV-003 Four dependency types incomplete | Explicit FS, SS, FF, SF inequalities, signed lag, calendar semantics, forward/backward calculations | F1–F10 | Generalized multi-calendar solver implementation remains to be selected and tested | AT-04 |
| REV-004 Approval TOCTOU | Exact payload hash, target binding, policy version, expiry, identity, role, and execution-time revalidation | H1–H3, D6 | Identity provider and policy implementation depend on owner decisions | AT-12 |
| REV-005 External recovery | Durable operation, attempt records, UNVERIFIED state, reconciliation before retry, read-back | C7, D7, H3–H7 | Provider-specific behavior must be documented per API operation | AT-08 |
| REV-006 Polymorphic references | Composite project-scoped foreign keys and typed subject-link tables | C1, C4, C10 | Exactly-one-subject-link enforcement may need deferred constraint or domain transaction | AT-13 |
| REV-007 Lifecycle and health undefined | Separate lifecycle and health state machines; health includes ruleset, baseline, snapshot, explanation | C2, D2, D3 | Health thresholds and baseline policy need owner-approved rules | AT-11 |
| REV-008 Completion rules ambiguous | Versioned acceptance policies, mandatory criteria, evidence validity, review and waiver controls | C4, D4, D5 | Waiver authority and policy details require owner approval | AT-02, AT-03 |
| REV-009 Agent contracts missing | Versioned JSON Schemas for input, output, domain, evidence, schedule, and execution requests | G2–G7 | Runtime schema registry and schema-evolution policy require implementation | AT-10 |
| REV-010 Duplicate agent execution | Execution keys, leases, heartbeats, bounded retries, inbox deduplication, stale-output rejection | C8, D8, E5, G9 | Worker and queue guarantees depend on DEC-02 | AT-14 |
| REV-011 Historical reconstruction | Valid time and recorded time, aggregate versions, ordered event sequence, immutable snapshots | C8, C9, E3, E7 | Bitemporal query implementation and correction semantics require testing | AT-15 |
| REV-012 Evidence immutability | Content hashes, append-only artifacts and observations, supersession rather than overwrite | C4, C10, I6 | Storage-level immutability and retention controls depend on chosen storage | AT-16 |
| REV-013 Constraints and indexes | Explicit keys, foreign keys, checks, unique constraints, project isolation, indexes | C1–C10 | Actual query plans and production index sizing require workload evidence | AT-13 |
| REV-014 Authorization propagation | Actor/project/policy context validated at API, domain, evidence, agent, and executor boundaries | B1–B3, H2, I5 | Final role matrix depends on DEC-03 and DEC-04 | AT-12, AT-17 |
| REV-015 Retention/deletion lifecycle | Archive, cancellation, append-only history, controlled purge and privacy-aware erasure | C10, I8 | Legal retention and deletion policy remains unresolved under DEC-03 | AT-18 |
| REV-016 GitHub consistency/concurrent changes | Provider resource IDs/versions, conditional updates where available, read-back and reconciliation | C7, H4–H7 | GitHub operation-specific consistency and conditional-write behavior must be verified | AT-08, AT-19 |

## K1. Finding status

All 16 findings have a proposed design correction and a corresponding acceptance test.

Their status is:

**DESIGN ADDRESSED — IMPLEMENTATION AND TEST VERIFICATION PENDING.**

This is not equivalent to verified resolution.

---

# L. Proof of concept scope and acceptance tests

## L1. Smallest useful vertical slice

The smallest useful POC should demonstrate one complete, evidence-backed task lifecycle with durable events and one controlled external operation.

### POC workflow

1. Create one project.
2. Create one milestone and two tasks.
3. Add a dependency between the tasks.
4. Create a versioned acceptance policy and mandatory criterion.
5. Capture one evidence artifact and observation.
6. Create a claim revision linked to that observation.
7. Evaluate the mandatory criterion.
8. Attempt task completion without passing evidence and confirm rejection.
9. Submit a valid completion proposal.
10. Apply the task transition through the domain service.
11. Verify aggregate version, event, audit record, and outbox record committed atomically.
12. Simulate duplicate event delivery and confirm inbox deduplication.
13. Create a protected external-operation request in a test environment.
14. Require a separate approval.
15. Simulate a provider timeout after possible success.
16. Reconcile provider state before retrying.
17. Produce a report showing the task state, evidence, evaluation, and event history.

This is a vertical slice because it validates the complete chain from project data to evidence, state transition, event, approval, external operation, and report.

## L2. POC boundaries

Included:

- one project;
- one user or test identity, subject to the identity approach;
- one task and milestone workflow;
- one dependency type initially, followed by all four dependency types in the scheduling test;
- one evidence source type;
- one acceptance criterion;
- one approval workflow;
- one GitHub test operation if DEC-04 authorizes it;
- one report.

Excluded from the initial POC:

- production multi-tenant deployment;
- resource leveling;
- advanced portfolio management;
- multiple AI-agent collaboration at scale;
- full enterprise role hierarchy;
- production availability commitments;
- unrestricted GitHub write operations;
- automated production deployment;
- advanced generalized multi-calendar scheduling optimization.

## L3. Acceptance test catalogue

All tests below are proposed. None has been executed.

### AT-01 — Project planning and persistence

**Given:** A new project request.  
**When:** The domain service creates a project, objective, deliverable, and tasks.  
**Then:**

- all records persist;
- project relationships are valid;
- aggregate versions begin at the specified initial version;
- project isolation is enforced;
- a report can retrieve the records.

**Pass condition:** All persisted records and relationships are independently read back and validated.

### AT-02 — Evidence-backed task completion

**Given:** A task with at least one mandatory criterion.  
**When:** A completion command is submitted without passing evidence.  
**Then:** The command is rejected and the task remains in its previous state.

**When:** A valid observation is linked to a claim revision and the criterion receives a valid PASS evaluation.  
**Then:** The task may enter IN_REVIEW and then DONE only after all policy requirements pass.

**Pass condition:** The database state, event history, evidence references, and evaluation history all agree.

### AT-03 — Milestone completion policy

**Given:** A milestone with required and optional child tasks.  
**When:** A required child remains incomplete.  
**Then:** The milestone cannot become DONE.

**When:** All mandatory criteria and required children pass.  
**Then:** Completion is allowed subject to required review.

**Pass condition:** Optional tasks are treated according to policy, and an empty child list does not imply completion.

### AT-04 — Generalized dependency calculation

Test all four relationships using the numerical examples in section F2.

**Pass condition:**

- calculated earliest constraints match expected values;
- negative and positive lag behave correctly;
- multiple predecessors are all enforced;
- missing duration produces INCOMPLETE;
- a structurally cyclic but temporally feasible test case is not incorrectly labeled infeasible;
- a contradictory constraint set is correctly identified as infeasible.

### AT-05 — Evidence-based reporting

**Given:** A report snapshot containing supported, contradicted, and unknown claims.  
**When:** A report is generated.  
**Then:** Each factual statement references the appropriate claim revision, observation, evaluation, or event.

**Pass condition:** Unsupported statements are labeled UNKNOWN, PROPOSED, or otherwise correctly classified.

### AT-06 — Risk and issue management

**Given:** A risk and an active blocking issue.  
**When:** The issue changes state and a mitigation is proposed.  
**Then:** The risk/issue history and responsible actor are preserved.

**Pass condition:** Risk and issue state changes are auditable and do not silently erase prior assessments.

### AT-07 — Decision tracking

**Given:** An unresolved owner decision.  
**When:** An agent proposes an option.  
**Then:** The decision remains proposed or pending until an authorized owner decides.

**Pass condition:** An agent cannot approve an owner-reserved decision.

### AT-08 — External operation reconciliation

**Given:** An authorized test operation.  
**When:** The provider performs the operation but the response is lost.  
**Then:** The local state becomes UNVERIFIED.

**When:** Reconciliation finds the intended provider state.  
**Then:** The operation becomes SUCCEEDED without a duplicate write.

**Pass condition:** No blind retry occurs after an ambiguous timeout.

### AT-09 — Atomic state/event/outbox behavior

Inject a failure after the aggregate update but before event/outbox insertion.

**Pass condition:** The entire transaction rolls back. No partial state mutation remains.

Also test a process termination after commit but before response.

**Pass condition:** Retrying with the same command ID returns the original committed result without duplicate state mutation.

### AT-10 — Agent contract validation

Submit:

- valid input;
- missing required field;
- unknown field;
- invalid enum;
- wrong project ID;
- malformed output.

**Pass condition:** Invalid payloads are rejected before domain mutation.

### AT-11 — Health calculation

**Given:** No approved baseline.  
**When:** The health engine evaluates schedule health.  
**Then:** It returns UNKNOWN.

**Given:** A valid baseline and current forecast.  
**When:** A versioned health ruleset evaluates the snapshot.  
**Then:** It returns the state justified by the rules and records the explanation.

**Pass condition:** Absence of warnings alone never produces ON_TRACK.

### AT-12 — Approval binding and execution-time authorization

Test:

- changed payload after approval;
- expired approval;
- revoked approval;
- consumed approval replay;
- requester attempting self-approval;
- permission revoked after approval;
- changed target resource.

**Pass condition:** Every invalid case is denied before external execution.

### AT-13 — Referential integrity and project isolation

Attempt:

- task-to-milestone link across projects;
- claim link to nonexistent task;
- evaluation link to wrong project;
- duplicate unique key;
- invalid state enum;
- deletion of evidence referenced by a claim.

**Pass condition:** Database constraints or domain transaction reject invalid relationships; history remains intact.

### AT-14 — Duplicate agent execution and worker recovery

Simulate:

- duplicate queue delivery;
- worker crash with lease;
- expired lease recovery;
- duplicate execution key;
- late output after a newer aggregate version.

**Pass condition:** No duplicate domain mutation; stale output is retained only as diagnostic data.

### AT-15 — Historical reconstruction

Create a fact with valid time earlier than recorded time.

**Pass condition:** The system can produce both:

- current reconstructed belief about the earlier valid time;
- what the system knew at that earlier recorded time.

The two queries must differ as expected.

### AT-16 — Evidence immutability

Attempt to update or delete an artifact or observation through normal application credentials.

**Pass condition:** Mutation is denied. A correction produces a new record linked by supersession.

### AT-17 — Authorization boundary testing

Attempt unauthorized reads and writes through:

- API;
- domain service;
- agent proposal;
- evidence endpoint;
- report generation;
- external executor.

**Pass condition:** Every boundary independently enforces project scope and permission.

### AT-18 — Retention and deletion lifecycle

Test archive, controlled purge eligibility, audit retention, object retention, and personal-data deletion policy.

**Pass condition:** No ordinary delete silently cascades through evidence or audit history. Purge follows an explicit authorized retention workflow.

### AT-19 — Concurrent external change

Change a provider resource independently after local approval but before execution.

**Pass condition:** The executor detects version/state mismatch and refuses an unsafe overwrite or requests fresh authorization.

## L4. POC measurable exit criteria

The POC is acceptable only if:

1. All applicable POC acceptance tests pass in a recorded test run.
2. No task can reach DONE without passing mandatory criteria.
3. A domain state change and its event/outbox record are atomic.
4. Duplicate event delivery does not duplicate consumer effects.
5. Stale aggregate versions are rejected.
6. All four dependency types produce correct results for the defined test cases.
7. Missing duration produces an explicit incomplete result.
8. Approval payload tampering and replay are rejected.
9. Ambiguous external timeout is reconciled before retry.
10. Every report claim has traceable provenance or is explicitly classified as uncertain.
11. No agent has direct protected database-write access.
12. No critical security defect remains unresolved in the POC scope.

A green build or successful workflow run alone does not satisfy these criteria.

---

# M. Implementation-readiness assessment

## M1. Classification definitions

| Classification | Meaning |
|---|---|
| READY FOR POC | Sufficiently specified to build a bounded experimental slice without committing to unresolved production decisions. |
| READY FOR IMPLEMENTATION | Sufficiently specified for implementation, with no material technical blocker or unresolved owner choice for that component. |
| BLOCKED BY OWNER DECISION | The technical direction depends on an unresolved owner decision. |
| BLOCKED BY TECHNICAL DESIGN | Required behavior or correctness remains insufficiently specified. |
| DEFERRED | Intentionally outside the initial implementation scope. |

No component is classified as READY FOR IMPLEMENTATION merely because its design is detailed.

## M2. Component readiness

| Component | Classification | Reason |
|---|---|---|
| Core project/task domain model | READY FOR POC | Logical model and transition rules are defined; final storage binding remains conditional |
| Evidence registry vertical slice | READY FOR POC | Artifact, observation, claim, revision, link, and evaluation contracts are defined |
| Atomic domain event/outbox flow | READY FOR POC | Transaction boundary and recovery rules are explicit |
| Task completion enforcement | READY FOR POC | Completion invariant and test cases are defined |
| Basic dependency engine | READY FOR POC | Four dependency equations and numerical tests are defined |
| Production generalized scheduling solver | BLOCKED BY TECHNICAL DESIGN | Multi-calendar generalized constraint solver selection and validation remain open |
| Approval engine core | READY FOR POC | Payload binding and execution-time checks are specified |
| Production identity and role model | BLOCKED BY OWNER DECISION | DEC-03 remains unresolved |
| GitHub read adapter | BLOCKED BY OWNER DECISION | Scope and operating model depend on DEC-04 and DEC-02 |
| GitHub write executor | BLOCKED BY OWNER DECISION | Write permissions and approval policy remain unresolved under DEC-04 |
| External-operation reconciliation core | READY FOR POC | Durable operation protocol is defined; provider-specific implementation still requires API verification |
| Agent contract validation | READY FOR POC | Versioned input/output schemas and validation requirements are defined |
| Production agent orchestration | BLOCKED BY OWNER DECISION | Hosting, AI provider, automation scope, and service levels remain unresolved |
| Report snapshot and traceability | READY FOR POC | Snapshot and report-item provenance model is defined |
| Production retention/deletion policy | BLOCKED BY OWNER DECISION | Privacy, retention, and erasure policy depend on DEC-03 |
| Production backup/recovery | BLOCKED BY OWNER DECISION | Hosting, RPO/RTO, and operational service levels depend on DEC-02 and DEC-05 |
| Production observability and alerting | BLOCKED BY OWNER DECISION | Service-level objectives and operating model remain unresolved |
| Resource leveling | DEFERRED | Not required to validate the core vertical slice |
| Portfolio-level multi-project scheduling | DEFERRED | Requires explicit product scope and scheduling model |
| Advanced agent collaboration | DEFERRED | Not needed to validate proposal-only agent boundaries |
| Enterprise multi-tenant controls | BLOCKED BY OWNER DECISION | User/tenant model depends on DEC-03 |

## M3. Remaining technical design risks

The following must be closed before production architecture approval:

1. Select and prove the generalized temporal constraint solver.
2. Define exact database transaction isolation and migration behavior for the selected database.
3. Define exactly-one typed subject-link enforcement for claim and evaluation relationships.
4. Define provider-specific GitHub operation semantics and read-back behavior for every permitted operation.
5. Define object-storage immutability and retention implementation.
6. Define schema evolution and backward compatibility for agent and event contracts.
7. Define the complete role/permission matrix after DEC-03 and DEC-04.
8. Define the legal and operational deletion model.
9. Validate backup restoration across database, object storage, event history, and external-resource state.
10. Establish performance limits and load-test thresholds after DEC-05.

These are not hidden by the existence of this architecture document.

---

# N. Exactly five unresolved owner decisions

The following five decisions remain unchanged from Charter v0.1. No answer is assumed or approved by this document.

## DEC-01 Product Interface and Operating Model

**Question:** Will the product operate as a ChatGPT plugin/custom app, a standalone application, or both?

Conditional architecture:

- ChatGPT-only: interface and session integration are platform-dependent.
- Standalone: independent authentication, application hosting, and user experience are required.
- Both: shared domain services and authorization contracts must serve multiple interfaces.

**Status:** UNKNOWN — NOT APPROVED.

## DEC-02 Technology Stack and Hosting Environment

**Question:** Which backend, database, queue, AI provider, object storage, and hosting/deployment environment will be used?

Conditional architecture:

- The chosen database must support atomic transactions, constraints, and optimistic concurrency or demonstrate equivalent guarantees.
- The queue must support durable delivery or a recoverable outbox-polling design.
- Object storage must support integrity verification and retention controls.
- AI provider integration must support bounded execution, timeouts, and output validation.

**Status:** UNKNOWN — NOT APPROVED.

## DEC-03 User Model, Roles, and Data Governance

**Question:** Is the initial product single-user or multi-user, and what are the required roles, access rules, privacy, retention, backup, and data-isolation requirements?

Conditional architecture:

- Single-user: project ownership remains explicit; authorization boundaries are still enforced.
- Multi-user: memberships, role-based authorization, separation of duties, and project isolation are required.
- Multi-tenant: tenant scope must be added to project-scoped relationships and authorization checks.
- Retention, deletion, export, and personal-data erasure must follow the approved governance policy.

**Status:** UNKNOWN — NOT APPROVED.

## DEC-04 GitHub Integration Permissions and Approval Policy

**Question:** Will the initial release be read-only or permit authorized GitHub writes, and which operations require human approval?

Conditional architecture:

- Read-only: provider adapter can retrieve repository and project data without write execution.
- Authorized writes: external operation records, approval binding, execution-time authorization, reconciliation, and read-back are mandatory.
- Protected operations: approval policy must specify requester/approver separation and permitted targets.
- No GitHub write capability is assumed to be authorized by this document.

**Status:** UNKNOWN — NOT APPROVED.

## DEC-05 Automation Scope and Operational Service Levels

**Question:** What background monitoring, autonomy, concurrent project capacity, performance, availability, recovery, monitoring, and incident-response requirements are expected?

Conditional architecture:

- Manual/on-demand operation: background worker scope can remain limited.
- Scheduled monitoring: durable scheduling, missed-run recovery, and duplicate-run protection are required.
- Continuous automation: stronger observability, escalation, rate limiting, and operational recovery are required.
- Production service levels: RPO, RTO, latency, availability, and incident-response objectives must be approved.

**Status:** UNKNOWN — NOT APPROVED.

---

# Final architecture assessment

## Overall verdict

**Corrected Technical Architecture v0.2: DESIGN COMPLETE FOR REVIEW — NOT APPROVED.**

The design now provides explicit corrections for the five critical findings and eleven high findings, and incorporates the relevant medium-severity correctness and security recommendations.

The design establishes:

- relational integrity and project-scoped references;
- distinct evidence, observation, claim, revision, link, and evaluation entities;
- explicit lifecycle and health state machines;
- evidence-based task and milestone completion;
- atomic aggregate/event/outbox transactions;
- consumer deduplication and recovery;
- bitemporal historical reconstruction;
- four dependency types and calendar-aware scheduling semantics;
- versioned machine-readable agent contracts;
- proposal-only agent permissions;
- payload-bound approvals and execution-time authorization;
- durable external operations and ambiguous-timeout reconciliation;
- security boundaries, threat controls, and operational recovery;
- Charter-to-architecture traceability;
- a measurable vertical-slice POC.

## What this document does not establish

It does not establish that:

- the architecture has been approved;
- a technology stack has been selected;
- the schema has been implemented;
- the state machines have been coded;
- the scheduling engine exists;
- any GitHub integration has been executed;
- any test has passed;
- production readiness has been achieved.

## Recommended next gate

The next step should be a formal owner review of v0.2, followed by resolution of the five owner decisions that materially affect the implementation foundation.

After that, authorize only the bounded vertical-slice POC and require recorded evidence for every acceptance test.

**Final status: PROPOSED — NOT APPROVED — NOT IMPLEMENTED — TESTS NOT RUN.**
