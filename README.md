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

### Backup & disaster recovery

Policies and runbooks: [docs/Backup-Retention-DR.md](docs/Backup-Retention-DR.md).

```bash
make backup.all           # Postgres + Scorpio + Garage (local)
make restore.postgres FILE=storage/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump
```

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
make garage.check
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
make broker.check        # verify NGSI-LD API from Python (storage/broker)
```

Python integration lives in `storage/broker/` (`import broker`). See `storage/broker/README.md`.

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
make keycloak.wait      # wait until http://localhost:8080 responds
make keycloak.reimport  # if geotwin realm is missing (recreates container + imports realm)
make keycloak.setup     # clients + roles + groups via Admin API
make keycloak.roles     # roles/groups only (admin, municipal-employee, researcher)
make keycloak.logs
make keycloak.down
```

On first start, Keycloak imports the `geotwin` realm from `docker/keycloak/import/geotwin-realm.json` (dashboard + API clients, realm roles). `make keycloak.setup` also creates groups (`admin`, `municipal-employees`, `researchers`) and maps them to roles. JWT `realm_access.roles` uses slugs: `admin`, `municipal-employee`, `researcher`.

If the container stays up but port 8080 never responds, check `make keycloak.logs` for `Killed` — that usually means the Docker VM ran out of memory. Stop other heavy stacks (`make superset.down`, Scorpio) or increase Colima/Docker memory, then run `make keycloak.up` again.

### Superset (optional)

Not started by default — Superset lives behind the `superset` Compose profile and is memory-heavy. Use it only when you need the analytics UI.

| Variable | Default |
| --- | --- |
| UI | http://localhost:8088 |
| Admin user / password | `admin` / `admin` |
| Metadata DB port (host) | `5435` |

```bash
make superset.up      # explicit opt-in; first run runs superset-init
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

