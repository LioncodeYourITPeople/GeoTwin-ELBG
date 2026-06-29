#!/usr/bin/env bash
# Install aggregated Python dependencies without compiling netCDF4 from source.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

python -m pip install --upgrade pip

# Preinstall wheel; PIP_ONLY_BINARY prevents pip backtracking to netCDF4 1.6.x (source-only).
python -m pip install --only-binary=:all: 'netCDF4>=1.7.1'
export PIP_ONLY_BINARY=netCDF4

MODULE_REQS=(
  auth/requirements.txt
  storage/db/requirements.txt
  storage/files/requirements.txt
  storage/broker/requirements.txt
  sources/requirements.txt
  rest/requirements.txt
  cron/requirements.txt
  catalog/requirements.txt
  ml/requirements.txt
  docs/service/requirements.txt
  storage/pipelines/requirements.txt
)

for req in "${MODULE_REQS[@]}"; do
  echo "[install-python-deps] ${req}"
  python -m pip install -r "${req}" || exit 1
done

if [[ "${INSTALL_DEV:-0}" == "1" && -f requirements-dev.txt ]]; then
  echo "[install-python-deps] requirements-dev.txt"
  python -m pip install -r requirements-dev.txt || exit 1
fi
