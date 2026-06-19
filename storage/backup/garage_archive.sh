#!/usr/bin/env bash
# Archive Garage data + meta Docker volumes to storage/backups/garage/
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "${ROOT_DIR}"

PROJECT="${COMPOSE_PROJECT_NAME:-geotwin-elbg}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="${ROOT_DIR}/storage/backups/garage"
OUT_FILE="${OUT_DIR}/garage-volumes-${STAMP}.tar.gz"

DATA_VOL="${PROJECT}_garage_data"
META_VOL="${PROJECT}_garage_meta"

mkdir -p "${OUT_DIR}"

for vol in "${DATA_VOL}" "${META_VOL}"; do
  if ! docker volume inspect "${vol}" >/dev/null 2>&1; then
    echo "Volume ${vol} not found. Is Garage running (make garage.up)?" >&2
    exit 1
  fi
done

echo "[backup] Archiving ${DATA_VOL} and ${META_VOL} → ${OUT_FILE}"

docker run --rm \
  -v "${DATA_VOL}:/data:ro" \
  -v "${META_VOL}:/meta:ro" \
  -v "${OUT_DIR}:/backup" \
  alpine:3.21 \
  tar czf "/backup/garage-volumes-${STAMP}.tar.gz" -C / data meta

ls -1t "${OUT_DIR}/garage-volumes-"*.tar.gz 2>/dev/null | tail -n +4 | while IFS= read -r old; do rm -f "${old}"; done

echo "[backup] Done. Size: $(du -h "${OUT_FILE}" | awk '{print $1}')"
