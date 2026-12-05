# Production Identity and ChatGPT Connectivity Roadmap

**Status:** M1 tenant-aware database foundation IMPLEMENTED AND CI-VERIFIED; M2+ production multi-user connectivity remains BACKLOG  
**Design baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**M1 implementation start:** `04fd872643db902d8f0ba6636ce1ca0e91df24fd`  
**Scope guard:** No OAuth implementation, public deployment, cloud resource, hosting spend, ELIOT change, or DEC-01 through DEC-05 decision is included in this milestone.

## 1. Target outcome

Deliver a multi-user AI Project Manager that can be securely connected to a supported ChatGPT custom MCP app, authenticates each human user independently, enforces tenant and project membership in PostgreSQL, and resumes durable project memory from a completely new ChatGPT conversation and MCP connection.

The source of truth remains PostgreSQL. ChatGPT conversation memory is never a substitute for project events, projections, evidence, membership, or snapshots.

## 2. Current baseline

### Verified capabilities

- PostgreSQL-backed projects, users and database identity mappings.
- Database actor remains derived from PostgreSQL session_user through pm.database_identities.
- Tenant entities, Tenant Memberships and append-only tenant audit events.
- Projects have one immutable tenant_id association; human owner_user_id remains separate.
- Project Memberships are tenant-bound, support OWNER/EDITOR/VIEWER and active/revoked status.
- Tenant and Project authorization are enforced by PostgreSQL RLS, including FORCE ROW LEVEL SECURITY on user/tenant/project-owned data.
- Child data, events, snapshots, sessions, Evidence, relationships and idempotency records are protected by Project Membership and Tenant status.
- Existing event IDs, sequences, hashes, timestamps, actor attribution, Evidence and Snapshots survive the M1 migration unchanged.
- Single-user bootstrap is allowed only when exactly one enabled RUNTIME database identity is established; ambiguous legacy ownership fails closed.
- Project creation resolves or validates a tenant through the authenticated database identity.
- Existing MCP project tools continue to rely on PostgreSQL authorization.
- PostgreSQL integration and full Compose persistence/backup/restore acceptance are green.

### Known gaps that still block multi-user production

- No OAuth 2.1 authorization server integration, OIDC login flow, JWKS validation or protected-resource metadata.
- Static bearer middleware is bound to one configured database LOGIN and is not a multi-user credential model.
- ProjectManagerService reads process-wide runtime/verifier DSNs; it has no request-scoped principal/connection resolver.
- No tenant/project membership administration API, invitation lifecycle, accessible-project listing or Project Owner transfer API.
- No independent human Evidence Reviewer governance.
- No bounded/cursor-based event-history API.
- Recovery does not independently recompute every event hash from its canonical content.
- No actual ChatGPT OAuth connector test or verified refresh-token behavior.
- No public HTTPS domain, production host, OAuth client registration or provider credentials.
- No independent external security review of the M1 RLS/function boundary yet.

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
**Status:** APPROVED FOR MODEL C CORE SEMANTICS (2026-12-06); other recommendations remain unresolved  
**Dependencies:** M0 architecture package

The product owner explicitly approved Model C and the core principles recorded in docs/product-architecture-decisions.md: one Tenant per organization, Tenant-owned Projects, one Tenant per Project, a named human Project Owner, multi-Tenant human membership, explicit Project Membership, no initial cross-Tenant Project Membership, no automatic Project content access for Tenant Administrators, PostgreSQL RLS as the final authorization boundary, and preservation of Project history through membership/ownership changes.

This approval does not approve provider selection, OAuth, invitations, owner-transfer workflows, independent Evidence Reviewer governance, billing, hosting or other unlisted recommendations. Those remain RECOMMENDED or UNRESOLVED.

**Acceptance criteria:**

1. Product owner selects Model C and records the core semantics in writing — **PASS**.
2. Tenant/project ownership and membership semantics for M1 — **PASS**.
3. Existing-project bootstrap strategy uses trusted DB identity and fails closed on ambiguity — **IMPLEMENTED AND TESTED**.
4. Evidence review policy remains future scope — **NOT APPROVED / NOT IMPLEMENTED**.
5. M1 RLS boundary and negative-test plan — **IMPLEMENTED; independent external review remains a production gate**.

**Exit gate:** Satisfied for the approved M1 database foundation. Unapproved recommendations remain open and must not be inferred from this approval.

### M1 — Tenant Schema and Tenant-aware RLS foundation

**Priority:** P0  
**Status:** IMPLEMENTED AND CI-VERIFIED (database foundation); independent external security review remains outstanding  
**Dependencies:** M0, M0.5 core product approval

Implemented in the forward-only migration sql/0002_tenant_foundation.sql and the application integration:

- tenants, tenant_memberships, tenant_audit_events and protected bootstrap metadata.
- tenant_id on projects and project_members; composite foreign keys prevent cross-tenant membership/reference relationships.
- Human owner_user_id remains distinct from durable Tenant ownership.
- Tenant roles TENANT_OWNER/TENANT_ADMIN/TENANT_MEMBER and Project roles OWNER/EDITOR/VIEWER.
- Revocation-aware Tenant and Project Membership state; tenant suspension/deletion lifecycle states fail closed.
- Tenant-aware FORCE RLS across Projects, Memberships, Objectives, Tasks, Decisions, Events, Sessions, Snapshots, Evidence, references and Idempotency records.
- Project reads require active Tenant membership and explicit Project Membership; writes additionally require OWNER/EDITOR.
- Tenant Admin/Owner roles do not automatically grant Project content access.
- Project creation resolves or validates tenant association through the database-authenticated actor.
- Existing-data preflight, backup, transactional migration, fail-closed ambiguity handling, rollback/recovery and pre/post-M1 restore tests.
- Table ownership, BYPASSRLS, SECURITY DEFINER, direct grants, views and authorized write paths reviewed and tested.

**Not included in M1:** invitation delivery, tenant/project membership administration APIs, Project Owner transfer, independent human Evidence Reviewer governance, request-scoped identity routing, OAuth, public deployment or billing. These remain later milestones. No existing project/event/history identifiers are rewritten.

**Verification:** PostgreSQL integration 16/16 passed with 0 skipped; full Compose runtime/persistent-volume acceptance 1/1 passed with 0 skipped in the latest green run 47583088143. See [M1 implementation report](m1-implementation-report.md) and [M1 security review](m1-security-review.md).

**Exit gate:** M1 database foundation is implemented and CI-verified. Production multi-user onboarding remains blocked on independent security review and M2/M3.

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

**IMPLEMENTED AND VERIFIED:** M1 Tenant Schema and Tenant-aware RLS database foundation, existing-data migration, Project creation tenant resolution, PostgreSQL adversarial tests and full Compose backup/restore acceptance.

**IMPLEMENTED BUT NOT FULLY VERIFIED:** Repository-level security review; independent external security review is still required before production multi-tenant onboarding.

**REQUIRES FUTURE MILESTONE:** M2 request-scoped database identity routing and per-user credential lifecycle; M3 OAuth/OIDC Resource Server and actual ChatGPT compatibility; M4 tenant/project collaboration APIs and owner transfer; M5 cross-conversation recovery/pagination improvements; M6+ approved hosting/deployment.

**NOT IMPLEMENTED:** OAuth, public HTTPS deployment, invitations, tenant/project membership administration APIs, Project Owner transfer, independent human Evidence Reviewer governance, billing and production hosting.

No hosting provider, domain, cloud resource, provider credential, recurring spend or public deployment was selected or created in M1. DEC-01 through DEC-05 and ELIOT remain unchanged.
