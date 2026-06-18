# GeoTwin-ELBG

Local Digital Twin platform for smart and sustainable communities.

## Local development

### Prerequisites

- Docker and Docker Compose
- GNU Make (optional, for convenience targets)
- Python 3.11 or 3.12

### Setup

Copy the example env file and adjust values if needed:

```bash
cp .env.example .env
# or: make env
```

Activate the Python environment (creates `.venv`, installs deps, loads `.env`):

```bash
source scripts/sourceme
# or: make sourceme   # prints the command above
```

Add a module's dependencies in `<module>/requirements.txt`, then reference it from the root `requirements.txt` with `-r <module>/requirements.txt`.

Install without sourcing (e.g. CI):

```bash
make install      # runtime dependencies
make install.dev  # includes pytest
make test
```

Start infrastructure (Postgres + Garage + Scorpio):

```bash
make infra.up
```

Start the REST API (after `source scripts/sourceme` or `make install`):

```bash
make dev.backend
```

API: http://localhost:8000 — docs at http://localhost:8000/docs

Or start services individually:

```bash
make postgres.up
make garage.up
make scorpio.up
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

### Scorpio (NGSI-LD context broker)

FIWARE-compatible context broker for NGSI-LD entities. Uses a dedicated PostGIS database (separate from the main `geotwin` Postgres).

| Variable | Default |
| --- | --- |
| NGSI-LD API | http://localhost:9090 |
| PostGIS host | `localhost` |
| PostGIS port | `5434` |
| PostGIS user / password / db | `ngb` / `ngb` / `ngb` |

Useful targets:

```bash
make scorpio.up          # local dev (no Kafka, lighter)
make scorpio.up.kafka    # full stack with Kafka
make scorpio.logs        # follow broker logs
make scorpio.down        # stop broker stack
```

Quick health check (a `400` JSON response means the broker is up):

```bash
curl -s -H 'Accept: application/ld+json' \
  'http://localhost:9090/ngsi-ld/v1/entities?type=Test'
```

On Apple Silicon, the Scorpio image runs under x86 emulation and the first startup can take a few minutes.

### Keycloak

OAuth2 / OpenID Connect identity provider for local development.

| Variable | Default |
| --- | --- |
| Admin console | http://localhost:8080 |
| Admin user / password | `admin` / `admin` |

```bash
make keycloak.up
make keycloak.logs
make keycloak.down
```

### Superset

Dashboards and analytics UI. Uses its own Postgres and Redis services.

| Variable | Default |
| --- | --- |
| UI | http://localhost:8088 |
| Admin user / password | `admin` / `admin` |
| Metadata DB port (host) | `5435` |

```bash
make superset.up      # first run runs superset-init (migrations + examples)
make superset.logs
make superset.down
```

On first start, wait for `geotwin-superset-init` to complete before the UI is ready. Set `SUPERSET_LOAD_EXAMPLES=yes` in `.env` to load sample dashboards (requires more memory).

### REST API

FastAPI backend for GeoTwin services. Uses the shared `auth` module for Keycloak JWT validation.

| Endpoint | Auth | Description |
| --- | --- | --- |
| `GET /health` | Public | Health check |
| `GET /api/me` | Bearer JWT | Current user profile + roles |
| `GET /docs` | Public | OpenAPI UI |

```bash
make dev.backend
make keycloak.up   # required for protected routes
```

Protected routes expect `Authorization: Bearer <access_token>` from Keycloak.

