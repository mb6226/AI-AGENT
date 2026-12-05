# Tenant and Project Authorization Model — Proposed

**Status:** Model C and core tenant/project authorization semantics APPROVED (2026-12-06); M1 database foundation implemented. Unlisted workflow recommendations remain recommendations.  
**Baseline:** 4c32d81389d18f7115009dba88e1b6d49ca26198  
**Security principle:** Tenant membership is not project access; a client-supplied tenant or user identifier is never an authorization credential.

## 1. Authorization chain

External Identity → Internal User → Tenant Membership → Project Membership → Project Role → Operation Authorization → PostgreSQL RLS

Each step is a verified lookup or policy check. A token may identify an external principal, but the application maps it to a stable internal user. Tenant and project membership remain authoritative in PostgreSQL.

| Layer | Trusted input | Must not trust |
|---|---|---|
| OAuth resource server (future) | Validated signature/introspection, exact issuer, subject, audience, time, scopes | Email as identity, ID token as API bearer, client-supplied user UUID |
| Identity resolver | Exact (iss,sub) mapping to internal user | Display name, tenant slug, request header |
| Tenant authorization | Active membership row and tenant state | User-selected tenant ID without membership check |
| Project authorization | Project tenant and active project membership | Tenant admin as implicit project role |
| DB identity router | Server-resolved actor mapped to LOGIN; authenticated session_user | HTTP X-User-ID, client GUC, shared DB LOGIN |
| PostgreSQL RLS | session_user-derived actor plus tenant/project predicates | Application-only authorization |
| Audit | Internal user, tenant, project, operation and outcome | Conversation ID or MCP session ID as identity |

## 2. Conceptual data model

Conceptual only; not SQL or a migration.

- InternalUser: stable UUID, active/disabled state, created timestamp.
- ExternalIdentity: issuer, subject, internal_user_id, linked_at, status; unique exact issuer+subject.
- Tenant: stable UUID, status, display metadata, created timestamp.
- TenantMembership: tenant_id, user_id, role, status, invited_by, accepted_at, revoked_at; unique active membership per tenant/user.
- Project: existing project UUID plus tenant_id; owner_user_id remains the named accountable owner.
- ProjectMembership: existing project_id, user_id, OWNER/EDITOR/VIEWER; user must be active in the project's tenant.
- ProjectReviewerGrant (future): project_id, reviewer_user_id, granted_by, scope, status; not part of M1 unless separately approved.
- Invitation: tenant-scoped invitation with secure token hash, intended invitee, role, expiry, inviter and lifecycle state.
- AuditEvent: append-only actor, tenant, project, action, outcome, timestamp and correlation metadata.

A tenant is a customer data/lifecycle boundary. A project is a child resource of exactly one tenant. A human user is not owned by a tenant and can belong to many tenants.

## 3. Authorization predicates

A project operation requires all applicable predicates:
1. Token valid for this MCP resource and required coarse scope (future OAuth).
2. Exact issuer+subject resolves to one active internal user.
3. Selected tenant exists and is ACTIVE.
4. User has ACTIVE membership in that tenant.
5. Project belongs to that tenant.
6. User has ACTIVE project membership.
7. Project role permits the operation.
8. Database session is authenticated as the LOGIN mapped to the same user and capability.
9. RLS and database guards independently enforce tenant/project predicates.

Fail closed if any predicate is absent, stale, ambiguous or inconsistent. Tenant context is a routing hint; the database must prove it.

## 4. Tenant and project role semantics

### Tenant roles
- TENANT_OWNER: accountable for tenant lifecycle and ownership transfer; no automatic project-content access.
- TENANT_ADMIN: manages tenant membership, invitations and tenant settings; no automatic project-content access.
- TENANT_MEMBER: may be added to projects; no implicit project access.

Tenant owners/admins may be separately added to projects with explicit project roles. This separation prevents identity administration from silently becoming access to customer project content.

### Project roles
- OWNER: one accountable project owner; project administration and membership management; owner transfer is audited.
- EDITOR: create/update project work and submit evidence; cannot transfer ownership or manage tenant membership.
- VIEWER: read-only project access.
- REVIEWER: do not add to the existing role enum/check as an implicit M1 behavior change. Evidence reviewer is a separate explicit grant/policy proposed for later governance. Reviewer gets only the evidence/context read and verification capability granted, not general edit rights.

Project membership is constrained to active members of the project's tenant. Cross-tenant project membership is not supported initially. Any future guest collaboration requires a separate product feature and isolation review.

## 5. Tenant lifecycle and revocation

| State/event | Required authorization behavior |
|---|---|
| Tenant ACTIVE | Normal tenant membership and project role checks apply |
| Tenant SUSPENDED | Deny ordinary reads/writes; allow approved compliance/break-glass only |
| Tenant DELETION_PENDING | Deny new invitations/projects; allow approved export/retention only |
| Tenant TOMBSTONED | No normal access; preserve audit/retention references |
| Membership INVITED/PENDING | No access until accepted |
| Membership SUSPENDED/REVOKED/EXPIRED | No tenant or project access, even if stale project_members row remains |
| Project membership revoked | Next DB operation fails; open MCP transport is not an authorization lease |
| User DISABLED | No ordinary token acceptance; disable all associated DB identities |

Every request rechecks current authorization. Do not rely on cached tenant/project role claims in a long-lived token. Any future cache requires bounded invalidation and a tested revocation SLA; database remains final authority.

## 6. Preventing attack classes

### Cross-tenant access
- Project has exactly one tenant_id.
- Every project-scoped row is scoped by project_id and either has tenant_id or joins to a project whose tenant is checked.
- Composite foreign keys or equivalent constraints prevent membership/project references crossing tenants.
- RLS checks active tenant membership AND project membership.
- Tenant filters are not only application WHERE clauses.
- A user in Tenant A cannot query a Tenant B project by guessing its UUID.

### Unauthorized project discovery
- List operations return only projects accessible to the authenticated user.
- Direct lookup of an unauthorized project returns a non-enumerating not-found/unauthorized response.
- Tenant/project slugs and UUIDs are locators, not capabilities.
- Search, pagination counts, errors and timing must not leak other tenants' project existence.

### Privilege escalation
- Tenant role cannot be supplied by client during invitation acceptance; server validates invite grant.
- Project owner/admin mutations use narrow audited functions/commands, not direct runtime DML.
- RLS and triggers validate role transitions and immutable ownership constraints.
- Tenant membership changes cannot be made through project membership endpoints.
- Owner transfer is atomic and verifies current owner authority and target active tenant membership.

### Tenant admin confused with project owner
- Tenant roles manage tenant lifecycle only.
- Tenant admins receive no blanket project SELECT policy.
- Support/break-glass access is separate, time-limited, approved and audited.
- Tenant owner may be explicitly assigned to a project, but that is a project membership decision.

### Client-controlled identity injection
- Application derives user from validated (iss,sub).
- DB identity router selects credential from server-side mapping.
- Never accept user_id, database_role, tenant_id or actor in client-set GUC/HTTP header as authorization input.
- Shared LOGIN plus arbitrary user ID/GUC is **REJECTED**.

### Stale membership and pooled-connection confusion
- Recheck active membership for each operation and inside DB transaction.
- Pool keys include internal user, database role and capability; never share a connection across actors.
- On checkout, assert session_user and resolved actor match request principal.
- On return, rollback open transaction and clear all transaction/session state; reject pool reset failures.
- Prefer transaction-scoped work; no transaction spans model/tool interaction.
- Concurrent A/B requests must prove no actor bleed, including error, timeout, cancellation and retry paths.
- Credential revocation disables LOGIN and identity mapping; connection termination/recycling is part of deprovisioning.

## 7. Request lifecycle: OAuth token to PostgreSQL

ChatGPT MCP request  
→ HTTPS / MCP transport  
→ validate access token: signature/introspection, iss, aud/resource, exp, nbf, scopes  
→ map exact (iss,sub) to active internal_user_id  
→ resolve explicit tenant/project locator (not trusted as authorization)  
→ load active tenant membership and project role  
→ choose per-user DB LOGIN + RUNTIME or VERIFIER capability  
→ checkout pool partitioned by (user, role, capability)  
→ assert session_user maps to same user/capability  
→ begin short transaction  
→ execute SQL/functions with tenant + project RLS and constraints  
→ commit/rollback  
→ audit result with actor, tenant, project, operation and correlation ID  
→ release only after transaction reset succeeds

Reviewer actions additionally require an active project reviewer grant, reviewer != submitter, and a separately authorized verifier capability. Current implementation does not enforce all reviewer conditions.

### Failure behavior
- Invalid/missing token: 401; no database operation.
- Valid token but disabled user: deny before DB routing and disable associated LOGIN.
- No active tenant membership: deny without project discovery.
- No project membership: non-enumerating denial; no project data.
- DB actor mismatch: abort, quarantine connection, alert; never retry with shared credentials.
- RLS denial: deny and record structured security event without leaking protected row details.
- Tenant suspension: deny ordinary operations regardless of token validity.

## 8. RLS design principles for M1

1. Enable and FORCE ROW LEVEL SECURITY where appropriate; review table owner, BYPASSRLS and SECURITY DEFINER behavior.
2. Add tenant predicates to all tenant-owned data access, not only projects.
3. Keep project membership as a second independent predicate.
4. Use safe SECURITY DEFINER functions with fixed search_path, least privilege and explicit grants.
5. Do not grant application roles direct DML on membership or identity mapping tables.
6. Use constraints to make cross-tenant references structurally impossible.
7. Ensure child tables inherit tenant isolation through composite keys or secure joins.
8. Protect events, snapshots, evidence, task-evidence and event-evidence relationships against cross-tenant links.
9. Test RLS with actual non-owner LOGIN roles; superuser/table-owner tests are insufficient.
10. Treat pooling, prepared statements and session reset as security-sensitive.

## 9. Verified pre-M1 baseline limitations

At the pre-M1 baseline:
- No tenant table or tenant membership relation.
- Projects have owner_user_id and project_members OWNER/EDITOR/VIEWER.
- RLS checks project membership through pm.authenticated_actor(), derived from session_user mapping.
- Runtime/verifier roles cannot directly read pm.database_identities.
- MCP HTTP uses static deployment bearer token.
- MCP module has a module-level service singleton.
- ProjectManagerService reads global runtime/verifier DSNs; verifier DSN defaults to runtime DSN.
- No request-scoped identity router exists.
- Existing RLS does not establish a tenant boundary.

## 10. Decision status and related documents

- Product model C: **APPROVED by product owner on 2026-12-06**.
- Tenant/project authorization separation: **APPROVED**.
- Cross-tenant project membership: **REJECTED for initial product version; explicitly approved**.
- Shared DB login with client actor: **REJECTED**.
- Tenant Admin implicit Project access: **REJECTED; explicitly approved boundary**.
- Project reviewer grant and independent human review: **RECOMMENDED for future governance; NOT IMPLEMENTED**.
- Invitation, membership-management and owner-transfer workflows: **NOT IMPLEMENTED; require a later collaboration milestone**.

## 11. M1 implementation status

The M1 migration and application integration now implement the database authorization foundation described by this model:

- pm.tenants, pm.tenant_memberships and append-only pm.tenant_audit_events.
- tenant_id on Projects and Project Memberships, composite foreign keys, active/revoked membership state and tenant lifecycle states.
- Tenant-aware FORCE ROW LEVEL SECURITY on Tenant and Project-owned data.
- Project reads require active Tenant membership **and** active explicit Project Membership; writes additionally require OWNER or EDITOR.
- Tenant Admin/Owner roles do not grant Project content access.
- The database actor remains session_user → pm.database_identities → internal user UUID.
- Project creation resolves/validates the tenant using the authenticated database actor. A supplied tenant UUID is only a selector.

M1 does not implement the request-scoped identity router, shared service refactor, OAuth, tenant/project membership administration APIs, invitations, owner transfer or independent Evidence Reviewer governance. The current MCP server still has a deployment-scoped bearer token and a process-wide service/DSN configuration; full multi-user ChatGPT access therefore remains blocked on M2 and M3.

Related: [Product decisions](product-architecture-decisions.md), [Evidence governance](evidence-verification-governance.md), [M1 specification](m1-implementation-specification.md), [M1 implementation report](m1-implementation-report.md), [M1 security review](m1-security-review.md), [Open questions](pre-m1-open-questions-and-risks.md).
