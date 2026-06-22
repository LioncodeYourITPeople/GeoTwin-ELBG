#!/bin/sh
set -eu

echo "[ckan] Running prerun..."
python3 /srv/app/prerun.py

echo "[ckan] Starting CKAN..."
exec ckan -c "${CKAN_INI:-/var/lib/ckan/ckan.ini}" run --host 0.0.0.0 --port 5000
