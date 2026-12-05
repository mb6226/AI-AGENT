# Integrated AI Project Manager
## Product Architecture, Persistent Memory Integration, and Executable Delivery Plan

**Version:** 1.0  
**Architecture Status:** PROPOSED — NOT APPROVED  
**Implementation Status:** NOT VERIFIED  
**Delivery Status:** PRE-IMPLEMENTATION  
**Scope:** Integrated Project Management Engine + Mandatory Persistent Project Memory

---

# 1. Executive Decision

The product shall be designed and implemented as one integrated system:

**AI Project Manager = Project Management Engine + Persistent Project Memory**

Persistent Project Memory is a foundational subsystem. It is not an optional feature, an independent plugin capability, or a future enhancement.

The Project Management Engine must never assume that the AI model remembers previous conversations.

Every project-related session must retrieve and validate authoritative project state before performing project work.

The architecture has one central rule:

> The Memory Service owns durable project state and history. The Project Management Engine interprets that state, proposes changes, and coordinates authorized operations. The AI model is neither the system of record nor an authority for declaring changes persisted.

## 1.1 Recommended architectural approach

Use a small, modular backend with:

1. Project Identity and Registry.
2. Persistent Memory Service.
3. Project Domain Engine.
4. Evidence and Artifact Registry.
5. Session and Continuity Manager.
6. Agent Orchestrator.
7. Approval and Authorization Service.
8. Reporting and Health Assessment.

For the first implementation, these should be modules in one deployable application, not independent microservices.

The first implementation should use a transactional persistent store, immutable event history, structured current-state projections, and a mandatory session initialization API.

No vector database, autonomous multi-agent infrastructure, distributed message broker, or complex scheduling infrastructure is required for the first proof.

## 1.2 What this architecture preserves

The following existing design principles remain valid:

- Modular monolith as the initial application structure.
- Relational integrity for project-scoped data.
- Immutable event history.
- Explicit evidence provenance.
- Versioned structured records.
- Composite project-scoped foreign keys.
- Consistent state/event persistence.
- Approval-bound external operations.
- Optimistic concurrency and stale-write rejection.
- Fenced execution for long-running work.
- Historical reconstruction.
- Explicit project health assessments.
- Agent contracts with strict schemas.
- No acceptance of work without evidence.

The Persistent Memory proposal is integrated into these principles rather than implemented as a parallel architecture.

---

# 2. Existing Work Inspection

## 2.1 Repository facts

The current repository was inspected:

`mb6226/AI-AGENT`

Observed repository facts:

| Item | Observation |
|---|---|
| Repository | `mb6226/AI-AGENT` |
| Default branch | `main` |
| Visibility | PUBLIC |
| Root content | `reply.md` |
| Persistent Memory proposal | Present in `reply.md` |
| README.md | Not found at the inspected path |
| Open issues | None returned |
| Pull requests | None returned |
| Source-code implementation | Not established by the inspected root |
| Automated test suite | Not established |
| Working memory service | NOT VERIFIED |
| Cross-conversation recovery | NOT VERIFIED |

The repository's latest visible content includes the Persistent Project Memory architecture proposal.

The proposal is a design document. It is not evidence that the proposed memory subsystem exists as working software.

The latest inspected commit history also does not establish a working project-management or memory implementation.

Repository links:

- Repository: https://github.com/mb6226/AI-AGENT
- Memory proposal: https://github.com/mb6226/AI-AGENT/blob/main/reply.md

## 2.2 Important security finding

The inspected repository is public.

Therefore:

**Do not store private project memory, private conversation records, confidential decisions, user information, or sensitive evidence in this repository.**

The existing repository may contain public architecture and source code.

A GitHub-backed memory POC, if selected, must use a separate private repository with explicitly reviewed access permissions.

## 2.3 Previous architecture and review findings

The previous corrected architecture and adversarial review identified important issues that remain architectural requirements.

The critical findings were:

| Finding | Required integrated solution |
|---|---|
| REV-001: Atomic state and event persistence | One transaction for accepted state changes and their events |
| REV-002: Evidence-to-claim traceability | Evidence references must resolve to verifiable sources |
| REV-003: Generalized scheduling | Scheduling must be a domain service with versioned calculations |
| REV-004: Approval TOCTOU | Revalidate authorization and approval immediately before dispatch |
| REV-005: External operation recovery | Persist intent, execution attempts, external IDs, and reconciliation state |

The following high-priority findings also remain applicable:

- Referential integrity.
- Project lifecycle and health.
- Completion policies.
- Strict agent input/output schemas.
- Retry and lease handling.
- Temporal event ordering.
- Evidence immutability.
- Database constraints and indexes.
- Authorization.
- Retention and deletion.
- GitHub reconciliation and concurrency.

The medium and low findings concerning report consistency, schema evolution, provider traceability, observability, artifact storage, search optimization, and resource leveling must remain in the architecture backlog.

They do not all need to be implemented in the first vertical slice.

## 2.4 Previous Persistent Memory proposal

The previous memory proposal is retained as the basis for this integrated design.

Its valid concepts include:

- Stable project identity.
- Structured authoritative state.
- Immutable historical events.
- Decisions and supersession.
- Tasks and milestones.
- Risks, issues, and blockers.
- Evidence registry.
- Session archive.
- Snapshots.
- Integrity validation.
- Deterministic reconstruction.
- Mandatory session initialization.
- Interrupted-session recovery.
- Optimistic concurrency.
- Idempotency.
- Project isolation.
- Schema versioning.
- Cross-conversation acceptance testing.

The main architectural change in this document is that these capabilities are now treated as internal foundations of the Project Management Engine.

They are not a separate feature that agents may optionally use.

---

# 3. Integrated Product Architecture

## 3.1 Logical architecture

```text
                    USER INTERFACE
                           |
                           v
                SESSION / API ENTRY POINT
                           |
                           v
               PROJECT IDENTITY RESOLVER
                           |
                           v
             SESSION INITIALIZATION GATE
                           |
                           v
             PERSISTENT PROJECT MEMORY
          +----------------+----------------+
          |                |                |
     Project State     Event History    Evidence Registry
          |                |                |
     Snapshots         Session History   Artifact References
          |                |                |
          +----------------+----------------+
                           |
                           v
                  CONTEXT BUILDER
                           |
                           v
                PROJECT MANAGEMENT ENGINE
          +----------------+----------------+
          |                |                |
       Planning         Execution        Monitoring
          |                |                |
       Tasks            Agents           Project Health
       Milestones       Workers          Reporting
       Dependencies    Integrations      Risk Management
       Decisions        Approvals         Issue Management
          |                |                |
          +----------------+----------------+
                           |
                           v
                 DOMAIN COMMAND HANDLER
                           |
                           v
              AUTHORIZATION / VERSION CHECK
                           |
                           v
                 MEMORY TRANSACTION
                           |
                           v
              DURABLE EVENT + STATE UPDATE
                           |
                           v
                VERIFIED COMMIT RESULT
```

The memory layer is always present in the project-management execution path.

There is no supported path for an agent to perform a project state transition using only its conversational context.

## 3.2 Architectural boundaries

The system has four important boundaries.

### Boundary 1 — Conversation versus project

A conversation is temporary.

A project is persistent.

Conversation IDs must never be used as project identities.

### Boundary 2 — Proposal versus accepted state

Agents may propose tasks, risks, decisions, or status changes.

A proposal is not an accepted project change.

The Domain Engine validates and authorizes it before committing it.

### Boundary 3 — Current projection versus historical record

The current project state is a materialized projection.

The immutable event history records what happened.

The projection can be rebuilt from the event history.

### Boundary 4 — External execution versus internal truth

A GitHub action, worker execution, API request, or external integration does not automatically mean that the intended project change succeeded.

The system must record the attempt, verify the external outcome, and persist the result.

---

# 4. Component Responsibility Matrix

| Component | Primary responsibility | Authority |
|---|---|---|
| Project Identity Registry | Resolve stable project IDs and project membership | Project identity |
| Session Manager | Create and track conversation sessions | Session lifecycle |
| Memory Service | Persist and retrieve project state and history | Durable project memory |
| Event Store | Store immutable domain events | Historical change record |
| Snapshot Service | Build and validate state snapshots | Reconstructable projection |
| Integrity Validator | Validate hashes, sequence, schema, and references | Memory integrity result |
| Context Builder | Produce the validated context required by agents | Session context package |
| Project Domain Engine | Validate and apply project commands | Accepted domain transitions |
| Planning Engine | Objectives, deliverables, work breakdown, and plans | Planning proposals and accepted plan state |
| Task Manager | Task lifecycle and acceptance criteria | Task state |
| Scheduling Engine | Dependencies, dates, calendars, and schedule calculations | Schedule revisions |
| Decision Manager | Decision proposals, approval, rejection, and supersession | Decision state |
| Risk and Issue Manager | Risk, issue, and blocker lifecycle | Risk/issue state |
| Evidence Registry | Register source evidence and provenance | Evidence metadata and verification state |
| Agent Orchestrator | Assign bounded work to agents | Execution coordination |
| Approval Service | Validate approval requirements and decisions | Approval records |
| Integration Adapters | Communicate with GitHub and external systems | External observations |
| Monitoring Service | Observe execution and operational conditions | Monitoring observations |
| Health Assessment | Assess project health from explicit inputs | Versioned health assessments |
| Reporting Engine | Produce reports from pinned state and evidence | Report artifacts |
| Authorization Service | Enforce user and project permissions | Access decision |
| Audit Service | Record access and operational audit information | Audit history |

The AI model is not the authority for any of the persistent records in this table.

---

# 5. Persistent Project Memory

Persistent Memory is the mandatory foundation of the integrated system.

It contains the following categories.

## 5.1 Authoritative project state

Minimum project records:

- Project identity and configuration.
- Objectives.
- Deliverables.
- Scope and exclusions.
- Constraints.
- Decisions.
- Tasks.
- Milestones.
- Dependencies.
- Risks.
- Issues.
- Blockers.
- Approvals.
- Baselines.
- Project status.
- Project membership and permissions.

Each record must have:

- Stable ID.
- Project ID.
- Schema version.
- Record version.
- Current status.
- Creation provenance.
- Evidence references where applicable.
- Relationships.
- Supersession references where applicable.

## 5.2 Immutable event history

Every accepted project state transition creates an immutable event.

Examples:

- PROJECT_INITIALIZED.
- OBJECTIVE_CREATED.
- OBJECTIVE_UPDATED.
- DECISION_PROPOSED.
- DECISION_APPROVED.
- DECISION_REJECTED.
- DECISION_SUPERSEDED.
- TASK_CREATED.
- TASK_STATUS_CHANGED.
- MILESTONE_CREATED.
- DEPENDENCY_ADDED.
- RISK_CREATED.
- BLOCKER_RESOLVED.
- EVIDENCE_REGISTERED.
- APPROVAL_GRANTED.
- SESSION_INTERRUPTED.
- SESSION_COMPLETED.

An event must contain:

```json
{
  "event_id": "evt_...",
  "project_id": "prj_...",
  "project_sequence": 12,
  "event_type": "TASK_CREATED",
  "aggregate_type": "task",
  "aggregate_id": "tsk_...",
  "aggregate_version": 1,
  "event_index": 1,
  "actor_id": "user_or_service_id",
  "session_id": "ses_...",
  "recorded_at": "ISO-8601",
  "valid_time": "ISO-8601",
  "evidence_refs": [],
  "correlation_id": "corr_...",
  "idempotency_key": "..."
}
```

The project-level sequence is the retrieval watermark.

Aggregate versions remain local to each aggregate.

The sequence and snapshot watermark must be committed consistently.

## 5.3 Immutable history and mutable projections

The system uses:

- Immutable events for history.
- Mutable projections for current state.
- Versioned snapshots for efficient reconstruction.

For example:

A task's current status may be `IN_PROGRESS`.

Its historical events may show:

```text
TASK_CREATED
TASK_READY
TASK_STARTED
TASK_BLOCKED
TASK_UNBLOCKED
TASK_STARTED
```

The current projection can be updated.

The original events must not be rewritten.

A correction creates a new event and an explicit relationship to the corrected record.

## 5.4 Evidence and artifact registry

Evidence must have:

- Evidence ID.
- Project ID.
- Evidence type.
- Source type.
- Source identifier.
- Source location.
- Content hash where applicable.
- Observed timestamp.
- Recorded timestamp.
- Verification status.
- Related task, decision, report, or event.
- Provenance classification.

Important distinction:

`USER_REPORTED` is not the same as `INDEPENDENTLY_VERIFIED`.

A generated narrative is not proof of test execution.

A successful API response is not proof of the complete external business outcome.

## 5.5 Sessions and conversations

Each conversation session must record:

- Session ID.
- Project ID.
- Conversation identifier where available.
- Startup memory sequence.
- Context snapshot ID.
- Session objective.
- Changes proposed.
- Changes accepted.
- Changes persisted.
- Evidence registered.
- Unresolved work.
- Last verified project state.
- Next valid action.
- Shutdown or interruption status.

A session summary helps retrieval.

It does not replace the structured project state or event history.

---

# 6. AI Project Management Engine

The Project Management Engine operates on validated project context.

## 6.1 Project discovery and initialization

Responsibilities:

1. Identify whether the user is starting a new project or resuming an existing one.
2. Resolve project identity.
3. Check project access.
4. Retrieve existing memory.
5. Validate project status.
6. Identify incomplete initialization.
7. Create project identity and initial records when authorized.

A project with an existing stable ID must be resumed.

The system must not create a duplicate project simply because a new conversation started.

If multiple projects match, ask the user to identify the intended project.

## 6.2 Charter and scope management

The engine manages:

- Project purpose.
- Objectives.
- Success criteria.
- Scope.
- Exclusions.
- Constraints.
- Deliverables.
- Stakeholders.
- Assumptions.
- Unresolved owner decisions.

A charter is a versioned project artifact.

Approval of the charter is a separate explicit transition.

The system must not silently convert a draft into an approved baseline.

## 6.3 Work breakdown and task management

The engine transforms accepted objectives into:

- Deliverables.
- Milestones.
- Work packages.
- Tasks.
- Dependencies.
- Acceptance criteria.
- Required evidence.

Task statuses:

- BACKLOG.
- READY.
- IN_PROGRESS.
- BLOCKED.
- IN_REVIEW.
- DONE.
- CANCELLED.

A task is DONE only when its completion criteria have supporting evidence.

## 6.4 Scheduling and dependencies

The scheduling engine calculates dates using:

- Dependency graph.
- Duration estimates.
- Working calendars.
- Constraints.
- Milestones.
- Resource availability where known.

Each schedule revision must record:

- Input project sequence.
- Calendar version.
- Algorithm version.
- Assumptions.
- Calculated dates.
- Constraint violations.
- Calculation timestamp.

A schedule calculation is not an approved baseline.

Approval and baseline creation remain separate operations.

## 6.5 Risk, issue, and blocker management

The system distinguishes:

- Risk: a possible future event.
- Issue: a problem that has occurred.
- Blocker: an obstacle preventing progress.

Each record includes:

- Description.
- Probability where applicable.
- Impact.
- Priority.
- Trigger.
- Mitigation.
- Contingency.
- Owner or UNASSIGNED.
- Status.
- Evidence references.

Do not fabricate numerical precision where evidence is weak.

## 6.6 Decision management

The Decision Manager supports:

- Proposal.
- Options.
- Rationale.
- Owner.
- Approval.
- Rejection.
- Withdrawal.
- Expiration.
- Supersession.

Decision statuses:

- PROPOSED.
- APPROVED.
- REJECTED.
- SUPERSEDED.
- WITHDRAWN.
- EXPIRED.

Only an approved decision may be presented as an approved project decision.

A later decision can supersede an earlier one without deleting the original.

## 6.7 Agent orchestration

Agents perform bounded activities such as:

- Research.
- Planning.
- Schedule analysis.
- Risk analysis.
- Document review.
- Code inspection.
- Test analysis.
- Reporting.

Every agent receives a context package.

Every agent returns a typed proposal.

The Domain Engine decides whether the proposal is valid.

Agents must not write directly to authoritative project tables or bypass approval requirements.

## 6.8 Approval and authorization

Approval and authorization are separate concepts.

Authorization answers:

"Is this actor allowed to perform this operation?"

Approval answers:

"Has the required decision-maker approved this particular operation?"

Both must be checked before consequential operations.

For external operations, revalidate immediately before dispatch to prevent time-of-check/time-of-use errors.

## 6.9 Monitoring, health, and reporting

Monitoring records observations.

Health Assessment interprets observations using a versioned assessment ruleset.

The system must distinguish:

- Observed facts.
- User-reported information.
- Calculated values.
- AI-generated assessments.
- Approved overrides.

Reports must pin:

- Project ID.
- Memory sequence.
- Snapshot ID.
- Evidence watermark.
- Assessment ruleset version.
- Report generation time.

A report must not combine inconsistent snapshots without explicitly identifying that condition.

---

# 7. Memory-to-Project-Manager Integration Contract

This is the most important integration contract in the architecture.

Every project-related operation must carry the following context:

```json
{
  "project_id": "prj_...",
  "session_id": "ses_...",
  "memory_sequence": 42,
  "context_snapshot_id": "snp_...",
  "record_refs": [
    {
      "record_id": "tsk_...",
      "expected_version": 3
    }
  ],
  "evidence_refs": [],
  "correlation_id": "corr_...",
  "idempotency_key": "..."
}
```

The exact fields required for each operation depend on its command schema, but project and session identity are mandatory.

## 7.1 Context package

The Context Builder produces a validated package containing:

- Project ID.
- Session ID.
- Memory sequence.
- Snapshot ID.
- Project status.
- Active objectives.
- Current scope and constraints.
- Approved decisions.
- Active tasks.
- Milestones and dependencies.
- Risks, issues, and blockers.
- Relevant evidence.
- Outstanding approvals.
- Last verified session.
- Unresolved work.
- Integrity status.
- Context freshness status.

The package must identify the records from which its information was derived.

## 7.2 Stale context detection

A context package is stale when:

- The project memory sequence has advanced.
- A referenced record version has changed.
- A decision has been superseded.
- An approval has expired or been revoked.
- A dependency has changed.
- An evidence reference is no longer valid.
- A project permission has changed.
- The snapshot fails integrity validation.

Before committing a command:

1. Reload or validate the current project watermark.
2. Verify every expected record version.
3. Verify authorization.
4. Verify required approval.
5. Verify evidence references.
6. Apply domain invariants.
7. Commit the change.

If the expected version does not match, reject the command as stale.

The agent must reload the affected state and reconsider its proposal.

It must not automatically apply a stale proposal to a newer project state.

## 7.3 Accepted change protocol

Every accepted project change follows this sequence:

```text
Agent/User Proposal
        |
        v
Schema Validation
        |
        v
Authorization Check
        |
        v
Approval Check
        |
        v
Expected Version Check
        |
        v
Domain Invariant Validation
        |
        v
Create Immutable Event
        |
        v
Update Current Projection
        |
        v
Commit Transaction
        |
        v
Return Verified Commit Reference
```

The state change and event must be atomic.

A successful proposal is not a committed change.

A committed change is not reported as durable until the storage transaction succeeds and its result is verified.

## 7.4 Failed or ambiguous persistence

If a write times out:

- Do not immediately create a new logical update.
- Query the idempotency key.
- Determine whether the original transaction committed.
- If committed, return the existing result.
- If not committed, retry safely.
- If the outcome cannot be established, report `PERSISTENCE_OUTCOME_UNKNOWN`.

Never report a failed or ambiguous write as successful.

---

# 8. Data Ownership and Source-of-Truth Matrix

| Data | Authoritative component | Supporting source |
|---|---|---|
| Project identity | Project Registry | User confirmation |
| Current project state | Memory Service projections | Event history |
| Historical changes | Immutable Event Store | Commit/transaction references |
| Objectives | Project Domain Engine + Memory | User-approved objective |
| Scope and constraints | Project Domain Engine + Memory | Approved charter |
| Decisions | Decision Manager + Memory | Approval event and rationale |
| Tasks | Task Manager + Memory | Task transition events |
| Milestones | Planning Engine + Memory | Approved plan |
| Dependencies | Scheduling/Domain Engine + Memory | Dependency events |
| Risks | Risk Manager + Memory | Evidence and observations |
| Issues | Issue Manager + Memory | External observations and user reports |
| Evidence metadata | Evidence Registry | Original artifact/source |
| Artifact bytes | Approved artifact storage | Content hash and source |
| Session state | Session Manager + Memory | Conversation reference |
| Authorization | Authorization Service | User/project membership |
| Approvals | Approval Service + Memory | Authorized approval event |
| External execution | Integration Adapter observations | External system response |
| Project health | Health Assessment | Pinned metrics and evidence |
| Reports | Reporting Engine | Pinned project snapshot |
| Search index | Search Service | Rebuildable derived data |

Search results and session summaries are never authoritative project state.

---

# 9. Mandatory Cross-Conversation Lifecycle

Every project-related conversation follows this lifecycle.

## Stage 1 — New conversation

Create a new session identity.

Do not assume prior messages are available.

## Stage 2 — Project identity resolution

Resolve the intended project using:

- Explicit project ID.
- Authenticated project selection.
- An unambiguous project identifier.

Do not rely only on a project name if multiple matches exist.

## Stage 3 — Memory retrieval

Load:

- Project manifest.
- Latest valid snapshot.
- Events after the snapshot watermark.
- Current structured records.
- Relevant evidence.
- Active approvals.
- Recent sessions.

## Stage 4 — Integrity validation

Check:

- Schema versions.
- Record IDs.
- Project isolation.
- Hashes.
- Event sequence.
- Snapshot watermark.
- Referential integrity.
- Supersession relationships.
- Authorization.

## Stage 5 — State reconstruction

Reconstruct the current project state from a valid snapshot and subsequent events.

If no valid snapshot exists, replay from the beginning where feasible.

## Stage 6 — Previous-session recovery

Identify:

- Last completed session.
- Interrupted sessions.
- Committed changes.
- Pending updates.
- Unresolved work.
- External operations with uncertain outcomes.

## Stage 7 — Context report

Produce a concise report:

```text
Project:
Project ID:
Memory integrity:
Recovered sequence:
Current status:
Active objective:
Approved decisions:
Active tasks:
Blockers:
Top risks:
Last verified action:
Unresolved work:
Next valid action:
```

## Stage 8 — Project work

Only after successful initialization may the engine proceed with project-related operations.

## Stage 9 — Incremental persistence

Persist meaningful accepted changes during the session.

Do not rely only on end-of-session summaries.

## Stage 10 — Session completion or interruption

Record:

- Last verified state.
- Persisted updates.
- Unresolved work.
- Outstanding operations.
- Next valid action.
- Session completion or interruption.

A session is COMPLETED only if all required writes have been verified.

Otherwise, it must be INTERRUPTED or RECOVERY_REQUIRED.

## 9.1 Continuity states

The startup process returns one of:

- CONTINUITY_ESTABLISHED.
- CONTINUITY_ESTABLISHED_WITH_WARNINGS.
- CONTINUITY_NOT_ESTABLISHED.
- MEMORY_INTEGRITY_FAILURE.
- PROJECT_IDENTITY_AMBIGUOUS.
- ACCESS_DENIED.

The system may answer general questions if project memory is unavailable.

It must not claim to have resumed or recovered the project.

---

# 10. POC Versus Database-Backed Production

## 10.1 GitHub-backed POC

Advantages:

- Versioned history.
- Reviewable commits.
- Durable file storage.
- Simple artifact references.
- Existing GitHub integration.
- Recovery through commit history.

Limitations:

- No native relational foreign keys.
- File-based queries.
- Branch update conflicts.
- Application-level transaction construction.
- Limited concurrent writes.
- Repository size and API constraints.
- Search requires an additional index.
- Public repositories are unsuitable for confidential memory.

A GitHub-backed POC is viable only with a separate private repository and a correctly tested commit-and-ref concurrency mechanism.

A series of independent file updates is not an atomic memory transaction.

## 10.2 Database-backed implementation

Advantages:

- Transactional state/event writes.
- Relational constraints.
- Composite project-scoped foreign keys.
- Efficient queries.
- Better concurrency handling.
- Stronger authorization boundaries.
- Easier indexing and reporting.
- Easier evolution into a production memory service.

Costs:

- Requires a database and deployment environment.
- Requires backup and recovery configuration.
- Requires schema migration management.
- Requires operational monitoring.

## 10.3 Recommendation

**Recommend a small database-backed Memory Service as the first real integrated implementation.**

Reason:

The first proof must demonstrate not only that files can be stored, but that accepted project state and its event history are committed atomically, concurrent updates are protected, and independent conversations can recover the same authoritative state.

A relational transaction is the more direct way to prove these requirements.

This is a technical recommendation, not an owner approval of DEC-02.

If the database environment is not yet available, a separate private GitHub repository remains a viable alternative POC. However, the application must implement and test the complete atomic commit and optimistic concurrency protocol before claiming reliable concurrent memory.

## 10.4 Smallest deployment

The first implementation requires only:

```text
One application
    |
    +-- Project Registry
    +-- Session Manager
    +-- Memory API
    +-- Event Store
    +-- Snapshot/Projection Handler
    +-- Context Builder
    +-- Minimal Project Domain Engine
    |
    +-- One persistent relational database
```

No separate vector database.

No message broker.

No microservices.

No autonomous multi-agent platform.

No production-scale scheduling engine.

The first application can run as one service with clear internal module boundaries.

## 10.5 Migration path

The memory contract must remain storage-independent.

Define interfaces such as:

```text
ProjectRepository
MemoryReader
MemoryWriter
EventStore
SnapshotRepository
EvidenceRepository
SessionRepository
AuthorizationProvider
```

The initial implementation uses one relational database adapter.

A later production implementation may introduce:

- Dedicated database infrastructure.
- Object storage.
- Rebuildable full-text or semantic search.
- Distributed workers.
- External event streaming.
- Separate services where justified.

The record schemas, event semantics, project identity, provenance, sequence rules, and session lifecycle remain unchanged.

Migration must preserve:

- Stable IDs.
- Event order.
- Original timestamps.
- Provenance.
- Supersession relationships.
- Evidence references.
- Snapshot watermarks.
- Historical reconstruction.

---

# 11. Prioritized Implementation Roadmap

The implementation should proceed in the following order.

## M0 — Architecture and contract freeze

**Type:** Architecture

Tasks:

1. Confirm the integrated product boundary.
2. Define project identity.
3. Define record envelopes.
4. Define event schema.
5. Define snapshot schema.
6. Define session schema.
7. Define memory API contracts.
8. Define authorization boundaries.
9. Define stale-write behavior.
10. Define the first vertical-slice acceptance scenario.

Dependencies: Existing architecture and memory proposal.

Acceptance criteria:

- All required schemas are documented.
- Project and session identities are mandatory.
- Event and state consistency rules are explicit.
- No owner decision is silently resolved.
- All first-slice tests are specified.

Verification:

Architecture review against REV-001 through REV-025.

Completion condition:

The implementation team can build the first slice without inventing persistence or lifecycle rules.

## M1 — Persistent Memory Foundation

**Type:** Implementation

Tasks:

1. Create project registry.
2. Create database schema.
3. Implement project-scoped records.
4. Implement immutable event storage.
5. Implement current-state projections.
6. Implement record versioning.
7. Implement idempotency keys.
8. Implement transactional state/event writes.
9. Implement snapshot creation.
10. Implement integrity validation.

Minimum data types:

- Project.
- Objective.
- Decision.
- Task.
- Evidence.
- Event.
- Snapshot.
- Session.

Dependencies: M0.

Acceptance criteria:

- One project can be created with a stable ID.
- Every record is project-scoped.
- Every accepted state change creates an event.
- State and event commit atomically.
- Duplicate update retries do not duplicate logical changes.
- Invalid cross-project references are rejected.

Verification:

Automated schema, transaction, and integrity tests.

Completion condition:

The Memory Service can write and read a consistent project state.

## M2 — Mandatory Read and Recovery

**Type:** Implementation + Integration

Tasks:

1. Implement project resolver.
2. Implement session initialization.
3. Implement manifest/project loading.
4. Implement snapshot loading.
5. Implement event replay.
6. Implement integrity checks.
7. Implement previous-session recovery.
8. Implement context builder.
9. Implement continuity status response.
10. Add a hard initialization gate to project operations.

Dependencies: M1.

Acceptance criteria:

- A new session can recover a project without prior conversation context.
- Invalid memory is not silently accepted.
- Access-denied projects are not disclosed.
- Interrupted sessions are identified.
- The recovered context identifies its sequence and snapshot.

Verification:

Start a fresh application session and retrieve the project from persistent storage.

Completion condition:

The application can demonstrate independent read and recovery.

## M3 — Minimal Project Management Engine

**Type:** Implementation

Tasks:

1. Implement objective creation.
2. Implement decision proposal and approval.
3. Implement task creation.
4. Implement task state transitions.
5. Implement evidence registration.
6. Implement basic dependency validation.
7. Implement next-action selection from current project state.
8. Implement project context reporting.

Dependencies: M1 and M2.

Acceptance criteria:

- Objectives, decisions, and tasks are persisted.
- Decisions cannot be reported as approved without an approval event.
- Task completion requires acceptance evidence.
- The next action is derived from current state and dependencies.
- Every accepted transition creates a durable event.

Verification:

Domain-level automated tests and database inspection.

Completion condition:

The Project Management Engine can manage a small project using authoritative memory.

## M4 — Version Safety and Concurrent Updates

**Type:** Implementation + Reliability

Tasks:

1. Implement expected record versions.
2. Implement project sequence checks.
3. Reject stale commands.
4. Implement idempotent retry.
5. Detect same-record conflicts.
6. Permit safe independent-record updates.
7. Record ambiguous persistence outcomes.
8. Implement interrupted-write recovery.

Dependencies: M1–M3.

Acceptance criteria:

- Concurrent updates cannot silently overwrite one another.
- A stale agent proposal is rejected.
- Retrying a committed command returns the original result.
- An ambiguous transaction is reconciled before retry.
- A session cannot report an unverified write as committed.

Verification:

Automated concurrency, failure-injection, and retry tests.

Completion condition:

The Memory Service and Domain Engine preserve correctness under concurrent and interrupted operations.

## M5 — Independent Conversation Acceptance

**Type:** Integration + Real Cross-Conversation Testing

Tasks:

1. Execute Conversation A.
2. Verify all persisted records.
3. Close Conversation A.
4. Start Conversation B independently.
5. Do not provide Conversation A's messages or summary.
6. Resolve the same project.
7. Recover all expected records.
8. Verify evidence references.
9. Identify the last verified action.
10. Identify the next valid action.
11. Make a new authorized change.
12. Verify that change in persistent storage.
13. Repeat retrieval in another fresh session.

Dependencies: M1–M4.

Acceptance criteria:

- Conversation B recovers the exact expected state.
- No previous conversation context is required.
- The system identifies the correct last verified action.
- The next action is consistent with the recovered state.
- The new change is committed and verifiable.
- A third session can recover Conversation B's change.

Verification:

Independent session IDs, independent conversation contexts, persistent database inspection, event and transaction references.

Completion condition:

The full mandatory acceptance scenario passes.

## M6 — Production Hardening

**Type:** Architecture + Implementation + Operations

Tasks:

1. Full role and permission model.
2. Retention and deletion policy.
3. Backup and restore.
4. Schema migration framework.
5. Operational monitoring.
6. Audit and access logging.
7. Artifact storage lifecycle.
8. Search.
9. Reporting consistency.
10. External integration recovery.
11. Performance and load testing.
12. Deployment and rollback procedures.

Dependencies: M1–M5 and relevant owner decisions.

Acceptance criteria:

Production security, recovery, observability, and operational requirements are demonstrated.

Completion condition:

The system satisfies an approved production readiness checklist.

---

# 12. First Vertical Slice Specification

The first vertical slice must combine real Project Management behavior with real Persistent Memory.

It must not be a memory-only demonstration.

## 12.1 Scope

Implement only:

- One project.
- One objective.
- One approved decision.
- One task.
- One evidence record.
- Two independent sessions.
- One subsequent authorized project change.

Do not implement the complete planning, scheduling, reporting, or agent ecosystem yet.

## 12.2 Conversation A

Input:

The user asks to initialize a project and manage its first objective.

Operations:

1. Create stable project ID.
2. Create session A.
3. Create project record.
4. Create objective.
5. Propose decision.
6. Record explicit approval.
7. Create task.
8. Register evidence.
9. Commit all accepted changes.
10. Verify the resulting transaction and event sequence.
11. Persist session A completion.

Expected persisted state:

```text
Project: ACTIVE

Objective:
  objective_id: OBJ-001
  status: ACTIVE

Decision:
  decision_id: DEC-001
  status: APPROVED

Task:
  task_id: TASK-001
  status: READY

Evidence:
  evidence_id: EVD-001
  verification_status: VERIFIED or USER_REPORTED,
  according to the actual source

Session:
  session_id: SESSION-A
  status: COMPLETED
```

Evidence must not be classified as VERIFIED unless its source was actually checked.

## 12.3 Conversation B

Start an independent conversation.

It must not inherit Conversation A's conversation context or session summary.

Operations:

1. Create session B.
2. Resolve the same project ID.
3. Retrieve current memory.
4. Validate integrity.
5. Reconstruct project state.
6. Retrieve objective.
7. Retrieve approved decision.
8. Retrieve task.
9. Resolve evidence.
10. Retrieve previous session.
11. Explain the last verified project action.
12. Identify the next valid project-management action.
13. Propose a new authorized task update or project change.
14. Validate current versions and permissions.
15. Persist the new change.
16. Verify the commit/transaction.
17. Complete session B.

## 12.4 Conversation C verification

A third independent session should retrieve the project again.

It must recover:

- Original objective.
- Original approved decision.
- Original task.
- Original evidence.
- Conversation B's new change.
- Correct event ordering.
- Correct last verified action.

This third session proves that Conversation B did not merely use transient data from the request.

## 12.5 Vertical-slice success condition

The vertical slice passes only if:

**A writes → B independently recovers → B correctly continues management → C independently recovers B's change.**

A successful write in A alone is not success.

A successful retrieval in B without a new persisted change is incomplete.

A new change in B without independent recovery in C is also incomplete.

---

# 13. Acceptance and Test Matrix

| ID | Test | Expected result | Verification |
|---|---|---|---|
| INT-001 | Initialize project | Stable project identity created | Database inspection |
| INT-002 | Create objective | Objective and event persisted | Transaction/event inspection |
| INT-003 | Approve decision | Approval event and projection agree | Event replay |
| INT-004 | Create task | Task and event persisted | Database inspection |
| INT-005 | Register evidence | Evidence provenance and reference validate | Evidence resolution |
| INT-006 | Independent session B | Correct state recovered | Fresh session |
| INT-007 | Session C recovery | B's change recovered | Third fresh session |
| INT-008 | Missing memory service | Continuity not established | Failure injection |
| INT-009 | Corrupt snapshot | Integrity failure detected | Hash corruption test |
| INT-010 | Event sequence gap | Reconstruction rejected or explicitly degraded | Event integrity test |
| INT-011 | Duplicate update retry | No duplicate logical event | Idempotency test |
| INT-012 | Same-record concurrency | Stale update rejected | Concurrent writer test |
| INT-013 | Different-record concurrency | Both valid updates persist | Concurrent writer test |
| INT-014 | Cross-project reference | Rejected | Referential integrity test |
| INT-015 | Unauthorized project access | Access denied | Authorization test |
| INT-016 | Rejected decision | Not presented as approved | State reconstruction |
| INT-017 | Superseded decision | Original preserved, new decision active | Event replay |
| INT-018 | Interrupted session | Recovery identifies last committed state | Failure injection |
| INT-019 | Crash after commit before response | Retry detects existing update | Idempotency/reconciliation |
| INT-020 | Stale agent proposal | Proposal rejected and refreshed | Version check |
| INT-021 | Schema migration | Explicit migration or rejection | Migration test |
| INT-022 | Summary contradicts state | Authoritative structured state wins | Conflict test |
| INT-023 | Failed final write | Session not marked COMPLETED | Session lifecycle test |
| INT-024 | Evidence unavailable | Evidence reported unresolved, not verified | Evidence validation |

Each executed test must produce:

- Test ID.
- Implementation version.
- Initial state.
- Operation.
- Expected result.
- Actual result.
- Transaction or commit reference.
- Verification output.
- Timestamp.
- Pass/fail.

A test specification is not a test result.

A successful CI run is not proof of independent cross-conversation continuity.

---

# 14. Critical Reliability and Security Decisions

## 14.1 Atomicity

One accepted domain command must persist:

- Immutable event.
- Current-state projection.
- Record version update.
- Project sequence update.
- Idempotency result.

These must be committed in one database transaction.

If any part fails, the entire transaction rolls back.

## 14.2 Event ordering and snapshots

The project sequence is allocated transactionally.

A snapshot records the exact sequence it represents.

A snapshot must never claim to include events that were not committed.

Historical reconstruction is:

```text
Valid Snapshot at Sequence N
        +
Committed Events N+1 ... Current Sequence
        =
Current Reconstructed State
```

The event history remains the historical record.

## 14.3 GitHub branch concurrency

If the GitHub POC is used:

- Read the exact branch head SHA.
- Build the complete memory update.
- Create the commit.
- Move the branch only if the expected previous head is still current.
- On conflict, reload and rebuild.
- Never silently force-overwrite another session's changes.

The exact GitHub ref-update mechanism must be tested before relying on it for optimistic locking.

The current public AI-AGENT repository must not be used as private project memory.

## 14.4 Idempotency

Every logical command has an idempotency key.

A retry must return the original result if the command already committed.

A timeout does not justify creating a new event ID for the same logical operation.

## 14.5 Project isolation and authorization

Every project-scoped record and relationship must include or enforce project identity.

Use composite project-scoped foreign keys where applicable.

The service must validate project membership and permissions on every read and write.

A valid project ID is not authorization.

## 14.6 Schema versioning

Every persisted record has a schema version.

Migrations must be:

- Explicit.
- Versioned.
- Testable.
- Reversible where feasible.
- Recorded in migration history.

Unknown schema versions must not be silently interpreted as current records.

## 14.7 Corruption and recovery

The system must detect:

- Missing events.
- Duplicate sequences.
- Broken references.
- Invalid hashes.
- Invalid supersession links.
- Corrupt snapshots.
- Inconsistent projections.

Recovery uses a known valid snapshot and event replay.

The recovery operation itself must be auditable.

## 14.8 Interrupted sessions

Session completion is a durable state transition.

If the session stops before persistence, its last uncommitted proposal remains uncommitted.

If the session stops after persistence but before receiving a response, the next session must reconcile the idempotency key and committed transaction.

The system must distinguish:

- Not attempted.
- Attempted.
- Committed.
- Failed.
- Outcome unknown.
- Recovered.

## 14.9 Concurrent conversations

Two independent conversations may work on the same project.

Each has its own session ID and context snapshot.

Before a write, the system validates the expected sequence and record versions.

Non-conflicting updates may proceed.

Conflicting updates require explicit reconciliation.

## 14.10 Stale agent proposals

An agent proposal is tied to the context snapshot and record versions used to generate it.

If the project changes before application, the proposal is stale.

The Domain Engine rejects it and requests a fresh proposal using the new state.

## 14.11 Privacy and secrets

Do not store:

- Passwords.
- API tokens.
- Private keys.
- Authentication cookies.
- Unnecessary personal information.

Conversation archives must follow the approved retention policy.

The first implementation should store structured session records and references rather than automatically copying entire raw transcripts.

Retention and deletion rules remain subject to DEC-03.

---

# 15. Risk Register

| ID | Risk | Impact | Mitigation | Priority |
|---|---|---|---|---|
| R-001 | Memory is unavailable at session startup | Project continuity failure | Mandatory startup gate and explicit failure state | P0 |
| R-002 | AI acts on stale context | Incorrect project changes | Expected versions and sequence validation | P0 |
| R-003 | State and event diverge | Corrupt project history | Atomic transactions | P0 |
| R-004 | Duplicate writes after timeout | Duplicate tasks or decisions | Idempotency and reconciliation | P0 |
| R-005 | Cross-project data leakage | Security breach | Project-scoped authorization and constraints | P0 |
| R-006 | Public repository stores private memory | Confidentiality breach | Separate private storage and access review | P0 |
| R-007 | Conversation summary is mistaken for truth | False project status | Structured records and evidence hierarchy | P0 |
| R-008 | Concurrent conversations overwrite changes | Lost updates | Optimistic concurrency and conflict resolution | P0 |
| R-009 | Snapshot is inconsistent | Incorrect recovery | Sequence watermark and integrity checks | P1 |
| R-010 | Evidence source disappears | Unverifiable claims | Content hashes, provenance, and artifact lifecycle | P1 |
| R-011 | Schema changes break old records | Failed reconstruction | Versioned migration | P1 |
| R-012 | Interrupted external operation is duplicated | Unintended external effects | Operation IDs, fencing, and reconciliation | P1 |
| R-013 | Excessive architecture scope delays proof | Delivery failure | Narrow vertical slice | P1 |
| R-014 | Retention rules remain undefined | Privacy and compliance exposure | Owner decision DEC-03 | P1 |
| R-015 | GitHub API or database unavailable | Temporary continuity loss | Recovery and availability policy | P1 |

---

# 16. Unresolved Owner Decisions

The five existing decisions are preserved unchanged.

| ID | Existing decision title | Status |
|---|---|---|
| DEC-01 | Product Interface and Operating Model | UNRESOLVED |
| DEC-02 | Technology Stack and Hosting Environment | UNRESOLVED |
| DEC-03 | User Model, Roles, and Data Governance | UNRESOLVED |
| DEC-04 | GitHub Integration Permissions and Approval Policy | UNRESOLVED |
| DEC-05 | Automation Scope and Operational Service Levels | UNRESOLVED |

The integrated architecture does not silently approve any of these decisions.

### Implementation implications

- DEC-01 affects how projects are selected and resumed.
- DEC-02 affects database, hosting, storage, and deployment.
- DEC-03 affects authorization, privacy, retention, and deletion.
- DEC-04 affects repository access and GitHub write permissions.
- DEC-05 affects automated operations, recovery monitoring, and service levels.

The recommendation to use a small relational Memory Service is a proposed technical direction, not an owner decision.

---

# 17. Implementation Readiness Assessment

## 17.1 Current status

| Capability | Classification |
|---|---|
| Project Manager operating skill | VERIFIED as installed skill content |
| Persistent Memory architecture proposal | VERIFIED as repository document |
| Integrated architecture in this document | PROPOSED |
| Stable project identity implementation | UNKNOWN |
| Memory database implementation | UNKNOWN |
| Immutable event store implementation | UNKNOWN |
| Transactional state/event writes | UNKNOWN |
| Mandatory startup loader | UNKNOWN |
| Cross-conversation recovery | UNKNOWN |
| Domain Engine integration | UNKNOWN |
| Evidence registry implementation | UNKNOWN |
| Concurrency protection | UNKNOWN |
| Automated acceptance tests | UNKNOWN |
| Independent Conversation A/B/C proof | NOT EXECUTED |

## 17.2 Architecture readiness

The architecture is sufficiently defined to begin a focused implementation design and contract review.

However, the previous adversarial findings must be addressed in the implementation.

The architecture is not a production approval.

## 17.3 Implementation readiness

The repository inspection does not establish a working implementation of the integrated system.

No implementation or tests are claimed in this assessment.

The first coding milestone should be the Memory Service and its minimal Domain Engine integration.

Do not begin with a large autonomous agent system.

---

# 18. Final Recommendation

The smallest real implementation should be:

**One deployable backend application, one transactional persistent database, one Memory Service, one minimal Project Domain Engine, and one mandatory session recovery path.**

Implement only these domain records first:

1. Project.
2. Objective.
3. Decision.
4. Task.
5. Evidence.
6. Session.
7. Event.
8. Snapshot.

Then execute this proof:

```text
CONVERSATION A
    |
    | Initialize project
    | Create objective
    | Approve decision
    | Create task
    | Register evidence
    | Commit transaction
    | Verify durable state
    |
    v
PERSISTENT MEMORY
    |
    | Conversation A ends
    | No conversational context is carried forward
    |
    v
CONVERSATION B
    |
    | Resolve same project
    | Load and validate memory
    | Recover objective, decision, task, evidence
    | Explain last verified action
    | Identify next valid action
    | Make authorized change
    | Commit transaction
    |
    v
PERSISTENT MEMORY
    |
    v
CONVERSATION C
    |
    | Independently retrieve project
    | Verify Conversation B's change
    |
    v
ACCEPTANCE PASSED
```

The implementation must prove:

- Durable storage.
- Atomic state/event updates.
- Stable project identity.
- Independent conversation recovery.
- Evidence traceability.
- Stale-write rejection.
- Idempotent retries.
- Honest failure behavior.

## Final answer to the central question

The first thing to build is not a sophisticated AI agent.

It is a small integrated Project Management Engine whose every accepted operation passes through a real Persistent Memory Service.

The first successful product demonstration must show that:

**Conversation A creates and manages project state, Conversation B independently recovers that state and continues managing it, and Conversation C independently verifies Conversation B's changes.**

That is the smallest implementation that proves the product's defining promise.

**Architecture status:** PROPOSED — NOT APPROVED  
**Implementation status:** NOT VERIFIED  
**First milestone:** Persistent Memory + Minimal Project Domain Engine  
**First acceptance gate:** Independent A → B → C continuity test  
**DEC-01 through DEC-05:** PRESERVED UNCHANGED
