# pipelines (under storage/)

Bonobo ETL graphs for external data ingestion (CAMS, Sentinel, EEA, OSM, Eurostat).

Located at `storage/pipelines/`; import as `pipelines` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
| --- | --- |
| `config.py` | `PIPELINES_DRY_RUN`, mock flags, sidecar prefixes |
| `async_bridge.py` | Sync wrappers around async broker/files/db services |
| `nodes/` | Extract, transform, load callables per source |
| `graphs/` | Bonobo graph definitions |
| `run.py` | CLI: `python -m pipelines.run <graph>` |

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `PIPELINES_DRY_RUN` | `false` | Skip Scorpio, TimescaleDB, and Garage writes |
| `PIPELINES_CAMS_USE_MOCK` | `false` | Force mock CAMS readings |
| `PIPELINES_EEA_USE_MOCK` | `false` | Force mock EEA stations |
| `PIPELINES_OSM_USE_MOCK` | `false` | Force mock OSM road summaries |
| `PIPELINES_EUROSTAT_USE_MOCK` | `false` | Force mock Eurostat context |
| `PIPELINES_SENTINEL_USE_MOCK` | `false` | Force mock Sentinel STAC catalog |
| `PIPELINES_CAMS_POLL_INTERVAL` | `10` | Seconds between ADS task status checks |
| `PIPELINES_CAMS_POLL_TIMEOUT` | `600` | Max seconds to wait for a CAMS download |
| `PIPELINES_CAMS_SIDECAR_PREFIX` | `pipelines/cams` | Garage key prefix for CAMS JSON sidecars |
| `PIPELINES_EEA_SIDECAR_PREFIX` | `pipelines/eea` | Garage prefix for EEA entities |
| `PIPELINES_OSM_SIDECAR_PREFIX` | `pipelines/osm` | Garage prefix for OSM summaries |
| `PIPELINES_EUROSTAT_SIDECAR_PREFIX` | `pipelines/eurostat` | Garage prefix for Eurostat snapshots |
| `PIPELINES_SENTINEL_SIDECAR_PREFIX` | `pipelines/sentinel` | Garage prefix for Sentinel STAC metadata |
| `PIPELINES_EUROSTAT_DATASET` | `demo_r_pjangrp3` | Eurostat JSON-stat dataset code |
| `PIPELINES_SENTINEL_SEARCH_LIMIT` | `10` | Max STAC items per collection per run |
| `PIPELINES_SENTINEL_OPENEO_USE_MOCK` | `false` | Mock openEO jobs and rasters (no CDSE calls) |
| `PIPELINES_OPENEO_POLL_INTERVAL` | `30` | Seconds between openEO job status polls |
| `PIPELINES_OPENEO_POLL_TIMEOUT` | `3600` | Max seconds to wait for openEO batch jobs |
| `PIPELINES_SENTINEL_COMPOSITE_DAYS` | `30` | Temporal compositing window for indicators |
| `PIPELINES_SENTINEL_MAX_CLOUD_COVER` | `20` | Max cloud cover % for S2/S5P load_collection |
| `PIPELINES_SENTINEL_RASTER_PREFIX` | `pipelines/sentinel/cog` | Garage key prefix for indicator COGs |
| `PIPELINES_SENTINEL_MAX_NODATA_RATIO` | `0.85` | Reject rasters with more nodata than this |
| `PIPELINES_MUNICIPAL_GIS_USE_MOCK` | `false` | Force bundled municipal GIS fixtures |
| `PIPELINES_MUNICIPAL_GIS_SIDECAR_PREFIX` | `pipelines/municipal` | Garage prefix for vulnerable-facility entities |
| `MUNICIPAL_GIS_NESTOS_PATH` | — | Optional Nestos municipal GeoJSON export |
| `MUNICIPAL_GIS_SANDANSKI_PATH` | — | Optional Sandanski municipal GeoJSON export |
| `SOURCES_HTTP_MAX_RETRIES` | `3` | HTTP retry attempts for external APIs |
| `SOURCES_HTTP_RETRY_BASE_DELAY` | `1.0` | Initial retry delay (seconds) |
| `SOURCES_HTTP_RETRY_MAX_DELAY` | `30.0` | Maximum retry delay (seconds) |
| `CAMS_API_KEY` | — | ADS personal access token |

Requires the same env as broker, db, and files modules (`SCORPIO_*`, `DATABASE_URL`, `GARAGE_*`).

## Graphs

| Graph | Description |
| --- | --- |
| `cams_demo` | CAMS ADS forecast → `AirQualityObserved` + `WeatherObserved` → Scorpio + TimescaleDB + Garage |
| `eea_stations` | EEA reference stations → `PointOfInterest` → Scorpio + TimescaleDB + Garage |
| `osm_roads` | OSM road network summary → Garage sidecar |
| `eurostat_context` | Eurostat demographic snapshot → Garage sidecar |
| `sentinel_catalog` | Sentinel-2 / Sentinel-5P STAC metadata → Garage sidecar |
| `sentinel_openeo` | openEO NDVI / NO₂ / aerosol / LST composites → Garage COG + PostGIS |
| `reference_geodata` | OSM roads, EEA land use, INSPIRE admin boundaries → PostGIS (GeoServer) |
| `scorpio_to_postgis` | Scorpio entity locations → PostGIS `scorpio_locations` (WFS) |
| `vulnerable_facilities` | Municipal GIS / OSM schools, hospitals, care homes → Scorpio + TimescaleDB |
| `all` | Run every graph sequentially |

## Usage

```bash
make infra.up migrate
make pipelines.all
make pipelines.cams
make pipelines.eea
make pipelines.osm
make pipelines.eurostat
make pipelines.sentinel
make pipelines.sentinel-openeo
make pipelines.reference-geodata
make pipelines.scorpio-sync
```

Or directly:

```bash
PYTHONPATH=.:storage python -m pipelines.run all
PYTHONPATH=.:storage python -m pipelines.run cams_demo
```

## Operational model

Pipelines run as **ephemeral Python CLI jobs** (manual runs or the host cron daemon in `cron/`). See `docs/ingestion/`.

## Notes

- Bonobo 0.6.x needs `setuptools<81` (for `pkg_resources`, used by its `fs` dependency).
- `pipelines/_compat.py` restores legacy `collections` aliases required by Bonobo on Python 3.10+.
