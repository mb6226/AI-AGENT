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


## Production container and persistent storage

A production-oriented Dockerfile and Compose stack are provided:

- PostgreSQL 16 data persists in the `postgres_data` named volume.
- The application runs as non-root with a read-only root filesystem and dropped Linux capabilities.
- Database migration `0001_initial` is applied once and recorded in `public.pm_schema_migrations`.
- Secrets are supplied as Docker secret files; no credentials belong in Git.
- `GET /health/live` reports process liveness and `GET /health/ready` checks PostgreSQL reachability.
- Uvicorn performs graceful shutdown; tool errors are logged and unexpected internal errors are sanitized.
- The service uses bounded per-operation PostgreSQL connections; it does not yet use a connection pool.

See [Production operations](docs/production-operations.md) and copy `.env.production.example` to an untracked `.env`. Provision the actor-bound runtime and verifier PostgreSQL LOGINs before starting the service. Compose stores data in a local named volume; it is not HA or off-site backup.

## Cross-conversation project recovery

The `get_project_recovery(project_id)` MCP tool returns the project identity and description, every current objective/task/decision/evidence/session projection, the complete immutable event history (including before/after state and event-chain metadata), the latest session snapshot, snapshot integrity checks, blocked tasks, and heuristic next actions. The continuation summary is generated from PostgreSQL records on each call. A session snapshot is only a checkpoint; it does not replace the event history.

The current schema does not model project-level status or a first-class risk register. Recovery marks both limitations explicitly; blocked tasks are exposed as blockers. Milestones are also not yet a first-class resource.

## ChatGPT Remote MCP authentication status

The Streamable HTTP transport and MCP SDK protocol are implemented and tested. The legacy static bearer adapter remains a single-database-identity test/deployment mechanism and must not be used as a shared multi-user credential. Auth0 OAuth resource-server mode is implemented below.

This branch now implements the MCP OAuth resource-server side with Auth0 as the external authorization server: RFC 9728 Protected Resource Metadata, OAuth bearer challenges, per-tool `securitySchemes`, and RS256 access-token validation (JWKS signature, issuer, audience, expiry, subject, and scope). The MCP server does not issue tokens. The first deployment is intentionally single-subject because each process uses one actor-bound PostgreSQL LOGIN; multi-user per-subject connection routing is not yet implemented. Auth0 tenant/API/application creation, CIMD/DCR settings, callback allowlisting, HTTPS hosting, and database identity provisioning remain deployment steps.

Official references:
- [Connect custom MCP servers to ChatGPT](https://developers.openai.com/api/docs/guides/custom-mcp-server)
- [OpenAI MCP authentication requirements](https://developers.openai.com/plugins/build/auth)
- [OpenAI MCP server implementation guide](https://developers.openai.com/plugins/build/mcp-server)

A public stable HTTPS host, domain/TLS, configured OAuth/OIDC provider, and an authorized ChatGPT workspace/account are still required before real ChatGPT connectivity can be tested.


## Auth0 OAuth resource-server integration

The MCP server can run in either of two mutually exclusive modes:

- **Auth0 OAuth mode** when all of the OAuth variables below are configured.
- **Legacy static bearer mode** for existing controlled deployments and integration tests when none of them are configured.

Partial OAuth configuration is a startup error; it never falls back to the static bearer token.

Install the updated dependencies and configure:

```bash
PM_OIDC_ISSUER=https://YOUR_TENANT_REGION.auth0.com/
PM_MCP_RESOURCE_URL=https://YOUR_PUBLIC_HOST/mcp
PM_OIDC_ALLOWED_SUBJECT='auth0|YOUR_AUTH0_SUBJECT'
PM_OIDC_ALLOWED_CLIENT_ID='YOUR_AUTH0_APPLICATION_CLIENT_ID'
# Optional when Auth0 publishes JWKS at its standard location:
# PM_OIDC_JWKS_URL=https://YOUR_TENANT_REGION.auth0.com/.well-known/jwks.json
```

In Auth0, create a custom API whose **Identifier exactly equals**
`PM_MCP_RESOURCE_URL`, enable the `project_manager:access` permission, and
configure the ChatGPT OAuth application to request that API audience and
scope. Use Authorization Code with PKCE. The API must issue RS256 JWT access
tokens. Do not send an ID token to the MCP endpoint.

The verifier checks the JWT signature against the issuer's JWKS, exact issuer,
audience, expiry/not-before validity, subject allowlist, exact configured
OAuth client ID, and required scope. The MCP SDK publishes Protected Resource Metadata and
returns OAuth bearer challenges. Every MCP tool advertises an OAuth
`securitySchemes` requirement. Health probes remain available without OAuth.

**Important identity boundary:** this first OAuth deployment intentionally
accepts exactly one Auth0 subject because the current process has one
actor-bound `PM_RUNTIME_DSN` and `PM_VERIFIER_DSN`. The PostgreSQL LOGIN used
by those DSNs must already be mapped in `pm.database_identities` to the
`pm.app_users` row whose `oidc_issuer` and `oidc_subject` match the Auth0
issuer and subject. The verifier refuses every other Auth0 subject. Do not
remove the subject allowlist or share this database login across users.
Multi-user operation requires a separate per-subject database-identity
resolver/provisioning design and is not claimed by this change.

No Auth0 tenant, application, API, credentials, domain, DNS, TLS endpoint, or
VPS configuration is created by this code change. Keep client secrets and
database credentials in the deployment secret store; never commit them.
