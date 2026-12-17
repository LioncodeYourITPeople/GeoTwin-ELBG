---
title: "Local services guide"
description: "Run the stack locally: components, ports, Makefile profiles, and health checks."
tags: [platform, docker, development]
order: 10
---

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
    JobsWorker[Jobs worker]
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
    CatalogAPI[DCAT-AP REST API]
  end

  subgraph geospatial [Map layers]
    MapAPI["/api/open/map"]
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
  Manifest --> CatalogAPI
  CatalogAPI --> API
  API --> MapAPI
  Dash --> MapAPI
  MapAPI --> PG
  MapAPI --> Garage
  Cron --> API
  JobsWorker --> PG
  Pipelines[Bonobo pipelines] --> Scorpio
  Pipelines --> PG
  Pipelines --> Garage
  Pipelines --> external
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
| Colima resources (Apple Silicon) | **4–6 GB RAM** recommended if running Scorpio + Keycloak together |

---

## Service inventory

### Docker services (`docker-compose.yml`)

| Service | Container | Default URL / port | Role |
| --- | --- | --- | --- |
| **postgres** | `geotwin-postgres` | `localhost:5432` | App database (TimescaleDB/ParadeDB): NGSI history, raster catalog, app data |
| **garage** | `geotwin-garage` | S3 `:3900`, web `:3902` (vhost), admin `:3903` | S3-compatible object storage (sidecars, COGs, uploads). Public objects are served at `http://{bucket}.web.garage.localhost:3902/` after `make garage.setup` — not at `http://localhost:3902/`. |
| **scorpio-db** | `geotwin-scorpio-db` | `localhost:5434` | PostGIS backing store for Scorpio |
| **scorpio** | `geotwin-scorpio` | `http://localhost:9090` | FIWARE NGSI-LD context broker |
| **keycloak** | `geotwin-keycloak` | `http://localhost:8080` | OAuth2/OIDC identity provider (`nestos` + `sandanski` realms) |

Optional Kafka overlay (`docker/scorpio/compose.kafka.yml`, started via `make scorpio.up.kafka`):

| Service | Container | Port | Role |
| --- | --- | --- | --- |
| **scorpio-kafka** | `geotwin-scorpio-kafka` | internal `:9092` | Kafka bus for scaling-ready Scorpio deployments |

### Host processes (not in Compose)

| Process | Default URL | Role | Start command |
| --- | --- | --- | --- |
| **REST API** | `http://localhost:8000` | FastAPI backend: auth, NGSI-LD proxy, files, layers, open-data catalog, analytics, health. Root `GET /` serves an infrastructure link page. | `make dev.backend` |
| **Dashboard** | `http://localhost:3000` | Next.js UI + BFF proxy to API | `make dev.dashboard` |

UI locales (cookie `NEXT_LOCALE`): **en**, **el**, **bg**. Help manuals: [user-manuals/en/](../user-manuals/en/), [user-manuals/el/](../user-manuals/el/), [user-manuals/bg/](../user-manuals/bg/) (dashboard `/help`).
| **Ingestion scheduler** | — | Cron-driven pipeline, ML, and municipal report jobs | `make cron.start` |
| **Jobs worker** | — | Procrastinate worker: executes async scenario runs deferred by the API | `make jobs.start` (background) or `make jobs.worker` (foreground) |

The **open data catalog** is served by the REST API (DCAT-AP 3.0 export from `catalog/datasets.yaml`). There is no separate catalog container or sync job — the manifest is read at request time.

### External data sources (hosted elsewhere)

Configured via `.env`; no local container. Used by ingestion pipelines and source health checks.

| Source | Purpose |
| --- | --- |
| Copernicus CAMS (ADS) | Air-quality forecasts |
| EEA | Reference monitoring stations |
| Copernicus Data Space (STAC + openEO) | Sentinel catalog & raster composites |
| OpenStreetMap (Overpass/Nominatim) | Road network summaries |
| Eurostat | Demographic context |

API keys and URLs: see [`.env.example`](../../.env.example) and [References.md](../References.md).

---

## Startup profiles

### 1. Minimal API development

Auth + database + broker + storage.

```bash
make env install
make infra.up          # postgres + garage + scorpio
make garage.setup      # public read on media bucket (once)
make migrate
make pipelines.reference-geodata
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

The catalog is part of the REST API — no extra Docker services. After profile 1:

```bash
make dev.backend                 # serves /api/catalog/* and /catalog.jsonld
make dev.dashboard               # optional browse UI at /catalog
```

Details: [Catalog.md](Catalog.md).

### 4. Ingestion only (pipelines)

Requires core infra + migrations. Does not require Keycloak unless pipelines call authenticated API routes.

```bash
make infra.up migrate
# Set CAMS_API_KEY, CDSE_*, etc. in .env
make pipelines.cams-aq           # air quality
make pipelines.cams-weather      # weather (independent)
make pipelines.cams              # both graphs
make pipelines.all               # all graphs
# or:
make cron.start                  # background scheduler (see cron/schedules.py)
```

Pipeline graphs: `cams_air_quality`, `cams_weather`, `eea_stations`, `sentinel_catalog`, `sentinel_openeo`, `osm_roads`, `eurostat_context`, `reference_geodata`, `scorpio_to_postgis`.

Individual Makefile targets: `pipelines.cams-aq`, `pipelines.cams-weather`, `pipelines.eea`, `pipelines.osm`, `pipelines.eurostat`, `pipelines.sentinel`, `pipelines.sentinel-openeo`, `pipelines.reference-geodata`, `pipelines.scorpio-sync`.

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

On memory-constrained machines, start Keycloak without Scorpio:

```bash
make keycloak.up.solo      # stops Scorpio first, then Keycloak
```

---

## Makefile quick reference

| Target | Services started |
| --- | --- |
| `make infra.up` | postgres, garage, scorpio-db, scorpio |
| `make infra.down` | Stops core infra |
| `make infra.logs` | Tail postgres, garage, scorpio logs |
| `make postgres.up` | postgres only |
| `make garage.up` | garage only |
| `make scorpio.up` | scorpio-db + scorpio |
| `make scorpio.up.kafka` | Scorpio with Kafka overlay |
| `make keycloak.up` | keycloak |
| `make keycloak.up.solo` | stop Scorpio, then start keycloak |
| `make dev.backend` | FastAPI (host) |
| `make dev.dashboard` | Next.js (host) |
| `make cron.start` | Ingestion scheduler (host, background) |
| `make cron.stop` | Stop background scheduler |
| `make cron.status` | Scheduler status (JSON) |
| `make cron.list` | Scheduled jobs table |
| `make cron.run-now JOB=cams` | Run one scheduled job immediately (`municipal-reports`, `ml-train`, …) |
| `make jobs.worker` | Procrastinate worker (foreground) |
| `make jobs.start` | Procrastinate worker (background, `.geotwin/jobs.pid`) |
| `make jobs.stop` | Stop background Procrastinate worker |
| `make jobs.status` | Worker status (JSON) |
| `make jobs.schema` | Apply Procrastinate schema to Postgres |

Health / setup checks:

```bash
make db.check
make garage.check
make broker.check
make keycloak.wait
make keycloak.setup
make keycloak.roles
```

Validation (E2E smoke / perf / dashboard critical path — see [Validation.md](Validation.md)):

```bash
make test                 # includes API smoke pytest
make smoke.stack          # against running API
make perf.endpoints
make validate.api         # smoke + perf
make validate.dashboard   # Playwright (mock auth by default)
```

Pipeline runs:

```bash
make pipelines.cams-aq
make pipelines.cams-weather
make pipelines.cams           # both CAMS graphs
make pipelines.all
make pipelines.eea
make pipelines.osm
make pipelines.eurostat
make pipelines.sentinel
make pipelines.sentinel-openeo
make pipelines.reference-geodata
make pipelines.scorpio-sync
```

---

## Ports summary

| Port | Service |
| --- | --- |
| 3000 | Dashboard |
| 3900 | Garage S3 API |
| 3902 | Garage web (public objects via `{bucket}.web.garage.localhost`) |
| 3903 | Garage admin |
| 5432 | App Postgres |
| 5434 | Scorpio PostGIS |
| 8000 | REST API (infra portal at `/`, catalog, analytics) |
| 8080 | Keycloak |
| 9090 | Scorpio NGSI-LD |

---

## Environment variables (by layer)

Copy [`.env.example`](../../.env.example) to `.env`. Critical groups:

| Group | Variables | Used by |
| --- | --- | --- |
| App DB | `POSTGRES_*`, `DATABASE_URL` | API, pipelines, Alembic |
| API | `BACKEND_PORT`, `CORS_ORIGINS`, `API_PUBLIC_URL`, `BACKEND_PUBLIC_URL` | FastAPI, catalog distribution URLs |
| Garage | `GARAGE_*` | API file routes, pipelines, catalog |
| Scorpio | `SCORPIO_URL`, `SCORPIO_*`, `NGSI_NOTIFICATION_CALLBACK_URL` | API, broker, pipelines |
| Keycloak | `KEYCLOAK_*`, `NEXT_PUBLIC_KEYCLOAK_*` | API JWT validation, dashboard |
| External APIs | `CAMS_*`, `EEA_*`, `CDSE_*`, `OPENEO_*`, `OSM_*`, `EUROSTAT_*` | Pipelines, source proxies |
| Pipelines | `PIPELINES_*` | Bonobo graphs |
| Platform | dataspace (`internal` or `edc`) | ODRL share grants (`/api/sharing/*`), optional EDC bridge — [EDC.md](EDC.md) |
| Cron | `GEOTWIN_CRON_*` | Ingestion scheduler daemon |

---

## Health endpoints

Set `TWIN_MANAGER_ENABLED=true` to mount twin-manager.v2 routes (`GET /api/twin`, `/api/tm/*`). Default is off; `GET /health` stays available either way (same probe logic as when Twin Manager is enabled).

| Endpoint | Auth | Checks |
| --- | --- | --- |
| `GET http://localhost:8000/` | Public | Infrastructure landing page (dashboard, Keycloak, map API, Garage, Scorpio links) |
| `GET http://localhost:8000/health` | Public | Fast liveness: Postgres, Garage, Scorpio, catalog, map layers, dataspace; source **config** only. Overall `status` is `ok` / `degraded` / `error` with a `checks` map (Twin Manager probe) |
| `GET http://localhost:8000/health?sources=1` | Public | Same plus short-timeout reachability probes for external data APIs |
| `GET http://localhost:8000/api/twin` | Public | Twin Manager self-description (`apiVersion: twin-manager.v2`) — id, pilots, capabilities, OIDC issuers; management under `/api/tm` |
| `GET http://localhost:8000/api/platform/status` | JWT | Dataspace mode and active grant count |
| `GET http://localhost:9090/ngsi-ld/v1/entities?type=AirQualityObserved&limit=1` | Public | Scorpio (200 JSON = up) |
| `GET http://localhost:8000/api/catalog/datasets` | Public | Open data catalog |
| `GET http://localhost:8000/catalog.jsonld` | Public | DCAT-AP 3.0 export |
| Dashboard health panel | Session | Aggregates API + Keycloak + map layers API |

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

If Keycloak stays up but port 8080 never responds, check `make keycloak.logs` for `Killed` — usually insufficient Docker VM memory. Stop Scorpio (`make scorpio.down`) or increase Colima memory, then retry.

---

## Backup

Local backup scripts (core data volumes):

```bash
make backup.all      # postgres + scorpio + garage archives
make restore.postgres FILE=.geotwin/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump
```

See [Backup-Retention-DR.md](Backup-Retention-DR.md).

---

## Municipal analytics & reports

Role-based analytics dashboards and scheduled CSV reports (no separate BI server). Data comes from PostGIS/TimescaleDB historization and live Scorpio aggregates.

### Roles & scope

| Role | Dashboard view | `pilotCase` |
| --- | --- | --- |
| `admin` | Platform-wide metrics and regional comparison | All pilots |
| `municipal-employee` | Single municipality dashboard | Required (`nestos` or `sandanski` via Keycloak user attribute) |
| `researcher` | Cross-border regional comparison | — |

### API & UI

| Surface | Path |
| --- | --- |
| Dashboard | `/analytics` (nav: **Analytics & reports**) |
| Analytics JSON | `GET /api/platform/analytics?days=` (`7`, `14`, `30` default, `90`) |
| CSV export | `GET /api/platform/analytics/export` (`municipal-employee`, `admin`; same `days` presets) |
| KPI evidence | `GET /api/platform/kpi-evidence` (admin); also shown on `/analytics` for admins |
| Report list | `GET /api/platform/reports` |
| Generate report | `POST /api/platform/reports/generate` |
| Scheduled reports | Cron job `municipal-reports` (Mondays 08:00 UTC) → `python -m reports generate-all` |

The dashboard time-window control drives both observation trends and pollutant KPI averages for the selected lookback.

Manual report generation:

```bash
python -m reports generate-all
```

Charts cover historized observations (including `WeatherObserved` from the CAMS pipeline), live entity counts, raster layers, and regional trends.

---

## Human oversight & proposal workflow

GeoTwin implements **human-in-the-loop governance** for all advisory AI outputs. The system proposes; municipal operators (`municipal-employee`, `admin`) decide.

### Workflow

| Status | Meaning |
| --- | --- |
| `pending_review` | Auto-created from an AI output |
| `under_review` | A reviewer has commented or been assigned |
| `approved` | Accepted as proposed |
| `adapted` | Accepted with operator modifications |
| `rejected` | Declined with documented rationale |

Valid transitions: `pending_review → under_review → {approved, adapted, rejected}`. Terminal states are immutable.

### AI sources

Proposals are created automatically from:

1. **Inference risk alerts** (`ml/inference/alerts.py`) — threshold breaches from LSTM forecasts and RF risk scores
2. **What-if scenario runs** (`ml/whatif/orchestrator.py`) — policy intervention impact estimates
3. **Sensitivity studies** (`ml/sensitivity/orchestrator.py`) — ranked prescriptive policy levers

Creation is **idempotent** per `(source_type, source_id)`.

### API & UI

| Surface | Path |
| --- | --- |
| REST API | `GET/POST /api/proposals`, `POST /api/proposals/{id}/decide`, `GET /api/notifications` |
| Dashboard | `/proposals`, `/proposals/{id}` |
| In-app notifications | Bell icon in dashboard chrome (role-targeted) |
| Email notifications | Optional: portable [`vendor/messaging/`](../../vendor/messaging/) + GeoTwin adapter [`emails/`](../../emails/). Mirrors in-app events via Procrastinate `tasks.email.send_email_delivery`; requires jobs worker (`make jobs.start`). Mailtrap SMTP defaults in `.env.example`. |

### Audit trail

Every lifecycle event (`created`, `comment_added`, `assigned`, `status_changed`, `adapted`) is appended to `proposal_audit_events` in the same database transaction. Events are read-only via `GET /api/proposals/{id}/audit`.

### EU AI Act (Limited Risk) transparency

Each proposal stores a `transparency` JSON block:

- `ai_system_role`: `advisory` (non-binding)
- `risk_classification`: `limited_risk`
- `regulation_refs`: links to `eu-ai-act` in the sources registry
- Model versions, confidence, and SHAP explainability metadata
- Bilingual disclaimer (EN/EL) shown in the review UI

Approved proposals record **proof of human authorization**; they do not auto-trigger external municipal systems in the pilot.

### Database migration

```bash
make migrate
```

Tables: `proposals`, `proposal_comments`, `proposal_audit_events`, `user_notifications`.

### Demo / test data

Seed three demo proposals (risk alert, what-if scenario, sensitivity study) without running ML pipelines:

```bash
make governance.seed-proposals           # idempotent — skips if demos already exist
make governance.seed-proposals FRESH=1   # always creates a new demo set
```

Or from the dashboard: **Governance → Proposals → Seed demo proposals** (operators only).

API: `POST /api/proposals/seed` with body `{ "fresh": false }`.

---

## Related documentation

| Topic | Document |
| --- | --- |
| Open data catalog | [Catalog.md](Catalog.md) |
| Ingestion pipelines | [storage/pipelines/README.md](../../storage/pipelines/README.md) |
| Ingestion architecture | [ingestion/README.md](../ingestion/README.md) |
| NiFi flow mapping (production) | [ingestion/nifi-flows.md](../ingestion/nifi-flows.md) |
| Cron schedules | [cron/README.md](../../cron/README.md) |
| NGSI-LD broker | [storage/broker/README.md](../../storage/broker/README.md) |
| Architecture (project) | [Description.md](../Description.md) |
| Validation (smoke / perf / E2E) | [Validation.md](Validation.md) |
