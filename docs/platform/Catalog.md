---
title: "Open data catalog (DCAT-AP)"
description: "DCAT-AP 3.0 catalog API and dataset manifest for ingestion metadata."
tags: [platform, catalog, dcat]
order: 20
---

# GeoTwin Open Data Catalog (DCAT-AP 3.0)

GeoTwin-ELBG publishes federated metadata for all ingestion pipelines through a **native REST API** with **DCAT-AP 3.0** JSON-LD export. Dataset definitions live in [`catalog/datasets.yaml`](../../catalog/datasets.yaml); the API reads this manifest at request time (no separate sync step).

## Quick start (local)

The catalog is served by the FastAPI backend — no extra Docker services.

```bash
make env install
make dev.backend                 # terminal 1
make dev.dashboard               # terminal 2 (optional browse UI)
```

**Catalog API:** http://localhost:8000/api/catalog/datasets  
**DCAT export:** http://localhost:8000/catalog.jsonld  
**Dashboard UI:** http://localhost:3000/catalog (Keycloak login required)

## Dataset manifest

Each entry in `catalog/datasets.yaml` includes:

| Field | Purpose |
| --- | --- |
| `upstream_source` | Original data provider (CAMS, EEA, OSM, …) |
| `license_id` / `license_uri` | SPDX or upstream license link |
| `pipeline_job_id` | Links to [`cron/schedules.py`](../../cron/schedules.py) for update frequency |
| `access_level` | `open`, `restricted`, or `confidential` |
| `distributions` | Garage prefixes, REST APIs, or Scorpio NGSI-LD endpoints |

Cron schedules are validated against `cron/schedules.py` at test time to prevent drift.

## API endpoints

| Route | Auth | Description |
| --- | --- | --- |
| `GET /api/catalog/datasets` | Public | List open datasets; query params: `q`, `theme`, `format`, `pilot_case`, `upstream_source` |
| `GET /api/catalog/datasets/{id}` | Public | Single open dataset with resolved distribution URLs |
| `GET /api/catalog/datasets/all` | JWT | All non-confidential datasets (authenticated) |
| `GET /catalog.jsonld` | Public | DCAT-AP 3.0 catalog document |
| `GET /catalog.rdf` | Public | Same as JSON-LD (`application/ld+json`) for harvester compatibility |
| `GET /api/catalog/datasets/{id}/sidecars` | Public | List Garage JSON sidecars with public URLs |
| `GET /api/catalog/datasets/{id}/provenance` | Public | W3C PROV-O JSON-LD lineage bundle ([Provenance.md](Provenance.md)) |
| `GET /api/open/ldes` | Public | LDES stream index ([LDES.md](LDES.md)) |
| `GET /api/open/ldes/sentinel` | Public | Sentinel STAC event stream |
| `GET /api/open/ldes/indicators` | Public | Sentinel indicator raster event stream |
| `GET /api/open/ngsi-ld/entities` | Public | NGSI-LD entity query (Scorpio proxy) |
| `GET /api/open/ngsi-ld/history` | Public | Observation history from TimescaleDB |
| `GET /api/open/layers` | Public | Environmental raster layer catalog |

## DCAT-AP mapping

[`catalog/dcat.py`](../../catalog/dcat.py) maps manifest entries to:

- REST API response objects (`DatasetItem`, `DistributionItem`)
- DCAT-AP JSON-LD documents (`to_dcat_dataset`, `to_dcat_catalog`) including compact `prov:*` links

PROV-O bundles: [`catalog/prov.py`](../../catalog/prov.py) / [Provenance.md](Provenance.md).

Accrual periodicity uses ISO 8601 intervals (`PT6H`, `P1D`, `P1W`, `P1M`) derived from cron expressions.

## Storage and API links

Distributions point to existing GeoTwin infrastructure — no duplicate file copies:

- **Garage** — public object URLs via `GARAGE_WEB_PUBLIC_ENDPOINT`
- **FastAPI** — `API_PUBLIC_URL` + `/api/layers`, `/api/ngsi-ld/...`
- **Scorpio** — NGSI-LD entity queries by type

## Authentication

- **Public read** — open datasets and DCAT exports are discoverable without login
- **Keycloak OIDC** — dashboard `/catalog` page and `GET /api/catalog/datasets/all`
- **Future restricted data** — `restricted` datasets visible only to authenticated users; `confidential` never exposed via public routes

## Adding a new dataset

1. Add a pipeline graph under `storage/pipelines/graphs/`
2. Register the cron schedule in `cron/schedules.py`
3. Add a manifest entry in `catalog/datasets.yaml` with source, license, and distributions
4. Restart the API (manifest is read on each request; no sync job)

## License tiers (project policy)

From [`docs/Description.md`](../Description.md):

- **Open** — CC BY 4.0 (Copernicus derivatives, public APIs)
- **Restricted** — consortium-only (ODRL policies + share grants via REST `/api/sharing/*`)
- **Confidential** — municipal operational data (not published in the catalog)

Only `access_level: open` datasets appear on public catalog endpoints.
