# M1 — PostgreSQL Security Review

**Status:** Repository-level review and adversarial integration verification completed. Independent external security review remains required before production multi-tenant onboarding.  
**Scope:** M1 Tenant Schema and Tenant-aware RLS on branch production-readiness/remote-mcp.

## 1. Identity invariant

The authoritative actor path remains:

`session_user → pm.database_identities → internal user UUID`

The actor is not derived from client-provided user IDs, HTTP headers, MCP arguments, PostgreSQL GUCs or tenant slugs. SECURITY DEFINER functions that need an actor call the existing database identity resolver. The M1 project-creation tenant parameter is only a selector and is checked against the actor's active Tenant Membership.

## 2. Table inventory and RLS boundary

RLS is ENABLED and FORCEd on all Tenant/Project-owned user data:

| Table | Isolation predicate |
|---|---|
| tenants | Active Tenant Membership |
| tenant_memberships | Own membership or authorized Tenant Owner/Admin |
| tenant_audit_events | Authorized Tenant Owner/Admin; immutable audit rows |
| projects | Active Tenant Membership plus explicit Project Membership |
| project_members | Active Tenant Membership and Project scope |
| app_users | Self-read |
| objectives, tasks, decisions | Project Membership; OWNER/EDITOR for writes |
| memory_events | Project Membership; OWNER/EDITOR for writes |
| sessions, memory_snapshots | Project Membership; OWNER/EDITOR for writes |
| evidence | Project Membership; OWNER/EDITOR for writes |
| event_evidence_refs, task_evidence | Project Membership and same-Project relationship constraints |
| idempotency_requests | Actor/project-scoped access through controlled functions |

The project-scoped RLS helper verifies all of: database-authenticated actor, active Tenant, active Tenant Membership, active Project Membership and permitted Project role. Tenant suspension, deletion-pending, deletion and tombstone states fail closed for ordinary access. INVITED, PENDING, SUSPENDED, REVOKED or EXPIRED Tenant Membership cannot satisfy the predicate; REVOKED Project Membership cannot satisfy it.

### System-table exceptions

- `pm.database_identities`: no direct SELECT/INSERT/UPDATE/DELETE grants to Runtime or Verifier. Read by the controlled identity SECURITY DEFINER function.
- `pm.tenant_bootstrap_state`: no direct Runtime/Verifier grants. Accessed by the controlled Tenant bootstrap resolver/trigger.

These are identity/bootstrap metadata, not Project content tables. They are intentionally not exposed through user-facing RLS policies.

## 3. Table ownership and BYPASSRLS

- Tables in schema `pm` are owned by `pm_migrator`.
- `pm_migrator` is a non-login, non-superuser, NOBYPASSRLS owner role.
- `pm_runtime` and `pm_verifier` are capability group roles, not shared user identities; they do not have BYPASSRLS.
- The migration's final catalog audit recursively inspects actual role membership and fails if an application member is SUPERUSER or BYPASSRLS.
- FORCE ROW LEVEL SECURITY prevents the table owner from bypassing the policies for ordinary table access.
- PostgreSQL superusers remain a trusted administrative/break-glass boundary and can bypass RLS by platform design. Adversarial integration tests use actual non-owner LOGIN roles; superuser-only tests are not treated as proof of tenant isolation.

## 4. SECURITY DEFINER review

M1 SECURITY DEFINER functions are owned by `pm_migrator`, use a pinned search_path (pg_catalog, pm and pg_temp, with explicit qualification where required), and have narrowly scoped purposes:

- resolve the actor's active Tenant or perform the single-identity bootstrap;
- create the initial Project Owner Membership for the authenticated actor;
- evaluate active Tenant/Project Membership and role predicates;
- validate same-Tenant Project Membership;
- prevent revocation of a human who remains a Project Owner;
- maintain append-only Tenant/Project Membership audit records;
- preserve Project aggregate-state semantics while excluding the new tenant_id metadata;
- support existing idempotency and Evidence verification operations under the existing Runtime/Verifier capability model.

PUBLIC function execution is revoked. Runtime/Verifier execute grants are explicit. Trigger-only functions are not exposed as application APIs. No function accepts a client-supplied actor UUID as authority.

## 5. Direct grants and write paths

- Runtime can create a Project only when its session_user maps to an enabled RUNTIME identity and the selected/resolved Tenant Membership is active.
- Initial Project OWNER Membership is created through a controlled SECURITY DEFINER function; Runtime cannot directly mutate Project Membership tables.
- Runtime can write Project data only through the existing per-table RLS role predicates and integrity triggers.
- Verifier cannot directly INSERT/UPDATE/DELETE Evidence or Projects; verification uses the existing controlled verification function and verifier identity.
- Runtime/Verifier cannot directly read or mutate database identity mappings, Tenant bootstrap state, or Tenant/Project Membership tables.
- Tenant and Project Membership changes are currently provisioned through trusted database administration. User-facing membership administration/invitation APIs are not part of M1.
- Project tenant_id is immutable after creation; the runtime role has no update grant for that column.
- Hard deletion of Tenants, Tenant Memberships and Project Memberships is blocked. Use lifecycle status/revocation.

## 6. Constraints, triggers, views and relationships

- Composite foreign keys bind Project Membership to both the Project's Tenant and the user's Tenant Membership.
- Event/Evidence and Task/Evidence references are constrained to the same Project; a Project itself has exactly one Tenant.
- Project owner_user_id remains the named human owner and must match the single active OWNER Project Membership.
- Active Tenant ownership is constrained; active Tenants require an active Tenant Owner.
- Tenant and Project ownership are not silently reassigned.
- Tenant, Tenant Membership and Project Membership changes create append-only audit events.
- Existing immutable Event, Snapshot and Evidence triggers remain in place.
- Project tenant_id is immutable after creation.
- No views or materialized views exist in the pm schema; the review found no view-based RLS bypass path.

## 7. Tests and residual limitations

Real PostgreSQL integration tests verify cross-Tenant read/write denial, unauthorized Project discovery, explicit Project Membership, Tenant Admin isolation, Viewer write denial, INVITED/REVOKED Tenant Membership, Project Membership revocation, suspended/deletion-pending/deleted/tombstoned Tenant denial, cross-Tenant foreign-key rejection, Evidence/Event/child-table isolation, GUC identity injection failure, Tenant reassignment/hard-delete rejection, migration ambiguity rollback, backup/restore and concurrent distinct database identities.

The current service opens separate database connections and has no shared cross-user pool. The repeated-transaction concurrency test verifies that separate physical connections retain their session_user identity; it does not certify a future shared pool. M2 must design and test per-user/capability routing and any connection-pool reset/isolation rules.

The current MCP server still uses a deployment-scoped static bearer credential and a module-level ProjectManagerService with process-wide DSNs. M1 does not make the application fully multi-user or ChatGPT OAuth-connected. Owner transfer, invitation lifecycle, membership-management APIs and independent human Evidence Reviewer governance remain outside M1.

An independent reviewer should still examine the migration, policy predicates, SECURITY DEFINER functions, privileged role topology and operational backup/restore procedure before production onboarding.
