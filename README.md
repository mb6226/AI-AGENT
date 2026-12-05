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

## Integrated MCP Server

The same backend service is exposed through the official MCP Python SDK using
**Streamable HTTP** at `POST/GET/DELETE /mcp/`. The server is not a second
database or a separate product: MCP tools call `ProjectManagerService`, which
uses the existing PostgreSQL migration, RLS policies, immutable event history,
snapshots, and idempotency implementation.

### Start

Install the package and configure a dedicated database LOGIN for one
authenticated application actor:

```bash
python -m pip install -e ".[test]"
export PM_RUNTIME_DSN='postgresql://<actor_login>:<password>@<db-host>:5432/<database>'
export PM_VERIFIER_DSN='postgresql://<verifier_login>:<password>@<db-host>:5432/<database>'
export PM_MCP_BEARER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export PM_MCP_HOST=127.0.0.1
export PM_MCP_PORT=8000
python -m project_manager.mcp_server
```

The endpoint is `http://127.0.0.1:8000/mcp/` for local testing. In a hosted
deployment, terminate TLS at a trusted reverse proxy and expose only HTTPS.
Never commit the bearer token or database credentials. The process refuses
to start without a bearer token of at least 32 characters.

### Identity and multi-user boundary

This initial HTTP authentication adapter is a deployment-scoped bearer token
bound to the process's configured PostgreSQL LOGIN. That LOGIN is mapped by
`pm.database_identities` to exactly one application actor. It is intentionally
not a shared multi-user credential and MCP arguments cannot select or spoof
the database actor.

For a multi-user hosted service, integrate an OAuth/OIDC gateway/token
validator and route each verified subject to that subject's separately
provisioned database identity/connection. Do not simply pass a client-supplied
user ID or trust an unsigned header. The database remains the authority for
project membership and operation authorization.

### MCP tools

The endpoint currently exposes:
- `create_project`, `update_project`, `get_project_memory`, `get_project_overview`
- `create_objective`
- `create_session`, `recover_session`
- `create_task`, `start_task`, `complete_task`
- `create_decision`
- `register_evidence`, `verify_evidence`

The current schema has objectives but no dedicated milestones table or milestone
lifecycle. Milestones are therefore not advertised as a supported resource yet;
adding them requires a separate migration and event/authorization coverage.

Every operation delegates to the existing service and database authorization.
The verifier operation uses the separately configured verifier LOGIN.

### ChatGPT connection

A reachable HTTPS deployment and ChatGPT support for adding a custom remote
MCP connector are still required. This repository does not provision hosting,
DNS/TLS, OAuth registration, or ChatGPT account connector settings. The
current bearer-token adapter is suitable for controlled deployment and
protocol integration tests; before connecting a multi-user ChatGPT surface,
add the platform-compatible OAuth authorization flow and per-user identity
routing described above. A successful local MCP test does not mean ChatGPT is
already connected.

### MCP verification

The PostgreSQL 16 GitHub Actions workflow runs a real MCP SDK client against
the Streamable HTTP endpoint. It verifies authentication rejection, MCP
initialization, tool discovery, project creation, and reading the created
project and event back from PostgreSQL.
