# Product Architecture Decisions — Pre-M1

**Status:** Model C and the core tenant/project principles below are APPROVED by the product owner (2026-12-06). All other recommendations remain recommendations unless separately approved.  
**Baseline:** 4c32d81389d18f7115009dba88e1b6d49ca26198  
**Scope:** Product and architecture decisions only. DEC-01 through DEC-05 are unchanged.

## 1. Decision governance

- **RECOMMENDED:** architecture team proposal.
- **APPROVED:** only when the product owner explicitly records approval. Model C and the exact core principles in Section 1.1 are approved; other recommendations are not.
- **REJECTED:** option prohibited by an explicit security invariant or this recommendation.
- **UNRESOLVED:** owner decision or evidence still required.
- **VERIFIED:** repository fact, not approval.

## 1.1 Product-owner approval record — 2026-12-06

The product owner explicitly approved these implementation invariants:

1. Each organization is an independent Tenant and owns its Projects.
2. Each Project belongs to exactly one Tenant and has a designated human Project Owner.
3. A human may belong to multiple Tenants.
4. Tenant membership never implies Project content access; explicit Project Membership is required.
5. Cross-tenant Project Membership is not supported in the initial version.
6. Tenant Administrators manage their Tenant but do not automatically access Project content.
7. PostgreSQL RLS is the authoritative Project authorization boundary.
8. Project history, decisions, tasks, Evidence and persistent memory remain associated with the Project through membership/ownership changes.

The approval also authorizes the Tenant, Tenant Membership, Project ownership and Project Membership schema and RLS foundation described by M1. It does **not** approve provider selection, OAuth, invitations, owner-transfer workflows, independent Evidence Reviewer governance, billing, hosting or any other unlisted recommendation. Those remain RECOMMENDED or UNRESOLVED.

## 2. Approved product model and supporting recommendations

**APPROVED: B2B multi-tenant SaaS (Model C)**, with tenant-owned project resources and explicit project membership. Only the principles explicitly listed in Section 1.1 are approved. Supporting details below that are not repeated in Section 1.1 remain RECOMMENDED, not approved.

### Tenant and user model
1. A tenant is a customer organization/workspace and durable owner of its projects and tenant data.
2. Each human has one stable internal application user ID, independent of tenant membership.
3. One internal user may belong to multiple tenants; role is specific to each membership.
4. Tenant roles: TENANT_OWNER, TENANT_ADMIN, TENANT_MEMBER. Add billing-specific roles only when billing is a real product capability.
5. Tenant administration manages tenant profile, invitations, membership and lifecycle. It does not automatically grant project data access.
6. Each project belongs to exactly one tenant.
7. Project roles remain OWNER, EDITOR and VIEWER in M1. Reviewer authorization is a separate grant/policy and not an implicit project role.
8. The project OWNER is the named human accountable for operation; tenant remains the durable resource owner.
9. Project collaborators must be active members of the project's tenant. Cross-tenant project membership is prohibited in the first version.
10. A project may transfer only through an audited, atomic owner-transfer operation.

### Human identity and account lifecycle
- Every human authenticates with an independent identity. Shared human accounts, shared OAuth grants and shared PostgreSQL LOGIN credentials are prohibited.
- External identity is exact (issuer, subject) from a validated provider assertion/token. Email, display name, domain, ChatGPT workspace and client-supplied user IDs are not identity keys.
- Internal application user UUID remains stable across IdP account changes.
- Link multiple external identities only after proof of control of each, or an independently verified dual-controlled recovery process. Matching email alone never links accounts.
- For lost accounts, first use IdP recovery. If impossible, require high-assurance support recovery, independent proof, cooling-off period, dual approval and immutable audit. Never reassign by email match.
- Deprovisioning disables authentication and database identities, revokes grants/sessions where supported, and preserves authored history. Retention/anonymization requires an approved policy; do not cascade-delete audit history.

## 3. Product-level decisions

| # | Question | Recommendation | Status |
|---:|---|---|---|
| 1 | Independent identity per human? | Yes; each human maps to one internal user. | **RECOMMENDED** |
| 2 | User in multiple tenants? | Yes; one user, many tenant memberships. | **RECOMMENDED** |
| 3 | Project members from different tenants? | No initially; one project belongs to one tenant. | **RECOMMENDED** |
| 4 | Who owns a project? | Tenant owns resource; named user OWNER is accountable. | **RECOMMENDED** |
| 5 | Tenant admins access every project? | No; explicit project membership is mandatory. | **RECOMMENDED** |
| 6 | Who may submit evidence? | Active project OWNER/EDITOR. | **RECOMMENDED** |
| 7 | Who may verify evidence? | Explicitly assigned project reviewer. | **RECOMMENDED** |
| 8 | Submitter prohibited from verifying own evidence? | Yes for VERIFIED approval. | **RECOMMENDED** |
| 9 | Separate reviewer role required? | Separate reviewer grant, not general edit role. | **RECOMMENDED** |
| 10 | User leaves tenant? | Revoke tenant membership; transfer any owned project first; preserve history. | **RECOMMENDED** |
| 11 | Tenant suspended? | Deny normal tenant/project access; audited break-glass only. | **RECOMMENDED** |
| 12 | Tenant deleted? | Soft-delete first; retention/legal hold/export before purge. | **RECOMMENDED** |
| 13 | Project ownership transfer? | Atomic audited transfer to eligible active tenant member. | **RECOMMENDED** |
| 14 | External IdP account changed/lost? | Link new issuer+subject to same internal user only after strong proof. | **RECOMMENDED** |

All 14 remain recommendations. None is APPROVED.

## 4. Tenant lifecycle

### Creation and bootstrap
Tenant creation has an explicit creator/owner and durable UUID. Initial owner becomes TENANT_OWNER. Do not infer ownership from email domain or ChatGPT workspace. Existing projects are assigned to a bootstrap tenant only after the owner confirms the organization boundary and ownership mapping.

### Invitations and membership
- Invitations are tenant-scoped, single-use, expiring, and bound to the intended email only as a delivery/claim hint.
- Invitee authenticates independently and explicitly accepts.
- Pending invitation grants no access.
- Membership states: INVITED/PENDING, ACTIVE, SUSPENDED, REVOKED, EXPIRED.
- Role changes and revocations are audited and effective on the next authorized operation.
- Current project owners must transfer ownership before tenant membership is removed.

### Multiple tenants
Tenant membership is many-to-many. A user selects explicit tenant context for each operation; context is a locator, not proof of access. RLS independently checks membership. Role in Tenant A never grants access in Tenant B.

### Suspension and deletion
Suspension denies ordinary access without deleting records. Break-glass access is separate, time-limited, approved and audited. Deletion is a lifecycle workflow, not an immediate cascade. Export, legal hold, retention, billing and audit obligations must be resolved before purge. Preserve immutable historical actor attribution.

## 5. Project roles

| Role | Read | Project work writes | Manage project membership | Ownership transfer | Evidence verification |
|---|---:|---:|---:|---:|---:|
| OWNER | Yes | Yes | Yes | Per policy | Only if separately reviewer-authorized and not submitter |
| EDITOR | Yes | Yes | No by default | No | Only if separately reviewer-authorized and not submitter |
| VIEWER | Yes | No | No | No | No by default |
| TENANT_ADMIN | No implicit access | No implicit access | Tenant membership only | No | No |
| TENANT_OWNER | No implicit access | No implicit access | Tenant administration | No implicit access | No |

Exactly one active project OWNER is recommended. Tenant ownership remains durable if the named owner leaves. Ownership transfer changes authoritative ownership and membership atomically and appends an immutable event.

## 6. Review of M0 recommendations

| M0 recommendation | Product dependency | Assessment | Status |
|---|---|---|---|
| Auth0 first compatibility experiment | SaaS acceptability, region, budget, identity federation | Conditional candidate only; provider choice follows product model and commercial/privacy approval | **UNRESOLVED** |
| Dedicated PostgreSQL LOGIN per internal user | Independent human identity and actor attribution | Best fit for current session_user invariant; benchmark scale before production | **RECOMMENDED** |
| Separate Runtime and Verifier identities | Independent review policy | Keep distinct capability, but it does not prove a different human reviewer. Existing verifier DSN falls back to runtime DSN when unset. | **RECOMMENDED; semantics need redesign** |
| Authorization Code + PKCE S256 | Human per-user authentication | Fits current ChatGPT OAuth requirements | **RECOMMENDED** |
| Exact (iss,sub) mapping | Stable user identity | Required; never use email as identity key | **RECOMMENDED** |
| Tenant-aware PostgreSQL RLS | Explicit tenant ownership | Required if Model C is approved; additive to project membership RLS | **RECOMMENDED** |

### Important technical correction before M1

The current database has a RUNTIME/VERIFIER capability distinction, but pm.verify_evidence currently authorizes a verifier actor with project OWNER or EDITOR membership. It does not enforce verifier_user_id != evidence.created_by. The service defaults PM_VERIFIER_DSN to PM_RUNTIME_DSN when unset. A separate DB capability is therefore not equivalent to independent human review.

M1 must not change evidence behavior. Before a later independent-review feature, add explicit reviewer entitlement and submitter-not-equal-verifier enforcement with immutable review audit. Do not describe the current behavior as independent verification.

## 7. Security invariants
1. Database actor identity is derived from database-authenticated identity, not client fields.
2. Shared DB LOGIN plus user_id/header/GUC impersonation is **REJECTED**.
3. Tenant membership and project membership are separate predicates.
4. Tenant administrators do not inherit project membership.
5. A project belongs to one tenant; project members must belong to that tenant.
6. Suspended tenants cannot use ordinary project operations.
7. Every operation checks current membership; MCP session lifetime is not an authorization lease.
8. Project IDs, event IDs, sequences, hashes and history are immutable through tenant backfill.
9. Deprovisioning preserves historical actor attribution.
10. Security-definer functions fail closed and use a fixed safe search_path.

## 8. Proposed ADRs (not approved)

| Proposed record | Subject | Dependency |
|---|---|---|
| ADR-PROD-001 | Select product model A/B/C | Product owner approval |
| ADR-PROD-002 | Tenant ownership and tenant roles | ADR-PROD-001 |
| ADR-PROD-003 | One tenant per project; explicit project roles | ADR-PROD-002 |
| ADR-PROD-004 | Invitation and removal lifecycle | ADR-PROD-002 |
| ADR-PROD-005 | Evidence reviewer independence | Evidence governance approval |
| ADR-PROD-006 | Tenant suspension/deletion and retention | Legal/product/security review |
| ADR-PROD-007 | Bootstrap tenant and project mapping | Inventory and owner confirmation |

These are proposed records only. DEC-01 through DEC-05 are not modified.

## 9. References
- OpenAI [MCP authentication contract](https://developers.openai.com/plugins/build/auth)
- OpenAI [ChatGPT custom MCP availability and workspace permissions](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- PostgreSQL [Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- Repository evidence: sql/0001_migration.sql, src/project_manager/service.py, src/project_manager/mcp_server.py
- Related: [Product Model Evaluation](product-model-evaluation.md), [Authorization Model](tenant-and-project-authorization-model.md), [Evidence Governance](evidence-verification-governance.md)
