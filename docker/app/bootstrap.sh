#!/bin/sh
set -eu

export PYTHONPATH="/app:/app/storage:/app/rest${PYTHONPATH:+:$PYTHONPATH}"

echo "[bootstrap] Applying Alembic migrations..."
(cd /app/storage/db && alembic upgrade head)

echo "[bootstrap] Applying Procrastinate schema..."
if ! python -m jobs schema; then
    echo "[bootstrap] Procrastinate schema skipped (may already exist)"
fi

if [ "${RUN_KEYCLOAK_SETUP:-true}" = "true" ]; then
    export KEYCLOAK_URL="${KEYCLOAK_URL:-http://keycloak:8080}"
    echo "[bootstrap] Configuring Keycloak realms (KEYCLOAK_URL=${KEYCLOAK_URL})..."
    sh /app/scripts/keycloak_setup || echo "[bootstrap] keycloak_setup skipped or failed (realms may already exist from import)"
fi

echo "[bootstrap] Done."