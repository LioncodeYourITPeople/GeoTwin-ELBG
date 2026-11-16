#!/usr/bin/env bash
# Ensure required Postgres extensions when the data volume predates init scripts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${ROOT}/.env" ]]; then
  # shellcheck disable=SC1090
  set -a && source "${ROOT}/.env" && set +a
fi

CONTAINER="${GEOTWIN_POSTGRES_CONTAINER:-geotwin-postgres}"
PGUSER="${POSTGRES_USER:-geotwin}"
PGDB="${POSTGRES_DB:-geotwin}"

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER}"; then
  echo "Postgres container '${CONTAINER}' is not running; skipping extension bootstrap."
  echo "Start it with: make postgres.up"
  exit 0
fi

echo "Ensuring Postgres extensions in ${CONTAINER} (database ${PGDB})..."
docker exec -i "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U "${PGUSER}" -d "${PGDB}" <<'EOSQL'
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS postgres_fdw;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;
EOSQL

docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U "${PGUSER}" -d "${PGDB}" \
  -c "ALTER DATABASE \"${PGDB}\" SET postgis.gdal_enabled_drivers TO 'ENABLE_ALL';"