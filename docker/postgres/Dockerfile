FROM paradedb/paradedb:latest-pg16

USER root

RUN apt-get update && \
    apt-get install -y --no-install-recommends gnupg curl ca-certificates && \
    curl -fsSL https://packagecloud.io/timescale/timescaledb/gpgkey | gpg --dearmor -o /etc/apt/trusted.gpg.d/timescaledb.gpg && \
    echo "deb https://packagecloud.io/timescale/timescaledb/debian/ bookworm main" > /etc/apt/sources.list.d/timescaledb.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends timescaledb-2-postgresql-16 postgresql-16-postgis-3 && \
    rm -rf /var/lib/apt/lists/* && \
    rm -f /etc/apt/sources.list.d/timescaledb.list && \
    apt-get clean && \
    sed -i "s/^shared_preload_libraries = '\(.*\)'/shared_preload_libraries = 'timescaledb,\1'/" \
        /usr/share/postgresql/postgresql.conf.sample

COPY init.sh /docker-entrypoint-initdb.d/20_init_geotwin.sh
RUN chmod +x /docker-entrypoint-initdb.d/20_init_geotwin.sh

USER postgres
