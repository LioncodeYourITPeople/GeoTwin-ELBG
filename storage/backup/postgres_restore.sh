#!/usr/bin/env bash
# Restore a custom-format pg_dump into the geotwin Postgres container.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to.dump> [postgres|scorpio-db]" >&2
  exit 1
fi

DUMP_FILE="$1"
SERVICE="${2:-postgres}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "${ROOT_DIR}"

if [[ ! -f "${DUMP_FILE}" ]]; then
  echo "Dump file not found: ${DUMP_FILE}" >&2
  exit 1
fi

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

case "${SERVICE}" in
  postgres)
    CONTAINER="${POSTGRES_CONTAINER:-geotwin-postgres}"
    USER="${POSTGRES_USER:-geotwin}"
    DB="${POSTGRES_DB:-geotwin}"
    ;;
  scorpio-db)
    CONTAINER="${SCORPIO_DB_CONTAINER:-geotwin-scorpio-db}"
    USER="${SCORPIO_DB_USER:-ngb}"
    DB="${SCORPIO_DB:-ngb}"
    ;;
  *)
    echo "Unknown service: ${SERVICE}" >&2
    exit 1
    ;;
esac

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER}"; then
  echo "Container ${CONTAINER} is not running." >&2
  exit 1
fi

echo "[restore] Dropping and recreating public schema in ${DB} on ${CONTAINER}"
docker exec -i "${CONTAINER}" psql -U "${USER}" -d "${DB}" -v ON_ERROR_STOP=1 <<'SQL'
DROP SCHEMA public CASCADE;
CREATE SCHEMA public;
GRANT ALL ON SCHEMA public TO public;
SQL

echo "[restore] Restoring from ${DUMP_FILE}"
docker exec -i "${CONTAINER}" pg_restore -U "${USER}" -d "${DB}" --no-owner --no-privileges \
  < "${DUMP_FILE}"

echo "[restore] Done."
