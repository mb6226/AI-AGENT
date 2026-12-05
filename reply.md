# AI PROJECT MANAGER
# Complete First Vertical Slice — Build-Ready Technical Specification

**Document Version:** 2.0  
**Document Status:** PROPOSED — COMPLETE TECHNICAL SPECIFICATION  
**Implementation Status:** NOT STARTED / NOT VERIFIED  
**Test Status:** NOT EXECUTED  
**Deployment Status:** NOT EXECUTED  
**Repository:** `mb6226/AI-AGENT`  
**Scope:** Persistent project memory, MCP integration, and independent Conversation A → B → C continuity.

---

# 1. Executive Summary

## 1.1 Product Definition

The product boundary is:

**AI Project Manager = Project Management Engine + Persistent Project Memory**

These are two integrated foundational subsystems.

### Project Management Engine

Responsible for:

- Project identity and lifecycle.
- Objectives.
- Decisions.
- Tasks.
- Evidence relationships.
- Project state transitions.
- Authorization.
- Project execution coordination.

### Persistent Project Memory

Responsible for:

- Immutable event history.
- Authoritative project state.
- Session records.
- Snapshots.
- Historical reconstruction.
- Evidence provenance.
- Integrity validation.
- Cross-conversation continuity.
- Interrupted-session recovery.

Neither subsystem is optional.

Persistent Project Memory is a mandatory foundational subsystem, not an optional feature or a convenience layer.

## 1.2 Fundamental Architecture Principles

1. The backend is the authoritative source of project state.
2. ChatGPT conversation history is not authoritative project memory.
3. Model-generated recollection is not proof of persistence.
4. Plugin instructions are not a persistence mechanism.
5. Every new conversation must initialize an independent backend session.
6. The project identity remains stable across conversations.
7. Every accepted project state transition must be persisted.
8. State changes and corresponding events must be committed atomically.
9. Historical events must be immutable.
10. A snapshot must represent a precise committed event sequence.
11. Evidence must have explicit relationships to project records.
12. Authentication and authorization must be enforced by the backend.
13. A write must not proceed when project continuity cannot be established.
14. No implementation or test may be reported as completed without actual evidence.

## 1.3 First Vertical Slice Objective

The first slice must prove that:

- A user can authenticate through the installed ChatGPT MCP App.
- The backend can create a project.
- The backend can persist project records and immutable events.
- Conversation A can create an objective, decision, task, and evidence.
- Conversation B can independently recover the same project.
- Conversation B can update the task.
- Conversation C can independently verify that update.
- None of the three conversations requires the previous conversation transcript.

The test must use actual ChatGPT conversations for the final integration acceptance.

---

# 2. Scope and Exclusions

## 2.1 Included

The first slice includes:

- One authenticated test user.
- One project.
- One OWNER membership.
- Independent backend sessions.
- One objective.
- One proposed and approved decision.
- One task.
- One evidence record.
- Explicit task-evidence linkage.
- Immutable event history.
- Project sequence allocation.
- Versioned snapshots.
- Idempotent writes.
- Optimistic concurrency.
- OAuth authentication.
- MCP tool discovery and invocation.
- A/B/C cross-conversation recovery.
- Database integrity tests.
- Actual ChatGPT integration acceptance.

## 2.2 Excluded

The first slice does not include:

- Autonomous multi-agent execution.
- General-purpose scheduling.
- Advanced resource leveling.
- Vector databases.
- Semantic memory search.
- External GitHub write operations.
- Production multi-organization administration.
- Complex team hierarchies.
- Full project reporting.
- External task execution.
- General-purpose file storage.
- Raw conversation transcript archival.
- Distributed microservices.
- Automatic approval of business decisions.
- Automatic execution of external side effects.

These exclusions do not remove the future architectural requirements. They limit the initial implementation to a testable vertical slice.

---

# 3. Repository Inspection and Current State

## 3.1 Inspected Repository

Repository:

`mb6226/AI-AGENT`

Branch inspected:

`main`

Inspection date:

2026-12-05

### Verified inspection results

| Item | Result |
|---|---|
| Repository | VERIFIED |
| Default branch | `main` |
| Root tree | `reply.md` only |
| Current specification | Present |
| Backend source | Not present in inspected tree |
| Database migrations | Not present in inspected tree |
| MCP server | Not present in inspected tree |
| Automated test suite | Not present in inspected tree |
| Deployment configuration | Not present in inspected tree |
| Actual ChatGPT connection | UNKNOWN |
| Actual Persistent Memory service | UNKNOWN |
| A/B/C acceptance | NOT EXECUTED |

The inspected repository is public.

It must not be used as the storage location for private project memory.

The backend database and its operational storage must be separate from the public repository.

## 3.2 Existing Project Manager Skill

The installed Project Manager skill can provide:

- Operating instructions.
- Planning behavior.
- Project-management methodology.
- Evidence-oriented reasoning.
- Decision and task management guidance.

It does not, by itself, establish:

- A backend connection.
- A stable authenticated identity.
- A database.
- A project session.
- A persistent event history.
- Cross-conversation recovery.

The MCP App and backend specified here provide those missing capabilities.

**VERIFIED:** An installed instruction skill is not equivalent to a connected persistent backend.

**UNKNOWN:** Whether an actual custom MCP App is currently installed and connected to this proposed backend.

---

# 4. Architecture

## 4.1 Logical Architecture

```text
                    USER
                      |
                      v
              CHATGPT CONVERSATION
                      |
                      v
              INSTALLED MCP APP
                      |
                      | MCP tool invocation
                      v
                OAUTH AUTH
                      |
                      v
                 MCP SERVER
                      |
                      v
             PROJECT MANAGEMENT
                 DOMAIN ENGINE
                      |
             +--------+--------+
             |                 |
             v                 v
        PROJECT STATE     MEMORY SERVICE
             |                 |
             +--------+--------+
                      |
                      v
                 POSTGRESQL
                      |
             +--------+--------+
             |                 |
             v                 v
       PROJECTIONS       IMMUTABLE EVENTS
             |
             v
          SNAPSHOTS
```

## 4.2 Integration Boundary

The required integration boundary is:

**ChatGPT → Installed MCP App → OAuth → MCP Server → Domain Engine → Memory Service → PostgreSQL**

Each component has a separate responsibility.

| Component | Responsibility |
|---|---|
| ChatGPT | User interaction and model reasoning |
| Installed MCP App | Exposes backend tools to ChatGPT |
| OAuth | Authenticates the user |
| MCP Server | Tool discovery, transport, validation, invocation |
| Domain Engine | Project rules and state transitions |
| Memory Service | Events, snapshots, replay, integrity |
| PostgreSQL | Authoritative durable storage |

ChatGPT must never access PostgreSQL directly.

The model must never receive database credentials.

The backend must not trust a model-generated user ID.

## 4.3 Deployment Topology

The initial deployment is a modular monolith.

```text
                    CHATGPT WEB
                         |
                         | HTTPS
                         v
              PUBLIC MCP ENDPOINT
                         |
                         v
                NODE.JS APPLICATION
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       AUTH          MCP SERVER     DOMAIN ENGINE
                                         |
                                         v
                                    MEMORY SERVICE
                                         |
                                         v
                                   PRIVATE NETWORK
                                         |
                                         v
                                     POSTGRESQL
```

The database must not be publicly exposed.

The application must be reachable by ChatGPT through an approved HTTPS endpoint or a supported Secure MCP Tunnel.

---

# 5. Technology Stack

## 5.1 Proposed Stack

| Layer | Proposed technology |
|---|---|
| Runtime | Node.js 22 LTS |
| Language | TypeScript |
| HTTP framework | Fastify |
| MCP | Official MCP TypeScript SDK |
| MCP transport | Streamable HTTP |
| Validation | Zod |
| Database | PostgreSQL 16+ |
| SQL access | Kysely or parameterized SQL |
| Migrations | Explicit SQL migrations |
| Authentication | OAuth 2.1 / OpenID Connect |
| JWT validation | `jose` |
| Unit testing | Vitest |
| Integration testing | Vitest + isolated PostgreSQL |
| Database testing | Testcontainers or equivalent |
| MCP testing | MCP Inspector |
| Local deployment | Docker Compose |
| Production deployment | Owner-approved hosting environment |

## 5.2 Technology Decision Status

All entries in this section are **PROPOSED**.

The PostgreSQL recommendation does not approve DEC-02.

The runtime and hosting recommendation does not approve a production technology baseline.

The final production technology stack remains subject to DEC-02.

## 5.3 Explicit Non-Requirements

The first slice does not require:

- Kafka.
- RabbitMQ.
- Redis.
- Kubernetes.
- A vector database.
- A distributed event broker.
- A separate microservice for each domain.
- An autonomous agent framework.

A modular monolith and PostgreSQL are sufficient for this initial scope.

---

# 6. Stable Identity and Cross-Conversation Continuity

## 6.1 Stable Project Identity

Every project receives a server-generated UUID.

Example:

```text
project_id = 8d3c...-uuid
```

This ID remains stable throughout the project's lifecycle.

A project ID is not a conversation ID.

A project ID must never be regenerated merely because a new conversation starts.

## 6.2 Stable User Identity

The backend uses:

```text
OIDC issuer + OIDC subject
```

to resolve the authenticated user.

The internal identity is:

```text
app_users.id
```

The backend must not use the following as its authoritative identity key:

- Display name.
- Email address alone.
- ChatGPT conversation ID.
- Model-generated user ID.
- User-supplied owner ID.

Email is optional profile information.

## 6.3 Independent Sessions

Each conversation receives a new backend session.

Example:

```text
Conversation A
  project_id = P1
  session_id = SA

Conversation B
  project_id = P1
  session_id = SB

Conversation C
  project_id = P1
  session_id = SC
```

Required:

```text
P1 = P1 = P1

SA != SB
SB != SC
SA != SC
```

The session ID is not reused between conversations.

## 6.4 Recovery Mechanism

A new conversation must:

1. Authenticate the user.
2. Discover accessible projects.
3. Resolve the intended project.
4. Create a new backend session.
5. Read the latest committed project state.
6. Validate the latest event sequence.
7. Validate the latest usable snapshot.
8. Recover records and previous session information.
9. Return structured project context.
10. Establish continuity before any project write.

The backend does not need the previous ChatGPT transcript.

The backend does not need the previous ChatGPT conversation ID.

The continuity key is:

**Authenticated user + stable project ID + durable project state + newly initialized backend session.**

## 6.5 Multiple Project Selection

`pm_list_projects` returns only projects accessible to the authenticated user.

If there is one clear project match, the user may proceed.

If multiple projects are plausible, the plugin must ask the user to select one.

It must not silently choose a project based on fuzzy matching.

A write must always include the exact selected `project_id`.

---

# 7. Authentication and Authorization

## 7.1 OAuth Flow

Proposed flow:

```text
ChatGPT App
    |
    v
Authorization Request
    |
    v
OAuth Authorization Server
    |
    v
User Authentication
    |
    v
Authorization Code
    |
    v
Token Exchange with PKCE
    |
    v
Access Token
    |
    v
MCP Server
    |
    v
Token Validation
    |
    v
Internal User Resolution
```

Use OAuth Authorization Code with PKCE/S256.

The exact identity provider remains unresolved under DEC-02.

## 7.2 Token Validation

For every protected MCP tool invocation, the server validates:

- Signature.
- Issuer.
- Audience.
- Expiration.
- Not-before time, if present.
- Required scopes.
- Token validity and revocation policy, where supported.

The server must not trust unverified JWT claims.

The server must not accept a user ID in tool input.

## 7.3 Required Scopes

```text
pm:read
pm:write
```

Read operations require `pm:read`.

Write operations require `pm:write`.

Additional role authorization is still required.

Scopes alone do not grant project access.

## 7.4 Role Matrix

| Role | Read | Create project | Create/update records | Approve decision |
|---|---:|---:|---:|---:|
| OWNER | Yes | Yes | Yes | Yes |
| EDITOR | Yes | No | Yes | No |
| VIEWER | Yes | No | No | No |

The first acceptance test uses one OWNER.

## 7.5 Session Ownership

Every session must reference:

- One project.
- One authenticated application user.
- One context snapshot.
- One session lifecycle.

A session is usable only if:

1. The current OAuth identity resolves to its `user_id`.
2. The user is still a member of its project.
3. The session belongs to that project.
4. The session status is ACTIVE.
5. The supplied snapshot belongs to that project.
6. The session has not been completed or interrupted.

A user cannot operate another user's session merely by supplying its UUID.

## 7.6 Decision Approval

Decision approval requires:

- A valid access token.
- `pm:write`.
- Project OWNER membership.
- Decision status PROPOSED.
- Correct expected decision version.
- Explicit user authorization.
- A valid active session.

The backend must record the authenticated approver.

Model inference is not approval.

A tool call must not infer approval merely because the user discussed or accepted the general direction.

---

# 8. Database Model

## 8.1 Database Tables

The initial schema contains:

1. `app_users`
2. `projects`
3. `project_members`
4. `sessions`
5. `objectives`
6. `decisions`
7. `tasks`
8. `evidence`
9. `memory_events`
10. `event_evidence_refs`
11. `objective_evidence`
12. `decision_evidence`
13. `task_evidence`
14. `memory_snapshots`
15. `idempotency_requests`

These tables form the minimum persistent domain and memory model.

## 8.2 Database Integrity Principles

Every project-scoped record must carry `project_id`.

Every relationship between two project-scoped records must use a composite foreign key containing `project_id`.

This prevents a record from one project from being linked to a record belonging to another project.

The database must enforce:

- User identity uniqueness.
- Project membership uniqueness.
- Project ownership.
- Session ownership.
- Project-scoped record references.
- Project-scoped event references.
- Evidence relationships.
- Snapshot ownership.
- Event sequence uniqueness.
- Aggregate version uniqueness.
- Event immutability.
- Valid decision approval metadata.
- Task completion evidence requirements.
- Idempotency uniqueness.

## 8.3 Complete Initial SQL Migration

The following is the proposed complete initial migration.

It is specification content only. It has not been applied or tested against a live PostgreSQL server.

### Migration: `0001_initial_schema.sql`

```sql
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------
-- 1. AUTHENTICATED APPLICATION USERS
-- -----------------------------------------------------

CREATE TABLE app_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    oidc_issuer TEXT NOT NULL,
    oidc_subject TEXT NOT NULL,

    email TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (oidc_issuer, oidc_subject)
);

-- -----------------------------------------------------
-- 2. PROJECTS
-- -----------------------------------------------------

CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    description TEXT,

    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'ARCHIVED')),

    owner_user_id UUID NOT NULL
        REFERENCES app_users(id),

    memory_sequence BIGINT NOT NULL DEFAULT 0
        CHECK (memory_sequence >= 0),

    last_event_hash CHAR(64),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (owner_user_id, slug),
    UNIQUE (id, owner_user_id)
);

-- -----------------------------------------------------
-- 3. PROJECT MEMBERS
-- -----------------------------------------------------

CREATE TABLE project_members (
    project_id UUID NOT NULL,
    user_id UUID NOT NULL,

    role TEXT NOT NULL
        CHECK (role IN ('OWNER', 'EDITOR', 'VIEWER')),

    added_by UUID,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, user_id),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (user_id)
        REFERENCES app_users(id),

    FOREIGN KEY (project_id, added_by)
        REFERENCES project_members(project_id, user_id)
        DEFERRABLE INITIALLY DEFERRED
);

-- -----------------------------------------------------
-- 4. SESSIONS
-- -----------------------------------------------------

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

    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),

    start_memory_sequence BIGINT NOT NULL
        CHECK (start_memory_sequence > 0),

    context_snapshot_id UUID,

    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at TIMESTAMPTZ,

    last_verified_event_id UUID,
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

-- -----------------------------------------------------
-- 5. OBJECTIVES
-- -----------------------------------------------------

CREATE TABLE objectives (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    title TEXT NOT NULL,
    description TEXT,

    status TEXT NOT NULL
        CHECK (
            status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')
        ),

    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),

    created_by UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id)
        REFERENCES projects(id),

    FOREIGN KEY (project_id, created_by)
        REFERENCES project_members(project_id, user_id)
);

-- -----------------------------------------------------
-- 6. DECISIONS
-- -----------------------------------------------------

CREATE TABLE decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    title TEXT NOT NULL,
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

    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),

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
        )
    )
);

-- -----------------------------------------------------
-- 7. TASKS
-- -----------------------------------------------------

CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,
    objective_id UUID NOT NULL,

    title TEXT NOT NULL,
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

    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),

    created_by UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, objective_id)
        REFERENCES objectives(project_id, id),

    FOREIGN KEY (project_id, created_by)
        REFERENCES project_members(project_id, user_id)
);

-- -----------------------------------------------------
-- 8. EVIDENCE
-- -----------------------------------------------------

CREATE TABLE evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    evidence_type TEXT NOT NULL,
    source_type TEXT NOT NULL,

    source_ref TEXT,
    description TEXT NOT NULL,

    content_sha256 CHAR(64),

    observed_at TIMESTAMPTZ,

    verification_status TEXT NOT NULL
        CHECK (
            verification_status IN (
                'USER_REPORTED',
                'UNVERIFIED',
                'VERIFIED',
                'UNAVAILABLE'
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
        )
    )
);

-- -----------------------------------------------------
-- 9. IMMUTABLE MEMORY EVENTS
-- -----------------------------------------------------

CREATE TABLE memory_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    project_sequence BIGINT NOT NULL
        CHECK (project_sequence > 0),

    event_type TEXT NOT NULL,

    event_schema_version INTEGER NOT NULL
        CHECK (event_schema_version > 0),

    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,

    aggregate_version INTEGER NOT NULL
        CHECK (aggregate_version > 0),

    event_index SMALLINT NOT NULL DEFAULT 1
        CHECK (event_index > 0),

    actor_user_id UUID NOT NULL,
    session_id UUID,

    payload JSONB NOT NULL,

    idempotency_key TEXT NOT NULL,
    correlation_id UUID NOT NULL,

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_time TIMESTAMPTZ,

    previous_event_hash CHAR(64),
    event_hash CHAR(64) NOT NULL,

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
        REFERENCES sessions(project_id, id)
);

-- -----------------------------------------------------
-- 10. EVENT TO EVIDENCE REFERENCES
-- -----------------------------------------------------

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

-- -----------------------------------------------------
-- 11. OBJECTIVE TO EVIDENCE
-- -----------------------------------------------------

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

-- -----------------------------------------------------
-- 12. DECISION TO EVIDENCE
-- -----------------------------------------------------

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

-- -----------------------------------------------------
-- 13. TASK TO EVIDENCE
-- -----------------------------------------------------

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

-- -----------------------------------------------------
-- 14. MEMORY SNAPSHOTS
-- -----------------------------------------------------

CREATE TABLE memory_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    project_id UUID NOT NULL,

    memory_sequence BIGINT NOT NULL
        CHECK (memory_sequence > 0),

    snapshot_schema_version INTEGER NOT NULL
        CHECK (snapshot_schema_version > 0),

    state_json JSONB NOT NULL,

    state_sha256 CHAR(64) NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),
    UNIQUE (project_id, memory_sequence),

    FOREIGN KEY (project_id)
        REFERENCES projects(id)
);

ALTER TABLE sessions
ADD CONSTRAINT fk_session_snapshot
FOREIGN KEY (project_id, context_snapshot_id)
REFERENCES memory_snapshots(project_id, id);

ALTER TABLE sessions
ADD CONSTRAINT fk_session_last_verified_event
FOREIGN KEY (project_id, last_verified_event_id)
REFERENCES memory_events(project_id, event_id);

-- -----------------------------------------------------
-- 15. IDEMPOTENCY REQUESTS
-- -----------------------------------------------------

CREATE TABLE idempotency_requests (
    user_id UUID NOT NULL,

    project_id UUID NOT NULL,

    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,

    request_sha256 CHAR(64) NOT NULL,

    response_json JSONB NOT NULL,

    event_id UUID NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (user_id, operation, idempotency_key),

    FOREIGN KEY (project_id, user_id)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, event_id)
        REFERENCES memory_events(project_id, event_id)
);

-- -----------------------------------------------------
-- 16. INDEXES
-- -----------------------------------------------------

CREATE INDEX idx_events_project_sequence
    ON memory_events(project_id, project_sequence);

CREATE INDEX idx_events_aggregate
    ON memory_events(
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version
    );

CREATE INDEX idx_sessions_project_user
    ON sessions(project_id, user_id, started_at DESC);

CREATE INDEX idx_tasks_project_status
    ON tasks(project_id, status);

CREATE INDEX idx_evidence_project
    ON evidence(project_id, created_at DESC);

CREATE INDEX idx_snapshots_project_sequence
    ON memory_snapshots(project_id, memory_sequence DESC);

CREATE INDEX idx_idempotency_created
    ON idempotency_requests(created_at);

COMMIT;
```

## 8.4 Owner Membership Enforcement

The project creator must become an OWNER member in the same transaction that creates the project.

The application transaction must:

1. Insert the project with `owner_user_id`.
2. Insert the project membership with role OWNER.
3. Insert the PROJECT_CREATED event.
4. Update the project memory sequence.
5. Insert the idempotency result.
6. Commit.

The database must also enforce that the owner membership exists at commit time.

A deferred constraint trigger must verify:

```text
projects.owner_user_id
    ==
project_members.user_id

AND

project_members.role
    ==
OWNER
```

for every committed project.

The same trigger must prevent deletion or demotion of the designated owner unless an explicit owner-transfer operation is introduced in a later migration.

The first slice does not implement owner transfer.

## 8.5 Event Aggregate Integrity

`memory_events.aggregate_id` is polymorphic.

A normal foreign key cannot point to several different aggregate tables.

Therefore:

- Project membership is enforced by database foreign keys.
- Session membership is enforced by composite foreign keys.
- Evidence references are enforced by explicit junction tables.
- Objective, Decision, Task, and Evidence aggregate existence is checked by the domain transaction.
- Aggregate version is checked against the current projection.
- An event must be inserted in the same transaction as the corresponding projection change.

A domain event must never be committed without its corresponding state transition.

## 8.6 Event Immutability

The database must reject UPDATE and DELETE on `memory_events`.

Proposed trigger:

```sql
CREATE OR REPLACE FUNCTION reject_memory_event_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'memory_events are immutable';
END;
$$;

CREATE TRIGGER trg_memory_events_immutable
BEFORE UPDATE OR DELETE
ON memory_events
FOR EACH ROW
EXECUTE FUNCTION reject_memory_event_mutation();
```

The application database role must not own the table.

The migration owner should be separate from the runtime application role.

The runtime role must not have permission to:

- Disable the trigger.
- Alter the event table.
- Drop the trigger.
- Delete event records.
- Update event records.

Corrections must append new events.

## 8.7 Event Hash Chain

Each event stores:

- Previous event hash.
- Event hash.
- Project sequence.
- Canonical event payload.

The hash is calculated from a canonical representation of:

```text
project_id
project_sequence
event_type
event_schema_version
aggregate_type
aggregate_id
aggregate_version
event_index
actor_user_id
session_id
payload
evidence references
previous_event_hash
```

Use SHA-256.

The project row stores the latest committed event hash.

For the first event:

```text
previous_event_hash = NULL
```

For every subsequent event:

```text
previous_event_hash = prior event_hash
```

Hash verification must reconstruct the chain from the stored canonical content.

A hash chain detects unauthorized modification or corruption. It does not prove that the original user statement was true.

## 8.8 Decision Approval Constraints

A decision can transition to APPROVED only when:

- It is currently PROPOSED.
- The expected version matches.
- The authenticated actor is an OWNER.
- `approved_by` is the authenticated user.
- `approved_at` is set.
- The approval event is inserted.
- The decision version increments.

The approval event and projection update must occur in the same transaction.

The database check constraint ensures that an APPROVED record has approval metadata.

The domain transaction and database role boundary ensure that only an OWNER performs the transition.

An approved decision cannot be approved a second time.

Changing an approved decision requires a new decision or a separately specified supersession operation.

## 8.9 Task Completion Requirements

Task transitions:

```text
BACKLOG -> READY
READY -> IN_PROGRESS
IN_PROGRESS -> BLOCKED
IN_PROGRESS -> IN_REVIEW
IN_REVIEW -> DONE
BLOCKED -> IN_PROGRESS
READY -> CANCELLED
BACKLOG -> CANCELLED
```

Additional transitions may be introduced only through a versioned domain change.

A task cannot become DONE unless:

1. It has at least one linked Evidence record.
2. At least one linked record has relationship type `COMPLETION_PROOF`.
3. That Evidence record has verification status `VERIFIED`.
4. The Evidence record belongs to the same project.
5. The Evidence record has a verification method, verifier, and timestamp.
6. The actor is authorized to update the task.
7. The expected task version matches.

For the first slice, the registered evidence is `USER_REPORTED`, not `VERIFIED`.

Therefore, the test task remains IN_PROGRESS at the end of Conversation B.

The A/B/C test must not falsely mark it DONE.

A database trigger must enforce the completion-proof requirement during a transition to DONE.

The trigger must run within the same transaction as the task update.

Because all project writes acquire the project row lock first, evidence-link changes and task completion checks are serialized for that project.

---

# 9. Event Schema Versioning

## 9.1 Event Envelope

Every event contains:

```json
{
  "event_id": "uuid",
  "project_id": "uuid",
  "project_sequence": 1,
  "event_type": "PROJECT_CREATED",
  "event_schema_version": 1,
  "aggregate_type": "project",
  "aggregate_id": "uuid",
  "aggregate_version": 1,
  "event_index": 1,
  "actor_user_id": "uuid",
  "session_id": null,
  "payload": {},
  "recorded_at": "2026-12-05T12:00:00Z",
  "valid_time": "2026-12-05T12:00:00Z",
  "previous_event_hash": null,
  "event_hash": "sha256"
}
```

## 9.2 Version Rules

Every event type has a schema version.

Example:

```text
TASK_CREATED v1
TASK_STATUS_CHANGED v1
DECISION_APPROVED v1
```

A schema change that alters the meaning or required structure of an event must increment the version.

Old events must not be rewritten.

## 9.3 Compatibility

The event reader must:

1. Identify event type.
2. Identify event schema version.
3. Load the matching validator.
4. Validate the payload.
5. Apply a deterministic upcaster if needed.
6. Preserve the original stored event.
7. Produce the current internal representation.

An upcaster must not alter historical event bytes or hashes.

Unknown event versions must result in:

```text
MEMORY_SCHEMA_UNSUPPORTED
```

The system must not silently skip an unknown event.

## 9.4 Snapshot Versioning

Snapshots also have a schema version.

A snapshot may be migrated into a newer in-memory representation.

The stored snapshot remains immutable.

If a snapshot cannot be read safely, rebuild from a verified event history.

If neither the snapshot nor event history can be validated, recovery must fail closed.

---

# 10. Snapshot and Recovery Design

## 10.1 Snapshot Meaning

A snapshot is a deterministic representation of project state at one precise project memory sequence.

Example:

```json
{
  "snapshot_id": "uuid",
  "project_id": "uuid",
  "memory_sequence": 9,
  "snapshot_schema_version": 1,
  "state": {
    "project": {},
    "objectives": [],
    "decisions": [],
    "tasks": [],
    "evidence": [],
    "previous_sessions": [],
    "active_sessions": []
  },
  "state_sha256": "sha256"
}
```

## 10.2 Snapshot Watermark

The snapshot's `memory_sequence` identifies the last event represented in the snapshot.

For a snapshot at sequence 9:

```text
Snapshot state includes all committed events <= 9.
```

No event after sequence 9 may be represented as if it were already included.

## 10.3 Snapshot Creation Transaction

All project writes lock the project row first.

Session startup uses the same locking protocol.

The transaction is:

1. Begin transaction.
2. Resolve and authorize authenticated user.
3. Lock project row using `SELECT ... FOR UPDATE`.
4. Validate project membership.
5. Check idempotency key.
6. Mark eligible stale sessions INTERRUPTED, if necessary, using their own event transitions.
7. Allocate a new session ID.
8. Insert the new session with `context_snapshot_id = NULL`.
9. Allocate the next project sequence.
10. Insert SESSION_STARTED event.
11. Update the project sequence and latest event hash.
12. Read project projections within the same transaction.
13. Construct deterministic snapshot state.
14. Insert the immutable snapshot using the new sequence.
15. Update the session with the snapshot ID.
16. Persist the idempotency result.
17. Commit.

The session, SESSION_STARTED event, snapshot, snapshot reference, project sequence, and idempotency result are atomic.

There is no committed session that points to a missing snapshot.

There is no committed SESSION_STARTED event without its corresponding session.

There is no snapshot that claims an event sequence that was not committed with it.

## 10.4 Snapshot Read Consistency

The project row lock serializes all compliant project writes.

The snapshot is created while the lock is held.

Therefore, the projection state and project memory sequence are consistent at snapshot creation.

The runtime database role must not permit direct application writes that bypass this transaction protocol.

## 10.5 Recovery Procedure

On every new session:

1. Read the latest valid snapshot.
2. Verify its hash.
3. Verify that its watermark is not greater than the committed project sequence.
4. Read events after the snapshot watermark.
5. Verify sequence continuity.
6. Verify event hash continuity.
7. Validate event schemas.
8. Replay events deterministically.
9. Compare reconstructed state against current projections.
10. Return CONTINUITY_ESTABLISHED only if validation succeeds.

If any mandatory integrity check fails:

```text
continuity_status = RECOVERY_FAILED
```

The backend must not allow project writes.

---

# 11. Project Memory Sequence

## 11.1 Definition

`projects.memory_sequence` is the authoritative monotonically increasing sequence for committed project events.

It is not a count of tool calls.

It is not a count of ChatGPT messages.

It is not an aggregate version.

Every committed event consumes exactly one project sequence.

## 11.2 Operations That Increment Sequence

The following operations increment the project memory sequence:

- PROJECT_CREATED.
- SESSION_STARTED.
- SESSION_COMPLETED.
- SESSION_INTERRUPTED.
- OBJECTIVE_CREATED.
- DECISION_PROPOSED.
- DECISION_APPROVED.
- TASK_CREATED.
- TASK_STATUS_CHANGED.
- EVIDENCE_REGISTERED.
- Any future accepted state transition that appends a project event.

## 11.3 Operations That Do Not Increment Sequence

These operations do not increment the project sequence:

- `pm_list_projects`.
- `pm_get_profile`.
- `pm_get_project_context`.
- Tool discovery.
- MCP initialization.
- OAuth token validation.
- Reading a snapshot.
- Reading an event.
- A failed write transaction.
- A rejected stale write.
- A rejected authorization request.
- An idempotent retry returning a previous result.
- A read-only integrity check.
- A database health check.

A successful idempotent retry does not create another event.

## 11.4 Aggregate Version

Aggregate version is separate from project sequence.

Example:

```text
Task aggregate version 1:
TASK_CREATED

Task aggregate version 2:
TASK_STATUS_CHANGED
```

A task version increases only when that task changes.

A project sequence increases for every project event, regardless of aggregate.

## 11.5 Event Index

`event_index` supports multiple events for one aggregate version in one domain transition if needed in the future.

For the first slice, each aggregate transition emits one event and uses:

```text
event_index = 1
```

---

# 12. Transaction and Idempotency Rules

## 12.1 Universal Write Transaction

Every project write follows this order:

1. Validate OAuth token.
2. Resolve authenticated application user.
3. Validate tool input.
4. Begin database transaction.
5. Lock project row.
6. Validate project membership and role.
7. Validate session ownership and ACTIVE status.
8. Look up idempotency record.
9. Compare request hash.
10. Validate context snapshot.
11. Validate current project sequence.
12. Validate expected aggregate version.
13. Validate domain transition.
14. Update projection.
15. Allocate next project sequence.
16. Insert immutable event.
17. Insert explicit evidence relationships, if applicable.
18. Update project sequence and latest event hash.
19. Insert idempotency response.
20. Commit.
21. Return committed result.

The actual SQL operation ordering may place the projection and event insertion in either order inside the transaction, provided all checks and constraints are satisfied before commit.

No partial result may become visible.

## 12.2 Project Lock

Every write uses:

```sql
SELECT id, memory_sequence, last_event_hash
FROM projects
WHERE id = :project_id
FOR UPDATE;
```

This serializes project writes.

It intentionally favors correctness over maximum write throughput.

## 12.3 Idempotency Scope

The unique idempotency key is:

```text
authenticated_user_id
+
operation
+
idempotency_key
```

The stored request hash is calculated from the canonical validated request, excluding volatile transport metadata.

The operation name is part of the key scope.

## 12.4 Idempotency Behavior

| Condition | Required result |
|---|---|
| First request | Execute transaction |
| Same key and same request hash | Return original stored response |
| Same key and different request hash | IDEMPOTENCY_KEY_REUSED |
| Retry after successful commit | Return original result |
| Retry after rollback | Execute safely |
| Timeout with unknown commit outcome | Resolve using same idempotency key |
| Duplicate request while original is processing | Wait for lock or return retryable in-progress result |
| Expired OAuth token | Reauthenticate before retry |
| Replayed request by unauthorized user | Reject |

The original idempotency result must be stored in the same transaction as the event and projection.

## 12.5 Idempotency for Every Write Tool

| Tool | Idempotency requirement |
|---|---|
| `pm_create_project` | Required; user + operation + key |
| `pm_start_session` | Required; retry returns the original session |
| `pm_create_objective` | Required |
| `pm_create_decision` | Required |
| `pm_approve_decision` | Required |
| `pm_create_task` | Required |
| `pm_register_evidence` | Required |
| `pm_update_task` | Required |
| `pm_end_session` | Required |

## 12.6 Ambiguous Commit

If the database connection fails during commit:

1. Do not invent a successful result.
2. Reconnect.
3. Query the idempotency record.
4. If the record exists and request hash matches, return its stored response.
5. If it does not exist, the transaction did not commit and may be retried.
6. If the database cannot establish the outcome, return `PERSISTENCE_OUTCOME_UNKNOWN`.

Do not create a new idempotency key to retry an ambiguous operation.

## 12.7 Concurrency

The first slice uses:

- Project row locking.
- Project memory sequence comparison.
- Aggregate version comparison.
- Idempotency uniqueness.

A stale context returns:

```json
{
  "error": {
    "code": "STALE_CONTEXT",
    "current_memory_sequence": 10,
    "refresh_required": true
  }
}
```

The model must refresh context and reconsider the operation.

It must not automatically replay a stale business decision.

---

# 13. Evidence Model

## 13.1 Evidence Record

Evidence contains:

- Evidence ID.
- Project ID.
- Evidence type.
- Source type.
- Source reference.
- Description.
- Optional SHA-256.
- Observation time.
- Verification status.
- Verification method.
- Verifier.
- Verification timestamp.
- Registering user.

## 13.2 Explicit Evidence Relationships

Evidence must not be represented only as free text or JSON embedded in a task.

The following relationships are required:

```text
objective_evidence
decision_evidence
task_evidence
event_evidence_refs
```

Each junction table contains `project_id`.

Composite foreign keys enforce project isolation.

## 13.3 Evidence Registration

`pm_register_evidence` may register evidence as:

- USER_REPORTED.
- UNVERIFIED.
- UNAVAILABLE.

Only a real verification procedure may set VERIFIED.

For the first slice, no external file upload is required.

The source reference may identify a test fixture.

## 13.4 Evidence Integrity

If a file is introduced in a later version:

- Calculate SHA-256 on the server.
- Store the file in controlled object storage.
- Keep the object identifier in the evidence record.
- Verify the digest during retrieval.
- Keep object storage outside the public source repository.

---

# 14. Session Lifecycle

## 14.1 Statuses

```text
ACTIVE
COMPLETED
INTERRUPTED
RECOVERY_REQUIRED
```

## 14.2 Session Start

A new conversation always calls `pm_start_session`.

The backend creates a new session.

The backend does not reuse the previous conversation's session.

## 14.3 Session Completion

`pm_end_session` records SESSION_COMPLETED.

It does not erase the session.

The completed session remains part of project history.

## 14.4 Interrupted Session

If a conversation disappears without ending the session:

- The session remains ACTIVE until a recovery process identifies it as stale.
- A configurable inactivity threshold may be used.
- The first prototype may use a proposed two-hour threshold.
- The threshold is a technical test parameter, not a production SLA.
- The backend records SESSION_INTERRUPTED.
- Uncommitted actions are not assumed to have happened.
- The next session recovers only committed project state.

## 14.5 Session Recovery Failure

If session initialization cannot validate:

- Project membership.
- Snapshot.
- Event chain.
- Schema compatibility.
- Projection consistency.

Then:

```text
continuity_status = RECOVERY_FAILED
```

The plugin must not proceed with project writes.

It must explain that continuity could not be established.

---

# 15. MCP Server and Transport

## 15.1 Endpoint

Proposed endpoint:

```text
https://<approved-host>/mcp
```

Use Streamable HTTP.

SSE may be supported only if a deployment or platform compatibility test demonstrates a requirement.

The endpoint must support:

- MCP initialization.
- Tool discovery.
- Tool invocation.
- Structured responses.
- Authentication.
- Authorization.
- Stable error results.

## 15.2 Tool Discovery

The server must advertise every required tool with:

- Stable tool name.
- Description.
- Input schema.
- Output schema where supported.
- Read/write annotation.
- Security requirements.
- Clear side-effect description.

Tool definitions must not change incompatibly without an app refresh/review.

## 15.3 MCP Server Instructions

The server should publish operating instructions equivalent to:

```text
For every project-related request:

1. Resolve the authenticated user.
2. List accessible projects if the project is not known.
3. Require explicit selection if multiple projects match.
4. Start a new backend session.
5. Validate recovered context.
6. Do not use prior conversation history as authoritative memory.
7. Do not invent IDs, versions, sequences, or snapshot references.
8. Use the current session context for writes.
9. Never claim persistence without a successful backend response.
10. Stop project work if continuity or integrity fails.
```

The instructions improve tool selection.

They do not replace backend enforcement.

## 15.4 Actual ChatGPT Installation

The implementation team must:

1. Deploy the MCP server to a reachable HTTPS endpoint.
2. Configure OAuth metadata.
3. Configure the authorization server.
4. Configure refresh-token support if required by the chosen OAuth provider.
5. Connect the endpoint in ChatGPT's custom MCP App experience.
6. Complete authentication.
7. Allow ChatGPT to discover the tools.
8. Review tool descriptions and schemas.
9. Enable required read/write tools.
10. Install the App.
11. Start a new conversation.
12. Select the App using `@`.
13. Invoke read tools.
14. Invoke write tools.
15. Verify database changes independently.

A successful local MCP Inspector test is not proof of ChatGPT integration.

---

# 16. Complete MCP Tool Contracts

All tool schemas use strict validation.

No tool accepts a user ID supplied by the model.

The server derives user identity from the authenticated OAuth token.

## 16.1 Common Response Envelope

Successful write operations return:

```json
{
  "success": true,
  "project_id": "uuid",
  "event_id": "uuid",
  "project_sequence": 3,
  "aggregate_version": 1,
  "context_snapshot_id": "uuid",
  "idempotent_replay": false,
  "persisted": true
}
```

The exact fields relevant to an operation are included in its response.

## 16.2 `pm_get_profile`

Input:

```json
{}
```

Output:

```json
{
  "user_id": "uuid",
  "authenticated": true,
  "identity_status": "VALID"
}
```

No project sequence increment.

## 16.3 `pm_list_projects`

Input:

```json
{
  "query": "AI Project Manager",
  "limit": 20
}
```

Output:

```json
{
  "projects": [
    {
      "project_id": "uuid",
      "name": "AI Project Manager",
      "status": "ACTIVE",
      "role": "OWNER",
      "memory_sequence": 8
    }
  ]
}
```

No project sequence increment.

## 16.4 `pm_create_project`

Input:

```json
{
  "name": "AI Project Manager Test",
  "slug": "ai-project-manager-test",
  "description": "A/B/C acceptance project",
  "idempotency_key": "project-create-A001"
}
```

Output:

```json
{
  "success": true,
  "project_id": "uuid",
  "owner_user_id": "uuid",
  "role": "OWNER",
  "memory_sequence": 1,
  "event_id": "uuid",
  "persisted": true
}
```

The transaction creates:

- Project.
- Owner membership.
- PROJECT_CREATED event.
- Project sequence 1.
- Idempotency result.

## 16.5 `pm_start_session`

Input:

```json
{
  "project_id": "uuid",
  "idempotency_key": "session-start-A001"
}
```

Output:

```json
{
  "success": true,
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "continuity_status": "CONTINUITY_ESTABLISHED",
  "integrity_status": "VALID",
  "previous_sessions": [],
  "project_context": {
    "objectives": [],
    "decisions": [],
    "tasks": [],
    "evidence": []
  },
  "last_verified_event_id": "uuid-or-null",
  "next_action": "Create the first project objective"
}
```

This operation increments the project sequence because it appends SESSION_STARTED.

A retry with the same idempotency key returns the original session and snapshot.

A new conversation must use a new idempotency key.

## 16.6 Common Write Envelope

Every post-session write includes:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "idempotency_key": "unique-operation-key",
  "correlation_id": "uuid"
}
```

Updates additionally include:

```json
{
  "record_id": "uuid",
  "expected_version": 1
}
```

The backend verifies all values.

## 16.7 `pm_get_project_context`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "context_snapshot_id": "uuid",
  "after_sequence": 0,
  "limit": 100
}
```

Output:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "current_memory_sequence": 8,
  "integrity_status": "VALID",
  "continuity_status": "CONTINUITY_ESTABLISHED",
  "objectives": [],
  "decisions": [],
  "tasks": [],
  "evidence": [],
  "recent_events": [],
  "previous_sessions": [],
  "last_verified_action": "Evidence registered",
  "next_action": "Continue the READY task"
}
```

This is read-only.

It does not increment the project sequence.

## 16.8 `pm_create_objective`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "title": "Deliver the first working vertical slice",
  "description": "Prove independent project recovery",
  "idempotency_key": "objective-create-A001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "objective_id": "uuid",
  "status": "ACTIVE",
  "version": 1,
  "memory_sequence": 3,
  "event_id": "uuid",
  "persisted": true
}
```

## 16.9 `pm_create_decision`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 3,
  "context_snapshot_id": "uuid",
  "title": "Use PostgreSQL in the isolated prototype",
  "rationale": "Test transactional persistence",
  "idempotency_key": "decision-create-A001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "decision_id": "uuid",
  "status": "PROPOSED",
  "version": 1,
  "memory_sequence": 4,
  "event_id": "uuid",
  "persisted": true
}
```

This is test data only.

It does not approve DEC-02.

## 16.10 `pm_approve_decision`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 4,
  "context_snapshot_id": "uuid",
  "decision_id": "uuid",
  "expected_version": 1,
  "approval_note": "Explicitly approved for the test project",
  "idempotency_key": "decision-approve-A001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "decision_id": "uuid",
  "status": "APPROVED",
  "version": 2,
  "approved_by": "authenticated-user-uuid",
  "memory_sequence": 5,
  "event_id": "uuid",
  "persisted": true
}
```

The user must explicitly authorize this action.

## 16.11 `pm_create_task`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 5,
  "context_snapshot_id": "uuid",
  "objective_id": "uuid",
  "title": "Implement the first memory recovery API",
  "description": "Create the backend recovery operation",
  "status": "READY",
  "idempotency_key": "task-create-A001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "task_id": "uuid",
  "status": "READY",
  "version": 1,
  "memory_sequence": 6,
  "event_id": "uuid",
  "persisted": true
}
```

## 16.12 `pm_register_evidence`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 6,
  "context_snapshot_id": "uuid",
  "evidence_type": "DOCUMENT",
  "source_type": "USER_PROVIDED",
  "source_ref": "test-fixture://conversation-a/evidence-001",
  "description": "Test evidence for TASK-001",
  "verification_status": "USER_REPORTED",
  "task_id": "uuid",
  "relationship_type": "COMPLETION_PROOF",
  "idempotency_key": "evidence-register-A001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "evidence_id": "uuid",
  "verification_status": "USER_REPORTED",
  "linked_task_id": "uuid",
  "memory_sequence": 7,
  "event_id": "uuid",
  "persisted": true
}
```

The Evidence and task link are created in the same transaction.

The evidence is not VERIFIED.

## 16.13 `pm_update_task`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 9,
  "context_snapshot_id": "uuid",
  "task_id": "uuid",
  "expected_version": 1,
  "new_status": "IN_PROGRESS",
  "reason": "Authorized continuation in Conversation B",
  "idempotency_key": "task-update-B001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "task_id": "uuid",
  "previous_status": "READY",
  "new_status": "IN_PROGRESS",
  "version": 2,
  "memory_sequence": 10,
  "event_id": "uuid",
  "persisted": true
}
```

## 16.14 `pm_end_session`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 10,
  "context_snapshot_id": "uuid",
  "status": "COMPLETED",
  "last_verified_event_id": "uuid",
  "next_action": "Continue TASK-001",
  "idempotency_key": "session-end-B001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "session_id": "uuid",
  "status": "COMPLETED",
  "memory_sequence": 11,
  "event_id": "uuid",
  "persisted": true
}
```

A session cannot be completed twice.

A retry returns the original result.

---

# 17. Error Contracts

All errors must contain a stable machine-readable code.

| Code | HTTP-equivalent status | Meaning |
|---|---:|---|
| UNAUTHENTICATED | 401 | Missing or invalid token |
| TOKEN_EXPIRED | 401 | Token expired |
| ACCESS_DENIED | 403 | Insufficient permission |
| PROJECT_NOT_FOUND | 404 | Project not accessible |
| RECORD_NOT_FOUND | 404 | Record does not exist |
| SESSION_NOT_FOUND | 404 | Session does not exist |
| SESSION_NOT_ACTIVE | 409 | Session cannot be used |
| STALE_CONTEXT | 409 | Project sequence changed |
| RECORD_VERSION_CONFLICT | 409 | Aggregate version changed |
| IDEMPOTENCY_KEY_REUSED | 409 | Key reused with a different request |
| INVALID_STATE_TRANSITION | 409 | Invalid domain transition |
| DECISION_NOT_PROPOSED | 409 | Decision cannot be approved |
| TASK_COMPLETION_EVIDENCE_REQUIRED | 409 | No valid completion proof |
| CROSS_PROJECT_REFERENCE | 422 | Referenced record belongs to another project |
| VALIDATION_ERROR | 422 | Invalid input |
| MEMORY_UNAVAILABLE | 503 | Memory backend unavailable |
| PERSISTENCE_OUTCOME_UNKNOWN | 503 | Commit outcome unknown |
| MEMORY_INTEGRITY_FAILURE | 500 | Event/snapshot integrity failure |
| MEMORY_SCHEMA_UNSUPPORTED | 500 | Unsupported event or snapshot version |
| RECOVERY_FAILED | 503 | Project recovery cannot be established |

Example:

```json
{
  "success": false,
  "error": {
    "code": "STALE_CONTEXT",
    "message": "Project state changed after this context was retrieved.",
    "current_memory_sequence": 10,
    "refresh_required": true
  }
}
```

## 17.1 Authentication Expiry

When OAuth expires:

1. Reject the operation.
2. Do not mutate project state.
3. Return UNAUTHENTICATED or TOKEN_EXPIRED.
4. Require the ChatGPT App to complete reauthentication.
5. Retry using the original idempotency key.
6. Return the original committed result if the first attempt succeeded.

## 17.2 Memory Unavailable

If PostgreSQL or Memory Service is unavailable:

- No project write may proceed.
- The plugin must not claim persistence.
- The plugin must not use guessed or cached context for a new write.
- Return MEMORY_UNAVAILABLE.

## 17.3 Recovery Failure

If recovery cannot validate the snapshot and event history:

- Do not establish continuity.
- Do not permit writes.
- Return RECOVERY_FAILED.
- Preserve the available diagnostic evidence.
- Require an authorized recovery procedure.

---

# 18. Exact A → B → C Sequence

This section defines the canonical acceptance scenario.

Use symbolic UUIDs in the following examples.

```text
Project:
P1

Owner:
U1

Conversation A:
SA

Conversation B:
SB

Conversation C:
SC
```

## 18.1 Complete Event Sequence

| Sequence | Event | Aggregate | Aggregate version | Conversation |
|---:|---|---|---:|---|
| 1 | PROJECT_CREATED | project P1 | 1 | Bootstrap |
| 2 | SESSION_STARTED | session SA | 1 | A |
| 3 | OBJECTIVE_CREATED | objective O1 | 1 | A |
| 4 | DECISION_PROPOSED | decision D1 | 1 | A |
| 5 | DECISION_APPROVED | decision D1 | 2 | A |
| 6 | TASK_CREATED | task T1 | 1 | A |
| 7 | EVIDENCE_REGISTERED | evidence E1 | 1 | A |
| 8 | SESSION_COMPLETED | session SA | 2 | A |
| 9 | SESSION_STARTED | session SB | 1 | B |
| 10 | TASK_STATUS_CHANGED | task T1 | 2 | B |
| 11 | SESSION_COMPLETED | session SB | 2 | B |
| 12 | SESSION_STARTED | session SC | 1 | C |

Final expected project sequence after Conversation C initialization:

```text
memory_sequence = 12
```

Snapshots:

| Conversation | Snapshot watermark |
|---|---:|
| A | 2 |
| B | 9 |
| C | 12 |

## 18.2 Conversation A

### A1 — Create project

Call:

`pm_create_project`

Result:

```text
project_id = P1
memory_sequence = 1
event = PROJECT_CREATED
```

### A2 — Start session

Call:

`pm_start_session`

Result:

```text
session_id = SA
memory_sequence = 2
event = SESSION_STARTED
snapshot watermark = 2
```

### A3 — Create objective

Call:

`pm_create_objective`

Result:

```text
objective_id = O1
objective_version = 1
memory_sequence = 3
event = OBJECTIVE_CREATED
```

### A4 — Propose decision

Call:

`pm_create_decision`

Result:

```text
decision_id = D1
decision_version = 1
status = PROPOSED
memory_sequence = 4
event = DECISION_PROPOSED
```

### A5 — Explicitly approve decision

The user explicitly authorizes approval.

Call:

`pm_approve_decision`

Result:

```text
decision_id = D1
decision_version = 2
status = APPROVED
memory_sequence = 5
event = DECISION_APPROVED
```

### A6 — Create task

Call:

`pm_create_task`

Result:

```text
task_id = T1
task_version = 1
status = READY
memory_sequence = 6
event = TASK_CREATED
```

### A7 — Register evidence

Call:

`pm_register_evidence`

Result:

```text
evidence_id = E1
verification_status = USER_REPORTED
task link = T1
memory_sequence = 7
event = EVIDENCE_REGISTERED
```

### A8 — Complete Conversation A session

Call:

`pm_end_session`

Result:

```text
session_id = SA
status = COMPLETED
memory_sequence = 8
event = SESSION_COMPLETED
```

Conversation A is complete.

Its records and events must be independently queryable from PostgreSQL.

## 18.3 Conversation B

Conversation B must be opened as a genuinely independent new ChatGPT conversation.

Do not paste Conversation A's transcript.

Do not paste Conversation A's summary.

Do not manually provide its objective, decision, task, or evidence information.

### B1 — Authenticate

The ChatGPT App must authenticate the same user identity:

```text
issuer = same issuer
subject = same subject
internal user = U1
```

### B2 — Resolve project

Call:

`pm_list_projects`

The backend returns P1.

The user selects P1 if selection is necessary.

### B3 — Start new session

Call:

`pm_start_session`

Result:

```text
project_id = P1
session_id = SB
memory_sequence = 9
event = SESSION_STARTED
snapshot watermark = 9
```

The backend must recover:

```text
Objective O1
Decision D1 = APPROVED
Task T1 = READY
Evidence E1 = USER_REPORTED
Previous session SA = COMPLETED
```

The new session ID must differ from SA.

### B4 — Verify previous state

Call:

`pm_get_project_context`

The backend must return the actual persisted records.

The model must not answer from guessed conversation memory.

### B5 — Update task

The user authorizes the task transition.

Call:

`pm_update_task`

Input:

```text
task_id = T1
expected_version = 1
new_status = IN_PROGRESS
memory_sequence = 9
session_id = SB
```

Result:

```text
task_version = 2
status = IN_PROGRESS
memory_sequence = 10
event = TASK_STATUS_CHANGED
```

### B6 — End Conversation B

Call:

`pm_end_session`

Result:

```text
session_id = SB
status = COMPLETED
memory_sequence = 11
event = SESSION_COMPLETED
```

## 18.4 Conversation C

Conversation C must also be a genuinely independent new ChatGPT conversation.

No transcript or summary from A or B may be supplied.

### C1 — Authenticate

The same OAuth identity must resolve to U1.

### C2 — Resolve project

Call:

`pm_list_projects`

Select P1.

### C3 — Start new session

Call:

`pm_start_session`

Result:

```text
project_id = P1
session_id = SC
memory_sequence = 12
event = SESSION_STARTED
snapshot watermark = 12
```

The backend must recover:

```text
Objective O1
Decision D1 = APPROVED
Task T1 = IN_PROGRESS
Evidence E1 = USER_REPORTED
Session SA = COMPLETED
Session SB = COMPLETED
```

### C4 — Verify B's update

Call:

`pm_get_project_context`

The response must include the event:

```text
sequence = 10
event_type = TASK_STATUS_CHANGED
aggregate_id = T1
aggregate_version = 2
previous_status = READY
new_status = IN_PROGRESS
actor_user_id = U1
session_id = SB
```

The event must prove that Conversation B made the update.

Conversation C must not infer this from a natural-language summary.

### C5 — Optional completion of C

If the test operator wants to close Conversation C, call `pm_end_session`.

That creates:

```text
sequence = 13
event = SESSION_COMPLETED
```

The mandatory A/B/C recovery assertion is already satisfied at sequence 12.

---

# 19. Repository Structure

The following is the complete proposed first-slice repository structure.

No files are created by this specification.

```text
AI-AGENT/
│
├── README.md
├── package.json
├── package-lock.json
├── tsconfig.json
├── eslint.config.js
├── .gitignore
├── .env.example
├── Dockerfile
├── compose.yaml
│
├── src/
│   │
│   ├── server.ts
│   ├── app.ts
│   ├── config.ts
│   │
│   ├── auth/
│   │   ├── oidc.ts
│   │   ├── token-validator.ts
│   │   ├── identity-resolver.ts
│   │   └── authorization.ts
│   │
│   ├── mcp/
│   │   ├── server.ts
│   │   ├── transport.ts
│   │   ├── tool-registry.ts
│   │   ├── tool-instructions.ts
│   │   └── tools/
│   │       ├── profile.ts
│   │       ├── projects.ts
│   │       ├── sessions.ts
│   │       ├── context.ts
│   │       ├── objectives.ts
│   │       ├── decisions.ts
│   │       ├── tasks.ts
│   │       └── evidence.ts
│   │
│   ├── domain/
│   │   ├── project-service.ts
│   │   ├── session-service.ts
│   │   ├── objective-service.ts
│   │   ├── decision-service.ts
│   │   ├── task-service.ts
│   │   ├── evidence-service.ts
│   │   ├── transition-rules.ts
│   │   └── domain-errors.ts
│   │
│   ├── memory/
│   │   ├── event-writer.ts
│   │   ├── event-reader.ts
│   │   ├── event-hasher.ts
│   │   ├── event-schemas.ts
│   │   ├── snapshot-service.ts
│   │   ├── snapshot-validator.ts
│   │   ├── replay-service.ts
│   │   ├── integrity-service.ts
│   │   └── recovery-service.ts
│   │
│   ├── db/
│   │   ├── pool.ts
│   │   ├── transaction.ts
│   │   ├── migrations/
│   │   │   └── 0001_initial_schema.sql
│   │   └── repositories/
│   │       ├── users.repository.ts
│   │       ├── projects.repository.ts
│   │       ├── members.repository.ts
│   │       ├── sessions.repository.ts
│   │       ├── objectives.repository.ts
│   │       ├── decisions.repository.ts
│   │       ├── tasks.repository.ts
│   │       ├── evidence.repository.ts
│   │       ├── events.repository.ts
│   │       ├── snapshots.repository.ts
│   │       └── idempotency.repository.ts
│   │
│   ├── contracts/
│   │   ├── common.ts
│   │   ├── project.ts
│   │   ├── session.ts
│   │   ├── objective.ts
│   │   ├── decision.ts
│   │   ├── task.ts
│   │   ├── evidence.ts
│   │   ├── event.ts
│   │   └── mcp-tools.ts
│   │
│   └── observability/
│       ├── logger.ts
│       ├── metrics.ts
│       ├── tracing.ts
│       └── audit.ts
│
├── tests/
│   │
│   ├── unit/
│   │   ├── transition-rules.test.ts
│   │   ├── event-schemas.test.ts
│   │   ├── event-hasher.test.ts
│   │   ├── snapshot-validator.test.ts
│   │   └── authorization.test.ts
│   │
│   ├── database/
│   │   ├── schema-integrity.test.ts
│   │   ├── project-isolation.test.ts
│   │   ├── event-immutability.test.ts
│   │   ├── snapshot-consistency.test.ts
│   │   └── evidence-constraints.test.ts
│   │
│   ├── integration/
│   │   ├── project-creation.test.ts
│   │   ├── session-lifecycle.test.ts
│   │   ├── decision-approval.test.ts
│   │   ├── task-lifecycle.test.ts
│   │   ├── evidence-registration.test.ts
│   │   ├── idempotency.test.ts
│   │   ├── concurrency.test.ts
│   │   └── recovery.test.ts
│   │
│   ├── security/
│   │   ├── oauth-validation.test.ts
│   │   ├── role-enforcement.test.ts
│   │   ├── session-ownership.test.ts
│   │   ├── cross-project-access.test.ts
│   │   └── replay-protection.test.ts
│   │
│   ├── contract/
│   │   ├── mcp-discovery.test.ts
│   │   ├── mcp-input-schemas.test.ts
│   │   ├── mcp-output-schemas.test.ts
│   │   └── mcp-errors.test.ts
│   │
│   └── e2e/
│       ├── simulated-a-b-c.test.ts
│       ├── actual-chatgpt-a.md
│       ├── actual-chatgpt-b.md
│       └── actual-chatgpt-c.md
│
└── docs/
    ├── architecture.md
    ├── database-design.md
    ├── mcp-integration.md
    ├── security-model.md
    ├── operations.md
    ├── acceptance-test.md
    └── adr/
        ├── 0001-modular-monolith.md
        ├── 0002-project-event-sequence.md
        └── 0003-session-recovery.md
```

## 19.1 File Responsibilities

| File/module | Responsibility |
|---|---|
| `server.ts` | Process entry point and graceful shutdown |
| `app.ts` | Construct and wire application dependencies |
| `config.ts` | Validate environment configuration |
| `oidc.ts` | OIDC discovery and authorization metadata |
| `token-validator.ts` | Verify access tokens |
| `identity-resolver.ts` | Map issuer/subject to internal user |
| `authorization.ts` | Enforce scopes and project roles |
| `mcp/server.ts` | Initialize MCP server |
| `transport.ts` | Streamable HTTP transport |
| `tool-registry.ts` | Register tools |
| `tool-instructions.ts` | Publish safe operating instructions |
| `tools/*` | Validate MCP inputs and invoke domain services |
| `project-service.ts` | Project creation and membership |
| `session-service.ts` | Session start, completion and interruption |
| `objective-service.ts` | Objective transitions |
| `decision-service.ts` | Decision proposal and approval |
| `task-service.ts` | Task transitions and completion rules |
| `evidence-service.ts` | Evidence registration and linking |
| `transition-rules.ts` | Pure domain transition validation |
| `event-writer.ts` | Atomic event append |
| `event-reader.ts` | Event retrieval |
| `event-hasher.ts` | Canonical event hashing |
| `event-schemas.ts` | Versioned event validation |
| `snapshot-service.ts` | Snapshot creation |
| `snapshot-validator.ts` | Snapshot integrity validation |
| `replay-service.ts` | Deterministic event replay |
| `integrity-service.ts` | Chain and projection checks |
| `recovery-service.ts` | New-session context recovery |
| `pool.ts` | PostgreSQL connection pool |
| `transaction.ts` | Transaction and project-lock helper |
| `repositories/*` | Parameterized persistence operations |
| `contracts/*` | Shared typed schemas |
| `logger.ts` | Structured logs |
| `metrics.ts` | Operational metrics |
| `tracing.ts` | Request and transaction tracing |
| `audit.ts` | Security and action audit records |
| `tests/unit/*` | Isolated domain tests |
| `tests/database/*` | Real database constraint tests |
| `tests/integration/*` | Multi-component transaction tests |
| `tests/security/*` | Identity and authorization tests |
| `tests/contract/*` | MCP protocol and schema tests |
| `tests/e2e/simulated-a-b-c.test.ts` | Simulated backend continuity |
| `tests/e2e/actual-chatgpt-*` | Human-observed actual ChatGPT test records |
| `docs/*` | Operational and architectural documentation |

## 19.2 Dependency Boundaries

Allowed dependency direction:

```text
MCP tools
   |
   v
Domain services
   |
   +------> Memory services
   |
   +------> Repository interfaces
                 |
                 v
            PostgreSQL
```

Authentication is a cross-cutting infrastructure dependency.

The domain layer must not import MCP SDK types.

The memory layer must not import ChatGPT-specific types.

Database repositories must not make authorization decisions independently of the domain service.

MCP tools must not execute SQL directly.

The domain layer must not depend on ChatGPT conversation history.

The memory service must remain reusable by future interfaces.

---

# 20. Implementation Sequence

Implementation must follow this order.

## Step 1 — Database and Backend Foundation

Deliver:

- Project configuration.
- PostgreSQL connection.
- Migration runner.
- Initial migration.
- Database runtime role.
- Project repository.
- User repository.
- Membership repository.
- Transaction helper.
- Health endpoint.

Acceptance:

- Migration applies cleanly.
- Owner membership invariant works.
- Project isolation constraints work.
- Runtime role cannot modify immutable events.
- Database integration tests pass.

## Step 2 — Memory Read/Write API

Deliver:

- Event writer.
- Event reader.
- Hash chain.
- Snapshot service.
- Replay service.
- Integrity validation.
- Idempotency repository.
- Recovery service.

Acceptance:

- Event and projection update are atomic.
- Sequence allocation is correct.
- Snapshot watermark is consistent.
- Replay reproduces projection state.
- Idempotent retries do not duplicate events.

## Step 3 — Project Management Domain

Deliver:

- Project creation.
- Objective creation.
- Decision proposal.
- Decision approval.
- Task creation.
- Task update.
- Evidence registration.
- Explicit evidence linking.
- Task completion guard.

Acceptance:

- Domain rules pass.
- Role restrictions pass.
- Version checks pass.
- Cross-project references fail.

## Step 4 — MCP Integration

Deliver:

- MCP server.
- Streamable HTTP endpoint.
- Tool registry.
- Tool schemas.
- OAuth resource protection.
- Authentication middleware.
- Structured error responses.

Acceptance:

- MCP Inspector initializes.
- Tool discovery succeeds.
- Read and write contracts validate.
- Authentication is enforced.
- Unauthorized operations fail.

## Step 5 — Mandatory Session Recovery

Deliver:

- Session start.
- Snapshot creation.
- Previous-session retrieval.
- Event replay.
- Recovery validation.
- Interrupted-session handling.

Acceptance:

- Every new session receives a new ID.
- Project identity remains stable.
- Recovery uses database state.
- Integrity failure blocks writes.

## Step 6 — Simulated A/B/C Acceptance

Deliver:

- Automated simulated A/B/C test.
- Database evidence.
- Event sequence assertions.
- Idempotency assertions.
- Concurrency assertions.

Acceptance:

- Simulated A/B/C passes.
- It is explicitly reported as simulated backend continuity, not ChatGPT integration.

## Step 7 — Deployment and Actual ChatGPT Installation

Deliver:

- HTTPS deployment.
- OAuth provider configuration.
- MCP App connection.
- Tool discovery.
- Installation.
- Actual A/B/C conversations.

Acceptance:

- Actual ChatGPT integration test passes.
- Each conversation is independent.
- Backend evidence proves persistence and recovery.

## Step 8 — Operational Readiness Review

Deliver:

- Logging.
- Metrics.
- Backup.
- Restore test.
- Recovery runbook.
- Security review.
- Owner acceptance.

Acceptance:

- Operational controls are demonstrated.
- No unresolved critical security or integrity defects remain.

---

# 21. Complete Test Strategy

## 21.1 Unit Tests

Required:

1. Project state validation.
2. Objective validation.
3. Decision state transitions.
4. Decision approval authorization.
5. Task state transitions.
6. Task completion evidence requirements.
7. Event payload schema validation.
8. Event schema version dispatch.
9. Event canonical hashing.
10. Snapshot hash validation.
11. Authorization role evaluation.
12. Error mapping.

Unit tests must not be treated as database integrity tests.

## 21.2 Database Tests

Run against real PostgreSQL.

Required tests:

- Unique OIDC issuer/subject.
- Unique project slug per owner.
- Owner membership creation.
- Owner membership cannot be removed without owner transfer.
- Cross-project objective reference rejected.
- Cross-project task reference rejected.
- Cross-project evidence reference rejected.
- Cross-project session reference rejected.
- Cross-project event evidence reference rejected.
- Event sequence uniqueness.
- Aggregate version uniqueness.
- Event UPDATE rejected.
- Event DELETE rejected.
- Snapshot foreign key enforced.
- Snapshot project isolation enforced.
- Approved decision requires approval metadata.
- Approval actor must be a project member.
- Task DONE without completion evidence rejected.
- Task DONE with USER_REPORTED evidence rejected.
- Task DONE with verified completion proof accepted.
- Duplicate idempotency key rejected or replayed according to contract.

## 21.3 Integration Tests

Required:

- Project creation and owner membership in one transaction.
- Session start and snapshot in one transaction.
- Session start rollback on snapshot failure.
- Objective creation with event.
- Decision proposal with event.
- Decision approval with event.
- Task creation with event.
- Evidence creation and link with event.
- Task update with event.
- Session completion with event.
- Idempotent retry.
- Ambiguous commit recovery.
- Stale sequence rejection.
- Aggregate version rejection.
- Projection reconstruction from events.
- Snapshot-plus-event replay.
- Interrupted session recovery.

## 21.4 Security Tests

Required:

- Missing token rejected.
- Invalid signature rejected.
- Wrong issuer rejected.
- Wrong audience rejected.
- Expired token rejected.
- Missing scope rejected.
- Viewer write rejected.
- Editor approval rejected.
- Owner approval accepted.
- Cross-project read rejected.
- Cross-project write rejected.
- Session owned by another user rejected.
- Session from another project rejected.
- Completed session write rejected.
- Model-supplied user ID ignored.
- Idempotency replay by another user rejected.
- OAuth refresh and revocation behavior tested.

## 21.5 MCP Contract Tests

Required:

- Server initialization.
- Streamable HTTP connection.
- Tool discovery.
- Exact tool names.
- Input schema validation.
- Output schema validation.
- Error serialization.
- Authentication behavior.
- Read-only annotations.
- Write-tool side-effect descriptions.
- Tool compatibility after schema changes.

## 21.6 Concurrency Tests

Required:

1. Two writes use the same project sequence.
2. The first transaction commits.
3. The second transaction observes stale sequence.
4. The second transaction is rejected.
5. No duplicate event sequence exists.
6. No projection update is lost.

Also test two independent projects to verify that project locks do not unnecessarily serialize unrelated projects.

---

# 22. Executable Acceptance Procedure

## 22.1 Test Environment

Use:

- One isolated PostgreSQL database.
- One test OAuth identity.
- One OWNER membership.
- One deployed MCP server.
- One installed ChatGPT App.
- Three separate ChatGPT conversations.

Use synthetic test data.

Do not use private production data.

## 22.2 Simulated Backend Test

Run:

`tests/e2e/simulated-a-b-c.test.ts`

The test must:

1. Create P1.
2. Create SA.
3. Create O1.
4. Create D1.
5. Approve D1.
6. Create T1.
7. Register E1.
8. Complete SA.
9. Create SB.
10. Recover A's records.
11. Update T1.
12. Complete SB.
13. Create SC.
14. Recover B's update.
15. Assert all expected sequence values.
16. Assert snapshot watermarks.
17. Assert event hash continuity.
18. Assert task version.
19. Assert session ownership.
20. Assert no duplicate events.

This test proves backend behavior only.

It does not prove that ChatGPT can connect to the App or recover memory in a new conversation.

## 22.3 Actual Conversation A

Open a ChatGPT conversation.

Select the installed Project Manager MCP App.

Authenticate.

Issue the project creation request.

Create:

- Objective.
- Proposed decision.
- Explicitly approved decision.
- Task.
- Evidence.

Verify:

- Tool responses.
- Project ID.
- Event IDs.
- Memory sequence.
- Database rows.
- Snapshot watermark.
- Event hash chain.

Record the actual tool-call evidence.

Do not manually copy project context into the next conversation.

## 22.4 Actual Conversation B

Open a genuinely new ChatGPT conversation.

Do not paste A's history.

Select the same installed App.

Authenticate as the same user.

Call:

`pm_list_projects`

Select P1.

Call:

`pm_start_session`

Verify:

- Same project ID.
- New session ID.
- Same authenticated user.
- Recovered objective.
- Recovered approved decision.
- Recovered task.
- Recovered evidence.
- Previous session SA.
- Memory sequence 9.
- Snapshot watermark 9.

Then authorize the task update.

Call:

`pm_update_task`

Verify:

```text
READY -> IN_PROGRESS
version 1 -> version 2
sequence 9 -> sequence 10
```

Complete the session.

Verify sequence 11.

## 22.5 Actual Conversation C

Open another genuinely new ChatGPT conversation.

Do not paste A or B history.

Select the same App.

Authenticate as the same user.

Call:

`pm_list_projects`

Select P1.

Call:

`pm_start_session`

Verify:

- Same project ID.
- New session ID.
- Memory sequence 12.
- Snapshot watermark 12.
- Objective O1.
- Decision D1 approved.
- Task T1 IN_PROGRESS.
- Evidence E1.
- Sessions SA and SB completed.

Call:

`pm_get_project_context`

Verify the event at sequence 10:

```text
TASK_STATUS_CHANGED
aggregate_id = T1
aggregate_version = 2
previous_status = READY
new_status = IN_PROGRESS
session_id = SB
actor_user_id = U1
```

The database event must prove that Conversation B made the change.

## 22.6 PASS Criteria

The actual A/B/C test passes only if:

1. The three ChatGPT conversations are independent.
2. No previous transcript or summary is supplied to B or C.
3. All three use the installed MCP App.
4. The authenticated identity is consistent.
5. Project ID is stable.
6. Session IDs are different.
7. A's records are recovered in B.
8. B's update is persisted.
9. B's update is recovered in C.
10. Event sequence values match.
11. Snapshot watermarks match.
12. Database records match tool responses.
13. Event history proves the update.
14. Idempotent retries do not duplicate events.
15. Stale writes are rejected.
16. Cross-project references are rejected.
17. Integrity validation succeeds.

## 22.7 FAIL Criteria

The test fails if:

- B or C needs A's transcript.
- The model only repeats information from conversation memory.
- A backend session is silently reused.
- The project ID changes.
- The authenticated identity changes unexpectedly.
- An expected record is missing.
- Task status is stale.
- Event history does not prove the B update.
- A write succeeds without an active session.
- A write succeeds after recovery failure.
- Duplicate events are created by retries.
- A cross-project reference is accepted.
- Snapshot state disagrees with event history.

## 22.8 Evidence Required for Acceptance

The test report must retain:

- Sanitized ChatGPT tool-call records.
- MCP server request logs.
- OAuth identity mapping evidence without exposing tokens.
- Database query results.
- Project event history.
- Snapshot metadata and hashes.
- Session records.
- Objective, Decision, Task, and Evidence records.
- A/B/C session ID comparison.
- A/B/C project sequence comparison.
- Test execution report.
- Tester identity and timestamp.

A simulated backend test must never be reported as actual ChatGPT cross-conversation continuity.

---

# 23. Deployment Architecture

## 23.1 Development Deployment

Use Docker Compose with:

- Application container.
- PostgreSQL container.
- Migration process.
- Health check.
- Test configuration.

The local environment is for backend development and automated tests.

It does not by itself establish ChatGPT accessibility.

## 23.2 ChatGPT Deployment

The MCP endpoint must be reachable through a supported connection method.

Proposed public endpoint:

```text
https://<approved-host>/mcp
```

Alternatively, use a supported Secure MCP Tunnel if the selected ChatGPT environment permits it.

The database remains private.

## 23.3 Secrets

Store secrets outside the repository:

- Database password.
- OAuth client secrets, if applicable.
- Token signing/verification configuration.
- Encryption keys, if introduced.
- Deployment credentials.

Never commit secrets to `AI-AGENT`.

## 23.4 Environment Variables

Proposed `.env.example` keys:

```text
NODE_ENV=
PORT=
DATABASE_URL=
DATABASE_POOL_SIZE=

OIDC_ISSUER=
OIDC_AUDIENCE=
OIDC_CLIENT_ID=
OIDC_CLIENT_SECRET=
OIDC_JWKS_URI=

MCP_PUBLIC_BASE_URL=
MCP_TRANSPORT=

LOG_LEVEL=
SESSION_IDLE_TIMEOUT_SECONDS=

APP_ENVIRONMENT=
```

Real values must not be placed in the repository.

---

# 24. Operational Logging and Diagnostics

## 24.1 Structured Logging

Every request should include:

- Request ID.
- Correlation ID.
- Tool name.
- Project ID.
- Session ID.
- Authenticated internal user ID.
- Operation name.
- Result code.
- Duration.
- Event ID, when applicable.
- Project sequence, when applicable.

Do not log:

- OAuth access tokens.
- Refresh tokens.
- Passwords.
- Database credentials.
- Sensitive user content unnecessarily.
- Full private evidence content.

## 24.2 Required Metrics

Track:

- MCP request count.
- MCP tool error rate.
- Authentication failures.
- Authorization failures.
- Database connection errors.
- Transaction duration.
- Project-lock wait duration.
- Idempotency replay count.
- Stale-context rejection count.
- Snapshot creation duration.
- Snapshot validation failures.
- Event hash validation failures.
- Recovery success/failure rate.
- Session interruption count.

## 24.3 Health Checks

Provide:

```text
GET /health/live
GET /health/ready
```

Liveness checks process health.

Readiness checks:

- Database connectivity.
- Migration compatibility.
- Required configuration.
- Memory service availability.

Do not expose sensitive diagnostics publicly.

## 24.4 Diagnostic Levels

Diagnostics must distinguish:

- Transport failure.
- Authentication failure.
- Authorization failure.
- Domain validation failure.
- Transaction rollback.
- Ambiguous commit.
- Snapshot integrity failure.
- Event integrity failure.
- Unsupported schema version.
- Recovery failure.

An operational error must not be misreported as a successful project operation.

---

# 25. Backup and Recovery

## 25.1 Backup Requirements

The PostgreSQL database is authoritative.

Backups must include:

- Project records.
- Memberships.
- Sessions.
- Objectives.
- Decisions.
- Tasks.
- Evidence.
- Event history.
- Evidence relationships.
- Snapshots.
- Idempotency records.

The backup method must preserve referential integrity.

## 25.2 Backup Policy

The first prototype must define:

- Backup frequency.
- Retention period.
- Encryption at rest.
- Backup access control.
- Backup storage location.
- Restore responsibility.

These are operational parameters requiring owner approval before production use.

## 25.3 Restore Procedure

1. Provision an isolated PostgreSQL instance.
2. Restore the database backup.
3. Verify schema version.
4. Verify project counts.
5. Verify event sequence continuity.
6. Verify event hash chains.
7. Verify snapshot hashes.
8. Replay events from the latest valid snapshot.
9. Compare reconstructed state with projections.
10. Run database integrity tests.
11. Only then authorize application traffic.

## 25.4 Recovery Failure

If restore or replay detects corruption:

- Keep the database unavailable for writes.
- Preserve the corrupted copy for diagnosis.
- Identify the last verified snapshot and event.
- Do not silently discard events.
- Do not invent missing sequence numbers.
- Require an authorized recovery decision.

## 25.5 Recovery Test

A backup is not considered verified until a restore test has completed successfully.

A backup file existing on disk is not proof of recoverability.

---

# 26. Security Requirements

The first slice must satisfy:

1. OAuth token validation on every protected tool call.
2. Project membership checks on every project operation.
3. Role-based authorization.
4. Session ownership checks.
5. Project-scoped foreign keys.
6. Parameterized SQL.
7. No arbitrary SQL MCP tool.
8. No public database port.
9. No committed secrets.
10. Immutable event history.
11. Idempotent writes.
12. Stale-context protection.
13. Sensitive-data redaction in logs.
14. Secure HTTPS transport.
15. Restricted database runtime role.
16. Explicit approval for decision approval.
17. No automatic task completion without verified evidence.
18. No writes when memory recovery fails.

Security controls must be tested, not merely documented.

---

# 27. Unresolved Technical Decisions

The following are technical questions that must be resolved during detailed implementation design without changing the owner decisions.

| ID | Question | Proposed default | Status |
|---|---|---|---|
| TD-01 | Exact OIDC provider | Owner-approved provider | UNKNOWN |
| TD-02 | Hosting provider | Owner-approved host | UNKNOWN |
| TD-03 | Exact MCP SDK version | Stable compatible release | UNKNOWN |
| TD-04 | PostgreSQL minor version | Supported PostgreSQL 16+ | PROPOSED |
| TD-05 | Migration runner | Explicit SQL runner | PROPOSED |
| TD-06 | Canonical JSON implementation | Deterministic canonical serializer | PROPOSED |
| TD-07 | Event hash format | SHA-256 | PROPOSED |
| TD-08 | Snapshot retention | Preserve initial acceptance snapshots | PROPOSED |
| TD-09 | Session idle threshold | Configurable test value | PROPOSED |
| TD-10 | Runtime database role | Restricted non-owner role | PROPOSED |
| TD-11 | Token revocation behavior | Provider-supported validation | UNKNOWN |
| TD-12 | ChatGPT tool confirmation behavior | Verify in target workspace | UNKNOWN |
| TD-13 | OAuth refresh behavior | Verify provider and ChatGPT support | UNKNOWN |
| TD-14 | Secure MCP Tunnel versus public HTTPS | Choose after deployment review | UNKNOWN |
| TD-15 | Production backup retention | Owner decision required | UNKNOWN |

These technical questions do not authorize the system to resolve DEC-01 through DEC-05.

---

# 28. Owner Decisions — Must Remain Unresolved

The following decisions are preserved exactly as unresolved owner decisions.

## DEC-01 — Product Interface and Operating Model

**Status: UNRESOLVED**

The owner must decide the final product interface and operating model.

This specification does not make that decision.

## DEC-02 — Technology Stack and Hosting Environment

**Status: UNRESOLVED**

The owner must decide the final technology stack and hosting environment.

The PostgreSQL and Node.js recommendations in this document are not approval of DEC-02.

## DEC-03 — User Model, Roles, and Data Governance

**Status: UNRESOLVED**

The owner must decide the final user model, roles, privacy, retention, and data-governance policy.

The single synthetic OWNER used in the prototype does not resolve DEC-03.

## DEC-04 — GitHub Integration Permissions and Approval Policy

**Status: UNRESOLVED**

The owner must decide GitHub permissions and approval policy.

The first slice does not perform GitHub writes.

## DEC-05 — Automation Scope and Operational Service Levels

**Status: UNRESOLVED**

The owner must decide automation scope and operational service levels.

The first slice does not introduce autonomous background agents or production SLAs.

No section of this document changes these decisions.

---

# 29. Platform Capabilities and Unverified Assumptions

## 29.1 Documented Capabilities

The current OpenAI documentation describes:

- Custom MCP server connections in ChatGPT.
- Remote HTTPS MCP endpoints.
- Streamable HTTP and SSE support.
- OAuth authentication options.
- Tool discovery.
- Read and write tools.
- App installation and use in conversations.
- Tool enablement and review.
- ChatGPT confirmation behavior for some write actions.

These are platform capabilities documented by OpenAI.

They do not prove this specific implementation works.

## 29.2 Platform Availability

Current published Help Center documentation states that full custom MCP support is available for ChatGPT Business and Enterprise/Edu on web.

It states that Pro currently has read/fetch permissions rather than full write capability.

The documentation does not list Free as having full MCP write capability.

The target account or workspace entitlement must therefore be verified before the actual A/B/C test.

## 29.3 Unverified Assumptions

The following require actual tests:

1. The target ChatGPT account can create a custom MCP App.
2. The target workspace permits the required write tools.
3. The OAuth provider works with ChatGPT's connection flow.
4. Refresh-token renewal works as configured.
5. Tool discovery exposes every required schema.
6. The App remains available in a genuinely new conversation.
7. The user is mapped to the same backend identity.
8. Tool calls use the intended authenticated user.
9. Write confirmations behave as expected.
10. The App invokes `pm_start_session` in a new conversation when instructed.
11. The backend receives enough information to authorize the session.
12. The complete A/B/C acceptance succeeds without transcript transfer.

## 29.4 No Unsupported Claims

Until actual installation and acceptance:

- Do not claim the App is connected.
- Do not claim OAuth works.
- Do not claim cross-conversation continuity works.
- Do not claim the database is deployed.
- Do not claim the MCP tools exist.
- Do not claim a test has passed.

---

# 30. Implementation Readiness Assessment

## 30.1 Specification Completeness

The document defines:

- Product boundary.
- Architecture.
- Database schema.
- Foreign keys.
- Project isolation.
- Owner membership.
- Session ownership.
- Event schema versioning.
- Event immutability.
- Hash chain.
- Snapshot transaction.
- Evidence relationships.
- Task completion rules.
- Decision approval rules.
- Idempotency.
- Optimistic concurrency.
- MCP contracts.
- OAuth responsibilities.
- Recovery behavior.
- Repository structure.
- Module boundaries.
- Implementation order.
- Test strategy.
- Deployment requirements.
- Monitoring.
- Backup and recovery.
- A/B/C acceptance.
- Owner decisions.
- Platform assumptions.

**Specification status: COMPLETE AS A FIRST-SLICE TECHNICAL DESIGN, SUBJECT TO IMPLEMENTATION REVIEW AND SQL EXECUTION VALIDATION.**

## 30.2 Implementation Readiness

The design is sufficiently detailed to enter a formal implementation review.

It is not yet a production-approved implementation baseline.

Before coding begins, the implementation team must:

1. Validate the SQL migration on the selected PostgreSQL version.
2. Validate deferred owner constraints and task-completion triggers.
3. Finalize the canonical event serializer.
4. Finalize the OAuth provider.
5. Verify ChatGPT write-tool availability.
6. Approve the temporary test deployment environment.
7. Confirm test-data handling.
8. Review the migration and transaction protocol.

**Implementation status: NOT STARTED.**

## 30.3 Actual Integration Readiness

The architecture is defined.

The actual ChatGPT integration remains unverified until:

- A remote MCP server is deployed.
- OAuth is configured.
- The custom App is created.
- Tools are discovered.
- The App is installed.
- Actual conversations A, B, and C pass.

**Actual ChatGPT integration: UNKNOWN / NOT EXECUTED.**

---

# 31. Final Technical Self-Audit

| Audit question | Result |
|---|---|
| Does the product retain mandatory Persistent Project Memory? | YES |
| Is the product boundary preserved? | YES |
| Is project identity independent of conversation identity? | YES |
| Are conversation sessions independent? | YES |
| Is backend state authoritative? | YES |
| Are project-scoped foreign keys defined? | YES |
| Is owner membership enforced? | YES, proposed deferred constraint |
| Is session ownership enforced? | YES |
| Is session-start ordering defined? | YES |
| Are snapshots tied to committed sequences? | YES |
| Are evidence links explicit? | YES |
| Are cross-project evidence links prevented? | YES |
| Is event immutability defined? | YES |
| Is event schema versioning defined? | YES |
| Are decision approval rules defined? | YES |
| Are task completion evidence rules defined? | YES |
| Is idempotency defined for every write tool? | YES |
| Is the A/B/C sequence internally consistent? | YES |
| Does each event increment project sequence once? | YES |
| Do reads avoid incrementing project sequence? | YES |
| Are MCP tool contracts defined? | YES |
| Are OAuth responsibilities defined? | YES |
| Is actual ChatGPT availability verified? | NO |
| Is the MCP App installed and tested? | NO |
| Is backend implementation present? | NO |
| Has the SQL been executed? | NO |
| Have automated tests been executed? | NO |
| Have backups been restored in a test? | NO |
| Have DEC-01 through DEC-05 been preserved? | YES |

## 31.1 Contradiction Checks

The following consistency rules apply across the entire specification:

- Project creation produces sequence 1.
- Session start produces one event and one sequence increment.
- Snapshot creation itself does not create another event.
- Snapshot watermark equals the sequence of the SESSION_STARTED event.
- Objective, decision, task, and evidence creation each produce one event.
- Decision approval increments the decision aggregate version.
- Task update increments the task aggregate version.
- Session completion increments the session aggregate version.
- Read operations do not increment project sequence.
- An idempotent replay does not increment project sequence.
- A failed transaction does not increment project sequence.
- A new conversation creates a new session.
- The same project ID is reused.
- The same authenticated identity is resolved independently.
- No write may proceed without a valid active session.
- No write may proceed if memory recovery fails.
- No evidence may be represented as VERIFIED without actual verification.
- No task may become DONE without verified completion evidence.
- No decision may be approved without authorized owner action.

---

# 32. Traceable Acceptance Matrix

| Requirement ID | Requirement | Specification section | Verification method | Status |
|---|---|---:|---|---|
| REQ-001 | Integrated product boundary | 1 | Architecture review | PROPOSED |
| REQ-002 | Mandatory Persistent Project Memory | 1, 10 | Architecture review | PROPOSED |
| REQ-003 | Stable project identity | 6 | Database + A/B/C test | NOT EXECUTED |
| REQ-004 | Independent conversation sessions | 6, 14 | A/B/C test | NOT EXECUTED |
| REQ-005 | Backend authoritative state | 1, 4 | Persistence inspection | NOT EXECUTED |
| REQ-006 | OAuth authentication | 7 | OAuth integration test | NOT EXECUTED |
| REQ-007 | Stable authenticated user mapping | 6, 7 | Identity integration test | NOT EXECUTED |
| REQ-008 | Role-based authorization | 7 | Security tests | NOT EXECUTED |
| REQ-009 | Project-scoped foreign keys | 8 | PostgreSQL integration tests | NOT EXECUTED |
| REQ-010 | Owner membership invariant | 8 | Deferred constraint test | NOT EXECUTED |
| REQ-011 | Session ownership | 7, 8 | Security/database test | NOT EXECUTED |
| REQ-012 | Immutable event history | 8 | Trigger and privilege test | NOT EXECUTED |
| REQ-013 | Event schema versioning | 9 | Schema compatibility test | NOT EXECUTED |
| REQ-014 | Event hash chain | 8, 9 | Integrity test | NOT EXECUTED |
| REQ-015 | Atomic state/event persistence | 12 | Transaction rollback test | NOT EXECUTED |
| REQ-016 | Project sequence consistency | 11, 18 | Sequence assertions | NOT EXECUTED |
| REQ-017 | Snapshot watermark correctness | 10, 18 | Snapshot consistency test | NOT EXECUTED |
| REQ-018 | Session/snapshot atomicity | 10 | Failure-injection test | NOT EXECUTED |
| REQ-019 | Explicit evidence relationships | 13 | Database relationship tests | NOT EXECUTED |
| REQ-020 | Cross-project evidence isolation | 8, 13 | Negative FK tests | NOT EXECUTED |
| REQ-021 | Decision approval constraints | 8, 7 | Role and transition tests | NOT EXECUTED |
| REQ-022 | Task completion proof | 8, 13 | Trigger and domain tests | NOT EXECUTED |
| REQ-023 | Idempotency for every write | 12, 16 | Retry and duplicate tests | NOT EXECUTED |
| REQ-024 | Optimistic concurrency | 12 | Concurrent transaction test | NOT EXECUTED |
| REQ-025 | MCP transport | 15 | MCP Inspector | NOT EXECUTED |
| REQ-026 | MCP tool discovery | 15, 16 | Actual App discovery | NOT EXECUTED |
| REQ-027 | MCP tool contracts | 16 | Contract tests | NOT EXECUTED |
| REQ-028 | Authentication expiry handling | 17 | OAuth expiry test | NOT EXECUTED |
| REQ-029 | Memory-unavailable behavior | 17 | Failure-injection test | NOT EXECUTED |
| REQ-030 | Recovery-failure behavior | 10, 17 | Corruption test | NOT EXECUTED |
| REQ-031 | Complete repository structure | 19 | Repository review | PROPOSED |
| REQ-032 | Module dependency boundaries | 19 | Architecture/code review | PROPOSED |
| REQ-033 | Implementation sequence | 20 | Delivery review | PROPOSED |
| REQ-034 | Unit test strategy | 21 | Test suite review | PROPOSED |
| REQ-035 | Database test strategy | 21 | PostgreSQL test suite | PROPOSED |
| REQ-036 | Security test strategy | 21, 26 | Security test suite | PROPOSED |
| REQ-037 | MCP test strategy | 21 | MCP contract tests | PROPOSED |
| REQ-038 | Simulated A/B/C test | 22 | Automated backend test | NOT EXECUTED |
| REQ-039 | Actual ChatGPT A/B/C test | 22 | Three independent ChatGPT conversations | NOT EXECUTED |
| REQ-040 | Deployment requirements | 23 | Deployment verification | NOT EXECUTED |
| REQ-041 | Operational logging | 24 | Log inspection | NOT EXECUTED |
| REQ-042 | Monitoring and diagnostics | 24 | Metrics inspection | NOT EXECUTED |
| REQ-043 | Backup requirements | 25 | Backup verification | NOT EXECUTED |
| REQ-044 | Restore and replay | 25 | Isolated restore test | NOT EXECUTED |
| REQ-045 | Preserve DEC-01 | 28 | Owner-decision audit | UNRESOLVED |
| REQ-046 | Preserve DEC-02 | 28 | Owner-decision audit | UNRESOLVED |
| REQ-047 | Preserve DEC-03 | 28 | Owner-decision audit | UNRESOLVED |
| REQ-048 | Preserve DEC-04 | 28 | Owner-decision audit | UNRESOLVED |
| REQ-049 | Preserve DEC-05 | 28 | Owner-decision audit | UNRESOLVED |
| REQ-050 | No unsupported implementation claims | Entire document | Evidence audit | NOT EXECUTED |

---

# 33. Final Owner Questions and Next Action

## 33.1 Is the specification complete?

**YES — as a complete first-slice technical specification.**

It defines the architecture, data model, transaction protocol, MCP contracts, security requirements, recovery mechanism, implementation sequence, test strategy, and acceptance criteria.

The SQL and transaction design still require execution-level validation against the selected PostgreSQL version before implementation approval.

## 33.2 Is the first vertical slice ready for implementation?

**READY FOR FORMAL IMPLEMENTATION REVIEW; NOT YET APPROVED FOR IMPLEMENTATION.**

The remaining prerequisites are:

- Technical validation of the SQL migration.
- OAuth provider selection.
- Approved test hosting.
- Confirmation of ChatGPT custom MCP write access.
- Approval of synthetic test identity and data handling.

## 33.3 Which owner decisions remain required?

All five remain unresolved:

- DEC-01 — Product Interface and Operating Model.
- DEC-02 — Technology Stack and Hosting Environment.
- DEC-03 — User Model, Roles, and Data Governance.
- DEC-04 — GitHub Integration Permissions and Approval Policy.
- DEC-05 — Automation Scope and Operational Service Levels.

No recommendation in this document resolves any of them.

## 33.4 What must be tested in the actual ChatGPT environment?

The actual target environment must prove:

1. Custom MCP App creation is permitted.
2. OAuth authentication works.
3. The App discovers all required tools.
4. Write tools are available.
5. The App can create a project.
6. Conversation B can recover it without A's transcript.
7. Conversation C can recover B's persisted task update.
8. The backend records and event sequence prove the continuity.
9. Authentication expiry and recovery behave correctly.
10. Memory failure blocks writes.

A simulated test cannot replace this test.

## 33.5 What is the single next action?

**Conduct a formal implementation-readiness review of this specification, beginning with execution-level validation of Migration 0001 and its deferred database constraints.**

No implementation, repository modification, deployment, or test execution is authorized or claimed by this document.
