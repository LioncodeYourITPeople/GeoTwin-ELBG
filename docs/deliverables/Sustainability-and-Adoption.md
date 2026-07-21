# Sustainability & adoption — technical contribution to PD5

**Project:** GeoTwin-ELBG — Local Digital Twin (LDT4SSC, 101226211)  
**Version:** 1.0  
**Audience:** Consortium partners, municipal IT staff, LDT4SSC asset reviewers  
**Repository:** [LioncodeYourITPeople/GeoTwin-ELBG](https://github.com/LioncodeYourITPeople/GeoTwin-ELBG)

---

## 1. Purpose and scope

This document is the **technical sustainability and adoption package** produced by the development repository. It describes what GeoTwin ships as reusable open-source assets, how the stack is operated and maintained in practice, and how another municipality can adopt the same components.

It is intended as **input to PD5** (Communication, Dissemination, Sustainability and Exploitation Report, M17). It does **not** replace consortium-level PD5 content owned by WP6 (stakeholder engagement history, cost–benefit analysis, business model, dissemination events). Those are coordinated by the Kavala Chamber of Commerce and other partners; this file covers the **technical evidence and handover material** that Lioncode contributes from the codebase.

| Topic | Where it is documented |
| --- | --- |
| Architecture & local services | [Services.md](../platform/Services.md), [Description.md](Description.md), [PD3 Pilot Scope & Architecture](PD3-Pilot-Scope-and-Architecture.md) |
| Governance / ODRL / IP (PD4) | [PD4 Governance Schema](PD4-Governance-Schema.md), [Data-Sharing.md](../platform/Data-Sharing.md) |
| Interoperability / MIMs Plus (PD2) | [PD2 Interoperability Self-Assessment](PD2-Interoperability-Self-Assessment.md), [compliance/pd2/](../compliance/pd2/) |
| API reference | OpenAPI at `GET /docs` when the REST API is running |
| User guides (non-technical) | [user-manuals/en/](../user-manuals/en/), [user-manuals/el/](../user-manuals/el/), and [user-manuals/bg/](../user-manuals/bg/) |
| Backup, retention, DR | [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md) |
| Data sharing & ODRL | [Data-Sharing.md](../platform/Data-Sharing.md) |
| Provenance (PROV-O) | [Provenance.md](../platform/Provenance.md) |
| LDES (Sentinel streams) | [LDES.md](../platform/LDES.md) |
| ML training & operations | [ml/README.md](../ml/README.md) |
| Ingestion | [ingestion/README.md](../ingestion/README.md), [storage/pipelines/README.md](../../storage/pipelines/README.md) |
| Smart Data Models | [smart-data-models/README.md](../smart-data-models/README.md) |

---

## 2. Design principles that support post-project sustainability

The implementation follows choices documented in [Description.md](Description.md) and reflected in the code:

1. **Open-source stack** — Docker Compose infrastructure, host-side Python/Node processes, and documented Makefile targets. No proprietary runtime lock-in for core services.
2. **EU open data first** — Primary indicators come from Copernicus CAMS, Sentinel (STAC/openEO), EEA, OSM, Eurostat, and INSPIRE reference layers. Physical IoT sensors are optional (`dataSource: iot` exists in the schema but the core path does not require new hardware).
3. **FIWARE interoperability** — NGSI-LD entities via Scorpio, Smart Data Model alignment, DCAT-AP 3.0 catalog export.
4. **Reproducible operations** — Cron schedules in `cron/schedules.py`, backup scripts in `storage/backup/`, CI in `.github/workflows/`.
5. **Human-in-the-loop AI** — Advisory outputs flow through the proposal workflow (`/api/proposals/*`); approved proposals do not auto-trigger external municipal systems.

---

## 3. Open-source asset inventory

The table below lists **concrete, repository-delivered assets** suitable for LDT4SSC Assets Repository / Toolbox Marketplace registration and post-project reuse. Paths are relative to the repository root unless noted.

### 3.1 NGSI-LD data models & validation

| Asset | Location | Notes |
| --- | --- | --- |
| **AirQualityObserved** (extended) | `docs/smart-data-models/AirQualityObserved.md`, `storage/broker/schemas/` | CAMS, forecasts, historized observations |
| **WeatherObserved** (extended) | `docs/smart-data-models/WeatherObserved.md` | Atmospheric covariates from CAMS pipeline |
| **PointOfInterest** (extended) | `docs/smart-data-models/PointOfInterest.md` | Vulnerability facilities, EEA stations, RF scores |
| GeoTwin extension vocabulary | `storage/broker/extensions.py` | `pilotCase`, `dataSource`, `vulnerabilityScore`, `isForecast`, … |
| NGSI-LD context composition | `storage/broker/context.py`, `storage/broker/contexts/` | Inline + optional remote FIWARE contexts |
| Validation rules | `docs/smart-data-models/validation-rules.md` | Pydantic schemas; `NGSI_STRICT_VALIDATION` env toggle |
| Entity URN convention | `docs/smart-data-models/README.md` | `urn:ngsi-ld:{type}:GeoTwin:local:{local_id}` |

Supported models are registered in `GEOTWIN_SUPPORTED_MODELS` in `storage/broker/context.py`. `WaterLevelObserved` is documented as deferred (Phase 2) in `docs/smart-data-models/README.md`.

### 3.2 ETL / ingestion pipelines (Bonobo)

| Graph ID | Makefile / cron target | Output |
| --- | --- | --- |
| `cams_demo` | `make pipelines.cams`, cron `cams` | `AirQualityObserved` + `WeatherObserved` → Scorpio, TimescaleDB, Garage |
| `eea_stations` | `make pipelines.eea`, cron `eea` | EEA reference stations → `PointOfInterest` |
| `osm_roads` | `make pipelines.osm`, cron `osm` | OSM road summary sidecars → Garage |
| `eurostat_context` | `make pipelines.eurostat`, cron `eurostat` | Eurostat demographic snapshot → Garage |
| `sentinel_catalog` | `make pipelines.sentinel`, cron `sentinel` | Sentinel STAC metadata → Garage |
| `sentinel_openeo` | `make pipelines.sentinel-openeo`, cron `sentinel-indicators` | NDVI / NO₂ / aerosol / LST COGs → Garage + PostGIS |
| `reference_geodata` | `make pipelines.reference-geodata`, cron `reference-geodata` | OSM / EEA / INSPIRE vectors → PostGIS (map API) |
| `scorpio_to_postgis` | `make pipelines.scorpio-sync`, cron `scorpio-sync` | Scorpio locations → PostGIS WFS layer |
| `vulnerable_facilities` | municipal GIS / OSM | Schools, hospitals, care homes with baseline `vulnerabilityScore` |
| `all` | `make pipelines.all` | Runs every graph sequentially |

Source: `storage/pipelines/README.md`, `cron/README.md`. Production NiFi mapping (reference only): `docs/ingestion/nifi-flows.md`.

### 3.3 Machine learning

| Asset | Package | Purpose | Default artifact paths |
| --- | --- | --- | --- |
| LSTM forecaster | `ml/prediction` | 48–72 h `pm25` / `no2` forecasts | `.geotwin/data/processed/models/lstm/` |
| Random Forest classifier | `ml/forest` | Health risk tiers + red zones | `.geotwin/data/processed/models/random_forest/` |
| Unified dataset builder | `ml/data` | Parquet train/val/test splits | `.geotwin/data/processed/training/` |
| What-if scenarios | `ml/whatif` | Policy intervention simulations | DB table `ml_scenario_runs` (migration `005`) |
| Sensitivity analysis | `ml/sensitivity` | Ranked policy levers | Linked to proposal workflow |
| Native MLOps registry | `ml/ops` | Experiments, versions, promotion gates | `.geotwin/ml/` (SQLite + filesystem) |

Registered model names: `lstm-forecast`, `random-forest-risk`. Stages: `none` → `staging` → `production`. See [ml/README.md](../ml/README.md).

AI transparency metadata attached to governance proposals (`ml/governance/proposals.py`):

- `ai_system_role`: `advisory`
- `risk_classification`: `limited_risk`
- `regulation_refs`: `eu-ai-act`
- Bilingual disclaimer (EN/EL) in the review UI

### 3.4 Infrastructure-as-Code & runtime

| Asset | Location | Role |
| --- | --- | --- |
| Docker Compose (core) | `docker-compose.yml` | Postgres, Garage, Scorpio + PostGIS, Keycloak |
| Scorpio Kafka overlay | `docker/scorpio/compose.kafka.yml` | Optional scaling profile (`make scorpio.up.kafka`) |
| Makefile orchestration | `Makefile` | `infra.up`, `migrate`, `pipelines.*`, `backup.*`, `dev.*`, `cron.*` |
| Ingestion scheduler | `cron/` | UTC cron daemon for pipelines, ML, municipal reports |
| Database migrations | `storage/db/alembic/versions/` | Revisions `001`–`007` (history, rasters, GeoServer, ML, proposals, sharing) |
| Keycloak realm import | `docker/keycloak/import/nestos-realm.json`, `sandanski-realm.json` | Baseline per-pilot realms, clients, roles |
| Keycloak setup scripts | `make keycloak.setup`, `make keycloak.reimport` | Groups, role mappings, demo users |
| Backup scripts | `storage/backup/` | `postgres_dump.sh`, `postgres_restore.sh`, `garage_archive.sh` |
| CI workflows | `.github/workflows/test.yml`, `frontend.yml` | Python tests (Postgres service) + dashboard lint/build |

**Docker services** (from `docs/platform/Services.md`): `postgres`, `garage`, `scorpio-db`, `scorpio`, `keycloak`.

**Host processes** (not in Compose): FastAPI REST (`make dev.backend`), Next.js dashboard (`make dev.dashboard`), cron daemon (`make cron.start`), docs site (`make dev.docs` → port 4000).

### 3.5 Open data catalog (DCAT-AP 3.0)

Manifest: `catalog/datasets.yaml`. Public export: `GET /catalog.jsonld`.

| Dataset ID | Access | Upstream source |
| --- | --- | --- |
| `geotwin-cams-air-quality` | open | Copernicus CAMS |
| `geotwin-eea-stations` | open | EEA |
| `geotwin-sentinel-stac` | open | Copernicus Data Space |
| `geotwin-sentinel-indicators` | open | openEO / CDSE |
| `geotwin-osm-roads` | open | OpenStreetMap |
| `geotwin-reference-geodata` | open | OSM / EEA / INSPIRE |
| `geotwin-eurostat-demographics` | open | Eurostat |
| `nestos-municipal-observations` | restricted | Municipal historization (Nestos) |
| `sandanski-municipal-observations` | restricted | Municipal historization (Sandanski) |

Map layer registry: `catalog/map_layers.yaml` (vectors, rasters, Scorpio-backed points).

### 3.6 Governance & cross-pilot data sharing

| Asset | Location |
| --- | --- |
| ODRL policy templates | `catalog/policies/cross-pilot-municipal.jsonld`, `consortium-research.jsonld`, `confidential-admin.jsonld` |
| Share workflow implementation | `sharing/` module, `rest/app/routers/sharing.py` |
| REST API | `/api/sharing/*` (request → approve/reject → grant → revoke) |
| Documentation | [Data-Sharing.md](../platform/Data-Sharing.md) |

Cross-pilot grants default to **90 days** (`P90D` in `cross-pilot-municipal.jsonld`). Enforcement is in-process (mode `internal` reported by `/health`); there is no separate EDC container in `docker-compose.yml`.

### 3.7 Dashboard & end-user documentation

| Asset | Location |
| --- | --- |
| Next.js dashboard | `dashboard/` — map, ML jobs, MLOps, scenarios, proposals, catalog, analytics |
| User manuals (EN/EL/BG) | `docs/user-manuals/en/`, `docs/user-manuals/el/`, `docs/user-manuals/bg/` — rendered at dashboard `/help` |
| Accessibility audit | `dashboard/docs/accessibility-audit.md` |
| Docs HTML site | `docs/service/` — auto-renders all `docs/**/*.md` at `make dev.docs` |

### 3.8 Municipal reporting

Weekly CSV reports per pilot municipality: `python -m reports generate-all` (cron job `municipal-reports`, Mondays 08:00 UTC). Reports are stored in Garage under `reports/{pilot}/` (see restricted dataset `storage_prefix` in `catalog/datasets.yaml`).

---

## 4. Replication guide for another municipality

This section describes **what the repository actually requires** to run GeoTwin for a new pilot area. It does not assume a separate production deployment playbook — production targets are outlined as goals in [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md) §11 but are not automated in this repository.

### 4.1 Prerequisites

From [README.md](../../README.md) and [Services.md](../platform/Services.md):

| Requirement | Version / note |
| --- | --- |
| Docker + Compose | Colima or Docker Desktop; **4–6 GB RAM** recommended if Scorpio + Keycloak run together |
| Python | 3.11 or 3.12 (`make install`) |
| Node.js | 20+ (dashboard) |
| GNU Make | Optional but used throughout |
| `.env` | `cp .env.example .env` or `make env` |

External API credentials (see `.env.example`): at minimum `CAMS_API_KEY` for CAMS ingestion; Sentinel/openEO jobs need Copernicus Data Space (`CDSE_*`) variables when not using mock mode.

### 4.2 Baseline deployment (documented profiles)

**Profile 1 — minimal API stack** (`docs/platform/Services.md`):

```bash
make env install
make infra.up
make garage.setup
make migrate
make pipelines.reference-geodata
make keycloak.up && make keycloak.wait
make dev.backend
```

**Profile 2 — full application** (add dashboard + optional scheduler):

```bash
make dev.dashboard          # second terminal
make cron.start             # optional: scheduled ingestion + ML + reports
```

**Profile 3 — ingestion only**:

```bash
make infra.up migrate
make pipelines.all          # or individual make pipelines.* targets
```

Verify health: `GET http://localhost:8000/health` (public).

### 4.3 Pilot-specific configuration

The current pilot implementation is **hard-coded for two regions** in `sources/pilot_regions.py`:

| `region_id` | Municipality | `pilot_case` | `country_code` | Bbox (W,S,E,N) |
| --- | --- | --- | --- | --- |
| `nestos` | Nestos | `nestos` | `GR` | 24.55, 41.05, 24.85, 41.25 |
| `sandanski` | Sandanski | `sandanski` | `BG` | 23.15, 41.50, 23.40, 41.65 |

Cross-border extent: `PILOT_BBOX` = 23.0, 41.0, 25.0, 41.7.

To add or replace a pilot municipality, a replicating team must update **at least**:

1. **`sources/pilot_regions.py`** — add/adjust `PilotRegion` entries and bbox.
2. **`storage/broker/extensions.py`** — extend `PilotCase` / `CountryCode` enums if new slugs or countries are needed.
3. **`catalog/datasets.yaml`** — `pilot_cases`, restricted dataset entries, `owner_pilot`, distributions.
4. **`catalog/map_layers.yaml`** — vector/raster layers per `pilot_region`.
5. **Keycloak** — per-pilot realms (`nestos`, `sandanski`); home pilot from token issuer (`auth/pilot_scope.py`); realm baselines in `docker/keycloak/import/`, setup via `make keycloak.setup`.
6. **Ingestion mocks** (optional for dry runs) — `PIPELINES_*_USE_MOCK` flags in `storage/pipelines/README.md`.

There is no single configuration file that defines a new pilot end-to-end; replication is a **code + manifest + identity** change set, then re-run migrations, pipelines, and ML dataset build.

### 4.4 Adding a new open dataset (existing pattern)

From [Catalog.md](../platform/Catalog.md):

1. Add a pipeline graph under `storage/pipelines/graphs/`.
2. Register the cron schedule in `cron/schedules.py`.
3. Add a manifest entry in `catalog/datasets.yaml` with source, license, and distributions.
4. Restart the API (manifest is read on each request).

### 4.5 Cross-municipality data exchange

For restricted municipal observations between pilots, use the REST dataspace documented in [Data-Sharing.md](../platform/Data-Sharing.md). Tests: `pytest tests/test_data_sharing.py -v`.

### 4.6 ML readiness for a new area

After ingestion history exists for the new bbox:

```bash
make pipelines.all
make ml.build-dataset
python -m ml train-lstm      # or make ml.train for Random Forest
```

Minimum data expectations are documented in [ml/README.md](../ml/README.md) (e.g. LSTM needs sufficient 6-hourly `AirQualityObserved` history per pilot). Scheduled retraining/inference is handled by cron jobs `ml-dataset`, `ml-train`, `ml-forecast`, `ml-score` (see `cron/README.md`).

---

## 5. Technical maintenance model

### 5.1 Scheduled operations (UTC)

All production-like refresh logic in the repository is driven by `cron/schedules.py` (see [cron/README.md](../../cron/README.md)):

| Category | Examples | Schedule |
| --- | --- | --- |
| Ingestion | CAMS every 6 h, EEA daily, Sentinel STAC every 12 h | See cron table |
| Reference geodata | OSM / EEA / INSPIRE vectors | Sundays 03:00 |
| ML | Dataset rebuild daily 06:00; RF retrain Mondays 06:30; LSTM inference daily 06:30 | See cron table |
| Municipal reports | `reports generate-all` | Mondays 08:00 |

Start/stop: `make cron.start`, `make cron.status`, `make cron.stop`. Logs: `.geotwin/cron.log`.

### 5.2 Backup & recovery

Implemented commands (local / pilot VM):

```bash
make backup.postgres    # → .geotwin/backups/postgres/
make backup.scorpio     # → .geotwin/backups/scorpio/
make backup.garage      # → .geotwin/backups/garage/
make backup.all
make restore.postgres FILE=.geotwin/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump
```

Policies, RPO/RTO targets, and production goals: [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md). Category A data: app Postgres, Scorpio PostGIS, Garage objects, Keycloak users (realm export in production).

### 5.3 Health monitoring

| Endpoint | Checks |
| --- | --- |
| `GET /health` | Postgres, Garage, Scorpio, catalog manifest, map layers, upstream sources, internal dataspace |
| `GET /api/platform/status` | Dataspace mode, active grant count (JWT) |
| Dashboard health panel | Aggregates API + Keycloak + map layers |

Upstream source availability is also checked via the sources registry (`sources/`); HTTP clients treat HTML maintenance pages as unavailable (`sources/client.py`).

### 5.4 Continuous integration

`.github/workflows/test.yml` runs on push/PR to `main`/`master`:

- Postgres 16 service (TimescaleDB + PostGIS image)
- `alembic upgrade head`
- `pytest tests/ -v` with `GEOTWIN_INTEGRATION=1`

`.github/workflows/frontend.yml` lints and builds the dashboard.

### 5.5 Runtime data not in Git

The following live under `.geotwin/` (gitignored) and must be backed up or regenerated:

| Path | Contents |
| --- | --- |
| `.geotwin/data/processed/training/` | ML parquet splits |
| `.geotwin/data/processed/models/` | Production LSTM / RF artifacts |
| `.geotwin/ml/` | MLOps registry |
| `.geotwin/backups/` | Local backup archives |
| `.geotwin/cron.log` | Scheduler logs |

Secrets (`.env`, Garage keys) must not be committed; see [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md) category D.

### 5.6 Access control maintenance

Keycloak realm roles used by the API (`README.md`):

| Role | Slug | Typical access |
| --- | --- | --- |
| Researcher | `researcher` | Read data, ML, scenarios |
| Municipal employee | `municipal-employee` | Researcher + broker writes, pilot-scoped analytics |
| Admin | `admin` | Pipelines, deletions, promotions, sharing decisions |

Municipal employees carry a `pilotCase` user attribute (`nestos` or `sandanski` in demo users).

---

## 6. External dependencies (operational cost drivers)

GeoTwin's core indicators do **not** depend on purchasing physical sensor networks. Operational dependencies are:

| Dependency | Used for | Cost model in pilot |
| --- | --- | --- |
| Copernicus CAMS (ADS) | Air quality + weather ingestion | Free registration; API key required |
| Copernicus Data Space | Sentinel STAC + openEO rasters | Account / quotas per CDSE terms |
| EEA, OSM, Eurostat, INSPIRE | Reference stations, roads, demographics, boundaries | Public APIs |
| Host infrastructure | Docker Compose stack on VM/cloud | Operator-managed (project docs reference IONOS for deployment context) |
| Optional Kafka overlay | Scorpio scaling profile | Self-hosted container |

Ingestion can run in mock mode for demos (`PIPELINES_*_USE_MOCK=true`) without calling external APIs.

---

## 7. PD5 technical contribution summary

The following bullets can be incorporated into the consortium PD5 report as **evidence from the GeoTwin-ELBG repository** (verified against this codebase at publication time):

1. **Reusable open-source LDT package** — Full stack in GitHub (`LioncodeYourITPeople/GeoTwin-ELBG`): NGSI-LD broker integration, Bonobo ETL graphs, FastAPI services, Next.js dashboard, DCAT-AP catalog, REST-based ODRL sharing, ML forecasting/classification, what-if scenarios, and human-in-the-loop governance.
2. **Documented Smart Data Models** — Three FIWARE-aligned models with GeoTwin extensions, validation schemas, and per-model guides under `docs/smart-data-models/`.
3. **Nine catalogued datasets** — Seven open (CAMS, EEA, Sentinel STAC, Sentinel indicators, OSM, reference geodata, Eurostat) and two restricted municipal observation sets with cross-pilot grant workflow.
4. **Operational continuity artifacts** — Makefile-driven IaC, Alembic migrations (7 revisions), cron scheduler (13 jobs), backup scripts, DR policy document, CI test workflow.
5. **Non-technical adoption support** — Bilingual user manuals integrated in the dashboard `/help` section.
6. **AI transparency for limited-risk advisory use** — Proposal workflow stores EU AI Act references, model versions, SHAP availability, and bilingual disclaimers; no autonomous municipal actuation.
7. **Replication path** — Documented local deployment profiles, pilot region configuration points, and catalog extension procedure; cross-border pilot bbox and Nestos/Sandanski configuration serve as a reference implementation.

**Out of scope for this repository** (expected in WP6 / PD5 consortium narrative): stakeholder workshop minutes, cost–benefit quantification, business model, dissemination event records, LDT4SSC marketplace submission status.

---

## 8. Related documentation index

| Document | Topic |
| --- | --- |
| [Services.md](../platform/Services.md) | Service inventory, startup profiles, ports, env groups |
| [Catalog.md](../platform/Catalog.md) | DCAT-AP catalog API |
| [Data-Sharing.md](../platform/Data-Sharing.md) | REST dataspace & ODRL grants |
| [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md) | Backup policy & DR targets |
| [ingestion/README.md](../ingestion/README.md) | Ingestion architecture |
| [ml/README.md](../ml/README.md) | ML training, API, MLOps |
| [ml/WhatIf.md](../ml/WhatIf.md) | Scenario explorer |
| [user-manuals/en/README.md](../user-manuals/en/README.md) | End-user guides |
| [Description.md](Description.md) | Project context & work plan |
| [PD3-Pilot-Scope-and-Architecture.md](PD3-Pilot-Scope-and-Architecture.md) | Formal M6 pilot scope, architecture, standards, OSS roadmap |
| [PD4-Governance-Schema.md](PD4-Governance-Schema.md) | M9 ODRL freeze, IP framework, post-pilot exploitation |
| [PD2-Interoperability-Self-Assessment.md](PD2-Interoperability-Self-Assessment.md) | MIMs Plus evidence pack for ISAQ M2/M15 |
| [References.md](../References.md) | External standards & APIs |

---

*Last updated: technical sustainability package v1.0 — Nestos & Sandanski pilot reference implementation.*
