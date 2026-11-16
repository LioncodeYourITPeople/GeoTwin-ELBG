# TimescaleDB + PostGIS — same stack as CI (.github/workflows/test.yml).
# (Debian PostGIS packages on ParadeDB Postgres are ABI-incompatible.)
FROM ngosang/timescaledb-postgis:2.24.0-pg16-postgis3.6

USER root

COPY init.sh /docker-entrypoint-initdb.d/20_init_geotwin.sh
RUN chmod +x /docker-entrypoint-initdb.d/20_init_geotwin.sh

USER postgres