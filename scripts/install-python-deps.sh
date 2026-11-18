#!/usr/bin/env bash
# Install aggregated Python dependencies without compiling netCDF4 from source.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

CONSTRAINTS="${ROOT}/requirements-constraints.txt"

# bonobo 0.6.x pins packaging~=19 (conflicts with matplotlib/SALib). Install it with --no-deps.
BONOBO_VERSION="0.6.4"
BONOBO_RUNTIME_DEPS=(
  'fs>=2.0,<3'
  'graphviz>=0.8,<0.9'
  'jinja2>=2.9,<3'
  'mondrian>=0.7,<1'
  'psutil>=5.4,<6'
  'python-slugify>=1.2.0,<2'
  'requests>=2.0,<3'
  'stevedore>=1.27,<2'
  'whistle>=1.0,<2'
)

MODULE_REQS=(
  auth/requirements.txt
  storage/db/requirements.txt
  storage/files/requirements.txt
  storage/broker/requirements.txt
  storage/map/requirements.txt
  sources/requirements.txt
  rest/requirements.txt
  vendor/cron/requirements.txt
  catalog/requirements.txt
  ml/requirements.txt
  vendor/jobs/requirements.txt
  vendor/messaging/requirements.txt
)

if command -v uv >/dev/null 2>&1; then
  echo "[install-python-deps] using uv"
  if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    INSTALL=(uv pip install)
  else
    INSTALL=(uv pip install --system)
  fi
else
  echo "[install-python-deps] using pip"
  INSTALL=(python -m pip install)
fi

echo "[install-python-deps] upgrade pip"
if command -v uv >/dev/null 2>&1; then
  if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    uv pip install --upgrade pip
  else
    uv pip install --system --upgrade pip
  fi
else
  python -m pip install --upgrade pip
fi

echo "[install-python-deps] netCDF4==1.7.2 (binary wheel)"
"${INSTALL[@]}" --only-binary netCDF4 -c "${CONSTRAINTS}" 'netCDF4==1.7.2'

REQ_ARGS=()
for req in "${MODULE_REQS[@]}"; do
  REQ_ARGS+=(-r "${req}")
done

echo "[install-python-deps] runtime modules (single resolve)"
"${INSTALL[@]}" --only-binary netCDF4 -c "${CONSTRAINTS}" "${REQ_ARGS[@]}"

echo "[install-python-deps] pipeline libs (setuptools, rasterio)"
"${INSTALL[@]}" --only-binary netCDF4 -c "${CONSTRAINTS}" 'setuptools>=68,<81' 'rasterio>=1.3'

echo "[install-python-deps] bonobo ${BONOBO_VERSION} (--no-deps; packaging pinned later)"
"${INSTALL[@]}" --only-binary netCDF4 -c "${CONSTRAINTS}" "bonobo==${BONOBO_VERSION}" --no-deps
"${INSTALL[@]}" -c "${CONSTRAINTS}" "${BONOBO_RUNTIME_DEPS[@]}"

if [[ "${INSTALL_DEV:-0}" == "1" && -f requirements-dev.txt ]]; then
  echo "[install-python-deps] requirements-dev.txt"
  "${INSTALL[@]}" -c "${CONSTRAINTS}" -r requirements-dev.txt
fi

# bonobo metadata pins packaging~=19; SALib/matplotlib need packaging>=20.
echo "[install-python-deps] packaging>=20.0 (resolve bonobo vs matplotlib)"
"${INSTALL[@]}" 'packaging>=20.0'

echo "[install-python-deps] verify netCDF4"
python -m pip show netCDF4 | grep -E '^(Name|Version):'
