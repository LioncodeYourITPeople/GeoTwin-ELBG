#!/usr/bin/env bash
# Refresh vendored FIWARE @context snapshots from smart-data-models GitHub.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONTEXTS_DIR="${ROOT_DIR}/storage/broker/contexts"

mkdir -p "${CONTEXTS_DIR}"

ENV_URL="https://raw.githubusercontent.com/smart-data-models/dataModel.Environment/master/context.jsonld"
POI_URL="https://raw.githubusercontent.com/smart-data-models/dataModel.PointOfInterest/master/context.jsonld"

echo "[fetch_fiware_contexts] Downloading Environment context..."
curl -fsSL "${ENV_URL}" -o "${CONTEXTS_DIR}/environment-remote.jsonld"

echo "[fetch_fiware_contexts] Downloading PointOfInterest context..."
curl -fsSL "${POI_URL}" -o "${CONTEXTS_DIR}/point-of-interest-remote.jsonld"

echo "[fetch_fiware_contexts] Done. Review diffs and update trimmed context files if needed."
