# M1 — Tenant Schema and Tenant-aware RLS Implementation Report

**Status:** IMPLEMENTED AND CI-VERIFIED — database foundation only. This is not a claim of full multi-user or ChatGPT-connected production readiness.  
**Repository:** mb6226/AI-AGENT  
**Branch:** production-readiness/remote-mcp  
**Starting commit:** 04fd872643db902d8f0ba6636ce1ca0e91df24fd  
**Code verification commit:** 293833715ecd258adfe6fb9123943d8e532c37f3  
**Code verification workflow:** https://github.com/mb6226/AI-AGENT/actions/runs/47582484385

## 1. Product approval boundary

The product owner approved Model C and the core Tenant/Project invariants on 2026-12-06. Only those explicitly approved principles are treated as approved. Provider selection, OAuth, invitations, owner-transfer workflows, independent Evidence Reviewer governance, billing, hosting and other unlisted recommendations remain recommendations or future work.

## 2. Implemented database foundation

Forward-only migration: `sql/0002_tenant_foundation.sql`  
Migration runner: `scripts/migrate.sh`  
Migration version: `0002_tenant_foundation`

Implemented:

- `pm.tenants`: stable UUID, name, unique slug, ACTIVE/SUSPENDED/DELETION_PENDING/DELETED/TOMBSTONED status, timestamps and actor attribution.
- `pm.tenant_memberships`: tenant/user, TENANT_OWNER/TENANT_ADMIN/TENANT_MEMBER, INVITED/PENDING/ACTIVE/SUSPENDED/REVOKED/EXPIRED lifecycle, timestamps, created/updated/revocation attribution and owner constraints.
- `pm.tenant_audit_events`: append-only audit trail for tenant, tenant-membership and project-membership changes.
- `pm.projects.tenant_id`: exactly one Tenant per Project. Existing `owner_user_id` remains the designated human Project Owner.
- `pm.project_members.tenant_id`: explicit OWNER/EDITOR/VIEWER membership with ACTIVE/REVOKED status and revocation/audit fields.
- Composite foreign keys prevent cross-tenant Project Membership and cross-project Evidence/Event relationship references.
- Hard deletion of Tenants, Tenant Memberships and Project Memberships is prohibited; lifecycle status/revocation preserves history.
- Project tenant ownership is immutable through normal application paths.

A human may belong to multiple Tenants. Tenant membership does not grant Project content access. Project access requires active Tenant membership and active explicit Project Membership. Project writes require OWNER or EDITOR. Tenant Owner/Admin roles do not automatically grant Project content access.

## 3. Identity and application integration

The database actor invariant is preserved:

`PostgreSQL session_user → pm.database_identities → internal user UUID`

No client-supplied user ID, HTTP identity header or client-controlled PostgreSQL GUC is used as authorization identity.

Project creation now accepts an optional Tenant UUID as a selector. The database validates that the authenticated actor is an active member of the selected Tenant. If the actor has exactly one active Tenant, it can be resolved automatically. If there are multiple active Tenants, explicit selection is required. An initial one-user bootstrap is allowed only when exactly one enabled RUNTIME database identity exists and matches the actor; ambiguous bootstrap fails closed.

Existing retrieval, update, task, objective, decision, session, Evidence and recovery tools continue to use their existing interfaces wherever possible; PostgreSQL RLS now enforces Tenant and Project boundaries beneath them. The service excludes the new `tenant_id` metadata from historical Project aggregate state so existing event serialization/hash semantics are not rewritten.

## 4. Protected data inventory

Tenant-aware RLS is enabled and FORCEd for:

- `pm.tenants`
- `pm.tenant_memberships`
- `pm.tenant_audit_events`
- `pm.projects`
- `pm.project_members`
- `pm.app_users`
- `pm.objectives`
- `pm.tasks`
- `pm.decisions`
- `pm.memory_events`
- `pm.sessions`
- `pm.memory_snapshots`
- `pm.evidence`
- `pm.event_evidence_refs`
- `pm.task_evidence`
- `pm.idempotency_requests`

The two system tables `pm.database_identities` and `pm.tenant_bootstrap_state` are intentionally not ordinary user-facing RLS tables. Runtime and Verifier roles have no direct privileges on them; access is confined to reviewed SECURITY DEFINER functions. Details are in [M1 security review](m1-security-review.md).

## 5. Existing-data migration and recovery

The migration is additive and forward-only. It does not rewrite the initial migration or historical Project/Event rows.

Preflight requires a single unambiguous human Project Owner across the legacy deployment and a trusted enabled RUNTIME database identity matching that owner. It validates OWNER membership consistency. Existing Project IDs, owner_user_id, Project Membership roles, Event IDs, sequences, hashes, previous hashes, actor attribution, timestamps, Evidence, Snapshots, Tasks, Decisions, Objectives and Sessions are retained. Existing Project Members are mapped to the bootstrap Tenant as Tenant Members; Project Owner is not inferred as Tenant Admin.

If ownership or identity is ambiguous, migration aborts transactionally. The ambiguous-owner test proves that the pre-M1 schema/data remain intact and that the pre-migration backup is retained.

`scripts/migrate.sh`:

1. Uses a database advisory lock.
2. Creates a custom-format `pg_dump` backup before M1.
3. Writes the backup with restrictive permissions and an atomic rename.
4. Applies M1 transactionally.
5. Records the migration version only after success.

Set `PM_M1_BACKUP_PATH` to a durable protected location before running the migration. Stop/quiesce application writes for the migration maintenance window: pg_dump is transactionally consistent, but writes committed after its snapshot and before migration must not be lost if an operator later restores the pre-M1 backup.

There is no destructive down migration. On failure, the transaction rolls back and the backup remains. For recovery after a committed migration, restore the pre-M1 backup into a separate database, validate Project/Event integrity, and switch the application only under an approved recovery procedure. Tests cover pre-M1 backup restore followed by M1 migration, post-M1 backup restore into a separate database, migration failure/rollback, and Project history integrity.

## 6. Verification results

Code verification workflow run **47582484385** completed successfully on code commit **293833715ecd258adfe6fb9123943d8e532c37f3**.

| Verification | Result |
|---|---:|
| PostgreSQL integration tests | 16 passed, 0 failed, 0 skipped |
| Full Compose runtime/persistent-volume acceptance | 1 passed, 0 failed, 0 skipped |
| Application compilation | PASS |
| Migration shell validation | PASS |
| Compose configuration validation | PASS |
| Production container build | PASS |
| Pre/post-M1 backup and restore checks | PASS |
| Ambiguous migration failure and rollback | PASS |
| Concurrent distinct-login isolation | PASS |

Artifacts:
- PostgreSQL integration: https://github.com/mb6226/AI-AGENT/actions/runs/47582484385/artifacts/15959080721
- Compose runtime acceptance: https://github.com/mb6226/AI-AGENT/actions/runs/47582484385/artifacts/15958941650

## 7. Known limitations and future milestones

- **M2 required:** request-scoped identity routing, per-user/capability database credential selection and lifecycle. ProjectManagerService still reads process-wide runtime/verifier DSNs; the MCP server still has a process-wide service singleton.
- **M3 required:** OAuth/OIDC Resource Server, token validation and actual ChatGPT OAuth compatibility. The existing static deployment-scoped bearer middleware is not a multi-user identity system.
- **M4 required:** Tenant/Project membership administration APIs, invitations, accessible-project discovery and Project Owner transfer. M1 supplies the database foundation but intentionally does not implement these collaboration APIs.
- **Future governance:** independent human Evidence Reviewer policy remains unapproved and unimplemented.
- No connection pool exists in the current service. The concurrency test reuses separate authenticated connections across repeated transactions; cross-user pool behavior cannot be claimed until a pool/router exists and is tested.
- An independent external security review remains a production onboarding gate.

M1 therefore establishes a secure database authorization foundation, not a fully multi-user ChatGPT-connected product.
