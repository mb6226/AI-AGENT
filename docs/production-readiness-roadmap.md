# Production Identity and ChatGPT Connectivity Roadmap

**Status:** DESIGN ROADMAP — implementation has not started  
**Design baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**Scope guard:** No OAuth implementation, public deployment, cloud resource, hosting spend, ELIOT change, or DEC-01 through DEC-05 decision is included in this milestone.

## 1. Target outcome

Deliver a multi-user AI Project Manager that can be securely connected to a supported ChatGPT custom MCP app, authenticates each human user independently, enforces tenant and project membership in PostgreSQL, and resumes durable project memory from a completely new ChatGPT conversation and MCP connection.

The source of truth remains PostgreSQL. ChatGPT conversation memory is never a substitute for project events, projections, evidence, membership, or snapshots.

## 2. Current baseline

### Verified capabilities

- PostgreSQL-backed projects, users, database identity mappings, project memberships and RLS.
- Project owner established from database-derived actor at creation.
- Project roles OWNER, EDITOR and VIEWER in the schema.
- Separate runtime/verifier database capabilities.
- Immutable event history and sequence/hash chain.
- Persistent project sessions and immutable snapshots.
- Recovery endpoint returning projections, event history, relationships and snapshot integrity.
- Streamable HTTP MCP transport and static deployment-scoped bearer middleware.
- Compose startup, persistence across application/PostgreSQL container recreation, RLS tests and backup/restore have passed the previous CI milestone.

### Known gaps that block multi-user production

- No OAuth 2.1 authorization server integration, OIDC login flow, JWKS validation or protected-resource metadata.
- Static bearer middleware is bound to one configured database LOGIN and is not a multi-user credential model.
- ProjectManagerService reads process-wide runtime/verifier DSNs; it has no request-scoped principal/connection resolver.
- No tenant table or tenant-aware RLS.
- No user invitation, tenant membership administration, project membership lifecycle or owner transfer API.
- No dedicated accessible-project listing tool.
- No bounded/cursor-based event-history API.
- Recovery does not independently recompute every event hash from its canonical content.
- No actual ChatGPT OAuth connector test or verified refresh-token behavior.
- No public HTTPS domain, production host, OAuth client registration or provider credentials.

Do not bypass these gaps with a shared service token, shared database login, client-supplied user ID, or an untrusted PostgreSQL session variable.

## 3. Ordered implementation milestones

Owners and estimates are intentionally UNASSIGNED until a delivery team and provider are selected.

### M0 — Architecture and provider decisions

**Priority:** P0  
**Status:** DESIGNED; approval required  
**Dependencies:** None

Decide and record:

- OIDC issuer and OAuth authorization server; whether one provider does both or a broker federates to an IdP.
- Exact access-token format, issuer, signing algorithms, JWKS rotation, resource audience, scopes, introspection/revocation capability and token TTL.
- Client registration mode supported by the actual ChatGPT MCP client.
- ChatGPT target plan, web surface, workspace policy and whether each user can complete an individual OAuth grant.
- Refresh-token/offline_access behavior supported by both provider and ChatGPT.
- Tenant bootstrap and invitation policy.
- Database identity provisioning model: per-user runtime LOGIN plus per-user verifier LOGIN, or a separately reviewed cryptographic identity-aware DB proxy.
- Evidence verification semantics: user acting as verifier versus a separately designated trusted verifier.
- Account recovery, identity linking and deprovisioning policy.

**Acceptance criteria:**

1. Provider discovery metadata and documentation reviewed.
2. ChatGPT custom MCP compatibility requirements recorded against the target account/workspace.
3. No reliance on email as identity key or shared DB credentials.
4. Database identity-routing model reviewed against the current session_user-based RLS.
5. Decisions recorded in new architecture ADRs without changing DEC-01 through DEC-05.

**Exit gate:** Provider and identity model selected before implementation begins.

### M0.5 — Product model and tenant policy approval gate

**Priority:** P0  
**Status:** BLOCKED — product-owner approval required  
**Dependencies:** M0 architecture package

Before M1 schema work begins, the product owner must explicitly approve the target product model (A personal, B internal/team, or C B2B SaaS), tenant ownership semantics, multiple-tenant membership, one-tenant-per-project, explicit project membership, tenant-admin boundaries, project ownership transfer, tenant suspension/deletion, and the initial bootstrap tenant. The recommendation package is in:

- docs/product-model-evaluation.md
- docs/product-architecture-decisions.md
- docs/tenant-and-project-authorization-model.md
- docs/evidence-verification-governance.md
- docs/m1-implementation-specification.md
- docs/pre-m1-open-questions-and-risks.md

No recommendation is approved by this roadmap. M1 must not start until the product owner records an explicit decision. If Model A or B is selected, redesign M1 scope rather than implementing a B2B tenant model by assumption.

**Acceptance criteria:**

1. Product owner selects Model A, B or C in writing.
2. Tenant/project ownership and membership semantics are explicitly approved or amended.
3. Existing-project bootstrap tenant and ownership mapping are confirmed.
4. Evidence review policy is accepted as future scope or separately approved.
5. Security owner reviews the proposed tenant/RLS boundary and M1 negative-test plan.

**Exit gate:** Product architecture decisions are explicitly approved; otherwise M1 remains blocked.

### M1 — Tenant and membership data model

**Priority:** P0  
**Status:** BACKLOG  
**Dependencies:** M0, M0.5 product approval gate

Add a new versioned migration; never edit applied migration 0001.

Implement:

- tenants and tenant_members.
- tenant_id on projects and tenant-aware foreign keys/indexes.
- Tenant-aware RLS predicates in addition to project_members.
- Tenant roles and explicit project roles.
- Invitations, acceptance, membership revocation and role changes.
- Audited owner transfer with acceptance by the new owner.
- Account enabled/disabled and identity-link lifecycle fields as required by the approved model.
- Backfill/bootstrap plan for existing projects and users.

**Acceptance criteria:**

1. Migration is repeatable/idempotent under the project's migration policy and has a rollback/forward-recovery plan.
2. Existing projects are assigned to a documented initial tenant without changing their internal project IDs or event history.
3. Tests prove tenant and project membership are both required.
4. OWNER/EDITOR/VIEWER permissions pass positive and negative tests.
5. Cross-tenant reads/writes fail even when a caller knows the project UUID.
6. Owner transfer preserves exactly one owner and records an immutable event.
7. No runtime role can read/write identity mapping or bypass RLS.

**Exit gate:** Multi-tenant isolation proven at the database layer before OAuth enables multiple users.

### M2 — Trusted user provisioning and database identity router

**Priority:** P0  
**Status:** BACKLOG  
**Dependencies:** M1

Implement the trusted mapping and credential lifecycle:

- Resolve OIDC identities by exact (iss, sub) to stable internal user UUID.
- Create/link/disable identities only through trusted provisioning workflows.
- Provision a separate PostgreSQL runtime LOGIN per user and, where needed, a separate verifier LOGIN mapped to the same internal user.
- Keep pm.database_identities inaccessible to application roles.
- Store and rotate per-user database credentials in a secrets manager.
- Build a request-scoped principal-to-database identity resolver.
- Refactor ProjectManagerService so each request uses the correct database identity.
- Partition any connection pools by database role/user; prove no identity bleed under concurrency.
- Remove any multi-user path that depends on one process-wide PM_RUNTIME_DSN / PM_VERIFIER_DSN.

**Acceptance criteria:**

1. Two authenticated users resolve to two different internal IDs and database LOGINs.
2. Each database LOGIN maps to exactly one internal user and one capability kind.
3. A client cannot choose the database role or internal actor using tool arguments or headers.
4. Concurrent requests from User A and User B cannot reuse each other's DB identity.
5. Disabled or unmapped identities fail closed.
6. Credential rotation and account deprovisioning are tested.
7. RLS tests pass through the real request router, not only direct SQL fixtures.

**Exit gate:** Request identity remains correct end-to-end from validated token to PostgreSQL session_user.

### M3 — OAuth 2.1 / OIDC authorization and MCP resource server

**Priority:** P0  
**Status:** BACKLOG  
**Dependencies:** M0, M2

Implement the provider-specific OAuth/OIDC integration:

- Authorization Code + PKCE S256.
- OIDC issuer, client, callback and state/nonce validation.
- OAuth authorization-server discovery and MCP Protected Resource Metadata (RFC 9728).
- Canonical resource URI and audience binding using RFC 8707.
- JWKS signature verification, issuer/audience/time/type/client validation.
- Scope enforcement for project read/write/admin and evidence verification.
- 401/403 challenge/error behavior.
- Token expiry and refresh/revocation handling.
- Account disablement and revocation/version checks.
- Structured audit events with secret redaction.

**Acceptance criteria:**

1. A real authorization code flow succeeds against the selected provider.
2. Wrong issuer, audience, signature, key, expiry, nbf, client and scope are rejected.
3. ID tokens and tokens for unrelated APIs are rejected as MCP bearer tokens.
4. PKCE mismatch, code replay, state/nonce mismatch and redirect mismatch are rejected.
5. Every HTTP request is validated even within an existing MCP protocol session.
6. Refresh rotation/reuse and grant revocation meet the approved policy.
7. Logs and errors contain no access tokens, refresh tokens, authorization codes or secrets.
8. MCP metadata and tool security declarations are validated against the exact supported MCP SDK version.

**Exit gate:** Security review and automated negative tests pass before public endpoint exposure.

### M4 — Project authorization and collaboration operations

**Priority:** P1  
**Status:** BACKLOG  
**Dependencies:** M1, M2, M3

Expose safe application operations for:

- Listing accessible tenants.
- Listing accessible projects in an explicit tenant.
- Inviting a collaborator and accepting/rejecting invitation.
- Changing/removing project membership.
- Audited ownership transfer.
- Listing and managing tenant membership under tenant roles.
- Rechecking authorization for every read/write and long-running operation.

**Acceptance criteria:**

1. One user can access multiple authorized projects.
2. Multiple users can collaborate on one project using explicit roles.
3. Viewer cannot mutate; editor cannot perform owner-only operations; owner can administer within policy.
4. Revocation blocks the next operation on an already-open MCP transport.
5. Project and tenant membership changes are immutable/audited and cannot be made through direct runtime DML.
6. Resource existence is not leaked to unauthorized users.

**Exit gate:** Full role and revocation matrix passes through MCP and RLS.

### M5 — Cross-conversation project discovery and recovery API

**Priority:** P0  
**Status:** BACKLOG  
**Dependencies:** M1, M2, M4

Implement:

- list_accessible_projects with exact search, tenant scoping and pagination.
- Explicit project selection and disambiguation.
- Recovery header with project identity, tenant, memory watermark and integrity status.
- Bounded event-history pages pinned to a recovery watermark.
- Snapshot validation and checkpoint selection.
- Deterministic event-hash recomputation.
- Event replay and projection consistency verification.
- Explicit incomplete/conflicting/unsupported states.
- Persistent project-session start/resume/complete/abandon operations.

**Acceptance criteria:**

1. A fresh ChatGPT conversation and fresh MCP protocol session can recover the same project after reauthentication.
2. No conversation ID or MCP session ID is needed to locate or authorize project memory.
3. Project selection never silently chooses an ambiguous or merely recent project.
4. All history pages can be fetched to the same watermark without mixing versions.
5. Snapshot remains a checkpoint; event history remains authoritative.
6. Corrupt/missing event or snapshot data is reported and cannot trigger automatic writes.
7. Evidence status, decision status and unsupported risk/project-status fields are represented accurately.
8. A user without membership cannot recover even when given the exact project UUID.

**Exit gate:** Fresh-conversation recovery acceptance suite passes for owner, editor, viewer and unauthorized user.

### M6 — Real ChatGPT compatibility proof

**Priority:** P0  
**Status:** BLOCKED until M0–M5 and a reachable HTTPS test endpoint  
**Dependencies:** M0, M3, M4, M5

This is a distinct product integration test, not a generic MCP SDK test.

Test:

- Target ChatGPT plan and web surface.
- Workspace admin/developer permissions and app publication rules.
- MCP endpoint discovery and tool scan.
- OAuth authorization and callback.
- Per-user identity mapping.
- Token refresh/expiry behavior.
- Tool security metadata and write confirmation UX.
- Two users with distinct project permissions.
- Fresh conversation, fresh MCP session and project recovery.
- Revocation during an open conversation.

**Acceptance criteria:**

1. Actual ChatGPT connects to the HTTPS endpoint without static shared bearer credentials.
2. Two distinct ChatGPT users produce distinct internal application identities.
3. User-specific project permissions are enforced in the database.
4. Expiry and reauthorization work without relaxing validation.
5. New conversation recovers the selected project from PostgreSQL.
6. All tests are recorded with the ChatGPT plan, workspace policy, provider metadata and date.

**Exit gate:** Signed-off ChatGPT compatibility report. Until then, connectivity remains NOT TESTED.

### M7 — Production security, operations and recovery hardening

**Priority:** P1  
**Status:** BACKLOG  
**Dependencies:** M1–M6

Add:

- Security review and independent penetration testing.
- Rate limits, request quotas, query timeouts and bounded recovery response sizes.
- Audit retention/integrity and incident alerts.
- TLS/domain, ingress/network controls and secret manager integration.
- OAuth key rotation and database credential rotation drills.
- Backup encryption, off-host retention and independent-host restore drill.
- Load/concurrency testing and connection-pool sizing.
- Monitoring, alerting, incident response and data retention/deletion procedures.

**Acceptance criteria:**

1. Threat-model scenarios have automated tests or documented compensating controls.
2. Revocation latency is measured and meets the approved SLA.
3. No cross-tenant access under concurrency or load.
4. Independent-host restore is demonstrated with integrity checks.
5. Alerts fire for token abuse, RLS denials, integrity failures and database health issues.
6. Operational runbooks are exercised by a person other than the original implementer.

**Exit gate:** Production security and operational review approved.

### M8 — Deployment and controlled rollout

**Priority:** P1  
**Status:** NOT AUTHORIZED / NOT STARTED  
**Dependencies:** M6, M7 and separate explicit approval

This later milestone may introduce a production host, DNS/TLS, provider registration and recurring hosting costs. It is explicitly outside the current design milestone.

**Acceptance criteria:**

1. Written approval of hosting provider, region, cost ceiling and data residency.
2. Production secrets and backup policy configured.
3. Deployment, rollback and restore drills pass.
4. Monitoring and incident response are active.
5. ChatGPT app is tested with real users and least-privilege access.
6. No merge or public rollout occurs without a separate approval.

## 4. Dependency graph

```mermaid
flowchart TD
    M0[M0 Provider and identity decisions] --> M1[M1 Tenant schema and RLS]
    M0 --> M3[M3 OAuth resource server]
    M1 --> M2[M2 User provisioning and DB identity router]
    M2 --> M3
    M1 --> M4[M4 Project collaboration APIs]
    M2 --> M4
    M3 --> M4
    M2 --> M5[M5 Project discovery and recovery]
    M4 --> M5
    M3 --> M6[M6 Real ChatGPT compatibility]
    M5 --> M6
    M6 --> M7[M7 Security and operations]
    M7 --> M8[M8 Deployment and rollout]
```

M2 and M3 can be developed in parallel after M0/M1 design agreement, but the full end-to-end acceptance gate requires both. M6 requires a reachable HTTPS test endpoint and an eligible ChatGPT workspace; that does not authorize public production deployment.

## 5. Architecture decisions to record (new ADRs; no DEC changes)

| Proposed ADR | Decision to record | Why it matters | Owner |
|---|---|---|---|
| ADR-ID-001 | Select OIDC issuer and OAuth AS/broker | Defines issuer, keys, discovery and operational dependency | UNASSIGNED |
| ADR-ID-002 | Define canonical MCP resource URI and token audience | Prevents token substitution and client ambiguity | UNASSIGNED |
| ADR-ID-003 | Adopt stable (iss, sub) to internal user mapping | Prevents email-based identity takeover | UNASSIGNED |
| ADR-ID-004 | Adopt tenant hierarchy and membership semantics | Defines isolation and organization administration | UNASSIGNED |
| ADR-ID-005 | Approve per-user DB LOGIN or reviewed identity-aware proxy | Preserves current session_user RLS boundary | UNASSIGNED |
| ADR-ID-006 | Define verifier actor and evidence approval policy | Prevents shared verifier identity confusion | UNASSIGNED |
| ADR-ID-007 | Define project invitation and owner-transfer rules | Controls collaboration and ownership changes | UNASSIGNED |
| ADR-ID-008 | Define ChatGPT plan/workspace and per-user authorization mode | Determines whether the target platform can satisfy identity isolation | UNASSIGNED |
| ADR-ID-009 | Define token TTL, refresh, revocation SLA and account recovery | Makes expiry and compromise behavior measurable | UNASSIGNED |
| ADR-ID-010 | Define recovery pagination and integrity-failure policy | Makes large-history continuity safe and complete | UNASSIGNED |

These are proposed new architecture records. DEC-01 through DEC-05 remain untouched and unresolved.

## 6. Risk and dependency register

| ID | Risk | Trigger | Mitigation / decision required | Status |
|---|---|---|---|---|
| R-ID-01 | ChatGPT client OAuth behavior differs from generic MCP SDK | OAuth discovery or refresh fails in ChatGPT | Early M6 compatibility spike after provider selection; never weaken resource validation | OPEN |
| R-ID-02 | Per-user PostgreSQL LOGIN model becomes operationally expensive | Large user count / connection pressure | Measure role/connection footprint; review identity-aware DB proxy without trusting GUCs | OPEN |
| R-ID-03 | Current service singleton routes all calls through one actor | Multi-user token added without refactor | M2 is a hard prerequisite for M3 production activation | OPEN |
| R-ID-04 | Missing tenant boundary | Multiple organizations share one database | M1 tenant schema and RLS before multi-tenant onboarding | OPEN |
| R-ID-05 | Project membership lifecycle absent | Need to invite/revoke collaborators | M4 service operations and audit trail | OPEN |
| R-ID-06 | Recovery payload grows without bound | Large project history | M5 watermark-pinned pagination and response limits | OPEN |
| R-ID-07 | Event content hash is not independently recomputed by recovery | Corrupt/tampered event content | M5 deterministic hash verification and replay tests | OPEN |
| R-ID-08 | IdP account loss or compromise strands project ownership | User cannot access original issuer account | M0 recovery policy and verified identity linking | OPEN |
| R-ID-09 | Refresh token not issued or retained by client | Access token expires | Validate offline_access discovery and real ChatGPT behavior; reauth fallback | OPEN |
| R-ID-10 | Hosting/domain/credentials require cost and approval | M6/M8 needs public HTTPS | Use isolated temporary approved test environment; obtain separate cost authorization before M8 | OPEN |

## 7. Definition of done for the overall identity/connectivity program

The program is not complete when OAuth login merely succeeds. It is complete only when all of the following are demonstrated together:

- A human authenticates with the selected OIDC provider.
- The resulting access token is audience-bound to the MCP resource and validated on every request.
- The exact external issuer/subject maps to one stable internal user.
- The database session identity is bound to that user, with RLS and tenant membership enforced.
- The user can access multiple authorized projects and cannot access unshared projects.
- Multiple users can collaborate through explicit roles and revocation is enforced.
- A new ChatGPT conversation and new MCP protocol session can recover project memory from PostgreSQL.
- Full event history and snapshot integrity are validated, with incomplete/conflicting memory represented honestly.
- Token expiry, refresh, revocation, account recovery and IdP outage behavior are tested.
- Actual ChatGPT compatibility is proven on the target plan/workspace.
- Security, operational, backup and incident-response acceptance criteria pass.
- A separate production deployment approval is granted.

## 8. Scope and status

**VERIFIED:** Existing single-actor PostgreSQL/MCP/Compose implementation and its previous CI acceptance.

**DESIGNED:** Identity architecture, OAuth/OIDC responsibilities, tenant/project authorization model, ChatGPT connection boundary, cross-conversation recovery, threat model and ordered implementation roadmap.

**ASSUMED:** A supported ChatGPT custom MCP client can interoperate with the selected future OAuth provider. This must be tested, not presumed.

**NOT IMPLEMENTED:** Every OAuth, tenant, multi-user routing, collaboration, project discovery/pagination and production security feature listed in the milestones.

**NOT TESTED:** Actual ChatGPT connection, real provider authorization, refresh/revocation behavior, multi-user tenant isolation in a hosted deployment and production deployment.

No hosting provider, domain, cloud resource, provider credential, recurring spend or public deployment is selected or created in this design milestone.
