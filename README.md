# GeoTwin-ELBG

Local Digital Twin platform for smart and sustainable communities.

## Local development

### Prerequisites

- Docker and Docker Compose
- GNU Make (optional, for convenience targets)
- Python 3 (for `make garage.setup`)

### Setup

Copy the example env file and adjust values if needed:

```bash
cp .env.example .env
# or: make env
```

Start infrastructure (Postgres + Garage):

```bash
make infra.up
```

Or start services individually:

```bash
make postgres.up
make garage.up
```

### Postgres

ParadeDB with TimescaleDB, `pg_trgm`, and `postgres_fdw`.

| Variable | Default |
| --- | --- |
| Host | `localhost` |
| Port | `5432` |
| User | `geotwin` |
| Password | `geotwin` |
| Database | `geotwin` |

Useful targets:

```bash
make postgres.logs    # follow logs
make postgres.build   # rebuild image after Dockerfile changes
make postgres.reset   # stop and remove persisted data volume
make postgres.down    # stop container
```

### Garage

S3-compatible object storage for local development.

| Endpoint | URL |
| --- | --- |
| S3 API | http://localhost:3900 |
| Web (public objects) | http://localhost:3902 |
| Admin API | http://localhost:3903 |

After starting Garage, enable public read on the media bucket:

```bash
make garage.setup
```

Then add to `/etc/hosts` for direct browser URLs:

```
127.0.0.1 geotwin-media.web.garage.localhost
```

See `GARAGE_*` variables in `.env.example` for bucket name, access keys, and ports.

### Keycloak

Keycloak settings are read from `.env` (see `KEYCLOAK_*` in `.env.example`).

Run a local Keycloak dev instance:

```bash
make keycloak
```

Admin console: http://localhost:8080 (or the host/port from your `.env`)
