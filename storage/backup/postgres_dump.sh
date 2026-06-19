#!/usr/bin/env bash
# Dump a Postgres service from docker compose to storage/backups/<label>/
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "${ROOT_DIR}"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

SERVICE="${1:-postgres}"
LABEL="${2:-geotwin}"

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
    echo "Unknown service: ${SERVICE} (use postgres or scorpio-db)" >&2
    exit 1
    ;;
esac

STAMP="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="${ROOT_DIR}/storage/backups/${LABEL}"
OUT_FILE="${OUT_DIR}/${LABEL}-${STAMP}.dump"

mkdir -p "${OUT_DIR}"

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER}"; then
  echo "Container ${CONTAINER} is not running. Start it first." >&2
  exit 1
fi

echo "[backup] Dumping ${DB} from ${CONTAINER} → ${OUT_FILE}"
docker exec -t "${CONTAINER}" pg_dump -U "${USER}" -Fc "${DB}" > "${OUT_FILE}"

# Retention: keep last 7 dumps per label (local dev default)
ls -1t "${OUT_DIR}/${LABEL}-"*.dump 2>/dev/null | tail -n +8 | while IFS= read -r old; do rm -f "${old}"; done

echo "[backup] Done. Size: $(du -h "${OUT_FILE}" | awk '{print $1}')"
