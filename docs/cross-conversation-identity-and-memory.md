# Cross-Conversation Identity and Persistent Project Memory

**Status:** DESIGN PROPOSAL — based on the existing PostgreSQL recovery model  
**Baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**Core invariant:** A ChatGPT conversation is temporary; the project and its authoritative memory are durable PostgreSQL records.

## 1. Non-negotiable continuity model

A completely new ChatGPT conversation must be able to resume an existing project without asking the user to retell its history. It does so by authenticating the user again, resolving an explicitly selected project, and retrieving the project's durable memory from PostgreSQL.

Neither ChatGPT conversation history nor an MCP protocol session is the source of truth. They are transient interaction contexts. PostgreSQL project projections, immutable event history, membership, evidence relationships and recovery snapshots are the persistent source of truth.

The recovery package must distinguish:

- Facts stored in authoritative project records.
- Derived summaries and suggested next actions.
- User-reported or unverified evidence.
- Verified evidence and the verifier identity/method.
- Missing, unsupported, stale, or conflicting information.
- Snapshot checkpoint data and its validation status.

A model-generated summary must never silently become a decision, task, evidence verification, risk, or project status record. Any durable change must use the corresponding authenticated MCP operation and database event.

## 2. Identity dimensions — never conflate these identifiers

| Identity | Lifetime | Purpose | Durable authority |
|---|---|---|---|
| External authenticated user | Across logins, subject to IdP lifecycle | OIDC issuer + subject proves who authenticated | IdP; mapped by app |
| Internal application user | Long-lived | Stable actor for ownership, authorship, membership and audit | pm.app_users.id |
| ChatGPT conversation | One conversation; may be copied, branched, deleted or unavailable | User-facing dialogue context | ChatGPT platform; not trusted as app identity |
| MCP protocol session | One transport/protocol lifecycle; can be recreated | Protocol request/response continuity and negotiated state | MCP client/server; not project identity |
| Project | Durable | Security and work boundary | pm.projects.id |
| Persistent project session | Durable work checkpoint | Records a work/recovery session and its starting snapshot | pm.sessions and pm.memory_snapshots |

A ChatGPT conversation ID must not be used as an application user ID, project ID, database actor, or authorization grant. An MCP session ID must not be treated as proof of authentication or project membership. A persistent project session is a database record and can be retrieved after a new conversation and a new MCP connection.

### What survives a restart?

| Event | External/internal identity | ChatGPT conversation | MCP protocol session | Project and persistent sessions |
|---|---|---|---|---|
| User starts a new ChatGPT conversation | Re-authenticated / remapped | New | Usually new | Survive |
| ChatGPT reconnects to MCP | Token revalidated | May remain same | May be new | Survive |
| MCP application container restarts | Revalidated on next request | Usually unaffected | Reconnect/reinitialize may be required | Survive in PostgreSQL |
| PostgreSQL container restarts with named volume | Same identity mapping after DB is available | Unaffected | Reconnect may be required | Survive |
| User's access token expires | User still exists; authorization must refresh | May remain open | Must not bypass auth | Survive |
| Project membership is revoked | User still authenticates | May remain open | May remain open temporarily | Data remains; access denied |

## 3. New-conversation recovery flow

The recommended UX is explicit project selection followed by an authenticated recovery call. A model must not guess the project based on vague conversational similarity, recency, or a remembered project name if more than one candidate exists.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as New ChatGPT conversation
    participant M as MCP resource server
    participant I as OIDC / OAuth
    participant D as PostgreSQL

    U->>C: Resume my project
    C->>M: Connect / MCP initialize with access token
    M->>I: Validate issuer, audience, signature, expiry, scopes
    M->>D: Resolve (iss, sub) to internal user and DB identity
    C->>M: list_accessible_projects(tenant)
    M->>D: Query only current user's tenant/project memberships
    D-->>M: Authorized project choices
    M-->>C: Project IDs, names, tenant, role, disambiguators
    C-->>U: Ask user to select when ambiguous
    U->>C: Select exact project
    C->>M: get_project_recovery(project_id)
    M->>D: RLS-authorized consistent recovery read
    D-->>M: Projections, events, links, latest snapshot and integrity
    M-->>C: Structured recovery package + watermark
    C->>M: Fetch more event pages if required
    M->>D: Read same project history through watermark
    D-->>M: Ordered event page(s)
    M-->>C: Complete history / explicit pagination state
    C-->>U: Resume with recovered context and uncertainty labels
```

### Step A — authenticate the user again

A new conversation has no right to inherit an earlier conversation's authority. ChatGPT obtains or refreshes an access token through the configured OAuth integration. The MCP server validates it and maps the exact (iss, sub) pair to the same internal user UUID.

If the user is unauthenticated, disabled, or cannot be mapped, recovery stops before any project data is read. No fallback to a conversation memory, static shared bearer token, email match, or user-supplied actor UUID is permitted.

### Step B — identify the project safely

Add a project discovery operation such as list_accessible_projects(tenant_id, search, cursor). It must return only projects for which the current internal user has active tenant and project membership. Return only enough metadata to distinguish projects: project UUID, name, slug, tenant display name/ID, user's project role, and safe updated/sequence metadata.

Selection rules:

1. If the user supplies a valid project UUID, resolve it under RLS and return its canonical project name and tenant. If the UUID is inaccessible, return a non-enumerating not-found/unauthorized response.
2. If the user supplies a name or slug, return exact matches only. If more than one result matches, ask the user to choose.
3. If there is exactly one exact match, present the canonical project and tenant before loading extensive history when the name is not unambiguous in the user's context.
4. Never choose a project solely because it was most recently used, most recently updated, or mentioned in an unrelated conversation.
5. A project ID found in prior ChatGPT text is a locator, not authorization. PostgreSQL membership must still pass.
6. Do not recover multiple projects into one context unless the user explicitly requests a cross-project overview and each project is independently authorized.

The current branch exposes get_project_recovery(project_id), but it does not yet expose a purpose-built accessible-project listing tool. That tool and its tenant-aware filtering are implementation dependencies.

### Step C — retrieve authoritative project memory

The recovery operation should return a versioned, machine-readable package:

- Canonical project identity and tenant.
- Current project metadata and memory sequence/watermark.
- Objectives, including status and descriptions.
- Tasks, status and completion metadata.
- Decisions, rationale, approval/rejection/supersession state and approver metadata.
- Evidence, type, verification status, verifier, method and timestamps.
- Task-to-evidence and event-to-evidence relationships.
- Persistent project sessions and their snapshot references.
- Complete immutable event history, or explicit pagination metadata for the complete history.
- Latest valid snapshot checkpoint, sequence and event anchor.
- Integrity results and any unsupported fields.
- Derived blockers and suggested next actions clearly labelled as derived.

The current schema has no first-class project-level status, dedicated risk register, or milestone lifecycle. The system must say those are unsupported; it must not invent an empty risk register or claim that a project has no risks. Current recovery can derive blockers from tasks whose status is BLOCKED. This is not equivalent to a full risk model.

### Step D — reconstruct context, not merely summarize it

The model should reconstruct a working context from the database records:

1. Read the current projections to understand the present state.
2. Read the complete event history in project sequence order to understand how the state evolved and why.
3. Validate event sequence continuity, previous-hash links, project watermark, aggregate versions and evidence relationships.
4. Read the latest persistent session snapshot as a checkpoint.
5. Confirm the snapshot hash, its starting memory sequence and its event anchor.
6. Compare snapshot contents to the authoritative event/projection state at the snapshot's sequence. Do not apply snapshot values as newer than events.
7. Identify decisions that are still PROPOSED versus APPROVED, REJECTED or SUPERSEDED.
8. Treat evidence as UNVERIFIED, USER_REPORTED, VERIFIED or REJECTED exactly as stored. A description or URI is not proof of verification.
9. Derive open work and blockers from actual task states. Distinguish an inferred recommendation from a persisted task.
10. Produce a continuation summary that includes the recovery watermark and uncertainty markers.

A summary is a view over the source records. It does not replace the source records.

## 4. Event history and snapshot authority

### Authority order

1. **Immutable event history** is the authoritative audit record of changes and actor attribution.
2. **Current projections** are the operational current state. Their versions and values must reconcile with the event history.
3. **Snapshots** are immutable recovery checkpoints at a specific project sequence and event hash.
4. **Continuation summaries** are derived, disposable, and regenerated from the above.
5. **ChatGPT conversation context** is ephemeral and may be incomplete, stale, or misleading.

A snapshot must never be treated as a complete substitute for event history. It records a bounded state at a particular point in time; events after that watermark remain necessary to reconstruct current state.

### Snapshot use

- Select the latest snapshot only after validating its content hash and event anchor.
- The snapshot's memory_sequence must equal the persistent session's start_memory_sequence.
- If the snapshot is invalid, mark it invalid and do not silently use it. Reconstruct from authoritative events if the history itself validates.
- If history cannot be validated, stop automatic reconstruction and surface the integrity failure. Do not guess which representation is correct.
- Keep prior snapshots immutable. New project sessions create new snapshots rather than overwriting old ones.

### Event history completeness

The current get_project_recovery implementation reads projections and event history under a PostgreSQL REPEATABLE READ transaction, includes relationship records and latest snapshot metadata, and checks event count/sequence continuity, previous-event links and the project watermark.

A known limitation remains: current recovery does not independently recompute every event's event_hash from its canonical payload. Before treating history integrity as cryptographically complete, implement deterministic event-hash recomputation using exactly the same canonical serialization as the database trigger, plus tamper tests. The database's existing immutable triggers and hash-chain construction remain important controls but do not eliminate this verification gap.

For large projects, the current all-events response is not a scalable long-term API contract. Add a bounded, cursor-based event-history API:

- Recovery header returns project ID, tenant, user authorization context, current memory sequence, last event hash and a recovery watermark.
- Event pages are ordered by project_sequence and are bound to that project and watermark.
- The cursor is opaque, signed or server-side state; it cannot change project, tenant, user or watermark.
- The client fetches all pages needed for complete history. If a page is unavailable, the response explicitly says history is incomplete.
- Each page rechecks the caller's current project membership and token validity.
- If the project advances during pagination, finish the original consistent watermark or restart recovery; do not silently mix versions.

## 5. Representing incomplete or conflicting memory

Use explicit machine-readable states rather than a single confidence score:

| Condition | Required representation | Model behavior |
|---|---|---|
| All projections and events reconcile | COMPLETE / VALID | Resume normally |
| More event pages remain | PARTIAL / next_cursor present | Continue fetching; do not claim complete history |
| Missing sequence or broken hash link | INTEGRITY_FAILURE | Stop mutation recommendations; report conflict |
| Snapshot hash invalid | SNAPSHOT_INVALID | Ignore checkpoint; attempt event reconstruction only if history validates |
| Snapshot older than current watermark | CHECKPOINT_BEHIND | Apply later events; do not treat snapshot as current |
| Projection differs from event replay | PROJECTION_CONFLICT | Stop automatic state mutation and request repair/review |
| Evidence not verified | UNVERIFIED or USER_REPORTED | Never present as verified fact |
| Decision still proposed | PROPOSED | Do not describe as an approved project decision |
| No risk schema exists | UNSUPPORTED | Do not infer “no risks” |
| Access denied or project absent | NOT_FOUND_OR_NOT_AUTHORIZED | Do not reveal whether another user's project exists |

On an integrity conflict, the recovery API should return the affected sequence/aggregate identifiers and a safe diagnostic code, not sensitive database internals. The model must avoid using corrupted state to trigger writes. Repair should be a separate audited operator workflow; never rewrite immutable history to make a test pass.

## 6. Preventing cross-user and cross-tenant leakage

Every recovery call follows this chain:

1. Validate the resource access token for this MCP server.
2. Resolve the exact issuer/subject to an internal user.
3. Select a database LOGIN mapped to that internal user.
4. Execute the query under PostgreSQL RLS.
5. Verify tenant membership and project role.
6. Return only records within the authorized project.
7. Audit the decision without logging tokens or sensitive evidence payloads.

Never trust project IDs, tenant IDs, user IDs, ChatGPT conversation IDs, MCP session IDs, or claimed roles passed in tool arguments as authorization. They are selectors or hints only; database policy decides access.

The database must not reuse a connection authenticated as User A for User B. If connection pooling is added, pool partitioning and identity reset must be proven under concurrency. A leaked transaction/session identity is a cross-tenant data disclosure vulnerability.

The same user may resume a project from multiple ChatGPT conversations. Two different users may share a project only after explicit project membership is granted. One user removing another user's membership must take effect on the next database operation, even if the second user's ChatGPT conversation and MCP transport remain open.

## 7. Persistent project sessions versus ChatGPT conversations

A persistent project session is created through the project's session operation. It records the internal user, project, start sequence and immutable context snapshot. It may be marked ACTIVE, COMPLETED or ABANDONED according to supported service operations.

It is not automatically one-to-one with a ChatGPT conversation. A conversation may:
- Start without creating a persistent session.
- Resume an existing project session.
- Create a new persistent session for a new work period.
- End without marking the persistent session complete.
- Be replaced by a new ChatGPT conversation while the project session remains durable.

The application should expose explicit start/resume/complete/abandon operations and return persistent session IDs. The ChatGPT conversation ID may be stored as optional, opaque correlation metadata only if the platform explicitly provides it and privacy rules permit it. It must not be required for recovery or authorization.

The MCP protocol session is similarly disposable. On reconnection, authenticate again and initialize a new protocol session. The durable project session and project ID are independently selected and recovered.

## 8. Wrong-project prevention and user experience

A safe new-conversation interaction is:

- User: “Resume the Atlas migration project.”
- Server: returns exact authorized matches, including tenant and project IDs.
- If there are multiple “Atlas” projects, ChatGPT asks which one.
- User selects one result.
- Server returns canonical project identity and a short recovery header.
- ChatGPT loads all required history pages and validates completeness.
- ChatGPT summarizes the current state and explicitly identifies blockers, pending decisions and unverified evidence.
- ChatGPT asks for confirmation only when the project identity remains ambiguous or an operation is consequential.

Do not silently recover “the last project” from an earlier conversation. If there is exactly one project with an exact name match, the system may offer it as the sole candidate, but it should still show its tenant/name before consequential changes.

## 9. Required implementation work

1. Add tenant schema and tenant-aware RLS through a new migration.
2. Add list_accessible_projects with pagination, tenant scope and exact search behavior.
3. Add a recovery header plus bounded event-history pages pinned to one watermark.
4. Add deterministic event-hash recomputation and projection-versus-event replay verification.
5. Add explicit integrity status and incomplete-history semantics to recovery responses.
6. Add project member invitation/acceptance/removal and role-management operations with immutable audit events.
7. Add explicit persistent project-session lifecycle operations and session ownership policy.
8. Refactor MCP request handling to map each validated user to the correct database identity on every request.
9. Test fresh ChatGPT conversation + fresh MCP connection for the same user and project, as well as a second user with no membership.
10. Add tests for ambiguous project names, revoked membership during an open conversation, invalid snapshots, missing event pages, projection conflicts and token expiry.

## 10. Acceptance criteria for continuity

A future implementation is accepted only when:

- A user can connect from a completely new ChatGPT conversation and authenticate as the same internal user.
- The user can list only their authorized projects in the selected tenant.
- Ambiguous project names require explicit disambiguation.
- The selected project is recovered from PostgreSQL, not from ChatGPT memory.
- Objectives, tasks, decisions, evidence, sessions, relationships and full event history are returned or explicitly paginated to completion.
- Snapshot is validated as a checkpoint and never replaces event history.
- A deliberately corrupted or incomplete history is reported as incomplete/invalid and does not trigger automatic writes.
- A second user without membership cannot recover the project, even with its UUID.
- Revoking membership blocks the next recovery/tool operation.
- No conversation ID or MCP session ID is required for continuity.
- No shared database identity or client-controlled user ID can impersonate another user.

## 11. Status

**VERIFIED:** PostgreSQL-backed project recovery and session snapshots exist; the recovery read uses a consistent transaction and reports sequence, chain-link, watermark and snapshot integrity checks. Existing Compose CI proved persistence across container recreation.

**DESIGNED:** The new-conversation identity flow, explicit project selection, full-history reconstruction, snapshot authority, incomplete/conflicting memory semantics, and cross-user isolation requirements.

**NOT IMPLEMENTED:** Tenant schema, accessible-project listing, event pagination, complete event-hash recomputation, projection replay verification, invitation/member lifecycle, and a multi-user OAuth identity router.

**NOT TESTED:** Real ChatGPT new-conversation continuity, because no OAuth provider or ChatGPT connection is configured.
