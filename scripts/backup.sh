#!/bin/sh
set -eu

# Read a secret file without allowing shell diagnostics to echo its contents.
if [ -n "${DATABASE_URL_FILE:-}" ]; then
  if [ ! -r "$DATABASE_URL_FILE" ]; then
    echo "Backup configuration error: DATABASE_URL_FILE is not readable" >&2
    exit 2
  fi
  if ! DATABASE_URL="$(cat "$DATABASE_URL_FILE" 2>/dev/null)"; then
    echo "Backup configuration error: could not read DATABASE_URL_FILE" >&2
    exit 2
  fi
fi
if [ -z "${DATABASE_URL:-}" ]; then
  echo "Backup configuration error: DATABASE_URL or DATABASE_URL_FILE is required" >&2
  exit 2
fi

DEST="${1:-backups/project-manager-$(date -u +%Y%m%dT%H%M%SZ).dump}"
if ! mkdir -p "$(dirname "$DEST")"; then
  echo "Backup error: destination directory could not be created" >&2
  exit 2
fi
umask 077
# Suppress pg_dump diagnostics because connection errors can contain details
# about the supplied connection string. A failed partial archive is removed.
if ! pg_dump --format=custom --no-owner --no-acl --file "$DEST" "$DATABASE_URL" 2>/dev/null; then
  rm -f "$DEST"
  echo "Backup failed: pg_dump returned a non-zero status; connection details were suppressed" >&2
  exit 1
fi
if [ ! -s "$DEST" ]; then
  rm -f "$DEST"
  echo "Backup failed: pg_dump produced an empty archive" >&2
  exit 1
fi
chmod 600 "$DEST"
echo "Backup written to $DEST"
