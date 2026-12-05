#!/bin/sh
set -eu

if [ -n "${DATABASE_URL_FILE:-}" ]; then
  DATABASE_URL="$(cat "$DATABASE_URL_FILE")"
fi
: "${DATABASE_URL:?DATABASE_URL or DATABASE_URL_FILE is required}"

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -c \
  "CREATE TABLE IF NOT EXISTS public.pm_schema_migrations (
     version text PRIMARY KEY,
     applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
   )"

if psql "$DATABASE_URL" -Atqc \
  "SELECT EXISTS (SELECT 1 FROM public.pm_schema_migrations WHERE version='0001_initial')" \
  | grep -qx t; then
  echo "Migration 0001_initial already applied"
  exit 0
fi

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/0001_migration.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -c \
  "INSERT INTO public.pm_schema_migrations(version) VALUES ('0001_initial')"
echo "Migration 0001_initial applied"
