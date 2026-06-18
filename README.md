# GeoTwin-ELBG

Local Digital Twin platform for smart and sustainable communities.

## Local development

### Prerequisites

- Docker and Docker Compose
- GNU Make (optional, for convenience targets)

### Postgres

Copy the example env file and adjust values if needed:

```bash
cp .env.example .env
```

Start Postgres (ParadeDB with TimescaleDB, `pg_trgm`, and `postgres_fdw`):

```bash
make postgres-up
# or: docker compose up -d postgres
```

Connection defaults:

| Variable | Default |
| --- | --- |
| Host | `localhost` |
| Port | `5432` |
| User | `geotwin` |
| Password | `geotwin` |
| Database | `geotwin` |

Other useful targets:

```bash
make postgres-logs    # follow logs
make postgres-build   # rebuild image after Dockerfile changes
make postgres-reset   # stop and remove persisted data volume
make postgres-down    # stop containers
```

### Keycloak

Keycloak settings are read from `.env` (see `KEYCLOAK_*` in `.env.example`).

Run a local Keycloak dev instance:

```bash
make keycloak
```

Admin console: http://localhost:8080 (or the host/port from your `.env`)
