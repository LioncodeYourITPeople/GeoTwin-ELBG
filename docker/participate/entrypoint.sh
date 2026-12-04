#!/usr/bin/env bash
# Boot Decidim only after Postgres is up, then make sure the organization
# answers on http://localhost:5010 (Decidim matches the hostname, not the port).
set -euo pipefail

APPDIR="$(cat /etc/participate-appdir)"
cd "${APPDIR}"

export RAILS_ENV="${RAILS_ENV:-production}"
export DECIDIM_HOST="${DECIDIM_HOST:-localhost}"
export DECIDIM_FORCE_SSL="${DECIDIM_FORCE_SSL:-false}"

echo "[participate] Waiting for Postgres at ${DATABASE_HOST:-participate-postgres}:${DATABASE_PORT:-5432}"
for _ in $(seq 1 60); do
  if (echo >/dev/tcp/"${DATABASE_HOST:-participate-postgres}"/"${DATABASE_PORT:-5432}") >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "[participate] Preparing the database"
# `rails db:prepare` loads every Decidim rake task and deadlocks under qemu.
bundle exec ruby -e 'STDOUT.sync = true; require "./config/environment"; ActiveRecord::Tasks::DatabaseTasks.prepare_all'

echo "[participate] Ensuring the GeoTwin organization"
bundle exec rails runner /opt/participate/ensure_organization.rb

echo "[participate] Listening on 0.0.0.0:${PORT:-3000}"
exec bundle exec rails server -b 0.0.0.0 -p "${PORT:-3000}"
