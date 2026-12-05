# Pre-M1 Open Questions and Risks

**Status:** Historical Pre-M1 decision register. P-01 through P-05 and the explicit single-user bootstrap rule in P-12 were subsequently resolved by the product owner's 2026-12-06 approval/implementation instruction. Other recommendations remain unresolved unless separately approved.  
**Baseline:** 4c32d81389d18f7115009dba88e1b6d49ca26198  
**Purpose:** Resolve product, security and migration dependencies before M1 implementation.

## 1. Blocking product-owner decisions

| ID | Question | Recommended default | Why it matters | Status |
|---|---|---|---|---|
| P-01 | Is product B2B SaaS, internal/team, or personal? | B2B SaaS (Model C) | Determines tenant schema and lifecycle | **APPROVED / RESOLVED for M1 core scope** |
| P-02 | Is customer organization durable project owner? | Yes; tenant owns, named user is accountable project OWNER | Prevents personal account departure orphaning work | **APPROVED / RESOLVED for M1 core scope** |
| P-03 | Can a human belong to multiple tenants? | Yes, one user with many memberships | Consultants/partners and cross-customer users | **APPROVED / RESOLVED for M1 core scope** |
| P-04 | Can projects contain members from different tenants? | No initially | Avoids guest/federation complexity | **APPROVED / RESOLVED for M1 core scope** |
| P-05 | Do tenant admins see all projects? | No; require project membership | Prevents admin privilege becoming data access | **APPROVED / RESOLVED for M1 core scope** |
| P-06 | Are independent human identities mandatory? | Yes; no shared accounts | Attribution and RLS | **UNRESOLVED** |
| P-07 | Is independent evidence verification required? | Yes for VERIFIED/completion proof; no self-verification | Defines reviewer policy | **UNRESOLVED** |
| P-08 | Is reviewer a project role or separate grant? | Separate reviewer grant | Avoids granting edit rights just to verify | **UNRESOLVED** |
| P-09 | Who creates initial tenant and transfers tenant ownership? | Explicit bootstrap owner and audited transfer | Safe migration | **UNRESOLVED** |
| P-10 | What does tenant suspension mean? | Deny ordinary access; break-glass only | Customer lockout/support semantics | **UNRESOLVED** |
| P-11 | What deletion/retention/legal-hold rules apply? | Soft-delete; purge only after checks | Event history and user attribution | **UNRESOLVED** |
| P-12 | Which bootstrap tenant receives existing projects? | One tenant only after owner confirms organization boundary | Backfill must not guess | **APPROVED / RESOLVED for M1 core scope** |
| P-13 | Target active users and concurrent requests? | Unknown; benchmark | Per-user LOGIN/pool sizing | **UNRESOLVED** |
| P-14 | Credential lifecycle and secret-vault requirements? | Managed secret storage, rotation, disable/revoke, pool eviction | Per-user LOGIN operations | **UNRESOLVED** |
| P-15 | Is managed SaaS identity (including Auth0) acceptable? | No provider/spend until approval | Commercial/privacy dependency | **UNRESOLVED** |
| P-16 | Which ChatGPT plan/workspace will be used? | Eligible Business or Enterprise/Edu web workspace | MCP availability and admin controls | **UNRESOLVED** |
| P-17 | Recovery standard if original IdP account is lost? | High-assurance dual-control; never email-only | Account takeover could transfer memberships | **UNRESOLVED** |
| P-18 | Can support staff access customer project data? | No routine access; approved break-glass only | Avoid hidden superuser | **UNRESOLVED** |

## 2. Security and architecture risks

| ID | Risk | Likelihood / impact | Trigger | Mitigation / gate | Status |
|---|---|---|---|---|---|
| R-01 | Product direction wrong for market | Medium / Critical | Owner chooses internal-only or personal | Approve model before M1 | OPEN |
| R-02 | Tenant membership grants all project access | Medium / Critical | Broad tenant-admin/member RLS | Independent project predicate and negative tests | OPEN |
| R-03 | Project ownership orphaned | Medium / High | Owner leaves tenant/account disabled | Mandatory atomic owner transfer | OPEN |
| R-04 | Existing projects assigned to wrong tenant | Medium / Critical | Bootstrap mapping guessed | Preflight inventory and owner-confirmed mapping | OPEN |
| R-05 | Tenant IDs enforced only in app filters | Medium / Critical | Missing RLS/child coverage | RLS inventory and non-owner attack tests | OPEN |
| R-06 | Verifier capability mistaken for independent review | High / High | RUNTIME/VERIFIER conflated with reviewer identity | Separate reviewer grant and submitter != verifier later | OPEN |
| R-07 | PM_VERIFIER_DSN defaults to runtime DSN | Verified behavior / High | Verifier DSN absent | Require explicit verifier identity in multi-user deployment | OPEN |
| R-08 | Pool reuses connection across actors | Medium / Critical | Global DSNs or unpartitioned pool | Pool partition by user/role/capability and concurrency tests | OPEN |
| R-09 | Email-based account linking takeover | Medium / Critical | Email changed/recycled | Exact issuer+subject and proof-based linking | OPEN |
| R-10 | Tenant admin/support becomes hidden superuser | Medium / Critical | Broad bypass policy | No implicit project read; audited break-glass | OPEN |
| R-11 | Suspension fails to revoke open MCP sessions | Medium / High | Long-lived transport | Recheck every operation/transaction | OPEN |
| R-12 | Hard delete destroys event attribution | Medium / Critical | Cascading delete of users/tenant | Tombstone, retention/legal hold, no cascading history deletion | OPEN |
| R-13 | Reviewer grant becomes privilege escalation | Medium / High | Reviewer role implies edit or tenant-wide visibility | Separate scoped grant and tests | OPEN |
| R-14 | M1 breaks backup/restore or Compose | Low / High | New tables/constraints not in restore path | Pre/post-M1 restore matrix and Compose regression | OPEN |
| R-15 | M1 migration changes immutable history | Low / Critical | Backfill rewrites events or IDs | Before/after digest checks; abort on mismatch | OPEN |
| R-16 | Per-user LOGIN/pool count exceeds capacity | Medium / High | User/concurrency growth | Benchmark; proxy only after threat review | OPEN |
| R-17 | Cross-tenant child references | Medium / Critical | Evidence/event/task link crosses tenant | Composite FKs and cross-tenant insert tests | OPEN |
| R-18 | Retention/privacy jurisdiction unclear | Medium / High | SaaS launch | Legal/privacy review before provider/deployment | OPEN |

## 3. Verified implementation facts and gaps

At baseline:
- pm.app_users has unique (oidc_issuer, oidc_subject) and optional email.
- pm.database_identities maps database_role to user_id and RUNTIME/VERIFIER identity_kind.
- pm.authenticated_actor() uses PostgreSQL session_user and rejects missing/disabled mappings or capability mismatch.
- Projects have owner_user_id; project_members roles are OWNER/EDITOR/VIEWER with a single-owner index.
- Project RLS is membership-based. No tenant schema or tenant-aware RLS exists.
- Runtime roles cannot directly mutate project_members or database_identities.
- ProjectManagerService reads process-wide PM_RUNTIME_DSN and PM_VERIFIER_DSN; PM_VERIFIER_DSN defaults to PM_RUNTIME_DSN.
- MCP server constructs one module-level ProjectManagerService and uses static deployment-scoped bearer middleware.
- Evidence verification uses VERIFIER capability but does not enforce reviewer distinctness from evidence creator.
- No tenant invitations/lifecycle, project member management API, owner transfer, request-scoped DB identity routing or per-user pools exist.

Evidence sources: sql/0001_migration.sql, src/project_manager/service.py, src/project_manager/mcp_server.py, docs/m0-architecture-decisions.md and docs/multi-user-database-identity-decision.md.

## 4. M0 decision dependencies

| M0 decision | Product decision dependency | Status before M1 |
|---|---|---|
| Auth0 candidate | Product model, data region, budget, enterprise federation | **UNRESOLVED** |
| Per-user PostgreSQL LOGIN | User count, concurrency, secret-vault and operations budget | **RECOMMENDED** |
| Separate runtime/verifier identities | Independent review policy and role model | **RECOMMENDED; semantics unresolved** |
| Authorization Code + PKCE S256 | Human identity mode and ChatGPT client profile | **RECOMMENDED** |
| Exact (iss,sub) | Stable internal identity/account-link policy | **RECOMMENDED** |
| Tenant-aware RLS | Approval of Model C | **BLOCKED pending product decision** |

## 5. M1 entry checklist

M1 implementation must not start until:
- [ ] Product owner explicitly approves Model A, B or C.
- [ ] If C: approves tenant ownership, one project/one tenant, multi-tenant users, and no automatic project access for tenant admins.
- [ ] Initial bootstrap tenant and project ownership mapping are confirmed.
- [ ] Tenant suspension, deletion, retention and legal-hold policy are approved or explicitly scoped out.
- [ ] Project roles and ownership-transfer semantics are approved.
- [ ] Evidence reviewer policy is accepted as later scope or separately approved.
- [ ] Security owner approves RLS threat model and non-owner test strategy.
- [ ] Database connection/user concurrency assumptions are recorded.
- [ ] Existing-project integrity checks and rollback plan are reviewed.

## 6. M1 must stop if

- Existing project owner and OWNER membership disagree.
- Any project cannot be mapped to confirmed tenant.
- Any project member is not an active tenant member and has no approved resolution.
- Migration changes project IDs, event IDs, sequences, hashes, actor attribution, evidence provenance or snapshots.
- Any RLS test passes only as superuser/table owner.
- Tenant admin can read a project without explicit project membership.
- Pooled connection can execute under another actor.
- Shared database login or client-controlled GUC/header is proposed as identity shortcut.

## 7. Product-owner approval record

No approval was supplied in this milestone. Product owner should explicitly state selected model and approve/amend the numbered decisions in product-architecture-decisions.md. Until then, M1 remains a design specification only.

Related: [Product model evaluation](product-model-evaluation.md), [Product decisions](product-architecture-decisions.md), [Authorization model](tenant-and-project-authorization-model.md), [Evidence governance](evidence-verification-governance.md), [M1 specification](m1-implementation-specification.md).
