#!/bin/sh
set -eu

if [ -n "${DATABASE_URL_FILE:-}" ]; then
  DATABASE_URL="$(cat "$DATABASE_URL_FILE")"
fi
: "${DATABASE_URL:?DATABASE_URL or DATABASE_URL_FILE is required}"

DEST="${1:-backups/project-manager-$(date -u +%Y%m%dT%H%M%SZ).dump}"
mkdir -p "$(dirname "$DEST")"
umask 077
pg_dump --format=custom --no-owner --no-acl --file "$DEST" "$DATABASE_URL"
chmod 600 "$DEST"
echo "Backup written to $DEST"
