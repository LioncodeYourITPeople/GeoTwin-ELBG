# GeoTwin Open Data Catalog (CKAN + DCAT-AP)

GeoTwin-ELBG publishes federated metadata for all ingestion pipelines through **CKAN 2.10** with **DCAT-AP** RDF export. Dataset definitions live in [`catalog/datasets.yaml`](../../catalog/datasets.yaml); synchronization is handled by [`catalog/sync.py`](../../catalog/sync.py).

## Quick start (local)

On **Apple Silicon**, CKAN runs as `linux/amd64` (QEMU emulation) because official `ckan/ckan-base` images have no arm64 build.

**Minimum Colima/Docker resources for the full CKAN stack** (CKAN + Postgres + Redis + Solr):

```bash
colima stop
colima start --cpu 4 --memory 8 --disk 60
```

First boot can take **3–5 minutes** on Apple Silicon while Solr initializes under emulation.

Catalog admin login (local): user `ckan_admin`, password from `CKAN_SYSADMIN_PASSWORD` in `.env` (default `ckan_admin`). Keycloak client `geotwin-ckan` is provisioned for future SSO integration.

```bash
make catalog.up      # CKAN + Keycloak
make ckan.wait
make ckan.setup      # writes CKAN_API_KEY to .env
make catalog.sync    # register all datasets
```

CKAN UI: http://localhost:5000  
DCAT catalog: http://localhost:5000/catalog.rdf

## Dataset manifest

Each entry in `catalog/datasets.yaml` includes:

| Field | Purpose |
| --- | --- |
| `upstream_source` | Original data provider (CAMS, EEA, OSM, …) |
| `license_id` / `license_uri` | SPDX or upstream license link |
| `pipeline_job_id` | Links to [`cron/schedules.py`](../../cron/schedules.py) for update frequency |
| `access_level` | `open`, `restricted`, or `confidential` |
| `distributions` | Garage prefixes, REST APIs, or Scorpio NGSI-LD endpoints |

Cron schedules are validated against `cron/schedules.py` at sync time to prevent drift.

## DCAT-AP mapping

[`catalog/dcat.py`](../../catalog/dcat.py) maps manifest entries to:

- CKAN `package_create` payloads (title, license, extras)
- CKAN URL resources for each distribution
- DCAT-AP JSON-LD documents (`to_dcat_dataset`)

Accrual periodicity uses ISO 8601 intervals (`PT6H`, `P1D`, `P1W`, `P1M`) derived from cron expressions.

## Storage and API links

Distributions point to existing GeoTwin infrastructure — no duplicate file copies:

- **Garage** — public object URLs via `GARAGE_WEB_PUBLIC_ENDPOINT`
- **FastAPI** — `API_PUBLIC_URL` + `/api/layers`, `/api/ngsi-ld/...`
- **Scorpio** — NGSI-LD entity queries by type

## Authentication

- **Public read** — open datasets are discoverable without login
- **Keycloak OIDC** — client `geotwin-ckan` for catalog editors/admins
- **API sync** — `CKAN_API_KEY` from `make ckan.setup` for automated upserts

Role mapping (realm → CKAN):

| Keycloak role | CKAN capability |
| --- | --- |
| `admin` | sysadmin |
| `municipal-employee` | editor |
| `researcher` | member |

## Pipeline integration

Set `PIPELINES_CATALOG_SYNC=true` in `.env` to trigger a non-blocking CKAN upsert after each Bonobo graph completes. A daily cron job (`catalog-sync`, 06:00 UTC) refreshes all metadata.

## Adding a new dataset

1. Add a pipeline graph under `storage/pipelines/graphs/`
2. Register the cron schedule in `cron/schedules.py`
3. Add a manifest entry in `catalog/datasets.yaml` with source, license, and distributions
4. Run `python -m catalog --dataset <id>` or `make catalog.sync`

## License tiers (project policy)

From [`docs/Description.md`](../Description.md):

- **Open** — CC BY 4.0 (Copernicus derivatives, public APIs)
- **Restricted** — consortium-only (ODRL via EDC, future)
- **Confidential** — municipal operational data (not published in CKAN)

Only `access_level: open` datasets are synced as public CKAN packages.
