#!/bin/sh
set -eu

if [ -n "${DATABASE_URL_FILE:-}" ]; then
  DATABASE_URL="$(cat "$DATABASE_URL_FILE")"
fi
: "${DATABASE_URL:?DATABASE_URL or DATABASE_URL_FILE is required}"

# Hold one session-level advisory lock across the migration, including the
# ledger write. The migration SQL is itself transactional.
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'PSQL'
SELECT pg_advisory_lock(hashtextextended('ai-project-manager:0001_initial', 0));

CREATE TABLE IF NOT EXISTS public.pm_schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

SELECT EXISTS (
    SELECT 1 FROM public.pm_schema_migrations WHERE version='0001_initial'
) AS already_applied \gset

\if :already_applied
    \echo 'Migration 0001_initial already recorded'
\else
    SELECT (
        to_regclass('pm.app_users') IS NOT NULL
        AND to_regclass('pm.database_identities') IS NOT NULL
        AND to_regclass('pm.projects') IS NOT NULL
        AND to_regclass('pm.project_members') IS NOT NULL
        AND to_regclass('pm.memory_snapshots') IS NOT NULL
        AND to_regclass('pm.sessions') IS NOT NULL
        AND to_regclass('pm.objectives') IS NOT NULL
        AND to_regclass('pm.decisions') IS NOT NULL
        AND to_regclass('pm.tasks') IS NOT NULL
        AND to_regclass('pm.evidence') IS NOT NULL
        AND to_regclass('pm.memory_events') IS NOT NULL
        AND to_regclass('pm.idempotency_requests') IS NOT NULL
        AND to_regprocedure('pm.authenticated_actor()') IS NOT NULL
        AND to_regprocedure('pm.advance_project_watermark()') IS NOT NULL
    ) AS schema_ready \gset

    \if :schema_ready
        INSERT INTO public.pm_schema_migrations(version)
        VALUES ('0001_initial') ON CONFLICT (version) DO NOTHING;
        \echo 'Recorded previously completed transactional migration 0001_initial'
    \else
        \i sql/0001_migration.sql
        INSERT INTO public.pm_schema_migrations(version)
        VALUES ('0001_initial') ON CONFLICT (version) DO NOTHING;
        \echo 'Migration 0001_initial applied and recorded'
    \endif
\endif

SELECT pg_advisory_unlock(hashtextextended('ai-project-manager:0001_initial', 0));
PSQL

# M1 is forward-only. Before applying it, create a durable custom-format
# backup. The migration itself is transactional; rollback after commit is a
# restore into a clean database, not destructive reverse DDL.
M1_APPLIED="$(psql "$DATABASE_URL" -Atqc "SELECT EXISTS (SELECT 1 FROM public.pm_schema_migrations WHERE version='0002_tenant_foundation')")"
if [ "$M1_APPLIED" != "t" ]; then
  : "${PM_M1_BACKUP_PATH:?PM_M1_BACKUP_PATH is required before applying M1}"
  BACKUP_DIR="$(dirname "$PM_M1_BACKUP_PATH")"
  mkdir -p "$BACKUP_DIR"
  umask 077
  BACKUP_TMP="${PM_M1_BACKUP_PATH}.tmp.$$"
  trap 'rm -f "$BACKUP_TMP"' EXIT HUP INT TERM
  if ! pg_dump --format=custom --file "$BACKUP_TMP" "$DATABASE_URL" 2>/dev/null; then
    echo "M1 pre-migration backup failed; migration was not applied" >&2
    exit 1
  fi
  test -s "$BACKUP_TMP"
  chmod 600 "$BACKUP_TMP"
  mv -f "$BACKUP_TMP" "$PM_M1_BACKUP_PATH"
  trap - EXIT HUP INT TERM

  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'PSQL_M1'
SELECT pg_advisory_lock(hashtextextended('ai-project-manager:0002_tenant_foundation', 0));
SELECT EXISTS (
  SELECT 1 FROM public.pm_schema_migrations WHERE version='0002_tenant_foundation'
) AS m1_already_applied \\gset
\\if :m1_already_applied
  \\echo 'Migration 0002_tenant_foundation already recorded'
\\else
  \\i sql/0002_tenant_foundation.sql
  \\echo 'Migration 0002_tenant_foundation applied and recorded'
\\endif
SELECT pg_advisory_unlock(hashtextextended('ai-project-manager:0002_tenant_foundation', 0));
PSQL_M1
else
  echo "Migration 0002_tenant_foundation already recorded"
fi
