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
    \\echo 'Migration 0001_initial already recorded'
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
        \\echo 'Recorded previously completed transactional migration 0001_initial'
    \else
        \\i sql/0001_migration.sql
        INSERT INTO public.pm_schema_migrations(version)
        VALUES ('0001_initial') ON CONFLICT (version) DO NOTHING;
        \\echo 'Migration 0001_initial applied and recorded'
    \endif
\endif

SELECT pg_advisory_unlock(hashtextextended('ai-project-manager:0001_initial', 0));
PSQL
