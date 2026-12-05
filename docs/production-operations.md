# Production operations

## Current deployment boundary

The Compose stack provides a persistent PostgreSQL 16 volume, a non-root application
container, health/readiness probes, a one-shot migration container, and Docker
secret-file inputs. The privileged migration DSN is mounted only into the migration
container; the long-running MCP application never receives that credential.
It is a single-application-identity deployment adapter, not a multi-user ChatGPT
OAuth deployment. The existing MCP bearer token is bound to the PostgreSQL LOGIN
configured in the runtime DSN. Do not share that credential among end users.

Before exposing the service publicly, put it behind a trusted HTTPS reverse proxy,
restrict direct database network access, and configure an OAuth 2.1/OIDC provider
that can issue user-bound tokens for this MCP resource. The current server does not
implement an OAuth authorization server, token endpoint, PKCE flow, CIMD/DCR,
JWKS validation, or per-token subject routing. Do not advertise OAuth until those
components are supplied and validated. ChatGPT must not be configured with a
static shared bearer token as a substitute for user authentication.

## Configuration and secrets

Copy `.env.production.example` to an untracked `.env` file and create the secret
files it references outside the repository. The files must contain, respectively:
PostgreSQL superuser password; a high-entropy MCP bearer token (at least 32
characters); runtime PostgreSQL DSN; verifier PostgreSQL DSN; and migration
PostgreSQL DSN. The runtime and verifier DSNs must map to provisioned database
identities for the intended actor. The migration DSN must have the superuser
privileges required by `sql/0001_migration.sql`.

The migration script holds a PostgreSQL session advisory lock across migration
and ledger recording, then records `0001_initial` only after the SQL transaction
succeeds. If the migration transaction committed but the ledger write was
interrupted, a subsequent run checks the required schema objects and safely
records the completed migration instead of replaying the DDL. An incomplete
schema fails closed rather than being silently accepted. CI runs the migration
twice and verifies exactly one ledger entry. Take a backup before schema upgrades.
Add future migrations as separately versioned, reviewed files; do not edit an
already-applied migration.

Make the MCP token and database DSN secret files readable by container UID 10001
(the app/migration user) while keeping them inaccessible to other host users.
The PostgreSQL password file is read by the database image entrypoint. Start with
`docker compose up --build -d`; Compose waits for the migration container to exit
successfully before starting the application. Inspect `docker compose ps`,
`docker compose logs migrate`, and `docker compose logs app`. Liveness is `GET /health/live`; readiness is
`GET /health/ready` and verifies the configured runtime database is reachable.
These two health endpoints intentionally do not require MCP authentication and
must not expose project data.

## Database provisioning

The database schema requires trusted provisioning of one PostgreSQL LOGIN mapped
to one `pm.app_users` row through `pm.database_identities`. Runtime and verifier
LOGINs must remain separate capabilities for the same actor. This repository's
current identity model does not automatically provision users from OAuth claims.
Provision identities through a separately reviewed DBA-controlled process before
starting the app. Never accept an actor ID from an MCP tool argument or unsigned
HTTP header.

## Backups and recovery

Run `DATABASE_URL_FILE=/run/secrets/migration_database_url sh scripts/backup.sh`
from a container that has PostgreSQL client tools and access to the database.
The backup is a PostgreSQL custom-format dump; store it encrypted off-host and
apply an access-controlled retention policy. The script sets restrictive file
permissions but does not encrypt, upload, or rotate backups.

To restore into a fresh, isolated PostgreSQL 16 database, use:
`pg_restore --clean --if-exists --no-owner --no-acl --dbname="$RESTORE_DATABASE_URL" backup.dump`.
Validate the restored database with the integration test suite before directing
application traffic to it. Do not restore over production without an approved
maintenance window and a verified pre-restore backup.

## Operational limitations

- The application currently opens a new psycopg connection per service operation;
  no shared in-process connection pool is configured. Keep initial concurrency
  conservative and add a measured pool before scaling replicas.
- Docker Compose persists PostgreSQL data in a named volume but is not a
  high-availability database, off-site backup system, or disaster-recovery plan.
- Project-level status and a first-class risk register are not modeled in the
  current schema. Recovery explicitly marks those fields as unsupported.
- Milestones do not have a dedicated table/lifecycle.
- The current service has no owner-transfer or automated OIDC-to-database identity
  provisioning workflow.
