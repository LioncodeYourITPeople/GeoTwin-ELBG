#!/usr/bin/env bash
# Restore Garage data + meta Docker volumes from a garage_archive tar.gz.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to.tar.gz>" >&2
  exit 1
fi

ARCHIVE="$1"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT_DIR}"

if [[ ! -f "${ARCHIVE}" ]]; then
  echo "Archive not found: ${ARCHIVE}" >&2
  exit 1
fi

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PROJECT="${COMPOSE_PROJECT_NAME:-geotwin-elbg}"
DATA_VOL="${PROJECT}_garage_data"
META_VOL="${PROJECT}_garage_meta"
GARAGE_CONTAINER="${GARAGE_CONTAINER:-geotwin-garage}"

for vol in "${DATA_VOL}" "${META_VOL}"; do
  if ! docker volume inspect "${vol}" >/dev/null 2>&1; then
    echo "Volume ${vol} not found. Run make garage.up first." >&2
    exit 1
  fi
done

if docker ps --format '{{.Names}}' | grep -qx "${GARAGE_CONTAINER}"; then
  echo "[restore] Stopping ${GARAGE_CONTAINER} before volume restore"
  docker stop "${GARAGE_CONTAINER}" >/dev/null || true
fi

ARCHIVE_ABS="$(cd "$(dirname "${ARCHIVE}")" && pwd)/$(basename "${ARCHIVE}")"
ARCHIVE_DIR="$(dirname "${ARCHIVE_ABS}")"
ARCHIVE_NAME="$(basename "${ARCHIVE_ABS}")"

echo "[restore] Wiping and restoring ${DATA_VOL} and ${META_VOL} from ${ARCHIVE_ABS}"

docker run --rm \
  -v "${DATA_VOL}:/data" \
  -v "${META_VOL}:/meta" \
  -v "${ARCHIVE_DIR}:/backup:ro" \
  alpine:3.21 \
  sh -eu -c '
    rm -rf /data/* /data/.[!.]* /data/..?* 2>/dev/null || true
    rm -rf /meta/* /meta/.[!.]* /meta/..?* 2>/dev/null || true
    tar xzf "/backup/'"${ARCHIVE_NAME}"'" -C /
  '

echo "[restore] Done. Start Garage with: make garage.up"