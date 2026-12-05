# AI Project Manager
## First Vertical Slice — Build-Ready Implementation Specification

**Version:** 1.0  
**Status:** PROPOSED — IMPLEMENTATION SPECIFICATION  
**Architecture:** Integrated Project Management Engine + Mandatory Persistent Project Memory  
**Repository:** `mb6226/AI-AGENT`  
**Scope:** One project, one objective, one approved decision, one task, one evidence record, and independent A/B/C conversation recovery.

---

# 1. Implementation Objective

Build the smallest real implementation that proves the following:

1. ChatGPT can communicate with the Project Manager backend through an installed MCP-based plugin.
2. The backend creates and maintains authoritative project state.
3. Every accepted project change is durably persisted.
4. A new ChatGPT conversation can retrieve the same project without receiving the previous conversation's history.
5. The new conversation can continue managing the project.
6. A third independent conversation can verify the new change.

The product boundary remains:

**AI Project Manager = Project Management Engine + Persistent Project Memory**

The AI model is not the memory store.

The ChatGPT conversation is not the project database.

The plugin instructions are not the persistence mechanism.

The backend is authoritative.

## 1.1 First-slice exclusions

Do not implement:

- General-purpose scheduling.
- Advanced resource management.
- Vector databases.
- Autonomous multi-agent execution.
- External GitHub write operations.
- Full project reporting.
- Enterprise multi-tenant administration.
- Raw conversation transcript archival.
- Complex artifact upload infrastructure.
- Distributed microservices.

The first slice contains only the records and operations required by the A/B/C acceptance test.

---

# 2. Repository Inspection

## 2.1 Current verified repository state

The repository was inspected again before preparing this specification.

Repository:

`mb6226/AI-AGENT`

Verified facts at the time of inspection:

| Item | Result |
|---|---|
| Repository visibility | PUBLIC |
| Default branch | `main` |
| Root tree | `reply.md` only |
| `reply.md` | Contains the integrated architecture proposal |
| README.md | Not present in inspected root |
| Backend source modules | Not present in inspected tree |
| Database migrations | Not present in inspected tree |
| MCP server implementation | Not present in inspected tree |
| Plugin-to-memory API | NOT VERIFIED |
| Database schema | NOT VERIFIED |
| Automated tests | NOT VERIFIED |
| Cross-conversation test | NOT EXECUTED |

The inspected tree contained no application source files or test directories.

Recent commit history exists, but it does not establish a working backend or memory implementation.

The architecture document is not implementation evidence.

## 2.2 Existing plugin capability

The installed `project-manager-agent` skill was inspected.

Its content establishes:

- Project discovery and planning instructions.
- Evidence-based status reporting.
- Task and risk management behavior.
- Decision tracking behavior.
- Repository inspection expectations.
- Human authorization principles.

It does not establish:

- A remote Memory API connection.
- An authenticated project identity.
- A session initialization API.
- Persistent state retrieval.
- Persistent write operations.
- Cross-conversation recovery.

Therefore:

**Installed Project Manager skill: VERIFIED.**

**Installed skill connected to a Persistent Memory backend: UNKNOWN / NOT VERIFIED.**

The implementation below supplies the missing connection.

## 2.3 Repository security constraint

The inspected repository is public.

It must not be used to store private project memory or confidential session records.

The backend database must be separate from the public source-code repository.

The repository may contain application code, public architecture documents, migrations, and tests, but not production credentials or private project data.

---

# 3. Recommended Technology Stack

## 3.1 Backend

| Component | Recommendation | Reason |
|---|---|---|
| Runtime | Node.js 22 LTS | Stable server runtime |
| Language | TypeScript | Typed API and domain contracts |
| HTTP framework | Fastify | Lightweight HTTP server |
| Plugin protocol | Model Context Protocol (MCP) | Direct ChatGPT tool integration |
| MCP implementation | Official MCP TypeScript SDK | Avoid custom protocol implementation |
| Input validation | Zod | Runtime validation of every tool input |
| Database | PostgreSQL 16+ | Transactions, constraints, JSONB, concurrency |
| SQL layer | Kysely or explicit parameterized SQL | Typed queries and transparent SQL |
| Authentication | OAuth 2.1 / OpenID Connect | Stable authenticated user identity |
| Token validation | `jose` | JWT signature, issuer, audience, and expiry validation |
| Tests | Vitest | Unit and integration testing |
| Database test environment | Testcontainers or isolated PostgreSQL container | Real transaction testing |
| Local deployment | Docker Compose | Reproducible development environment |

The SQL migrations must remain explicit and reviewable.

Do not hide important integrity rules inside ORM conventions.

## 3.2 Why PostgreSQL

PostgreSQL is recommended because the first vertical slice needs:

- Atomic state/event transactions.
- Composite foreign keys.
- Unique constraints.
- Record version checks.
- Project-level sequence allocation.
- Row-level locking.
- JSONB event payloads.
- Reliable recovery queries.

The most important requirement is that an accepted state transition and its immutable event must be committed in one database transaction.

PostgreSQL provides a direct way to implement that requirement.

## 3.3 Deployment topology

The first deployment should be one application and one database.

```text
                    CHATGPT
                       |
                       |
                 MCP over HTTPS
                       |
                       v
             AI PROJECT MANAGER
                  MCP SERVER
                       |
             +---------+---------+
             |                   |
             v                   v
        AUTHENTICATION       DOMAIN ENGINE
             |                   |
             |                   v
             |              MEMORY SERVICE
             |                   |
             |                   v
             |              POSTGRESQL
             |                   |
             +-------------------+
```

Required deployment properties:

- Public HTTPS endpoint for ChatGPT connectivity.
- Private database network.
- TLS between external client and MCP server.
- Database credentials available only to backend.
- Secrets supplied through deployment environment.
- Database backups for any data that must be retained.
- No direct database access from ChatGPT.

Do not expose PostgreSQL to ChatGPT.

---

# 4. Critical Plugin Integration Architecture

This is the central integration requirement.

## 4.1 The actual communication path

The installed ChatGPT plugin must communicate through an MCP server.

The complete path is:

```text
USER
 |
 v
CHATGPT CONVERSATION
 |
 v
INSTALLED AI PROJECT MANAGER APP
 |
 | MCP tool invocation
 v
REMOTE MCP SERVER
 |
 | Validate OAuth access token
 | Resolve authenticated user
 | Validate tool arguments
 v
PROJECT MANAGEMENT DOMAIN SERVICE
 |
 v
PERSISTENT MEMORY SERVICE
 |
 v
POSTGRESQL
 |
 v
STRUCTURED TOOL RESULT
 |
 v
CHATGPT
 |
 v
USER RESPONSE
```

ChatGPT never connects directly to the database.

The AI model never receives database credentials.

The MCP server exposes only the operations permitted by the user's authenticated identity.

## 4.2 MCP server endpoint

Proposed endpoint:

```text
POST https://<approved-host>/mcp
```

The server must implement the supported remote MCP transport.

Use the current supported streaming HTTP transport.

The server must expose:

- MCP initialization.
- Tool discovery.
- Tool invocation.
- OAuth authentication metadata.
- Structured tool results.
- Consistent error responses.

The actual hostname remains an environment/deployment decision.

## 4.3 ChatGPT plugin configuration

The implementation team must:

1. Deploy the MCP server to an HTTPS-accessible environment.
2. Configure its OAuth authorization mechanism.
3. Publish the protected-resource metadata.
4. Configure the MCP server URL in ChatGPT.
5. Configure authentication.
6. Create the custom MCP plugin/app.
7. Review the discovered tools.
8. Enable the required read and write tools.
9. Install the app.
10. Start a new conversation and invoke it.

The custom app must expose the Memory tools described in this document.

The existing project-management skill can continue to provide behavioral instructions, but the MCP app supplies the actual backend operations.

These are two different responsibilities.

## 4.4 Required plugin tools

The first release must expose these tools:

| Tool | Purpose | Access |
|---|---|---|
| `pm_get_profile` | Resolve authenticated account identity | Read |
| `pm_list_projects` | List accessible projects | Read |
| `pm_create_project` | Create one project | Write |
| `pm_start_session` | Create a new backend session and recover project state | Write |
| `pm_get_project_context` | Retrieve current project state and event history | Read |
| `pm_create_objective` | Create objective | Write |
| `pm_create_decision` | Create proposed decision | Write |
| `pm_approve_decision` | Approve a decision | Write |
| `pm_create_task` | Create task | Write |
| `pm_register_evidence` | Register evidence metadata and provenance | Write |
| `pm_update_task` | Make an authorized task change | Write |
| `pm_end_session` | Persist session completion | Write |

These tools must be registered with strict input schemas.

No arbitrary SQL tool is permitted.

No general-purpose database query tool is permitted.

## 4.5 Tool behavior instructions

The installed Project Manager app must include these mandatory operating instructions:

```text
For every project-related request:

1. Resolve the intended project.
2. Invoke pm_start_session.
3. Use only the returned project context and identifiers.
4. Do not rely on previous conversation history.
5. Do not invent project IDs, session IDs, record versions,
   memory sequences, or snapshot IDs.
6. Before every project write, use the current session context.
7. Include expected record versions and memory sequence.
8. If the backend reports stale context, retrieve fresh context.
9. Do not claim a change was saved unless the backend confirms it.
10. Invoke pm_end_session when the session is completed.
```

The backend must independently enforce the important parts of these instructions.

The model's compliance is not the security boundary.

---

# 5. How a Completely New ChatGPT Conversation Recovers the Same Project

This is the exact continuity mechanism.

## 5.1 What persists between conversations

The backend persists:

- `project_id`
- Project records.
- Objectives.
- Decisions.
- Tasks.
- Evidence.
- Immutable events.
- Current projections.
- Snapshots.
- Previous session records.
- User-to-project membership.

A new conversation does not need the previous conversation's ID or message history.

## 5.2 What changes between conversations

Each new conversation receives a new backend `session_id`.

For example:

```text
Conversation A:
  project_id = PRJ-001
  session_id = SES-A

Conversation B:
  project_id = PRJ-001
  session_id = SES-B

Conversation C:
  project_id = PRJ-001
  session_id = SES-C
```

The project ID remains stable.

The session ID changes.

This is intentional.

A session represents one working period, not the project itself.

## 5.3 Project identity resolution

The user is authenticated through OAuth.

The MCP server validates the access token and resolves:

```text
issuer
subject
    |
    v
app_users.id
    |
    v
project_members
    |
    v
accessible project IDs
```

The authenticated identity comes from the validated token.

The backend must never trust a `user_id` supplied by the model.

If the user says "resume my project", the plugin calls:

`pm_list_projects`

The backend returns accessible projects.

If exactly one project is an appropriate match, the plugin can select it.

If multiple projects match, the user must select one.

The plugin must not guess.

## 5.4 Session recovery

The plugin then calls:

`pm_start_session`

The backend:

1. Validates authentication.
2. Resolves project membership.
3. Creates a new session ID.
4. Reads the latest project state.
5. Reads the latest committed project sequence.
6. Validates event and projection consistency.
7. Builds a deterministic snapshot.
8. Persists the snapshot.
9. Records session startup.
10. Returns the recovered context.

The response contains the project ID, new session ID, current memory sequence, snapshot ID, and recovered project state.

ChatGPT then uses this returned context to continue work.

The backend does not need Conversation A's messages.

## 5.5 Important distinction

The system must not rely on a stable ChatGPT conversation ID.

The first slice does not require one.

The backend session is created explicitly by `pm_start_session`.

Cross-conversation continuity is established by:

**Authenticated user identity + stable project ID + durable project records + new session initialization.**

This is the core mechanism.

---

# 6. Authentication and Authorization

## 6.1 OAuth design

Use OAuth 2.1 Authorization Code with PKCE.

The MCP server acts as the protected resource server.

The identity provider acts as the authorization server.

The access token must contain or resolve:

- Issuer.
- Subject.
- Audience.
- Expiration.
- Granted scopes.

Recommended scopes:

```text
pm:read
pm:write
```

Read tools require `pm:read`.

Write tools require `pm:write`.

The MCP server must validate the token on every tool invocation.

Invalid or expired tokens must be rejected.

## 6.2 User mapping

Use the stable identity pair:

```text
(issuer, subject)
```

Map it to an internal `app_users.id`.

Do not use:

- Display name.
- Email address alone.
- ChatGPT conversation ID.
- Model-generated user ID.
- User-supplied project owner ID.

Email may be stored as optional profile information, but the identity key is issuer plus subject.

## 6.3 First-slice authorization model

Use three roles:

| Role | Read | Create project | Create/update records | Approve decision |
|---|---:|---:|---:|---:|
| OWNER | Yes | Yes | Yes | Yes |
| EDITOR | Yes | No | Yes | No |
| VIEWER | Yes | No | No | No |

The first acceptance test uses one authenticated OWNER.

Do not implement a complex organization hierarchy yet.

## 6.4 Approval behavior

The `pm_approve_decision` operation must:

- Require an authenticated user.
- Require project OWNER permission.
- Require a currently PROPOSED decision.
- Check the expected decision version.
- Require the user to have explicitly requested approval.
- Record the authenticated approver.
- Persist the approval event and projection atomically.

ChatGPT's UI confirmation behavior is not a substitute for backend authorization.

---

# 7. Exact Database Schema

## 7.1 Tables

The first slice requires these tables:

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
11. `memory_snapshots`
12. `idempotency_requests`

These tables are sufficient for the required first slice.

## 7.2 PostgreSQL migration

The following is the proposed initial schema.

```sql
CREATE TABLE app_users (
    id UUID PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (issuer, subject)
);

CREATE TABLE projects (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'ARCHIVED')),
    owner_user_id UUID NOT NULL REFERENCES app_users(id),
    memory_sequence BIGINT NOT NULL DEFAULT 0
        CHECK (memory_sequence >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (owner_user_id, slug),
    UNIQUE (id, owner_user_id)
);

CREATE TABLE project_members (
    project_id UUID NOT NULL REFERENCES projects(id),
    user_id UUID NOT NULL REFERENCES app_users(id),
    role TEXT NOT NULL
        CHECK (role IN ('OWNER', 'EDITOR', 'VIEWER')),
    added_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, user_id)
);

CREATE TABLE sessions (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    user_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'ACTIVE',
            'COMPLETED',
            'INTERRUPTED',
            'RECOVERY_REQUIRED'
        )),
    start_memory_sequence BIGINT NOT NULL,
    context_snapshot_id UUID,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at TIMESTAMPTZ,
    last_verified_event_id UUID,
    next_action TEXT,

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, user_id)
        REFERENCES project_members(project_id, user_id)
);

CREATE TABLE objectives (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    title TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),
    created_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, created_by)
        REFERENCES project_members(project_id, user_id)
);

CREATE TABLE decisions (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    title TEXT NOT NULL,
    rationale TEXT,
    status TEXT NOT NULL
        CHECK (status IN (
            'PROPOSED',
            'APPROVED',
            'REJECTED',
            'SUPERSEDED',
            'WITHDRAWN',
            'EXPIRED'
        )),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),
    proposed_by UUID NOT NULL,
    approved_by UUID,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, proposed_by)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, approved_by)
        REFERENCES project_members(project_id, user_id),

    CHECK (
        (status = 'APPROVED'
            AND approved_by IS NOT NULL
            AND approved_at IS NOT NULL)
        OR
        (status <> 'APPROVED')
    )
);

CREATE TABLE tasks (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    objective_id UUID NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL
        CHECK (status IN (
            'BACKLOG',
            'READY',
            'IN_PROGRESS',
            'BLOCKED',
            'IN_REVIEW',
            'DONE',
            'CANCELLED'
        )),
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

CREATE TABLE evidence (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    evidence_type TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_ref TEXT,
    description TEXT NOT NULL,
    content_sha256 CHAR(64),
    observed_at TIMESTAMPTZ,
    verification_status TEXT NOT NULL
        CHECK (verification_status IN (
            'USER_REPORTED',
            'VERIFIED',
            'UNVERIFIED',
            'UNAVAILABLE'
        )),
    registered_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),

    FOREIGN KEY (project_id, registered_by)
        REFERENCES project_members(project_id, user_id)
);

CREATE TABLE memory_events (
    event_id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    project_sequence BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version INTEGER NOT NULL,
    event_index SMALLINT NOT NULL DEFAULT 1,
    actor_user_id UUID NOT NULL,
    session_id UUID,
    payload JSONB NOT NULL,
    evidence_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    idempotency_key TEXT NOT NULL,
    correlation_id UUID NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_time TIMESTAMPTZ,
    previous_event_hash CHAR(64),
    event_hash CHAR(64) NOT NULL,

    UNIQUE (project_id, project_sequence),

    UNIQUE (
        project_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_index
    ),

    FOREIGN KEY (project_id, actor_user_id)
        REFERENCES project_members(project_id, user_id),

    FOREIGN KEY (project_id, session_id)
        REFERENCES sessions(project_id, id)
);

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

CREATE TABLE memory_snapshots (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id),
    memory_sequence BIGINT NOT NULL,
    schema_version INTEGER NOT NULL,
    state_json JSONB NOT NULL,
    state_sha256 CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (project_id, id),
    UNIQUE (project_id, memory_sequence)
);

ALTER TABLE sessions
ADD CONSTRAINT fk_session_snapshot
FOREIGN KEY (project_id, context_snapshot_id)
REFERENCES memory_snapshots(project_id, id);

CREATE TABLE idempotency_requests (
    project_id UUID NOT NULL REFERENCES projects(id),
    user_id UUID NOT NULL REFERENCES app_users(id),
    idempotency_key TEXT NOT NULL,
    request_sha256 CHAR(64) NOT NULL,
    response_json JSONB NOT NULL,
    event_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (project_id, user_id, idempotency_key),

    FOREIGN KEY (project_id, event_id)
        REFERENCES memory_events(project_id, event_id)
);
```

## 7.3 Additional integrity rules

The application must enforce:

1. A project owner must have an OWNER membership record.
2. Every project-scoped record must belong to an existing project.
3. Cross-project relationships must be rejected.
4. A session must belong to the authenticated project member.
5. A session cannot be used after completion.
6. A decision cannot be approved twice.
7. A task must reference an objective in the same project.
8. Evidence references must resolve within the same project.
9. Event sequences must be unique within a project.
10. Record versions must increase on accepted transitions.
11. Snapshot sequence must never exceed the committed project sequence.
12. The event actor must be a project member.
13. Event payloads must validate against their event-type schema.

Polymorphic event aggregate references must also be validated by the domain transaction because a single SQL foreign key cannot directly reference several possible aggregate tables.

## 7.4 Immutable events

The application must not update or delete existing `memory_events`.

Add a database trigger that rejects UPDATE and DELETE operations on this table.

Corrections create new events.

The event hash should be calculated from canonical serialized event content and the preceding event hash.

A hash detects accidental modification; it does not prove that the event's factual content is true.

---

# 8. Event Schema

## 8.1 Event envelope

Every event uses this envelope:

```json
{
  "event_id": "uuid",
  "project_id": "uuid",
  "project_sequence": 7,
  "event_type": "EVIDENCE_REGISTERED",
  "aggregate_type": "evidence",
  "aggregate_id": "uuid",
  "aggregate_version": 1,
  "event_index": 1,
  "actor_user_id": "uuid",
  "session_id": "uuid",
  "recorded_at": "2026-12-05T12:00:00Z",
  "valid_time": "2026-12-05T12:00:00Z",
  "payload": {},
  "evidence_refs": [],
  "idempotency_key": "client-generated-key",
  "correlation_id": "uuid",
  "previous_event_hash": "sha256",
  "event_hash": "sha256"
}
```

## 8.2 First-slice event types

| Event | Aggregate | Projection affected |
|---|---|---|
| PROJECT_CREATED | project | projects |
| SESSION_STARTED | session | sessions |
| OBJECTIVE_CREATED | objective | objectives |
| DECISION_PROPOSED | decision | decisions |
| DECISION_APPROVED | decision | decisions |
| TASK_CREATED | task | tasks |
| EVIDENCE_REGISTERED | evidence | evidence |
| TASK_STATUS_CHANGED | task | tasks |
| SESSION_COMPLETED | session | sessions |
| SESSION_INTERRUPTED | session | sessions |

## 8.3 Event payload examples

Objective:

```json
{
  "objective_id": "uuid",
  "title": "Deliver the first working vertical slice",
  "description": "Prove independent project recovery",
  "status": "ACTIVE"
}
```

Decision approval:

```json
{
  "decision_id": "uuid",
  "previous_status": "PROPOSED",
  "new_status": "APPROVED",
  "approver_user_id": "uuid",
  "approval_note": "Approved by the project owner"
}
```

Task status change:

```json
{
  "task_id": "uuid",
  "previous_status": "READY",
  "new_status": "IN_PROGRESS",
  "reason": "Authorized continuation in Conversation B"
}
```

The application must validate each payload using a versioned schema associated with `event_type`.

---

# 9. Snapshot Schema

A snapshot is a deterministic representation of project state at one committed memory sequence.

Example:

```json
{
  "snapshot_id": "uuid",
  "project_id": "uuid",
  "memory_sequence": 9,
  "schema_version": 1,
  "created_at": "2026-12-05T12:00:00Z",
  "state": {
    "project": {},
    "objectives": [],
    "decisions": [],
    "tasks": [],
    "evidence": [],
    "active_sessions": [],
    "last_verified_event": {},
    "unresolved_work": []
  },
  "state_sha256": "..."
}
```

For the first slice, create a snapshot at every new session start.

This keeps the acceptance scenario simple and makes each independent session's initial state auditable.

The snapshot is immutable.

A later session receives a new snapshot.

---

# 10. Session Schema and Lifecycle

## 10.1 Session record

```json
{
  "session_id": "uuid",
  "project_id": "uuid",
  "user_id": "uuid",
  "status": "ACTIVE",
  "start_memory_sequence": 9,
  "context_snapshot_id": "uuid",
  "started_at": "2026-12-05T12:00:00Z",
  "last_activity_at": "2026-12-05T12:00:00Z",
  "ended_at": null,
  "last_verified_event_id": "uuid",
  "next_action": "Start the first READY task"
}
```

## 10.2 Session status values

- ACTIVE.
- COMPLETED.
- INTERRUPTED.
- RECOVERY_REQUIRED.

## 10.3 New session behavior

Every new ChatGPT conversation calls `pm_start_session`.

The backend creates a new session.

It does not attempt to reuse the previous session ID.

The backend retrieves the project state independently.

## 10.4 Interrupted session behavior

If ChatGPT disappears before `pm_end_session`:

- The session remains ACTIVE until recovery identifies it as stale.
- The backend checks the last committed event and last activity.
- The backend marks it INTERRUPTED when the configured timeout policy is reached.
- The backend never assumes that uncommitted changes happened.
- The next session retrieves the latest committed project state.

For the first prototype, the inactivity threshold is a configurable technical setting, not a production service-level commitment.

---

# 11. Exact MCP Tool Contracts

All tool schemas must be published through MCP tool discovery.

The following contracts define the required inputs and outputs.

## 11.1 `pm_get_profile`

Purpose: Resolve the authenticated application user.

Input:

```json
{}
```

The server derives identity from the OAuth token.

It must not accept a user ID as input.

Output:

```json
{
  "user_id": "uuid",
  "display_name": "Project Owner",
  "authenticated": true
}
```

## 11.2 `pm_list_projects`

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

The results must be limited to projects accessible by the authenticated user.

## 11.3 `pm_create_project`

Input:

```json
{
  "name": "AI Project Manager",
  "description": "First vertical-slice acceptance project",
  "idempotency_key": "create-project-001"
}
```

Output:

```json
{
  "project_id": "uuid",
  "name": "AI Project Manager",
  "memory_sequence": 1,
  "created": true,
  "event_id": "uuid"
}
```

The backend creates:

- Project.
- OWNER membership.
- PROJECT_CREATED event.
- Idempotency result.

All are committed in one transaction.

This is a bootstrap operation. It is the only project operation that cannot receive an existing project ID and session ID because it creates them.

## 11.4 `pm_start_session`

Input:

```json
{
  "project_id": "uuid",
  "idempotency_key": "session-start-A-001"
}
```

Output:

```json
{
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
  "last_verified_action": null,
  "next_valid_action": "Define the first project objective"
}
```

The backend creates the session, records SESSION_STARTED, and persists the snapshot.

The returned context is generated from database state, not the current conversation.

## 11.5 `pm_get_project_context`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "include_events_after_sequence": 0,
  "limit": 100
}
```

Output:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "current_memory_sequence": 8,
  "context_snapshot_id": "uuid",
  "integrity_status": "VALID",
  "objectives": [],
  "decisions": [],
  "tasks": [],
  "evidence": [],
  "recent_events": [],
  "previous_sessions": [],
  "last_verified_action": "Evidence EVD-001 registered",
  "next_valid_action": "Start TASK-001"
}
```

The backend must verify that the session belongs to the project and authenticated user.

## 11.6 Common write envelope

Every project write after session initialization must carry:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "record_refs": [],
  "evidence_refs": [],
  "idempotency_key": "unique-command-key",
  "correlation_id": "uuid"
}
```

For updates to existing records, `record_refs` must contain the expected record version.

For example:

```json
{
  "record_id": "task-uuid",
  "record_type": "task",
  "expected_version": 1
}
```

The backend must not trust a version supplied by the model without comparing it to the database.

## 11.7 `pm_create_objective`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 2,
  "context_snapshot_id": "uuid",
  "title": "Deliver the first working vertical slice",
  "description": "Demonstrate independent project memory recovery",
  "idempotency_key": "objective-create-001",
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

## 11.8 `pm_create_decision`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 3,
  "context_snapshot_id": "uuid",
  "title": "Use PostgreSQL for the isolated first prototype",
  "rationale": "Transactional event and projection persistence",
  "idempotency_key": "decision-create-001",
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

This example decision is test data only.

It does not approve DEC-02.

## 11.9 `pm_approve_decision`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 4,
  "context_snapshot_id": "uuid",
  "decision_id": "uuid",
  "expected_version": 1,
  "approval_note": "Explicitly approved by the project owner",
  "idempotency_key": "decision-approve-001",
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

## 11.10 `pm_create_task`

Input:

```json
{
  "project_id": "uuid",
  "session_id": "uuid",
  "memory_sequence": 5,
  "context_snapshot_id": "uuid",
  "objective_id": "uuid",
  "title": "Implement the first memory recovery API",
  "description": "Create the backend operation used by a new conversation",
  "status": "READY",
  "idempotency_key": "task-create-001",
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

## 11.11 `pm_register_evidence`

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
  "description": "Evidence supporting the first project task",
  "observed_at": "2026-12-05T12:00:00Z",
  "verification_status": "USER_REPORTED",
  "idempotency_key": "evidence-register-001",
  "correlation_id": "uuid"
}
```

Output:

```json
{
  "evidence_id": "uuid",
  "verification_status": "USER_REPORTED",
  "memory_sequence": 7,
  "event_id": "uuid",
  "persisted": true
}
```

The backend must not accept a model-generated claim of VERIFIED without an actual verification procedure.

For the first slice, evidence may be registered as USER_REPORTED.

## 11.12 `pm_update_task`

This operation is used by Conversation B.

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
  "reason": "Authorized continuation in independent Conversation B",
  "idempotency_key": "task-start-B-001",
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

This operation must reject invalid transitions and stale versions.

## 11.13 `pm_end_session`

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
  "idempotency_key": "session-end-B-001",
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

The backend must reject COMPLETED if required session writes remain unverified.

---

# 12. Transaction Boundaries

Every accepted domain command must execute in one transaction.

For example, creating a task must atomically:

1. Validate the session.
2. Validate project membership.
3. Validate the expected project sequence.
4. Validate the objective reference.
5. Validate the task schema.
6. Allocate the next project sequence.
7. Insert the task projection.
8. Insert the immutable TASK_CREATED event.
9. Update the project memory sequence.
10. Persist the idempotency response.
11. Commit.

If any step fails, the entire transaction rolls back.

## 12.1 Project sequence allocation

For every write:

```sql
BEGIN;

SELECT memory_sequence
FROM projects
WHERE id = :project_id
FOR UPDATE;
```

The row lock serializes writes for the same project.

The service calculates:

```text
next_sequence = current_sequence + 1
```

It then writes the projection, event, and new sequence in the same transaction.

Different projects can be updated independently.

## 12.2 Event immutability

After commit:

- Existing events cannot be updated.
- Existing events cannot be deleted.
- Corrections append new events.
- Current projections may be updated.
- Snapshots are immutable.

## 12.3 Snapshot consistency

The snapshot is created from a consistent view of the project projection.

Its `memory_sequence` must equal the committed sequence it represents.

A snapshot cannot claim a later sequence than the state it contains.

---

# 13. Idempotency

Every write tool must receive an idempotency key.

The key is scoped to:

```text
project_id + authenticated_user_id + idempotency_key
```

The backend also calculates a request hash.

Behavior:

| Situation | Result |
|---|---|
| First request | Execute transaction |
| Same key, same request hash | Return original result |
| Same key, different request hash | Reject with IDEMPOTENCY_KEY_REUSED |
| Client timeout after commit | Retry returns original result |
| Client timeout before commit | Retry can execute safely |

The idempotency result and event must be committed in the same transaction.

Do not rely only on an in-memory cache.

---

# 14. Optimistic Concurrency and Stale Context

The first slice should use conservative project-level concurrency.

Every write supplies:

- `memory_sequence`
- `context_snapshot_id`
- Expected record versions where applicable.

The backend checks:

```text
request.memory_sequence == projects.memory_sequence
```

If false:

Return:

```json
{
  "error": {
    "code": "STALE_CONTEXT",
    "message": "Project memory changed after this context was created.",
    "current_memory_sequence": 12,
    "refresh_required": true
  }
}
```

The model must then:

1. Call `pm_get_project_context`.
2. Retrieve current record versions.
3. Re-evaluate the intended change.
4. Submit a new command with current versions and sequence.

Do not automatically rebase stale agent proposals.

The first implementation intentionally favors correctness over maximum write concurrency.

---

# 15. Error Contracts

All errors must have stable machine-readable codes.

| HTTP/MCP condition | Error code | Meaning |
|---|---|---|
| 401 | UNAUTHENTICATED | Missing or invalid token |
| 403 | ACCESS_DENIED | User lacks permission |
| 404 | PROJECT_NOT_FOUND | Project not visible or does not exist |
| 404 | RECORD_NOT_FOUND | Record does not exist |
| 409 | STALE_CONTEXT | Project sequence changed |
| 409 | RECORD_VERSION_CONFLICT | Record version changed |
| 409 | IDEMPOTENCY_KEY_REUSED | Same key used for different request |
| 409 | INVALID_STATE_TRANSITION | Domain transition not allowed |
| 422 | VALIDATION_ERROR | Invalid tool input |
| 422 | CROSS_PROJECT_REFERENCE | Related record belongs to another project |
| 503 | MEMORY_UNAVAILABLE | Memory service unavailable |
| 503 | PERSISTENCE_OUTCOME_UNKNOWN | Commit outcome cannot yet be established |
| 500 | MEMORY_INTEGRITY_FAILURE | Snapshot or event integrity failed |

## 15.1 Ambiguous persistence outcome

If a database connection is lost during commit:

1. Do not immediately create a new command.
2. Query the idempotency key.
3. If the transaction committed, return the original result.
4. If it did not commit, retry safely.
5. If the result cannot be established, return PERSISTENCE_OUTCOME_UNKNOWN.

The model must never claim that an ambiguous write succeeded.

---

# 16. Exact Initial Repository Structure

The inspected repository currently does not contain these application modules.

The following is the proposed initial structure to implement.

```text
AI-AGENT
