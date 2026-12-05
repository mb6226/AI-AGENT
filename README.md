# AI Project Manager — PostgreSQL vertical slice

This repository is being built as a PostgreSQL-backed persistent project-memory service with an MCP interface.

## Implemented vertical slice

- Project creation with database-derived owner identity and atomic OWNER membership.
- Immutable event history with project sequence allocation and SHA-256 hash chaining.
- Project-level membership checks enforced by PostgreSQL RLS and write guards.
- Session creation with immutable snapshot and recovery API.
- Task and decision persistence with aggregate-version event history.
- Evidence registration and verifier-only, idempotent evidence verification.
- Idempotency keys bound to canonical request hashes.
- MCP tools backed by the same transactional service layer.
- PostgreSQL 16 GitHub Actions integration workflow.

## Database identity provisioning

The migration intentionally does not create application LOGIN users or bind external identities. A trusted provisioning process must create one PostgreSQL LOGIN per authenticated end-user, grant that login membership in exactly one of `pm_runtime` or `pm_verifier`, and insert the corresponding `pm.database_identities` mapping as `pm_migrator`/DBA.

Do not use one shared database login to impersonate arbitrary users. The actor is resolved from `session_user`, never from an MCP argument or client-controlled session variable.

The test harness provisions isolated test LOGIN roles and mappings after applying the migration.

## Local integration run

Requires PostgreSQL 16, Python 3.11+, and a superuser database URL for migration/test setup.

```bash
python -m pip install -e ".[test]"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/0001_migration.sql
pytest -vv
```

Set `PM_RUNTIME_DSN` and `PM_VERIFIER_DSN` to user-specific LOGIN connections when running the MCP server. The verifier DSN must map to a verifier identity. Do not configure a shared service identity for multi-user impersonation.

## Unresolved owner decisions

DEC-01 through DEC-05 are intentionally preserved as unresolved. This implementation does not decide them.

## Security and operational boundaries

- `pm_runtime` and `pm_verifier` are NOLOGIN capability roles.
- Identity mapping and idempotency rows are not directly readable/writable by application roles.
- Runtime and verifier logins are distinct and actor-bound.
- The verifier can call only the controlled evidence-verification operation.
- Event and snapshot history is immutable at the database layer.
- Project owner transfer is not implemented.
- External OIDC token verification and account provisioning are deployment responsibilities and are not claimed as implemented here.
