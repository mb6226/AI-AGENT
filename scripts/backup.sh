#!/bin/sh
set -eu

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
TMP="${DEST}.tmp.$$"
trap 'rm -f "$TMP"' EXIT HUP INT TERM
# Suppress pg_dump diagnostics because connection errors can contain details
# about the supplied connection string. Never replace a prior good backup with
# a partial archive.
if ! pg_dump --format=custom --no-owner --no-acl --file "$TMP" "$DATABASE_URL" 2>/dev/null; then
  echo "Backup failed: pg_dump returned a non-zero status; connection details were suppressed" >&2
  exit 1
fi
if [ ! -s "$TMP" ]; then
  echo "Backup failed: pg_dump produced an empty archive" >&2
  exit 1
fi
chmod 600 "$TMP"
mv -f "$TMP" "$DEST"
trap - EXIT HUP INT TERM
echo "Backup written to $DEST"
