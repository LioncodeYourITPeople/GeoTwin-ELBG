# GeoTwin-ELBG

Local Digital Twin platform for smart and sustainable communities.

**Documentation index:** [docs/README.md](docs/README.md) — project description, platform guides, ML, and user manuals.

## Local development

### Prerequisites

- Docker and Docker Compose
- GNU Make (optional, for convenience targets)
- Python 3.11 or 3.12

`netCDF4` (CAMS ingestion) is installed from a prebuilt wheel when you run `source scripts/sourceme` or `make install`. If pip tries to compile it and fails with missing HDF5 headers, run:

```bash
pip install --only-binary=:all: 'netCDF4==1.7.2'
bash scripts/install-python-deps.sh
```

Or install system libraries: `brew install hdf5` (then set `HDF5_DIR=$(brew --prefix hdf5)`).

### Setup

**All-in-one Docker stack** (Postgres, Garage, Scorpio, Keycloak, API, dashboard, jobs worker, ingestion cron):

```bash
docker compose up -d --build
```

- GeoTwin API: http://localhost:8000/docs  
- Dashboard: http://localhost:3000  
- First boot runs migrations, Garage website ACL, and Keycloak client setup via the `bootstrap` service.

**Host dev stack** (auto-reload API/dashboard) — after cloning:

```bash
./setup up
# or: make setup
```

This creates `.env` / `dashboard/.env.local` if missing, starts Postgres + Garage + Scorpio, applies migrations, configures Garage and Keycloak, then runs the API, **jobs worker** (async scenario runs), and dashboard on the host. Use Ctrl+C (or `./setup down`) to stop.

```bash
./setup up -d    # background (logs under .setup-logs/)
./setup logs     # tail API + dashboard logs
./setup down     # stop API, dashboard, Keycloak, and infra
```

Manual steps (if you prefer not to use `./setup`):

```bash
make env
source scripts/sourceme   # or: make install.dev
make infra.up
make migrate
make garage.setup
make keycloak.up && make keycloak.wait && make keycloak.setup
make dashboard.install
make dev.backend      # http://localhost:8000/docs
make jobs.start       # background worker for async scenario runs (optional if not using ./setup)
make dev.dashboard    # http://localhost:3000
```

Add a module's dependencies in `<module>/requirements.txt`, then reference it from the root `requirements.txt` with `-r <module>/requirements.txt`.

Install without sourcing (e.g. CI):

```bash
INSTALL_DEV=1 bash scripts/install-python-deps.sh
# or: make install.dev
make test
```

API: http://localhost:8000 — infrastructure links at http://localhost:8000/ — OpenAPI at http://localhost:8000/docs

### Backup & disaster recovery

Policies and runbooks: [docs/platform/Backup-Retention-DR.md](docs/platform/Backup-Retention-DR.md).

```bash
make backup.all           # Postgres + Scorpio + Garage (local)
make restore.postgres FILE=.geotwin/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump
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

### EU LDT Data Modeller

Sidecar for municipality access to GeoTwin NGSI-LD data models (EU LDT Tool 9). Shared Postgres; separate Nestos and Sandanski UIs (`tool9` OIDC).

```bash
make data-modeller.up      # Nestos UI :5001, Sandanski UI :5002
make keycloak.setup        # tool9 in both realms (redirect URIs :5001 / :5002)
make data-modeller.seed    # import AirQualityObserved, WeatherObserved, POI presets
make data-modeller.logs
make data-modeller.down
```

`KEYCLOAK_URL` must be `http://localhost:8080` so issued tokens match the issuer Keycloak advertises. The dashboard `/data-modeller` page links to each UI when the sidecar is up. See [docs/platform/Data-Modeller.md](docs/platform/Data-Modeller.md).

Give Docker at least 4 GB of memory. Keycloak is killed on a 2 GB Docker limit once this sidecar is running next to Scorpio.

### EU LDT Participate

Decidim sidecar for consultations and votes. It has its own Postgres and Redis, and signs in through both the Nestos and Sandanski realms (`geotwin-participate`).

```bash
make participate.up       # UI http://localhost:5010
make participate.logs
make participate.down
```

Run `make keycloak.setup` once so both realms have the client. The dashboard link at `/participate` is shown only while Decidim answers. It is not part of `make infra.up`.

### EU LDT VuLens

Inference sidecar for the NEVULA vulnerability model. It has no sign-in and no database. A request trains the encoder on the records you send and returns clustered GeoJSON. The dashboard job builds those records from neighbourhood cells that already have downscaling covariates, Eurostat population shares, or a facility-distance flag, then saves the clusters for the layers map.

```bash
make vulens.up            # API http://localhost:5020
make vulens.logs
make vulens.down
```

The dashboard link at `/vulens` is shown only while `GET /v2/health/ready` answers. It is not part of `make infra.up`. The host port is 5020 so Keycloak can keep 8080. The image is linux/amd64 because the pinned Torch wheel has no arm64 build.

### Garage

S3-compatible object storage for local development.

| Endpoint | URL |
| --- | --- |
| S3 API | http://localhost:3900 |
| Web (public objects) | http://geotwin-media.web.garage.localhost:3902/ (virtual-host; not `localhost:3902`) |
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

### Pipelines (Bonobo ETL)

Python ETL graphs for external data ingestion (CAMS, EEA, OSM, Eurostat, Sentinel STAC, openEO indicators, reference geodata, Scorpio→PostGIS sync). Runs as CLI jobs — no separate ETL service.

```bash
make infra.up migrate
make pipelines.all              # every graph
make pipelines.cams-aq          # CAMS air quality
make pipelines.cams-weather     # CAMS weather (independent of AQ)
make pipelines.cams             # both graphs, sequentially
make pipelines.sentinel         # Sentinel STAC catalog metadata
make pipelines.sentinel-openeo  # openEO NDVI / NO₂ / aerosol / LST composites
make pipelines.reference-geodata  # OSM / EEA / INSPIRE vectors → PostGIS
make pipelines.scorpio-sync     # Scorpio entity locations → PostGIS (WFS)
make cron.start                 # background scheduler (see cron/README.md)
```

See `storage/pipelines/README.md` and `docs/ingestion/README.md`.

### Machine learning

Unified dataset build, LSTM forecasting, and Random Forest risk scoring:

```bash
make pipelines.all          # ingest data first
make ml.build-dataset       # .geotwin/data/processed/training
python -m ml train-lstm     # pollution forecaster
make ml.train               # Random Forest risk classifier
```

Guide: [docs/ml/README.md](docs/ml/README.md) — training, API, dashboard, and using model outputs.

### Keycloak

OAuth2 / OpenID Connect identity provider for local development.

| Variable | Default |
| --- | --- |
| Admin console | http://localhost:8080 |
| Admin user / password | `admin` / `admin` |

```bash
make keycloak.up
make keycloak.wait      # wait until http://localhost:8080 responds
make keycloak.reimport  # if nestos/sandanski realms are missing (recreates container + imports realms)
make keycloak.setup     # clients + roles + groups via Admin API (both realms)
make keycloak.roles     # roles/groups only (admin, municipal-employee, researcher)
make keycloak.logs
make keycloak.down
```

On first start, Keycloak imports the `nestos` and `sandanski` realms from `docker/keycloak/import/` (dashboard + API clients, realm roles). `make keycloak.setup` also creates groups (`admin`, `municipal-employees`, `researchers`) and maps them to roles in **both** realms. JWT `realm_access.roles` uses slugs: `admin`, `municipal-employee`, `researcher`. The issuing realm is the home pilot for municipal employees and researchers; admins see all pilots. Cross-pilot access is expanded only via ODRL grants.

Demo users (after `make keycloak.reimport`) — login with username/password only (realm is resolved automatically); pick a pilot when **creating** an account:

| User | Password | Role | Realm / pilot |
| --- | --- | --- | --- |
| `demo` | `demo1234` | `municipal-employee` | home pilot of the realm where the account lives |
| `researcher` | `researcher1234` | `researcher` | home pilot of that realm |
| `admin` | `admin1234` | `admin` | either realm (sees all pilots) |

If the container stays up but port 8080 never responds, check `make keycloak.logs` for `Killed` — that usually means the Docker VM ran out of memory. Stop Scorpio (`make scorpio.down`) or increase Colima/Docker memory, then run `make keycloak.up` again.

### REST API

FastAPI backend for GeoTwin services. Uses the shared `auth` module for Keycloak JWT validation and role-based access control.

| Role | Access |
| --- | --- |
| `researcher` | Read data (entities, history, sources, files, platform status) |
| `municipal-employee` | Researcher access + broker writes, ingestion source operations, flow tests |
| `admin` | Full access including pipeline runs, deletions, and destructive operations |

| Endpoint group | Auth | Description |
| --- | --- | --- |
| `GET /` | Public | Infrastructure landing page (links to dashboards, Keycloak, map API, Garage, Scorpio) |
| `GET /health` | Public | Fast health (infra + source config); add `?sources=1` for short-timeout upstream probes |
| `GET /catalog.jsonld` | Public | DCAT-AP 3.0 catalog export |
| `GET /api/me` | Bearer JWT + role | Current user profile + roles |
| `GET/POST/PATCH/DELETE /api/ngsi-ld/*` | Bearer JWT + role | Scorpio entities, subscriptions, historization, flow test |
| `GET /api/open/*` | Public | Open NGSI-LD proxy, observation history, map layer registry |
| `GET/PUT/DELETE /api/files/*` | Bearer JWT + role | Garage object storage |
| `GET/POST /api/pipelines/*` | Admin | Bonobo ingestion pipeline list/run |
| `GET/POST /api/ml/*` | Bearer JWT + role | ML datasets, training, inference, model registry |
| `GET/POST /api/scenarios/*` | Bearer JWT + role | What-if scenarios and sensitivity studies |
| `GET/POST /api/proposals/*` | Bearer JWT + role | Human-in-the-loop AI proposal review |
| `GET/POST /api/sources/*` | Bearer JWT + role | External data source proxies (CAMS, EEA, OSM, …) |
| `GET /api/platform/*` | Bearer JWT + role | Platform overview, analytics, municipal reports, dataspace status |
| `GET /api/catalog/*` | Public / JWT | Open data catalog (public list; authenticated full list) |
| `GET /api/map/*` | Bearer JWT + role | Map layer registry, GeoJSON vectors, raster PNG tiles |
| `GET /docs` | Public | OpenAPI UI |

```bash
make dev.backend
make keycloak.up   # required for protected routes
```

Protected routes expect `Authorization: Bearer <access_token>` from Keycloak. See `/docs` for the full route catalog.

