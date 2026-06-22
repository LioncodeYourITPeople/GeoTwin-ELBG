#!/bin/bash
set -Eeuo pipefail

export PGUSER="$POSTGRES_USER"

for DB in template1 "$POSTGRES_DB"; do
  echo "Loading additional extensions into $DB"
  psql -d "$DB" <<-'EOSQL'
    CREATE EXTENSION IF NOT EXISTS timescaledb;
    CREATE EXTENSION IF NOT EXISTS pg_trgm;
    CREATE EXTENSION IF NOT EXISTS postgres_fdw;
    CREATE EXTENSION IF NOT EXISTS postgis;
    CREATE EXTENSION IF NOT EXISTS postgis_raster;
EOSQL
  psql -d "$DB" -c "ALTER DATABASE \"${DB}\" SET postgis.gdal_enabled_drivers TO 'ENABLE_ALL';"
done
