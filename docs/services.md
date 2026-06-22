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
    CatalogSync[catalog sync CLI]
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
    CkanDB[(CKAN Postgres)]
    CkanRedis[CKAN Redis]
    CkanSolr[CKAN Solr]
    CKAN[CKAN]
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
  CatalogSync --> CKAN
  CKAN --> CkanDB
  CKAN --> CkanRedis
  CKAN --> CkanSolr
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
| Colima resources (Apple Silicon) | **8 GB RAM** recommended if running CKAN + Scorpio + Keycloak together |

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
| **ckan-db** | `geotwin-ckan-db` | internal | Postgres for CKAN metadata |
| **ckan-redis** | `geotwin-ckan-redis` | internal | CKAN job queue / cache |
| **ckan-solr** | `geotwin-ckan-solr` | internal | CKAN full-text search (required by CKAN) |
| **ckan** | `geotwin-ckan` | `http://localhost:5000` | Open data catalog (DCAT-AP metadata) |

### Host processes (not in Compose)

| Process | Default URL | Role | Start command |
| --- | --- | --- | --- |
| **REST API** | `http://localhost:8000` | FastAPI backend: auth, NGSI-LD proxy, files, layers, health | `make dev.backend` |
| **Dashboard** | `http://localhost:3000` | Next.js UI + BFF proxy to API | `make dev.dashboard` |
| **Ingestion scheduler** | — | Cron-driven Bonobo pipeline runner | `make cron.start` |
| **Catalog sync** | — | One-shot or scheduled push to CKAN | `make catalog.sync` |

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

### 3. Open data catalog (CKAN)

CKAN stack is **heavy** (Solr + amd64 emulation on Apple Silicon). Keycloak is needed for dashboard SSO but not for `catalog.sync` (API key).

```bash
make catalog.up        # ckan.up + keycloak.up
make ckan.wait         # first boot: 3–5 min
make ckan.setup        # org + CKAN_API_KEY in .env
make catalog.sync      # register datasets from catalog/datasets.yaml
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
make ckan.up && make ckan.wait && make ckan.setup && make catalog.sync
make dev.backend                 # terminal 1
make dev.dashboard               # terminal 2
make cron.start                  # optional
```

On memory-constrained machines, start stacks separately:

```bash
make ckan.up.solo      # stops Scorpio first, then CKAN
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
| `make ckan.up` | ckan-db, ckan-redis, ckan-solr, ckan |
| `make catalog.up` | ckan.up + keycloak.up |
| `make dev.backend` | FastAPI (host) |
| `make dev.dashboard` | Next.js (host) |
| `make cron.start` | Ingestion scheduler (host, background) |

Health / setup checks:

```bash
make db.check
make garage.check
make broker.check
make keycloak.wait
make ckan.wait
```

---

## Ports summary

| Port | Service |
| --- | --- |
| 3000 | Dashboard |
| 3900 | Garage S3 API |
| 3902 | Garage web (public objects) |
| 3903 | Garage admin |
| 5000 | CKAN |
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
| CKAN | `CKAN_BASE_URL`, `CKAN_API_KEY`, `CKAN_ORG` | Platform health, `make catalog.sync` |
| External APIs | `CAMS_*`, `EEA_*`, `CDSE_*`, `OPENEO_*`, `OSM_*`, `EUROSTAT_*` | Pipelines, source proxies |
| Pipelines | `PIPELINES_*`, `PIPELINES_CATALOG_SYNC` | Bonobo graphs, post-run CKAN sync |

After `make ckan.setup`, ensure `.env` contains a non-empty `CKAN_API_KEY`.

---

## Health endpoints

| Endpoint | Auth | Checks |
| --- | --- | --- |
| `GET http://localhost:8000/health` | Public | Postgres, Garage, Scorpio, upstream sources, CKAN, EDC |
| `GET http://localhost:8000/api/platform/status` | JWT | CKAN, EDC detail |
| `GET http://localhost:9090/ngsi-ld/v1/entities?limit=1` | Public | Scorpio (400 JSON = up) |
| `GET http://localhost:5000/api/3/action/status_show` | Public | CKAN |
| Dashboard health panel | Session | Aggregates API + infra |

---

## Apple Silicon notes

| Image | Platform | Note |
| --- | --- | --- |
| Scorpio | Often amd64 | First start can be slow under QEMU |
| CKAN + Solr | **amd64 only** | Set `platform: linux/amd64` in Compose; use `colima start --memory 8` |
| Postgres, Garage, Keycloak, Redis | arm64 or multi-arch | Usually native |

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
