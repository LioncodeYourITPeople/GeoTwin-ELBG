# GeoTwin-ELBG — Local services guide

This document lists every component you need to run the platform locally: what each service does, how it depends on others, default URLs, and the Makefile commands to start it.

## Overview

GeoTwin-ELBG combines **Docker Compose infrastructure** with **host-side Python/Node processes**. There is no single “start everything” target for the full stack; use the profiles below according to what you are working on.

```mermaid
flowchart TB
  subgraph host [Host processes]
    API[FastAPI REST :8000]
    Dash[Next.js dashboard :3000]
    Cron[Ingestion scheduler]
  end

  subgraph core [Core infrastructure]
    PG[(Postgres geotwin)]
    Garage[Garage S3]
    ScorpioDB[(Scorpio PostGIS)]
    Scorpio[Scorpio NGSI-LD]
  end

  subgraph auth [Authentication]
    KC[Keycloak]
  end

  subgraph catalog [Open data catalog]
    Manifest[catalog/datasets.yaml]
    CatalogAPI[Catalog API + DCAT export]
  end

  subgraph external [External APIs - not hosted]
    CAMS[Copernicus CAMS]
    EEA[EEA]
    OSM[OpenStreetMap]
    CDSE[Copernicus Data Space]
  end

  Dash --> KC
  Dash --> API
  API --> KC
  API --> PG
  API --> Garage
  API --> Scorpio
  Cron --> API
  Pipelines[Bonobo pipelines] --> Scorpio
  Pipelines --> PG
  Pipelines --> Garage
  Pipelines --> external
  API --> Manifest
  Manifest --> CatalogAPI
  Dash --> CatalogAPI
  Scorpio --> ScorpioDB
```

---

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Docker + Compose | Colima or Docker Desktop |
| Python 3.11 or 3.12 | `.venv` via `make install` |
| Node.js 20+ | Dashboard (`make dev.dashboard`) |
| `.env` | `cp .env.example .env` or `make env` |
| Colima resources (Apple Silicon) | **4 GB RAM** sufficient for Scorpio + Keycloak; no separate catalog stack |

---

## Service inventory

### Docker services (`docker-compose.yml`)

| Service | Container | Default URL / port | Role |
| --- | --- | --- | --- |
| **postgres** | `geotwin-postgres` | `localhost:5432` | App database (TimescaleDB/ParadeDB): NGSI history, raster catalog, app data |
| **garage** | `geotwin-garage` | S3 `:3900`, web `:3902`, admin `:3903` | S3-compatible object storage (sidecars, COGs, uploads) |
| **scorpio-db** | `geotwin-scorpio-db` | `localhost:5434` | PostGIS backing store for Scorpio |
| **scorpio** | `geotwin-scorpio` | `http://localhost:9090` | FIWARE NGSI-LD context broker |
| **keycloak** | `geotwin-keycloak` | `http://localhost:8080` | OAuth2/OIDC identity provider (`geotwin` realm) |

### Host processes (not in Compose)

| Process | Default URL | Role | Start command |
| --- | --- | --- | --- |
| **REST API** | `http://localhost:8000` | FastAPI backend: auth, NGSI-LD proxy, files, layers, health | `make dev.backend` |
| **Dashboard** | `http://localhost:3000` | Next.js UI + BFF proxy to API | `make dev.dashboard` |
| **Ingestion scheduler** | — | Cron-driven Bonobo pipeline runner | `make cron.start` |

### Catalog (built into REST API)

| Component | Default URL | Role | Start command |
| --- | --- | --- | --- |
| **Catalog API** | `http://localhost:8000/api/catalog/datasets` | DCAT-AP metadata from `catalog/datasets.yaml` | `make dev.backend` |
| **Catalog UI** | `http://localhost:3000/catalog` | Searchable browse page | `make dev.dashboard` |

### External data sources (hosted elsewhere)

Configured via `.env`; no local container. Used by ingestion pipelines and source health checks.

| Source | Purpose |
| --- | --- |
| Copernicus CAMS (ADS) | Air-quality forecasts |
| EEA | Reference monitoring stations |
| Copernicus Data Space (STAC + openEO) | Sentinel catalog & raster composites |
| OpenStreetMap (Overpass/Nominatim) | Road network summaries |
| Eurostat | Demographic context |

API keys and URLs: see [`.env.example`](../.env.example) and [docs/References.md](References.md).

### Planned / not in this repository

| Component | Status |
| --- | --- |
| Eclipse Dataspace Connector (EDC) | Health check stub only (`EDC_*` in `.env`) |
| Production Helm / K8s | Documented in `docs/Description.md`, not in repo |
| MinIO | Not used locally; Garage is the S3 backend |

---

## Startup profiles

### 1. Minimal API development

Auth + database + broker + storage.

```bash
make env install
make infra.up          # postgres + garage + scorpio
make garage.setup      # public read on media bucket (once)
make migrate
make keycloak.up && make keycloak.wait
make dev.backend
```

Optional: `make dev.dashboard` (needs Keycloak).

### 2. Full application stack

Everything in profile 1 plus the dashboard and optional ingestion.

```bash
# After profile 1 is up:
make dev.dashboard     # terminal 2
make cron.start        # optional: scheduled pipelines
```

### 3. Open data catalog

Served by the REST API and dashboard — no extra Docker stack.

```bash
make dev.backend                 # catalog API + DCAT export
make dev.dashboard               # /catalog browse UI (needs Keycloak)
```

Details: [docs/catalog/README.md](catalog/README.md).

### 4. Ingestion only (pipelines)

Requires core infra + migrations. Does not require Keycloak unless pipelines call authenticated API routes.

```bash
make infra.up migrate
# Set CAMS_API_KEY, CDSE_*, etc. in .env
make pipelines.cams              # single graph
make pipelines.all               # all graphs
# or:
make cron.start                  # background scheduler (see cron/schedules.py)
```

Pipeline graphs: `cams_demo`, `eea_stations`, `sentinel_catalog`, `sentinel_openeo`, `osm_roads`, `eurostat_context`.

### 5. Everything (workstation / demo)

Suggested order:

```bash
make env install migrate
make infra.up
make garage.setup
make keycloak.up && make keycloak.wait && make keycloak.setup
make dev.backend                 # terminal 1
make dev.dashboard               # terminal 2
make cron.start                  # optional
```

On memory-constrained machines, start stacks separately:

```bash
make keycloak.up.solo  # stops Scorpio first, then Keycloak
```

---

## Makefile quick reference

| Target | Services started |
| --- | --- |
| `make infra.up` | postgres, garage, scorpio-db, scorpio |
| `make infra.down` | Stops core infra |
| `make postgres.up` | postgres only |
| `make garage.up` | garage only |
| `make scorpio.up` | scorpio-db + scorpio |
| `make scorpio.up.kafka` | Scorpio with Kafka overlay |
| `make keycloak.up` | keycloak |
| `make dev.backend` | FastAPI (host) |
| `make dev.dashboard` | Next.js (host) |
| `make cron.start` | Ingestion scheduler (host, background) |

Health / setup checks:

```bash
make db.check
make garage.check
make broker.check
make keycloak.wait
```

---

## Ports summary

| Port | Service |
| --- | --- |
| 3000 | Dashboard |
| 3900 | Garage S3 API |
| 3902 | Garage web (public objects) |
| 3903 | Garage admin |
| 5432 | App Postgres |
| 5434 | Scorpio PostGIS |
| 8000 | REST API |
| 8080 | Keycloak |
| 9090 | Scorpio NGSI-LD |

---

## Environment variables (by layer)

Copy [`.env.example`](../.env.example) to `.env`. Critical groups:

| Group | Variables | Used by |
| --- | --- | --- |
| App DB | `POSTGRES_*`, `DATABASE_URL` | API, pipelines, Alembic |
| API | `BACKEND_PORT`, `CORS_ORIGINS`, `API_PUBLIC_URL` | FastAPI, catalog distribution URLs |
| Garage | `GARAGE_*` | API file routes, pipelines, catalog |
| Scorpio | `SCORPIO_URL`, `SCORPIO_*`, `NGSI_NOTIFICATION_CALLBACK_URL` | API, broker, pipelines |
| Keycloak | `KEYCLOAK_*`, `NEXT_PUBLIC_KEYCLOAK_*` | API JWT validation, dashboard |
| Catalog | `API_PUBLIC_URL`, `GARAGE_WEB_*`, `SCORPIO_URL` | Distribution URLs in catalog API |
| External APIs | `CAMS_*`, `EEA_*`, `CDSE_*`, `OPENEO_*`, `OSM_*`, `EUROSTAT_*` | Pipelines, source proxies |
| Pipelines | `PIPELINES_*` | Bonobo graphs |

---

## Health endpoints

| Endpoint | Auth | Checks |
| --- | --- | --- |
| `GET http://localhost:8000/health` | Public | Postgres, Garage, Scorpio, catalog manifest, upstream sources, EDC |
| `GET http://localhost:8000/api/platform/status` | JWT | EDC detail |
| `GET http://localhost:8000/catalog.jsonld` | Public | DCAT-AP 3.0 catalog export |
| `GET http://localhost:9090/ngsi-ld/v1/entities?limit=1` | Public | Scorpio (400 JSON = up) |
| Dashboard health panel | Session | Aggregates API + infra |

---

## Apple Silicon notes

| Image | Platform | Note |
| --- | --- | --- |
| Scorpio | Often amd64 | First start can be slow under QEMU |
| Postgres, Garage, Keycloak | arm64 or multi-arch | Usually native |

Garage public URLs need a hosts entry (once):

```
127.0.0.1 geotwin-media.web.garage.localhost
```

---

## Backup

Local backup scripts (core data volumes):

```bash
make backup.all      # postgres + scorpio + garage archives
```

See [docs/Backup-Retention-DR.md](Backup-Retention-DR.md).

---

## Related documentation

| Topic | Document |
| --- | --- |
| Open data catalog | [docs/catalog/README.md](catalog/README.md) |
| Ingestion pipelines | [storage/pipelines/README.md](../storage/pipelines/README.md) |
| Cron schedules | [cron/README.md](../cron/README.md) |
| NGSI-LD broker | [storage/broker/README.md](../storage/broker/README.md) |
| Architecture (project) | [docs/Description.md](Description.md) |
