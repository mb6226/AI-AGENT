# M1 — Tenant Schema and Tenant-aware RLS Implementation Specification

**Status:** M1 implementation authorized by the product owner and database foundation implemented; see the M1 implementation and security reports. Independent security review remains a production gate.  
**Precondition:** SATISFIED — Model C and the core tenant/project semantics were explicitly approved on 2026-12-06. Other Pre-M1 recommendations remain recommendations.  
**Implementation starting point:** 04fd872643db902d8f0ba6636ce1ca0e91df24fd  
**Scope:** M1 database migration and RLS foundation only. The executable implementation is in sql/0002_tenant_foundation.sql, scripts/migrate.sh and the related service/tests. This file remains the normative M1 scope specification; implementation deviations and deferred work are recorded below.

## 1. Objective and non-goals

Objective: add a durable tenant boundary to the existing project-centric model while preserving the database-authenticated actor invariant and all existing project/event identities.

M1 delivers tenant entities, tenant membership, tenant ownership of projects, project membership constrained to tenant membership, and tenant-aware RLS.

M1 does NOT implement OAuth, provider selection, token validation, production deployment, billing, public onboarding, ChatGPT connectivity, or a full invitation UI. It must not weaken RLS, immutable event rules, evidence behavior or Compose acceptance.

## 1.1 Implementation boundary

M1 implemented the Tenant/Project data and PostgreSQL authorization foundation. It deliberately did not implement tenant/project collaboration APIs, invitation delivery, role-management endpoints or Project Owner transfer because the mission explicitly excluded M4 collaboration APIs beyond the M1 authorization foundation. Those workflows remain future work; the current database preserves owner invariants and fails closed rather than permitting an unsupported transfer.

The implementation and verification details are in [M1 implementation report](m1-implementation-report.md) and [M1 security review](m1-security-review.md).

## 2. Required conceptual schema

Exact table/column names and types require migration review; these invariants are mandatory.

### Tenant
- Stable UUID primary key.
- Unique stable tenant slug/key in the product namespace.
- Status: ACTIVE, SUSPENDED, DELETION_PENDING, TOMBSTONED (or equivalent).
- Created/updated timestamps and actor attribution.
- No tenant identity inferred from email domain or ChatGPT workspace.
- Tenant owner is a user membership, not an email string.

### Tenant membership
- Tenant UUID + internal user UUID.
- Role: TENANT_OWNER, TENANT_ADMIN, TENANT_MEMBER.
- Status: INVITED/PENDING, ACTIVE, SUSPENDED, REVOKED, EXPIRED.
- Inviter, accepted_at, revoked_at, created_at, updated_at.
- Uniqueness prevents duplicate active memberships.
- At least one active TENANT_OWNER per ACTIVE tenant.
- Owner transfer is atomic and audited.
- Pending invitation grants no authorization.
- One internal user can belong to multiple tenants.

Invitation delivery/acceptance may be implemented later, but M1 must model active membership and constraints so pending invitations cannot be treated as active users.

### Project tenant ownership
- Add one tenant_id to each existing project.
- Each project belongs to exactly one tenant.
- Preserve existing project UUID and owner_user_id.
- Named owner_user_id must be active tenant member and correspond to the single OWNER project membership.
- Project owner remains named accountable human; tenant is durable resource owner.
- Project creation binds authenticated actor to active tenant membership and sets tenant_id server-side.
- Client-supplied tenant_id is a selector only; application/database prove membership.

### Project membership
- Preserve project_id, user_id and OWNER/EDITOR/VIEWER semantics.
- Every active project member must be active member of same tenant as project.
- Exactly one OWNER per active project.
- Cross-tenant project membership prohibited in M1.
- Membership changes remain protected from direct runtime DML.
- Tenant admin membership alone must not satisfy project SELECT/write policy.

### Child tables and relationships
All project-scoped tables inherit tenant boundary through project reference and/or composite project+tenant key. Inventory:
- sessions and memory_snapshots;
- objectives, decisions and tasks;
- evidence;
- memory_events;
- event_evidence_refs;
- task_evidence;
- idempotency requests and project references;
- future invitation/reviewer/audit tables.

Foreign keys prevent a row linking a project in one tenant to a member/resource in another. Composite keys are preferred where they make tenant consistency declarative. Do not duplicate tenant_id in every child table without integrity/performance reason; if denormalized, use composite foreign keys and consistency constraints.

## 3. Database constraints vs application authorization vs RLS

| Layer | Responsibility | Examples |
|---|---|---|
| Database constraints | Make invalid relationships structurally impossible | one tenant/project; membership tenant matches project tenant; unique active membership; one owner; FK integrity |
| Application authorization | Human workflows and operation policy | invite acceptance, role assignment, tenant selection, owner transfer, lifecycle and error mapping |
| PostgreSQL RLS | Final row-level enforcement | active tenant membership AND explicit project membership; tenant active |

Application filters are insufficient. RLS does not replace workflow validation or constraints. Security-definer functions must be narrow, auditable and fail closed.

## 4. RLS requirements

1. Tenant-owned rows have RLS enabled and appropriate FORCE ROW LEVEL SECURITY where table ownership/role topology requires it.
2. Tenant reads require active membership.
3. Project reads require active tenant membership AND explicit project membership.
4. Project writes require active tenant membership AND OWNER/EDITOR project role.
5. Tenant OWNER/ADMIN can manage tenant membership but cannot read project rows without project membership.
6. Project owner operations require active tenant and project membership.
7. Suspended/deletion-pending tenant blocks ordinary access.
8. Every project-scoped child table is protected directly or through secure tenant-aware join/function; no side channel through counts, events, snapshots or evidence links.
9. Cross-tenant inserts/updates fail even when client supplies valid UUIDs from two tenants.
10. Unauthorized project existence is not exposed through RLS queries, exception messages, list counts or timing-sensitive error differences.
11. RLS uses database-derived actor identity and active membership tables, never client-supplied actor identity.
12. Application roles cannot bypass RLS; review BYPASSRLS, table owner and SECURITY DEFINER boundaries.
13. SECURITY DEFINER functions use fixed search_path, least privilege and explicit grants.
14. Membership mutation and ownership transfer cannot be done through direct runtime table DML.
15. Deprovisioned/disabled database identities fail closed even if an old connection remains open.

## 5. Database identity propagation

M1 must preserve current pm.authenticated_actor() resolution from PostgreSQL session_user through pm.database_identities.

Future multi-user request flow:
1. OAuth resource server validates token and maps exact issuer+subject to internal user UUID.
2. Request-scoped identity resolver loads active user and selects DB LOGIN and capability.
3. Pool is partitioned by internal user, database role and capability (RUNTIME or VERIFIER).
4. Checkout verifies session_user and resolved actor match request principal.
5. Begin short transaction; no transaction spans MCP session/model turn.
6. Tenant and project authorization is checked in application and RLS.
7. Commit/rollback; verify connection reset before pool return.
8. Actor mismatch quarantines connection and fails closed.

Shared DB LOGIN plus client-controlled user_id, HTTP header, PostgreSQL GUC, SET ROLE or session variable is prohibited. A trusted proxy is outside M1 and requires separate proof of non-forgeable database actor context.

M1 may add tenant-aware DB functions and tests, but must not implement OAuth resolver or per-user credential provisioning unless separately authorized.

## 6. Existing project migration and bootstrap strategy

Migration is additive and staged. Do not rewrite the initial migration; create a new forward migration only after explicit approval.

### Preflight
- Inventory projects and owner_user_id/project_members.
- Validate exactly one OWNER membership and agreement with owner_user_id.
- Inventory referenced users and database_identities.
- Identify users/projects that cannot map to bootstrap tenant.
- Produce dry-run report with counts and exceptions.
- Obtain owner confirmation of initial tenant and project ownership.
- Stop if ownership is ambiguous; do not guess.

### Backfill
- Create one explicitly approved bootstrap tenant for existing deployment.
- Assign existing project rows to that tenant without changing project UUID.
- Add all existing project users to tenant membership as ACTIVE with conservative default role; do not infer TENANT_ADMIN from project OWNER.
- Preserve project OWNER/EDITOR/VIEWER membership exactly.
- Preserve owner_user_id and verify it maps to the single OWNER membership.
- Keep external identity pairs and internal user UUIDs unchanged.
- Do not change project slug, event IDs, event payloads, sequence numbers, hash bytes, timestamps or immutable history.
- Do not create synthetic project events solely to represent migration. Record migration provenance separately unless owner approves project event.
- Add constraints and RLS only after backfill validation in a transactionally safe staged rollout.

### Validation before commit
For every project, compare pre/post:
- project ID and owner_user_id;
- project membership set and roles;
- event IDs, project_sequence, event_hash, previous_event_hash, actor_user_id, payload and timestamps;
- project memory_sequence and last_event_hash;
- evidence IDs, created_by, verified_by, status and timestamps;
- snapshots and hashes/anchors;
- sessions, objectives, decisions, tasks and relationships.

Before/after record counts and cryptographic digests must match for immutable history fields. Any mismatch aborts migration.

## 7. Backward compatibility

- Existing project IDs and tool input project_id remain stable.
- Existing single-user Compose configuration remains usable for a documented single bootstrap tenant.
- Existing Runtime and Verifier capability semantics remain intact.
- Existing static MCP bearer auth remains until a separate OAuth milestone.
- No tenant is inferred from a client-supplied header.
- Existing project queries either require explicit tenant context or resolve tenant from authorized project membership; never default a global tenant for arbitrary users.
- A legacy compatibility path may be used only for the single bootstrap deployment and must still enforce DB tenant membership.
- Preserve event schema and serialization to avoid changing event hashes.

## 8. Acceptance test specification

### Schema and constraints
- Exactly one tenant per project; no project without tenant after migration.
- Project owner is active member of project tenant.
- Each active project has exactly one OWNER membership.
- No duplicate active tenant membership for user/tenant.
- No cross-tenant project membership or child references.
- Runtime roles cannot directly mutate tenant/project membership tables.
- Application DB roles cannot bypass RLS.

### Tenant isolation
Create at least two tenants (T1,T2), users (U1,U2,U3) and projects (P1 in T1, P2 in T2):
- U1 in T1 accesses only T1 projects explicitly shared with U1.
- U2 in T2 cannot read/write P1 even with its UUID.
- U1 cannot access P2 without T2 membership and project membership.
- T1 tenant admin cannot read P1 unless explicitly project member.
- User in both tenants is denied a project unless explicitly a project member.
- Search/list results, pagination totals and errors reveal no foreign tenant resources.

### Privilege and lifecycle
- Pending invite grants no access.
- Revoked/suspended tenant member loses access on next operation.
- Stale project_members row cannot bypass inactive tenant membership.
- Tenant suspension denies ordinary access for all members.
- Deletion pending blocks new project creation/invites.
- Owner transfer atomic; failure leaves previous owner intact.
- Removing current owner without transfer fails.
- Disabled user/database identity cannot continue through an already-open connection after revalidation boundary.

### Concurrent identity isolation
Run concurrent requests under at least two distinct DB LOGINs with interleaved success, failure, timeout, cancellation and retry:
- Each transaction's session_user maps to intended internal user.
- No connection/pool checkout shared across users/capabilities.
- No project/event actor attributed to other user.
- Pool reset failures quarantine connection.
- Client-supplied actor UUID/header/GUC has no effect.
- Repeated randomized concurrency tests show zero cross-actor leakage.
- Runtime and verifier capability paths tested independently.

### Migration integrity and rollback
- Dry-run and forward migration on production-like copy.
- Validate before/after digests for project IDs, event IDs, sequences, hashes, previous hashes, actor attribution, snapshots and evidence.
- Inject failure during backfill and constraint activation; rollback leaves pre-M1 schema/data usable.
- Document transactional DDL and split non-transactional operations if required.
- Test backup from pre-M1 and restore into pre-M1 compatible version.
- Test post-M1 backup restore into matching post-M1 version.
- Test pre-M1 backup restore followed by M1 migration.
- Ensure restore does not lose tenant ownership/membership.
- Preserve named-volume Compose restore behavior.

## 9. M1 exit gates

M1 completes only when:
1. Product owner explicitly approves Model C and tenant semantics.
2. Migration has reviewed forward-only design and rollback/recovery plan.
3. Database constraints and RLS pass adversarial tests with non-owner logins.
4. Tenant/project membership and lifecycle tests pass.
5. Concurrent actor-isolation tests pass.
6. Immutable history before/after digests match.
7. Pre/post-M1 backup/restore paths pass.
8. Existing PostgreSQL integration and full Compose runtime acceptance pass.
9. Security review confirms no shared-login impersonation or RLS weakening.
10. Exact final commit CI is green and artifacts retained.

Green CI is necessary but does not prove complete tenant isolation. Independent review of schema, policy predicates, SECURITY DEFINER functions and test role setup remains mandatory.

## 10. Explicit exclusions and deferred acceptance items

No OAuth implementation, token validator, IdP account, paid service, tenant UI, invitation delivery, tenant/project membership administration API, Project Owner transfer API, cloud resources, hosting, production deployment, main merge or ELIOT changes are part of M1.

The database foundation enforces active/revoked membership and preserves ownership/history, but owner transfer, invitation lifecycle, collaboration workflows and independent human Evidence Reviewer governance are not implemented. They require separate product approval and a later collaboration/governance milestone. The M1 security review is repository-level; an independent external security review remains required before production multi-tenant onboarding.

Related: [Product decisions](product-architecture-decisions.md), [Authorization model](tenant-and-project-authorization-model.md), [Evidence governance](evidence-verification-governance.md), [Open questions](pre-m1-open-questions-and-risks.md).
