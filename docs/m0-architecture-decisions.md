# M0 — Production Identity and ChatGPT Connectivity Architecture Decisions

**Status:** DECISION PACKAGE — recommendations are not approvals  
**Repository:** `mb6226/AI-AGENT`  
**Branch:** `production-readiness/remote-mcp`  
**Starting baseline:** `b315b4c8e5df96c9772d826e5f0008851996bea9`  
**Date:** 2026-12-06  
**Scope:** Architecture decision only. No OAuth, schema, RLS, infrastructure or deployment changes.

## 1. Governance summary

| Decision area | Status | Recommendation |
|---|---|---|
| Identity Provider / Authorization Server | **RECOMMENDED** | Auth0 as first candidate for a controlled compatibility spike, conditional on exact ChatGPT profile and resource audience proof |
| OAuth token format | **RECOMMENDED** | Short-lived asymmetric-signed JWT access token, dedicated MCP resource audience |
| OAuth grant | **RECOMMENDED** | Authorization Code + PKCE S256 |
| Client registration | **UNRESOLVED** | Prefer CIMD if ChatGPT and provider metadata support it; otherwise safe DCR or pre-registration if current client supports |
| Resource metadata | **RECOMMENDED** | RFC 9728; canonical HTTPS MCP resource URI; RFC 8414/OIDC discovery |
| Tenant identity | **RECOMMENDED** | Internal tenant UUID; explicit tenant membership; no tenant inferred from email/domain/ChatGPT workspace |
| External identity | **RECOMMENDED** | Exact `(issuer, subject)` mapped to stable internal user UUID |
| PostgreSQL user routing | **RECOMMENDED** | Dedicated per-user LOGIN, separate runtime/verifier capability identities |
| Shared DB login + client GUC/header | **REJECTED** | Does not preserve database-authenticated actor identity |
| Trusted identity-aware DB proxy | **UNRESOLVED / future alternative** | Requires independent design and proof that PostgreSQL can verify non-forgeable actor context |
| Existing DEC-01 through DEC-05 | **UNCHANGED** | Not modified and not approved by M0 |

No decision in this package is APPROVED. Product-owner approval is required for provider, spend, tenant policy, account recovery, verifier semantics, and database identity model.

## 2. Verified implementation context

At the starting commit:
- OIDC identity mapping exists in `pm.app_users`, unique on `(oidc_issuer, oidc_subject)`.
- `pm.database_identities` maps database LOGIN role name to one internal user and `RUNTIME` or `VERIFIER` capability.
- `pm.authenticated_actor()` uses PostgreSQL `session_user` and capability-role membership; it does not trust a client-supplied user ID.
- Existing project RLS checks database-derived actor and `pm.project_members`.
- Project roles are OWNER, EDITOR and VIEWER. One owner is enforced.
- There is no tenant table or tenant-aware RLS.
- Project member invitation/acceptance/revocation/role-change service APIs and owner transfer are absent.
- MCP server uses static deployment-scoped bearer middleware, not OAuth.
- `mcp_server.py` creates a module-level `ProjectManagerService` singleton.
- `ProjectManagerService` reads global `PM_RUNTIME_DSN` and `PM_VERIFIER_DSN`; the latter defaults to runtime DSN. It creates connections from those global DSNs.
- No per-request validated principal or per-user connection resolver exists.
- Existing Compose and integration CI behavior is a baseline to preserve.

These findings were checked against `sql/0001_migration.sql`, `src/project_manager/service.py`, `src/project_manager/mcp_server.py` and the existing architecture docs. This milestone does not change those implementation files.

## 3. ADR-style decision records (proposed, not approved)

### ADR-ID-001 — Provider and authorization server

**Context:** The application needs a stable issuer/subject, OIDC discovery, PKCE, API-specific access tokens, refresh/revocation and MCP-compatible client registration.

**Alternatives:** Keycloak, Auth0, ZITADEL, Microsoft Entra External ID.

**Evidence:** See `identity-provider-evaluation.md`. Auth0 has the strongest current direct MCP evidence: CIMD integration guidance and Resource Parameter Compatibility Profile for RFC 8707. ZITADEL's DCR documentation explicitly says its RFC 8707 `resource` parameter is ignored and DCR clients share project audience. Entra Agent ID CIMD is documented as public preview, not production-supported External ID proof. Keycloak offers OIDC/DCR/PKCE but needs more deployment operations and exact MCP metadata verification.

**Security implications:** Auth0's exact issuer-bound response, audience mapping, JWT signature/key rotation, client identity and refresh behavior must be tested. No provider's generic OIDC support is sufficient evidence of ChatGPT compatibility.

**Operational implications:** Auth0 minimizes identity infrastructure operations but creates SaaS/vendor dependency. Keycloak self-hosting maximizes control but adds patching, HA, backup and incident operations. ZITADEL and Entra are managed alternatives with the documented caveats.

**Cost implications:** No provider account, tenant or paid plan was created. Auth0 and ZITADEL commercial costs require a current quote. Keycloak has no software license charge but hosting/operations are not free. Entra External ID currently documents 50,000 MAU free core offer; premium add-ons are charged.

**Recommendation:** **RECOMMENDED Auth0** for a controlled, no-production compatibility spike only.

**Unresolved:** Product owner must approve SaaS, budget ceiling, data region, identity audience and Auth0 plan/feature entitlements.

### ADR-ID-002 — OAuth token profile

**Context:** MCP resource server must identify user and prove token was minted for this exact resource.

**Alternatives:** JWT local validation; opaque token with introspection; generic provider token; ID token.

**Evidence:** OpenAI's current authentication guide requires server-side validation of signature, issuer, audience, expiry and scope; ChatGPT passes access token as bearer. OpenAI expects the `resource` parameter in authorize and token requests and recommends mapping it to token audience. Provider-specific limitations are recorded in the provider evaluation.

**Security implications:** Dedicated audience and exact issuer prevent token substitution. `sub` must be trusted and stable. ID token is not API authorization. JWT revocation is bounded by expiry unless a local user-disable/version check or online introspection is used.

**Operational implications:** JWT plus JWKS cache reduces request latency; key rotation and unknown-`kid` refresh require safe controls. Opaque introspection adds network dependency and availability/latency considerations.

**Cost implications:** JWT validation avoids per-request provider introspection cost; local caching and short TTL reduce but do not eliminate compromise windows. Introspection may add provider/API costs or rate limits.

**Recommendation:** **RECOMMENDED** signed asymmetric JWT access token, Authorization Code + PKCE S256, dedicated resource audience, short target TTL 5–10 minutes, and exact `(iss, sub)` mapping. Opaque tokens only if trusted introspection returns all required claims and availability meets SLA.

**Unresolved:** Exact provider claims, token TTL, allowed algorithm, audience string and whether online introspection is required.

### ADR-ID-003 — Tenant and user model

**Context:** Existing schema has users and project memberships but no tenant boundary.

**Alternatives:** One implicit global tenant; tenant inferred from email/workspace; explicit database tenant; provider organization as sole authority.

**Evidence:** Existing SQL has no `pm.tenants` or `pm.tenant_members`. Existing project membership is explicit and RLS-based.

**Security implications:** Explicit tenant membership provides isolation independent of external IdP/workspace claims. Email domains and ChatGPT workspace labels are not trustworthy membership proof.

**Operational implications:** Tenant invitation, bootstrap, ownership, suspension, account recovery and project backfill policies must be implemented in a new migration and audited APIs.

**Cost implications:** Schema and application complexity; no provider cost by itself.

**Recommendation:** **RECOMMENDED** internal tenant UUID, tenant membership, tenant roles and project membership as distinct layers. A tenant member does not automatically access all projects unless product policy explicitly grants it.

**Unresolved:** Single-tenant bootstrap, organization creation, invitation policy, cross-tenant user membership, tenant owner/admin roles and billing owner.

### ADR-ID-004 — PostgreSQL identity routing

**Context:** Existing RLS derives actor from PostgreSQL `session_user`; current process has global DSNs.

**Alternatives:** Per-user LOGIN; trusted identity-aware proxy; shared login plus GUC/header; per-tenant login.

**Evidence:** `pm.authenticated_actor()` resolves `session_user` through `pm.database_identities`. The singleton service uses process-wide DSNs. Shared login + client-set actor cannot be verified by the DB.

**Security implications:** Per-user LOGIN preserves the existing database-authenticated actor. Proxy may be viable only with non-forgeable DB-side identity proof. Shared GUC/header is rejected.

**Operational implications:** Per-user role and credential lifecycle, per-principal pools and global connection limits are required. A proxy may improve pooling but introduces a critical trust component.

**Cost implications:** More roles/secrets/pools and possible DB connection pressure; proxy adds infrastructure and security-review cost.

**Recommendation:** **RECOMMENDED** per-user PostgreSQL LOGIN with separate runtime and verifier capability credentials, bounded role-partitioned pools, credential vault and request-scoped resolver.

**Unresolved:** Expected user/concurrency scale, verifier semantics, connection budget and pooler compatibility.

### ADR-ID-005 — Account linking, recovery and deprovisioning

**Context:** External IdP account may be lost, compromised or replaced; projects must retain internal identity.

**Alternatives:** Email-based auto-link; verified multi-identity linking; administrator reassignment.

**Evidence:** Current internal identity schema is unique on issuer+subject and email is optional. Email is mutable and may be recycled.

**Security implications:** Never merge identities solely by matching email. Require proof of control of both identities or a separately approved high-assurance recovery workflow. Preserve internal UUID and append identity-link audit event. Disable user immediately in application on compromise; revoke IdP sessions/grants; disable database identity mapping and credentials.

**Operational implications:** Recovery support process, dual control for admin recovery, audit trail and emergency owner-transfer process are needed.

**Cost implications:** Support and verification operations; potential recovery vendor services not selected.

**Recommendation:** **RECOMMENDED** stable internal user UUID, one-or-more verified external identity links, email as mutable metadata only, no automatic linking by email.

**Unresolved:** Recovery proof standards, support escalation, waiting periods, dual-control roles and inactive-user retention/deletion policy.

### ADR-ID-006 — ChatGPT integration boundary

**Context:** The OpenAI client controls parts of OAuth, client registration, callback and refresh behavior.

**Alternatives:** Assume generic MCP interoperability; implement exact documented metadata and perform real client test.

**Evidence:** OpenAI's current MCP authentication guide specifies resource metadata, AS metadata, PKCE S256, resource parameter, CIMD/DCR/pre-registered client modes, exact redirect callback handling and token validation responsibilities. ChatGPT Business and Enterprise/Edu web have full custom MCP support per current Help Center; Business admins/owners create/publish; Enterprise/Edu has RBAC for selected developers. Plan/workspace policies apply.

**Security implications:** Application owns resource-server validation and project authorization. ChatGPT's OAuth client behavior does not replace server-side checks. Workspace access is not a database tenant or project grant.

**Operational implications:** A reachable HTTPS endpoint, target workspace permission and actual user authorization test are required. No test was performed in M0.

**Cost implications:** No endpoint, tunnel, domain or provider account was created. A later test environment may require costs and separate approval.

**Recommendation:** **RECOMMENDED** exact OpenAI MCP auth profile plus real test; no compatibility claim until observed.

**Unresolved:** User's eligible plan/workspace, admin permissions, callback mode, CIMD vs DCR, refresh behavior and whether each individual ChatGPT user authorizes independently.

## 4. Tenant identity and project ownership model

Proposed identity chain:

```text
OIDC issuer + subject (external identity)
              |
              v
Internal application user UUID (stable)
              |
       explicit membership
              v
Tenant UUID + tenant role
              |
       explicit membership
              v
Project UUID + OWNER / EDITOR / VIEWER
              |
              v
PostgreSQL session_user -> database_identities -> internal user UUID
```

- **External identity:** exact `(iss, sub)`; issuer-specific immutable key. Email is profile/contact data only.
- **Internal user:** application-owned UUID, stable across provider changes and conversations.
- **Tenant:** application-owned UUID representing customer/workspace boundary. Not equal to IdP realm/org ID or ChatGPT workspace ID.
- **Tenant membership:** explicit user↔tenant relation with status, role, invitation provenance and audit history.
- **Project membership:** explicit project↔user role. Tenant membership is a necessary outer boundary, not automatic project access.
- **Project ownership:** exactly one OWNER. Project creation actor comes from PostgreSQL identity. Ownership transfer requires dedicated accepted, audited transaction.
- **Collaborators:** OWNER/EDITOR/VIEWER. Membership invitation, acceptance, revocation and role change are explicit audited operations.
- **Account linking:** multiple verified external identities may map to one internal UUID after proof of control. Never auto-link by email.
- **Recovery:** IdP self-service recovery first; otherwise high-assurance, audited recovery with dual control and proof independent of the compromised identity. Never reassign by email.
- **Deprovisioning:** disable internal user, revoke tenant/project memberships, disable database identity rows, rotate/revoke DB credentials, revoke IdP sessions/grants, terminate active DB sessions where required, preserve immutable history and ownership transfer process.

## 5. Existing project migration strategy

A future M1 migration must not change project IDs, event IDs, sequence numbers, event payloads, event hashes or historical timestamps.

**Recommended backfill (future, not performed):**
1. Create a designated initial tenant row with a new UUID.
2. Create initial tenant-owner/member relation for the current verified internal owner identity.
3. Add `tenant_id` to projects as nullable during controlled migration.
4. Backfill every existing project to the initial tenant UUID. Preserve each `projects.id` and `owner_user_id`.
5. Add tenant-aware membership and RLS constraints only after consistency checks prove every project owner is a tenant member.
6. Add tenant-aware indexes/FKs and make `tenant_id` NOT NULL.
7. Preserve every `project_members` row and project role; verify each existing project owner remains exactly one OWNER and belongs to the initial tenant.
8. Do not rewrite `pm.memory_events`, event payloads, sequence numbers or hashes. Tenant context can be derived through the project row for historical events.
9. Add new tenant/project membership lifecycle events prospectively; do not fabricate historical invitations or ownership changes.
10. Run before/after counts, FK checks, RLS isolation tests and a backup/restore rehearsal before migration acceptance.

**Rollback:** Prefer forward-fix once new tenant data exists. A pre-release rollback may drop only new tenant objects/columns if no application writes depend on them; do not rewrite or discard project/event history. Exact rollback policy belongs to M1.

## 6. Approval register

| Item | Status | Approver |
|---|---|---|
| Auth0 first candidate | RECOMMENDED | Product owner approval required |
| JWT token contract | RECOMMENDED | Security/product approval required |
| Tenant hierarchy | RECOMMENDED | Product owner approval required |
| Per-user PostgreSQL LOGIN | RECOMMENDED | Product owner + database/security review |
| Shared LOGIN + client GUC/header | REJECTED | Not eligible for approval |
| Evidence verifier as same user vs independent reviewer | UNRESOLVED | Product owner |
| Identity account recovery policy | UNRESOLVED | Product owner/security |
| ChatGPT plan/workspace and per-user authorization | UNRESOLVED | Product owner/workspace admin |
| Budget, region and provider contract | UNRESOLVED | Product owner |

## 7. Proposed next step

After product-owner approval, run a provider-only compatibility spike against Auth0's actual discovery metadata and a controlled ChatGPT workspace. Do not implement schema, OAuth or deployment until provider, tenant policy and database routing decisions are explicitly approved.
