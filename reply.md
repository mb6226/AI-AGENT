# Persistent Project Memory and Cross-Conversation Continuity Architecture

**Product:** AI Project Manager  
**Architecture status:** PROPOSED — NOT APPROVED  
**Document type:** Architecture Extension to Corrected Technical Architecture v0.2  
**Priority:** CORE PRODUCT CAPABILITY — MANDATORY  
**Implementation status:** NOT VERIFIED  
**External modifications:** None

---

# 1. Executive Architecture Decision

Persistent Project Memory shall be implemented as an explicit, durable, independently retrievable subsystem.

The AI model's implicit memory, previous conversation context, prompt instructions, and generated summaries shall never be treated as authoritative persistent project storage.

The system must be able to:

1. Identify a project independently of the current conversation.
2. Retrieve its latest authoritative state.
3. Reconstruct the relevant history.
4. distinguish current decisions from rejected and superseded decisions.
5. Recover tasks, milestones, blockers, risks, evidence, and reports.
6. Resume work without requiring the user to repeat previous project history.
7. Detect missing, stale, contradictory, or corrupted memory.
8. Record new project information without silently overwriting historical records.
9. Explain which source supports every important recovered fact.
10. Report honestly when continuity cannot be established.

## 1.1 Core architectural rule

**The project memory repository is the authoritative persistent record of project state.**

The AI model is a consumer and processor of that record. It is not the record itself.

A conversation is a temporary working session.

A project persists independently of any conversation.

## 1.2 Required architecture

The memory subsystem consists of:

- Project Identity Registry
- Persistent Memory Repository
- Immutable Memory Event Store
- Current Project Snapshot
- Structured Project Registers
- Evidence and Artifact Registry
- Conversation Session Archive
- Search and Retrieval Service
- Memory Integrity Validator
- Session Initialization Protocol
- Session Update and Recovery Protocol
- Memory Synchronization Controller

The memory subsystem must be independently retrievable before any project-related work begins.

---

# 2. Memory Architecture and Storage Boundaries

Not every piece of information belongs in the same storage format.

The architecture uses four primary storage categories.

## 2.1 Category A — Structured authoritative project state

This category contains information that must be directly queryable and machine-verifiable.

Examples:

- Project identity
- Project configuration
- Objectives
- Scope and exclusions
- Constraints
- Decisions
- Tasks
- Milestones
- Dependencies
- Ownership
- Risks
- Issues
- Blockers
- Current status
- Baselines
- Active approvals
- Project membership and permissions

Storage format:

- JSON or relational records
- Explicit identifiers
- Version numbers
- Controlled status values
- Typed relationships
- Validation rules

Structured records are authoritative for current project state.

A generated narrative summary cannot replace them.

## 2.2 Category B — Immutable historical records

This category contains facts about what happened.

Examples:

- A decision was approved.
- A decision was rejected.
- A task changed from IN_PROGRESS to DONE.
- A task was reopened.
- A test failed.
- A test subsequently passed.
- A blocker was created.
- A blocker was resolved.
- A decision was superseded.
- A scope change was accepted.
- An assessment was overridden.
- An external operation was attempted.

Historical records are append-only.

Corrections create new records that explicitly supersede or correct previous records.

Historical records are not silently edited or deleted to represent a new state.

## 2.3 Category C — Searchable knowledge documents

This category contains information that is useful for contextual retrieval but is not itself authoritative state.

Examples:

- Architecture documents
- Technical specifications
- Meeting notes
- Research summaries
- Design discussions
- Troubleshooting notes
- Retrospectives
- Project explanations
- Long-form decision rationale

These documents must have:

- Stable IDs
- Versions
- Source references
- Project identity
- Creation and update metadata
- Status
- Relationships to authoritative records

Semantic search may retrieve these documents.

Semantic search must not independently determine the current project state.

## 2.4 Category D — Conversation and session archive

This category records what happened in each AI Project Manager session.

It includes:

- Session identity
- Project identity
- Start and end timestamps
- User objectives for the session
- Recovered project context
- Important new information
- Decisions proposed or confirmed
- Actions taken
- Evidence obtained
- Unresolved questions
- Memory updates committed
- Memory update failures
- Last verified project state
- Next valid action

A session summary is not a replacement for the underlying evidence.

Where the original conversation or an exact source artifact is available and retention is authorized, preserve a reference to it.

Do not assume that a summary contains every fact from the original conversation.

---

# 3. Persistent Memory Data Model

## 3.1 Project identity

Every project must have an immutable `project_id`.

Project names and repository names are not sufficient identifiers because they may change or collide.

Example:

```json
{
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "project_identity",
  "name": "AI Project Manager",
  "description": "Evidence-driven AI project management system",
  "status": "PRE_IMPLEMENTATION",
  "created_at": "2026-12-05T00:00:00Z",
  "created_by": "user",
  "primary_repository": {
    "provider": "github",
    "repository": "mb6226/AI-AGENT"
  },
  "memory_schema_version": "1.0.0",
  "current_snapshot_id": "snp_000001",
  "current_memory_sequence": 0
}
```

The example is a schema illustration, not evidence that these values have been written to a repository.

## 3.2 Common memory record envelope

Every structured memory record must use a common metadata envelope.

```json
{
  "id": "mem_000001",
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "decision",
  "schema_version": "1.0.0",

  "created_at": "2026-12-05T00:00:00Z",
  "created_by": "user",

  "updated_at": null,
  "updated_by": null,

  "version": 1,
  "status": "ACTIVE",

  "source": {
    "source_type": "conversation",
    "conversation_id": "conv_000001",
    "session_id": "ses_000001",
    "message_reference": "message_000123"
  },

  "evidence_refs": [],

  "relationships": {
    "parent_ids": [],
    "related_ids": []
  },

  "supersedes": null,
  "superseded_by": null,

  "content_hash": "sha256:...",
  "provenance_status": "USER_REPORTED"
}
```

### Required rules

- `id` is globally unique.
- `project_id` is mandatory.
- `record_type` is controlled.
- `schema_version` is mandatory.
- Creation metadata is immutable.
- Current status is a projection of historical transitions.
- Historical changes create new events.
- `content_hash` covers the canonical record content.
- Evidence references must resolve to records within the same project.
- A record cannot supersede a record belonging to another project.
- A record cannot silently change its provenance classification.

The common envelope does not replace operation-specific validation.

## 3.3 Decision schema

Decisions are first-class persistent records.

```json
{
  "id": "dec_000001",
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "decision",
  "schema_version": "1.0.0",

  "title": "Use repository-backed memory for the initial POC",

  "decision_status": "PROPOSED",

  "context": "The system requires continuity across independent conversations.",

  "options_considered": [
    "GitHub-backed memory repository",
    "Database-backed memory service"
  ],

  "selected_option": null,

  "rationale": [],

  "decision_owner": "UNASSIGNED",

  "effective_from": null,

  "review_conditions": [],

  "evidence_refs": [],

  "supersedes": null
}
```

Allowed decision statuses:

- PROPOSED
- APPROVED
- REJECTED
- SUPERSEDED
- WITHDRAWN
- EXPIRED

A rejected decision remains in history.

A superseded decision remains in history.

Neither may be presented as the current approved decision.

## 3.4 Task schema

```json
{
  "id": "tsk_000001",
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "task",
  "schema_version": "1.0.0",

  "title": "Implement persistent memory repository",

  "description": "Implement durable project memory and retrieval.",

  "status": "BACKLOG",

  "priority": "P0",

  "owner": "UNASSIGNED",

  "milestone_id": null,

  "dependency_ids": [],

  "acceptance_criteria": [],

  "evidence_refs": [],

  "created_at": "2026-12-05T00:00:00Z",

  "version": 1
}
```

Allowed task states:

- BACKLOG
- READY
- IN_PROGRESS
- BLOCKED
- IN_REVIEW
- DONE
- CANCELLED

A task is DONE only when its acceptance criteria have supporting evidence.

The task record is the current projection.

Every state change is recorded separately in immutable history.

## 3.5 Evidence schema

```json
{
  "id": "evd_000001",
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "evidence",
  "schema_version": "1.0.0",

  "evidence_type": "test_result",

  "title": "Memory recovery acceptance test",

  "source": {
    "source_type": "test_execution",
    "source_id": "test_run_000001"
  },

  "location": {
    "repository_path": "evidence/tests/memory-recovery.json",
    "external_url": null
  },

  "content_hash": "sha256:...",

  "observed_at": "2026-12-05T00:00:00Z",

  "recorded_at": "2026-12-05T00:00:00Z",

  "verification_status": "UNVERIFIED",

  "supersedes": null
}
```

Evidence types include:

- TEST_RESULT
- SOURCE_CODE_REFERENCE
- COMMIT_REFERENCE
- DOCUMENT
- REPORT
- EXTERNAL_RESOURCE
- USER_CONFIRMATION
- CONVERSATION_REFERENCE
- EXECUTION_LOG
- SCREENSHOT
- OTHER

Evidence must distinguish:

- when something happened;
- when the system learned about it;
- where the evidence originated;
- whether the evidence was independently verified.

A generated summary is not a test result.

A user statement that a test passed is not equivalent to an observed test execution.

## 3.6 Session schema

```json
{
  "id": "ses_000001",
  "project_id": "prj_01JPM000000000000000001",
  "record_type": "conversation_session",
  "schema_version": "1.0.0",

  "conversation_id": "conv_000001",

  "started_at": "2026-12-05T00:00:00Z",
  "ended_at": null,

  "session_status": "OPEN",

  "startup_snapshot_id": "snp_000001",

  "recovered_memory_sequence": 0,

  "session_objective": [],

  "changes_proposed": [],

  "changes_committed": [],

  "evidence_created": [],

  "unresolved_items": [],

  "last_verified_state": null,

  "next_valid_action": null,

  "shutdown_status": "NOT_STARTED"
}
```

Allowed session statuses:

- OPEN
- ACTIVE
- INTERRUPTED
- COMPLETED
- RECOVERY_REQUIRED

A session may be interrupted.

The project memory must remain recoverable even if the session never reaches its shutdown protocol.

---

# 4. GitHub-Backed Persistent Memory for the Initial POC

## 4.1 Recommendation

Use a private GitHub repository as the initial durable memory store.

This is a POC storage choice, not a final production technology decision.

The repository provides:

- durable versioned storage;
- reviewable changes;
- commit history;
- branch protection;
- recovery through previous commits;
- structured files;
- auditable memory changes;
- stable references to source artifacts.

GitHub is not itself the memory architecture.

The memory architecture must define schemas, consistency, retrieval, provenance, conflict handling, and recovery independently of the storage provider.

## 4.2 Proposed repository structure

```text
project-memory/
│
├── memory-manifest.json
├── schema-registry.json
│
├── projects/
│   └── <project_id>/
│       │
│       ├── project.json
│       ├── manifest.json
│       │
│       ├── snapshots/
│       │   ├── latest.json
│       │   └── archive/
│       │
│       ├── state/
│       │   ├── objectives.json
│       │   ├── scope.json
│       │   ├── constraints.json
│       │   ├── decisions.json
│       │   ├── tasks.json
│       │   ├── milestones.json
│       │   ├── dependencies.json
│       │   ├── risks.json
│       │   ├── issues.json
│       │   └── blockers.json
│       │
│       ├── history/
│       │   ├── events/
│       │   ├── corrections/
│       │   └── supersessions/
│       │
│       ├── evidence/
│       │   ├── registry.json
│       │   └── references/
│       │
│       ├── reports/
│       │   ├── registry.json
│       │   └── archive/
│       │
│       ├── documents/
│       │   ├── architecture/
│       │   ├── research/
│       │   ├── meeting-notes/
│       │   └── technical-notes/
│       │
│       ├── sessions/
│       │   ├── registry.json
│       │   └── archive/
│       │
│       ├── indexes/
│       │   ├── decisions.json
│       │   ├── tasks.json
│       │   ├── evidence.json
│       │   └── documents.json
│       │
│       └── integrity/
│           ├── checksums.json
│           └── validation-results/
│
└── recovery/
    ├── checkpoints/
    └── recovery-log.json
```

## 4.3 Root manifest

The root manifest identifies available projects and the memory schema version.

```json
{
  "manifest_version": "1.0.0",
  "memory_repository_id": "memory_repo_001",
  "created_at": "2026-12-05T00:00:00Z",

  "projects": [
    {
      "project_id": "prj_01JPM000000000000000001",
      "path": "projects/prj_01JPM000000000000000001/",
      "status": "ACTIVE",
      "manifest_version": 1
    }
  ]
}
```

The project manifest is authoritative for that project's memory state.

## 4.4 Project manifest

```json
{
  "project_id": "prj_01JPM000000000000000001",

  "manifest_version": 1,

  "memory_schema_version": "1.0.0",

  "current_snapshot": "snapshots/latest.json",

  "current_memory_sequence": 42,

  "last_committed_event": "evt_000042",

  "last_verified_session": "ses_000010",

  "last_verified_state_at": "2026-12-05T00:00:00Z",

  "active_task_count": 8,

  "active_blocker_count": 2,

  "active_risk_count": 3,

  "integrity_status": "VALID",

  "last_integrity_check": "2026-12-05T00:00:00Z"
}
```

These values are illustrative.

The manifest must be updated atomically with the snapshot and event records it references.

## 4.5 Event schema

Each meaningful project change creates an immutable event.

```json
{
  "event_id": "evt_000042",

  "project_id": "prj_01JPM000000000000000001",

  "sequence": 42,

  "event_type": "TASK_STATUS_CHANGED",

  "aggregate_type": "task",

  "aggregate_id": "tsk_000001",

  "aggregate_version": 2,

  "event_index": 1,

  "recorded_at": "2026-12-05T00:00:00Z",

  "valid_time": "2026-12-05T00:00:00Z",

  "actor": {
    "type": "user",
    "id": "user_001"
  },

  "source_session_id": "ses_000010",

  "source_reference": "message_000123",

  "previous_value": {
    "status": "IN_PROGRESS"
  },

  "new_value": {
    "status": "DONE"
  },

  "evidence_refs": [
    "evd_000100"
  ],

  "correlation_id": "corr_000001",

  "supersedes_event_id": null,

  "content_hash": "sha256:..."
}
```

### Event invariants

- Events are append-only.
- `sequence` is monotonic within a project.
- Multiple events from one aggregate transition may share the same aggregate version.
- `event_index` distinguishes events within that transition.
- Duplicate event identities are rejected.
- Corrections are new events.
- Historical events are never silently rewritten.
- Each event is attributable to a source session, actor, or system process.

For the GitHub POC, the repository commit is the atomic persistence boundary.

All records belonging to one memory update must be committed together.

Do not treat independently uploaded files as an atomic memory transaction.

## 4.6 Snapshot schema

A snapshot is a materialized view of project state at a known event sequence.

```json
{
  "snapshot_id": "snp_000010",

  "project_id": "prj_01JPM000000000000000001",

  "memory_sequence": 42,

  "created_at": "2026-12-05T00:00:00Z",

  "schema_version": "1.0.0",

  "source_manifest_version": 41,

  "state": {
    "project_status": "PRE_IMPLEMENTATION",

    "active_decisions": [],

    "active_tasks": [],

    "active_milestones": [],

    "active_risks": [],

    "active_issues": [],

    "active_blockers": [],

    "current_baseline": null
  },

  "evidence_watermark": 100,

  "source_event_ids": [
    "evt_000001",
    "evt_000042"
  ],

  "state_hash": "sha256:..."
}
```

A snapshot is not the historical source of truth.

It is a reconstructable projection.

The event history remains authoritative.

A snapshot must identify exactly which events it includes.

---

# 5. GitHub Storage Transaction and Concurrency Model

GitHub-backed memory has different consistency properties from a relational database.

The POC must account for them explicitly.

## 5.1 Atomic memory update

A memory update must produce one Git commit containing:

1. New immutable event records.
2. New or corrected structured records.
3. Updated current-state projections.
4. New snapshot.
5. Updated project manifest.
6. Updated integrity metadata.

The commit is the unit of memory publication.

A session must not report a memory update as committed until the repository confirms the commit and the resulting branch reference.

## 5.2 Optimistic concurrency

Each writer reads the current branch reference and manifest version.

It prepares a new commit based on that exact parent.

The branch update must use the expected previous commit SHA.

If another session updates the branch first, the update must fail as a conflict.

The losing session must:

1. Reload the latest manifest.
2. Reload the latest snapshot.
3. Read events added by the winning session.
4. Revalidate its proposed changes.
5. Rebuild its update.
6. Retry against the new parent.

It must not overwrite the winning session's changes.

## 5.3 Concurrent updates

Two sessions may update different tasks.

Those updates can be merged if they do not conflict semantically.

Two sessions may also attempt to change the same decision or task.

In that case:

- preserve both proposed events;
- do not silently select one;
- detect the conflicting expected version;
- reject or hold the stale update;
- require domain-level conflict resolution.

A Git merge conflict is not the same as a business conflict.

The memory service must detect both.

## 5.4 Duplicate records

Each event and memory record has an immutable ID.

The system must reject duplicate IDs.

A retry must reuse the original idempotency key rather than create a new logical event.

Recommended idempotency identity:

`project_id + session_id + update_id`

The same logical update must not be committed twice merely because a tool call timed out.

## 5.5 GitHub limitations

GitHub is suitable for the initial POC, but it is not a full memory database.

Known limitations include:

- no relational FK enforcement;
- no native multi-record transaction API equivalent to a database transaction;
- concurrency conflicts on branch updates;
- file-based query limitations;
- semantic retrieval requires a separate index;
- repository history can become large;
- large binary artifacts require separate storage decisions;
- GitHub availability and API limits affect memory access.

Therefore, the POC must implement its own schema validation, integrity checks, locking/conflict handling, and recovery.

---

# 6. Future Production Memory Service

The production architecture should preserve the same logical memory contract while replacing GitHub as the primary storage engine.

## 6.1 Proposed components

| Component | Responsibility |
|---|---|
| Project Identity Service | Stable project identity and project membership |
| Memory API | Read/write interface for project memory |
| Relational Database | Structured current state and relationships |
| Immutable Event Store | Historical project changes |
| Object Storage | Large evidence and document artifacts |
| Search Index | Full-text and semantic retrieval |
| Snapshot Service | Rebuildable project snapshots |
| Integrity Service | Schema, hash, and relationship validation |
| Session Service | Session lifecycle and continuity |
| Memory Retrieval Service | Context selection and provenance |
| Synchronization Service | External and repository synchronization |

## 6.2 Production storage model

Use the existing architecture's relational primary state plus append-only history model.

Add:

- `memory_records`
- `memory_events`
- `memory_snapshots`
- `memory_snapshot_items`
- `memory_sessions`
- `memory_session_updates`
- `memory_documents`
- `memory_document_versions`
- `memory_evidence_links`
- `memory_retrieval_logs`
- `memory_integrity_checks`
- `memory_conflicts`
- `memory_sync_checkpoints`

Every project-scoped table must use project-scoped composite foreign keys.

For example:

`FOREIGN KEY (project_id, snapshot_id) REFERENCES memory_snapshots(project_id, id)`

A project cannot reference another project's memory records, snapshots, sessions, or evidence.

## 6.3 Database and search separation

The relational database is authoritative for:

- current task state;
- active decisions;
- milestones;
- dependencies;
- project configuration;
- risks and blockers;
- record relationships;
- memory sequence;
- session status.

The immutable event store is authoritative for:

- historical transitions;
- corrections;
- supersessions;
- session update events;
- provenance.

The search index is non-authoritative.

It may be deleted and rebuilt from structured records and documents.

A search result must always resolve to an authoritative record or document version.

---

# 7. Mandatory Session Initialization Protocol

This is a mandatory protocol, not an optional prompt suggestion.

Every project-related session must pass through initialization before the agent performs project work.

## 7.1 Session startup sequence

### Step 1 — Resolve project identity

Identify the intended project using:

- explicit project ID;
- repository identity;
- a unique registered project alias;
- or an unambiguous project selection.

If multiple projects match, ask the user to identify the project.

Never infer project identity from a similar project name alone.

### Step 2 — Load root memory manifest

Retrieve:

- repository identity;
- project registry;
- project manifest;
- schema version;
- current memory sequence;
- current snapshot reference.

If the manifest cannot be retrieved, continuity is not established.

### Step 3 — Validate memory integrity

Check:

- manifest structure;
- schema compatibility;
- snapshot existence;
- snapshot hash;
- latest event sequence;
- event identity uniqueness;
- event sequence continuity;
- project ID consistency;
- referenced record existence;
- supersession relationships.

A failed integrity check must be reported.

Do not silently skip missing records.

### Step 4 — Load latest snapshot

Load the latest valid snapshot.

Verify that its memory sequence matches the manifest.

If it does not, attempt deterministic reconstruction from the last known valid snapshot and subsequent events.

If reconstruction fails, report the failure.

### Step 5 — Load active registers

Load:

- active objectives;
- current scope;
- constraints;
- active decisions;
- tasks;
- milestones;
- dependencies;
- risks;
- issues;
- blockers;
- current baselines;
- outstanding approvals;
- unresolved conflicts.

### Step 6 — Load relevant evidence

Retrieve evidence associated with:

- active tasks;
- current decisions;
- unresolved blockers;
- latest reports;
- latest verified milestones;
- the user's current request.

Verify evidence references and hashes where supported.

Do not treat an unverified reference as verified evidence.

### Step 7 — Load previous sessions

Retrieve:

- most recent completed session;
- most recent interrupted session;
- latest committed session update;
- unresolved actions;
- last verified state;
- pending memory writes.

The latest session summary is useful context, not an authoritative replacement for project state.

### Step 8 — Detect contradictions and stale records

Check for:

- conflicting active decisions;
- tasks whose dependencies are inconsistent;
- superseded decisions presented as active;
- stale evidence;
- unverified test claims;
- outdated snapshots;
- incomplete session updates;
- unresolved external operations;
- inconsistent task and milestone state.

### Step 9 — Establish recovered context

Produce a concise context report.

It must include:

- project identity;
- memory repository and snapshot reference;
- recovered memory sequence;
- integrity status;
- current project status;
- active milestone;
- active tasks;
- blockers;
- top risks;
- relevant decisions;
- latest verified evidence;
- last verified action;
- interrupted or incomplete session;
- next valid action.

### Step 10 — Authorize project work

Only after successful initialization may the agent proceed with actions that depend on project history.

If memory is unavailable, the agent may answer general questions, but must not claim project continuity or act as though it recovered authoritative project state.

## 7.2 Mandatory startup result

The agent must produce one of these states:

- `CONTINUITY_ESTABLISHED`
- `CONTINUITY_ESTABLISHED_WITH_WARNINGS`
- `CONTINUITY_NOT_ESTABLISHED`
- `MEMORY_INTEGRITY_FAILURE`
- `PROJECT_IDENTITY_AMBIGUOUS`

Example:

```text
PROJECT MEMORY RECOVERY

Project: AI Project Manager
Project ID: prj_...
Memory sequence: 42
Snapshot: snp_000010
Integrity: VALID
Continuity: ESTABLISHED

Last verified action:
...

Current blockers:
...

Relevant decisions:
...

Next valid action:
...

Warnings:
None
```

This is a generated report based on retrieved records, not an assertion based on model memory.

---

# 8. Continuous Memory Update Protocol

Memory must be updated when meaningful project changes occur.

Waiting until the end of a conversation is insufficient.

## 8.1 Update triggers

Create a memory update after:

- a new decision is approved or rejected;
- a task changes state;
- a milestone changes state;
- a risk or issue is created or resolved;
- a blocker is created or removed;
- scope changes;
- a new test result is obtained;
- evidence is added or superseded;
- a report is generated;
- an external operation changes state;
- a correction is accepted;
- a session is completed or interrupted.

## 8.2 Update transaction

Each update follows this protocol:

1. Read the current project manifest.
2. Read the current memory sequence.
3. Validate the proposed update.
4. Verify project identity.
5. Verify referenced records.
6. Verify expected record versions.
7. Create immutable event records.
8. Update structured projections.
9. Create a new snapshot when required.
10. Update integrity metadata.
11. Commit all related changes atomically.
12. Verify the resulting repository state.
13. Return the committed sequence and commit reference.

The agent must not report a change as persisted before step 12.

## 8.3 Corrections

Corrections never overwrite original facts.

Example:

Original decision:

`DEC-010 — APPROVED`

Later correction:

`DEC-011 — SUPERSEDES DEC-010`

The original decision remains accessible.

The new record explains:

- what was wrong or outdated;
- why the correction is required;
- who authorized it;
- which evidence supports it;
- when the correction became effective.

## 8.4 Session shutdown

At the end of a session:

1. Record the session objective.
2. Record meaningful changes.
3. Record actions performed.
4. Link evidence.
5. Record unresolved items.
6. Record memory commit references.
7. Record last verified project state.
8. Record the next valid action.
9. Mark the session COMPLETED only after its required memory writes are verified.

If a write fails, mark the session `RECOVERY_REQUIRED` or `INTERRUPTED`.

Never mark a session fully persisted when its final memory update failed.

---

# 9. Interrupted Session Recovery

An interrupted session must not corrupt project memory.

The architecture distinguishes:

- conversation activity;
- proposed changes;
- committed changes;
- uncommitted changes.

Only committed changes affect authoritative project state.

## 9.1 Recovery protocol

When a new session starts:

1. Find the latest session record.
2. Determine whether it completed successfully.
3. Find its last committed memory sequence.
4. Identify any update proposals without a confirmed commit.
5. Check the repository for the corresponding update ID.
6. If the update exists, verify it and mark it recovered.
7. If it does not exist, do not assume it happened.
8. Re-evaluate the proposed change against current project state.
9. Ask for confirmation if the missing change depends on user intent that cannot be established.

## 9.2 No false recovery

If the user said “the task is complete” but the system crashed before evidence and state were committed, the new session must not automatically report the task as DONE.

It should report:

- the completion was reported;
- the memory update was not confirmed;
- the task's authoritative state remains unchanged;
- the missing evidence or confirmation is required.

---

# 10. Memory Retrieval and Conflict Resolution

## 10.1 Retrieval hierarchy

Use the following order:

1. Current authoritative structured state.
2. Immutable event history.
3. Verified evidence.
4. Versioned project documents.
5. Previous session records.
6. Search-index results.
7. Conversation summaries.

The hierarchy is intentional.

A recent summary must not override an older verified decision.

A semantic search result must not override the structured current state.

## 10.2 Semantic search

Semantic search is useful for questions such as:

- Why was the architecture designed this way?
- What alternatives were previously discussed?
- Which previous session investigated this issue?
- Where was a particular technical limitation explained?

It is not authoritative for:

- whether a task is DONE;
- whether a decision is approved;
- which baseline is active;
- whether a blocker is resolved;
- whether a test passed.

Those answers must come from structured records and evidence.

## 10.3 Current versus obsolete information

Every record must have a current lifecycle state.

The system must resolve:

- ACTIVE;
- REJECTED;
- SUPERSEDED;
- WITHDRAWN;
- EXPIRED;
- ARCHIVED.

A superseded record remains retrievable but is excluded from current-state selection.

## 10.4 Contradictory reports

When two records disagree:

1. Identify both sources.
2. Compare provenance.
3. Compare recorded time and valid time.
4. Compare verification status.
5. Compare record versions.
6. Check supersession relationships.
7. Determine whether one record explicitly corrects the other.
8. If no authoritative resolution exists, report a conflict.

Do not automatically choose the newest narrative.

## 10.5 Long-term reconstruction

For a project with extensive history:

1. Load the latest valid snapshot.
2. Verify its event watermark.
3. Load subsequent events.
4. Rebuild the current state.
5. Validate record relationships.
6. Load relevant evidence.
7. Rebuild indexes if necessary.
8. Identify stale or missing external references.
9. Compare the reconstructed state with the latest snapshot.
10. Report any difference.

Snapshots are optimization artifacts.

The event history and immutable source records remain the reconstruction basis.

---

# 11. Memory Reliability and Security

## 11.1 Integrity

Every record must have a canonical content hash.

The project manifest must identify the latest committed sequence.

Snapshots must include their source event watermark and state hash.

The integrity validator must detect:

- missing events;
- duplicate IDs;
- sequence gaps;
- invalid project references;
- broken supersession links;
- invalid hashes;
- incompatible schema versions;
- missing evidence references;
- inconsistent snapshot state.

Hash verification detects accidental changes.

It does not prove that the original information was true.

## 11.2 Version control and recovery

For the GitHub POC:

- use a private repository;
- protect the authoritative branch;
- restrict write access;
- use optimistic concurrency;
- retain commit history;
- verify commits after writes;
- create periodic recovery checkpoints;
- test restoration from a prior commit.

A branch protection rule is not a substitute for application-level memory validation.

## 11.3 Access control

Memory access must be project-scoped.

The agent must verify:

- authenticated user;
- project membership;
- allowed operation;
- access to requested evidence;
- write authority;
- approval requirements.

A valid memory record does not grant permission to access or modify it.

## 11.4 Sensitive information

Do not store secrets, passwords, API tokens, private keys, or unnecessary personal data in project memory.

Conversation archives must be subject to explicit retention and privacy policy.

For the initial POC:

- store structured session summaries;
- store references to source conversations where available;
- do not automatically copy complete raw transcripts into GitHub;
- redact secrets and sensitive content;
- keep evidence references separate from credentials.

## 11.5 Retention and deletion

The architecture must distinguish:

- logical archival;
- supersession;
- legal deletion;
- operational deletion;
- backup expiration.

A correction is not a deletion.

A superseded decision is not a deleted decision.

If legally required deletion applies, the system must record the permitted deletion event without retaining prohibited content.

The detailed retention policy remains subject to DEC-03.

## 11.6 Corruption recovery

If a snapshot is corrupt:

1. Mark it invalid.
2. Retrieve the last valid snapshot.
3. Replay immutable events.
4. Rebuild current projections.
5. Recalculate hashes.
6. Compare rebuilt state with the manifest.
7. Record the recovery operation.
8. Report any unrecoverable evidence.

Do not silently replace corrupted history.

---

# 12. Mandatory Cross-Conversation Acceptance Tests

These are required tests, not tests that have already been executed.

| Test | Scenario | Required result |
|---|---|---|
| MEM-001 | Decision approved in Conversation A; new Conversation B starts | Correct decision and rationale recovered |
| MEM-002 | Task completed with evidence in Conversation A | Task remains DONE and evidence resolves in Conversation B |
| MEM-003 | Decision rejected or superseded | It is not presented as the active decision |
| MEM-004 | New conversation starts after many sessions | Current state recovered without user repeating history |
| MEM-005 | Memory repository inaccessible | Agent explicitly reports continuity not established |
| MEM-006 | Two sessions update different records concurrently | Both updates persist without loss |
| MEM-007 | Two sessions update the same record | Stale update is rejected or conflict is explicitly resolved |
| MEM-008 | Project has extensive event and session history | Snapshot plus replay reconstructs the expected state |
| MEM-009 | Two projects have similar names and different IDs | No cross-project memory is loaded |
| MEM-010 | A decision is corrected | Original record remains and correction is linked |
| MEM-011 | Session crashes before memory commit | Uncommitted change is not presented as persisted |
| MEM-012 | Session crashes after commit but before response | New session detects the committed update and does not duplicate it |
| MEM-013 | Snapshot hash is corrupted | Integrity failure detected and recovery attempted |
| MEM-014 | Event sequence contains a gap | Memory is marked inconsistent |
| MEM-015 | Search index is deleted | Structured state remains available and index can be rebuilt |
| MEM-016 | Old schema version is encountered | Explicit migration or rejection; no silent interpretation |
| MEM-017 | User lacks access to a project | Memory is not disclosed |
| MEM-018 | Session summary contradicts authoritative task state | Structured state and evidence take precedence |
| MEM-019 | Evidence reference points to another project | Validation rejects the reference |
| MEM-020 | A completed session's last update failed | Session is not marked fully persisted |

## 12.1 Required evidence for test completion

Each acceptance test must produce:

- test ID;
- test input;
- initial repository state;
- operation performed;
- resulting repository state;
- relevant commit or database transaction reference;
- expected result;
- actual result;
- verification output;
- pass/fail status;
- execution timestamp;
- implementation version.

A written test plan is not evidence that a test passed.

A successful repository write is not evidence that cross-conversation recovery works.

The test must actually start a second independent conversation or simulate a fresh session with no inherited conversation context.

---

# 13. Minimum Viable Memory Architecture for the First POC

The first POC should prove one narrow but essential capability:

**A decision and task update committed in one conversation can be recovered correctly in a separate conversation without relying on the original conversation context.**

## 13.1 POC components

| Component | Minimum responsibility |
|---|---|
| Project Registry | Resolve stable project ID |
| GitHub Memory Repository | Durable storage |
| Manifest Loader | Locate current memory |
| Snapshot Loader | Retrieve current project state |
| Event Reader | Retrieve changes after snapshot |
| Schema Validator | Validate records and versions |
| Integrity Validator | Verify IDs, hashes, sequences, and references |
| Context Builder | Produce recovered project context |
| Memory Writer | Commit new records and snapshots |
| Session Manager | Record startup, updates, and shutdown |

No vector database is required for the first POC.

No autonomous multi-agent execution is required.

No live GitHub write integration is required.

A small structured memory implementation should be proven first.

## 13.2 Minimum POC data types

Implement only:

1. Project identity
2. Project configuration
3. Objectives
4. Constraints
5. Decisions
6. Tasks
7. Evidence references
8. Immutable memory events
9. Snapshots
10. Session records

Risks, milestones, dependencies, and documents can follow once the core persistence and recovery protocol is demonstrated.

## 13.3 POC scenario

### Conversation A

1. Initialize project memory.
2. Create decision DEC-MEM-001.
3. Record its rationale.
4. Create task MEM-TASK-001.
5. Change the task status.
6. Attach test evidence.
7. Commit the memory update.
8. Verify the repository commit.
9. Complete the session.

### Conversation B

Start with no prior conversation context.

The agent must:

1. Resolve the project.
2. Load the manifest.
3. Load the latest snapshot.
4. Retrieve relevant events.
5. Verify hashes and references.
6. Recover DEC-MEM-001.
7. Recover MEM-TASK-001.
8. Verify the task's evidence.
9. Report the last verified action.
10. Identify the next valid action.

The user must not need to repeat the decision or task history.

This is the minimum proof of cross-conversation continuity.

---

# 14. Implementation Roadmap

## Phase M1 — Memory contract and repository model

Deliver:

- stable project identity;
- record envelope;
- event schema;
- snapshot schema;
- manifest schema;
- schema registry;
- repository structure;
- integrity rules.

Exit criteria:

All core records have stable IDs, project IDs, versions, provenance, and explicit relationships.

## Phase M2 — Read and recovery path

Deliver:

- project resolver;
- manifest loader;
- snapshot loader;
- event replay;
- integrity validation;
- context builder.

Exit criteria:

A fresh session can recover a project from persistent storage without relying on previous conversation context.

## Phase M3 — Write and concurrency path

Deliver:

- immutable event writer;
- structured state projection;
- snapshot writer;
- atomic repository commit;
- optimistic concurrency;
- idempotency;
- conflict detection.

Exit criteria:

Concurrent sessions cannot silently overwrite one another.

## Phase M4 — Session lifecycle

Deliver:

- mandatory startup protocol;
- session record;
- incremental updates;
- shutdown protocol;
- interrupted-session recovery.

Exit criteria:

A session interruption cannot silently lose or fabricate project state.

## Phase M5 — Evidence and historical integrity

Deliver:

- evidence registry;
- provenance;
- correction and supersession;
- hash validation;
- recovery checkpoints;
- historical reconstruction.

Exit criteria:

The system can distinguish original evidence, corrected information, and current project state.

## Phase M6 — Search and production evolution

Deliver:

- full-text search;
- optional semantic index;
- relevance ranking;
- production database memory service;
- object storage;
- multi-user access controls;
- synchronization.

Exit criteria:

Search improves retrieval without becoming an alternative source of project truth.

---

# 15. Integration With the Existing AI Project Manager Architecture

Persistent Project Memory is not a separate optional feature.

It is a foundational layer used by existing components.

## 15.1 Integration changes

| Existing architecture component | Required memory integration |
|---|---|
| Project Registry | Stable project identity and memory location |
| Domain/State Engine | Publish immutable memory events for state transitions |
| Event Store | Preserve memory history and corrections |
| Evidence Registry | Link evidence to tasks, decisions, reports, and sessions |
| Decision Management | Preserve decision rationale and supersession |
| Task Management | Persist task state and transition history |
| Scheduling Engine | Pin schedule revisions and calendar versions |
| Risk Management | Persist risk history and current state |
| Health Assessment | Preserve inputs, rulesets, evidence, and overrides |
| Reporting Engine | Reconstruct reports from pinned project memory |
| Agent Orchestrator | Require recovered project context before project work |
| Agent Contracts | Include project identity and expected record versions |
| Worker System | Record execution attempts and memory update status |
| Approval System | Persist approval decisions and lifecycle history |
| GitHub Adapter | Store external references and synchronization observations |
| Audit System | Record all memory reads, writes, corrections, and recovery operations |

## 15.2 Mandatory architecture rule

Every project-related agent operation must include:

- `project_id`;
- `session_id`;
- `memory_sequence`;
- `context_snapshot_id`;
- relevant record IDs;
- expected record versions;
- evidence references where applicable.

Before applying a proposal, the domain service must verify that the expected project state is still current.

An agent must not act on stale recovered context without revalidation.

## 15.3 Memory and the existing event model

The existing event design already proposes:

- aggregate version;
- event index;
- immutable domain events;
- committed ordering;
- event replay.

Persistent memory should reuse these concepts.

Do not introduce a second independent and contradictory event-ordering model.

The project memory sequence is a project-level retrieval watermark.

Aggregate versions remain aggregate-local.

The project-level watermark must identify the committed event set represented by a snapshot.

For the GitHub POC, the commit SHA provides an immutable repository state reference, while the project memory sequence provides a logical event position.

For production, the memory service must map the project watermark to a consistent committed database/event-store snapshot.

---

# 16. Required Changes to Existing Architecture

The following additions are mandatory.

| Architecture area | Required change |
|---|---|
| Product capabilities | Add Persistent Project Memory and Cross-Conversation Continuity as a core capability |
| Project lifecycle | Add memory initialization and integrity status |
| Data architecture | Add memory repository, snapshots, sessions, and immutable memory events |
| Event model | Define project-level memory sequence and snapshot watermark |
| Agent orchestration | Enforce mandatory session initialization |
| Agent contracts | Require project/session/snapshot identity and expected versions |
| Evidence model | Add memory provenance and durable evidence references |
| Decision model | Add decision history, correction, and supersession |
| Reporting | Pin project memory and evidence watermarks |
| Security | Enforce project-scoped memory authorization |
| Reliability | Add memory recovery, integrity checking, and interrupted-session handling |
| Testing | Add cross-conversation acceptance suite |
| Operations | Monitor memory availability, integrity, freshness, and recovery |

---

# 17. Owner Decisions

The five existing owner decisions remain unchanged.

Persistent memory introduces implementation considerations but does not silently resolve or replace them.

| Decision | Existing title | Memory-related impact |
|---|---|---|
| DEC-01 | Product Interface and Operating Model | Determines how users identify and resume projects and inspect recovered context |
| DEC-02 | Technology Stack and Hosting Environment | Determines the eventual production database, object storage, search, and memory-service implementation |
| DEC-03 | User Model, Roles, and Data Governance | Determines project memory access, sensitive-data handling, retention, and deletion |
| DEC-04 | GitHub Integration Permissions and Approval Policy | Determines whether and how the initial memory repository may be accessed and updated |
| DEC-05 | Automation Scope and Operational Service Levels | Determines automated memory updates, recovery monitoring, and availability expectations |

The proposed GitHub-backed POC is a technical proposal. It does not constitute approval of DEC-02 or DEC-04.

---

# 18. Operational Metrics

The memory service must eventually expose measurable reliability indicators.

| Metric | Meaning |
|---|---|
| Memory retrieval success rate | Percentage of startup attempts that retrieve the required project memory |
| Continuity establishment rate | Percentage of project sessions with verified recovered context |
| Memory commit success rate | Percentage of valid updates successfully persisted |
| Memory commit latency | Time from accepted update to verified persistence |
| Integrity failure count | Detected corrupted or inconsistent memory records |
| Conflict detection rate | Concurrent updates correctly identified as conflicting |
| Recovery success rate | Interrupted sessions successfully reconstructed |
| Evidence resolution rate | Percentage of evidence references that resolve and validate |
| Snapshot reconstruction duration | Time required to rebuild state from snapshot and events |
| Stale context rejection rate | Stale proposals rejected before application |

These metrics must not be reported as measured until instrumentation and actual observations exist.

---

# 19. Known Limitations

The initial GitHub-backed POC will not provide all production capabilities.

Expected limitations:

1. No native relational FK enforcement.
2. File-based rather than relational querying.
3. Limited concurrent write throughput.
4. Repository branch conflicts require application-level handling.
5. Semantic search requires a separate index.
6. Large evidence artifacts may require external object storage.
7. Full raw conversation archival raises privacy and retention questions.
8. GitHub availability affects memory availability.
9. A repository commit proves persistence of files, not correctness of their contents.
10. A successful memory retrieval does not prove that every relevant historical record was retrieved.

These limitations must be visible in the POC report.

---

# 20. Final Assessment

## 20.1 Can the current plugin reliably preserve project continuity across separate conversations?

**UNKNOWN — NOT VERIFIED.**

The installed project-manager skill defines good operating behavior, including evidence-based status, traceability, and preserving continuity.

However, a skill is not a durable project memory database.

No implementation evidence currently demonstrates that the installed plugin:

- persists project decisions independently of conversations;
- loads a project manifest at every new session;
- reconstructs current state from durable history;
- verifies evidence references;
- handles concurrent memory updates;
- recovers interrupted sessions;
- detects stale or corrupted memory.

The existence of a plugin or skill must not be confused with the existence of this memory subsystem.

## 20.2 Current capability classification

| Capability | Classification |
|---|---|
| Project-management instructions | VERIFIED as installed skill content |
| Evidence-first operating principles | VERIFIED as installed skill content |
| Stable persistent project identity service | UNKNOWN |
| Durable project memory repository | UNKNOWN |
| Structured memory schemas | PROPOSED |
| Immutable memory event store | PROPOSED |
| Project snapshots | PROPOSED |
| Mandatory startup retrieval | PROPOSED |
| Cross-conversation recovery | UNKNOWN |
| Memory integrity validation | PROPOSED |
| Concurrent memory update protection | PROPOSED |
| Interrupted-session recovery | PROPOSED |
| Semantic memory search | PROPOSED |
| Evidence-linked session archive | PROPOSED |
| Production database memory service | PROPOSED |
| Acceptance tests executed | UNKNOWN — no execution evidence supplied |

The previously inspected `mb6226/AI-AGENT` repository was reported empty at that inspection point. That historical observation does not establish its current state, and it does not prove that no other memory implementation exists.

## 20.3 Smallest implementation that proves persistent memory works

Implement:

1. One stable project ID.
2. One private memory repository.
3. One project manifest.
4. One immutable event log.
5. One structured snapshot.
6. One decision record.
7. One task record.
8. One evidence reference.
9. One session record.
10. One mandatory startup loader.
11. One memory integrity validator.
12. One atomic memory update mechanism with concurrency protection.

Then prove the following:

- Conversation A writes a decision and task update.
- The repository confirms persistence.
- Conversation B starts without the original conversation context.
- Conversation B retrieves the correct decision, task, and evidence.
- A deliberately unavailable repository causes an honest continuity failure.
- Two concurrent sessions cannot silently overwrite the same project state.

That is the minimum meaningful proof.

## 20.4 What must change in the existing architecture?

Persistent Project Memory must be added as a foundational architecture layer between project identity and the project-management agents.

It must be integrated with:

- the event model;
- the evidence registry;
- the domain/state engine;
- session orchestration;
- agent contracts;
- reporting;
- project authorization;
- recovery and audit.

The most important behavioral change is:

**No project-related work in a new conversation may proceed on the assumption that the agent remembers the project. The agent must retrieve, validate, and reconstruct project memory first.**

## Final verdict

Persistent Project Memory is a mandatory architectural requirement.

The existing project-manager instructions and the previously proposed transactional architecture do not, by themselves, establish cross-conversation continuity.

The GitHub-backed POC is a viable starting proposal, provided it implements explicit schemas, immutable history, atomic repository commits, optimistic concurrency, integrity validation, and mandatory session initialization.

The production design should preserve the same memory contract while moving to a database-backed service with relational integrity, object storage, and a rebuildable search index.

**The next implementation milestone should not be a larger AI agent. It should be a demonstrably reliable memory read/write/recovery cycle across two independent conversations.**

---

**Document status:** PROPOSED — NOT APPROVED  
**Implementation status:** NOT STARTED / NOT VERIFIED  
**Acceptance tests:** SPECIFIED — NOT EXECUTED  
**Owner decisions DEC-01 through DEC-05:** PRESERVED UNCHANGED
