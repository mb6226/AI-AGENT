# Product Model Evaluation — Pre-M1

**Status:** Historical Pre-M1 architecture analysis. Model C was subsequently APPROVED by the product owner on 2026-12-06; commercial, provider, support and compliance recommendations remain unresolved.  
**Repository baseline:** 4c32d81389d18f7115009dba88e1b6d49ca26198  
**Scope:** Product-model decision only. No application, schema, RLS, OAuth, or infrastructure changes.

## 1. Executive recommendation

**Historical recommendation (subsequently approved): Model C — multi-tenant B2B SaaS**, with explicit tenant and project authorization boundaries.

The later approval authorizes the M1 database foundation only; it is not approval to commercially launch SaaS. The repository does not establish a paying customer segment, billing model, support model, compliance commitments, or data-residency requirements. Those remain product-owner decisions.

Why C is the strongest target:
- Persistent project memory, decisions, tasks, evidence and collaboration need durable organizational ownership.
- Tenant ownership preserves projects when an employee leaves.
- One human can work for multiple organizations without duplicating their identity.
- Project-level membership remains the data-access boundary; tenant membership alone does not disclose every project.
- It provides a coherent future route to invitations, administration, audit, billing, suspension and controlled customer onboarding.

**Delivery gate:** Design M1 for C, but do not implement M1 until the product owner explicitly approves C or selects another model.

## 2. Models compared

| Dimension | A. Personal single-user | B. Internal/team system | C. B2B multi-tenant SaaS |
|---|---|---|---|
| Product purpose | Private assistant and personal project memory | Shared work management inside one employer/team | Independent customer organizations manage projects in one service |
| Target customer | Individual | One company or controlled internal deployment | Multiple businesses/organizations |
| Tenant ownership | Implicit personal workspace | One organization/workspace | Explicit customer tenant |
| Human identity | One person; optional login methods | Each employee has an identity | Each human has one identity across tenants |
| Project ownership | Individual | Organization or named project owner | Tenant owns resource; named human owner is accountable |
| Collaboration | Optional sharing | Team members and groups | Tenant membership plus explicit project membership |
| Invitations | Self-sign-up / personal recovery | Admin invites employees | Tenant owner/admin invites and revokes |
| Roles | User; optional collaborator roles | Workspace admin/member plus project roles | Tenant owner/admin/member plus project roles and reviewer grants |
| Data isolation | Per-user | One organization boundary | Tenant boundary plus project boundary |
| Cross-conversation recovery | Re-authenticate same person; select own project | Re-authenticate employee; list authorized team projects | Re-authenticate user, select tenant, then authorized projects |
| Evidence submission | User submits | Team members submit | Project OWNER/EDITOR submit |
| Independent verification | Optional external reviewer | Peer/designated reviewer | Explicit project reviewer policy |
| Auditability | Personal history | Organization audit | Tenant and project audit |
| Operational complexity | Lowest | Medium | Highest |
| Scalability | Limited collaboration | Good within one organization | Strongest customer/product scalability |
| Migration from current schema | Least disruptive | Moderate | Highest; requires tenant backfill |

## 3. Decision matrix

Scores are directional architecture judgement, not measured benchmarks. 1 = poor fit, 5 = strong fit. Weighting prioritizes product fit, isolation, durable ownership and growth.

| Criterion | Weight | A Personal | B Internal/team | C B2B SaaS |
|---|---:|---:|---:|---:|
| Persistent collaborative memory fit | 5 | 2 | 4 | 5 |
| Durable ownership when users leave | 5 | 1 | 4 | 5 |
| Independent customer isolation | 5 | 2 | 2 | 5 |
| User membership in multiple organizations | 4 | 1 | 2 | 5 |
| Project-level least privilege | 5 | 3 | 4 | 5 |
| Evidence independence and audit | 4 | 2 | 4 | 5 |
| Low initial operations complexity | 3 | 5 | 3 | 2 |
| Low migration complexity | 3 | 5 | 3 | 2 |
| Commercial product scalability | 4 | 1 | 2 | 5 |
| **Weighted result (out of 190)** | | **86** | **120** | **172** |

The scores do not prove product-market fit. Model B may be preferable if this is explicitly internal-only. Model A is preferable only if individual ownership and private use are the intended product and collaboration is not core.

## 4. Trade-offs

### A. Personal project manager
Simplest identity and billing model, minimal administration, straightforward recovery. However, projects depend on one person's account; ownership transfer and independent review are awkward; customer organizations have no natural boundary.

Choose A only if the product is deliberately narrowed to private personal use.

### B. Internal/team system
Organization membership and employee lifecycle are understandable; central IT can manage identity. But it assumes one employer or controlled organization. Serving independent customers later requires separate deployments or a tenant redesign.

Choose B if the product is internal to one organization and there is no intent to serve independent customers in one service.

### C. B2B SaaS
Provides durable tenant ownership, independent isolation, multi-tenant humans and explicit collaboration. Costs are greater schema/application complexity, invitations, customer support, suspension, export/deletion, billing and operational assurance.

Choose C if independent organizations will use one hosted service. This requires separate decisions on hosting, support, contracts, retention, privacy, pricing and residency. None is approved here.

## 5. Migration impact

The existing schema is user-centric, not tenant-centric:
- pm.projects.owner_user_id references pm.app_users.
- pm.project_members is keyed by project and user with OWNER / EDITOR / VIEWER.
- A unique partial index enforces one OWNER membership per project.
- RLS resolves the actor from session_user and checks project membership.
- There is no tenant table or tenant membership.

For C, M1 must assign each project to one approved bootstrap tenant without replacing project IDs or rewriting the event stream. Existing owner_user_id and OWNER membership remain the accountable project-owner facts. All current project members must become active members of that same tenant before project access is preserved. Ambiguous ownership must stop migration, not be guessed.

## 6. Decision governance

| Decision | Status | Reason |
|---|---|---|
| Select Model C as target | **RECOMMENDED** | Best fit for independent organizations, durable ownership and isolation |
| Product owner accepts B2B SaaS | **UNRESOLVED** | No market, billing, hosting or compliance approval |
| Model A | Alternative, not selected | Does not fit organizational collaboration |
| Model B | Alternative, not selected | Valid for internal-only use |
| Begin M1 against C | **BLOCKED pending approval** | Schema depends on tenant semantics |

No decision is APPROVED. See [Product Architecture Decisions](product-architecture-decisions.md), [M1 Specification](m1-implementation-specification.md), and [Open Questions](pre-m1-open-questions-and-risks.md).
