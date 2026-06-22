# GeoServer OGC publication

GeoTwin-ELBG publishes geospatial data as standardized OGC services for the dashboard map and third-party systems.

## Architecture

```mermaid
flowchart LR
  Pipelines[Bonobo pipelines] --> PG[(PostGIS geotwin)]
  Scorpio[Scorpio NGSI-LD] --> Sync[scorpio_to_postgis]
  Sync --> PG
  PG --> GS[GeoServer + GeoWebCache]
  GS --> API[REST /api/open/ogc]
  API --> Dash[MapLibre dashboard]
  GS --> ThirdParty[External WMS/WFS clients]
```

| Component | Role |
| --- | --- |
| **PostGIS tables** | `reference_osm_roads`, `reference_landuse`, `reference_admin_boundaries`, `scorpio_locations`, `environmental_raster_tiles` |
| **GeoServer** | WMS/WFS/WCS services in workspace `geotwin` |
| **GeoWebCache** | EPSG:3857/4326 tile caching for WMS layers |
| **SLD styles** | [`docker/geoserver/styles/`](../docker/geoserver/styles/) — heatmaps, land use, risk zones |
| **Catalog** | [`catalog/ogc_layers.yaml`](../catalog/ogc_layers.yaml) + WMS/WFS distributions in [`catalog/datasets.yaml`](../catalog/datasets.yaml) |
| **Dashboard** | MapLibre raster WMS + WFS→GeoJSON via [`dashboard/app/api/geoserver/`](../dashboard/app/api/geoserver/) proxy |

## Local setup

```bash
make infra.up          # postgres + garage + scorpio + geoserver
make migrate           # creates publication tables + geoserver_ro role
make pipelines.reference-geodata   # OSM / EEA / INSPIRE vectors → PostGIS
make pipelines.scorpio-sync        # Scorpio points → PostGIS
make geoserver.wait
make geoserver.setup   # REST bootstrap: workspace, layers, styles, GWC
```

GeoServer admin UI: http://127.0.0.1:8081/geoserver/web/ (`admin` / `geoserver` by default).

## Service endpoints

| Service | URL |
| --- | --- |
| WMS | `http://127.0.0.1:8081/geoserver/geotwin/wms` |
| WFS | `http://127.0.0.1:8081/geoserver/geotwin/wfs` |
| Layer registry API | `http://localhost:8000/api/open/ogc/layers` |
| WMS proxy (public) | `http://localhost:8000/api/open/ogc/wms?layers=geotwin:nestos_landuse` |

## Published layers

### Reference (LabGeo / EU open data)

- `nestos_osm_roads`, `sandanski_osm_roads` — OpenStreetMap highways
- `nestos_landuse`, `sandanski_landuse` — EEA CORINE-style land-use classes
- `nestos_admin_boundaries`, `sandanski_admin_boundaries` — INSPIRE administrative units

### Environmental

- `sentinel_{indicator}_{region}` — PostGIS raster tiles (NDVI, NO₂, aerosol, LST)
- `aq_observations` — CAMS / air-quality points (WFS)

### Vulnerability

- `poi_vulnerability` — sensitive facilities with `vulnerability_score` risk zones (WFS + heatmap SLD)

## Pipelines

| Graph | Makefile target | Schedule |
| --- | --- | --- |
| `reference_geodata` | `make pipelines.reference-geodata` | Weekly (Sunday 03:00 UTC) |
| `scorpio_to_postgis` | `make pipelines.scorpio-sync` | Daily (02:30 UTC) |

Set `PIPELINES_REFERENCE_USE_MOCK=true` for offline development (synthetic pilot geometries).

## MapLibre integration

The dashboard `/map` page:

1. Lists Sentinel catalog layers (existing bbox footprints).
2. Toggles reference WMS overlays (land use, boundaries, roads).
3. Loads selected Sentinel layer as WMS raster when a catalog item is selected.
4. Fetches WFS GeoJSON for vulnerability POI and air-quality points.

Tile URLs are built in [`dashboard/lib/ogc-layers.ts`](../dashboard/lib/ogc-layers.ts) and proxied through Next.js to avoid CORS issues.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEOSERVER_URL` | `http://127.0.0.1:8081` | GeoServer base URL |
| `GEOSERVER_WORKSPACE` | `geotwin` | Workspace name |
| `GEOSERVER_DB_USER` | `geoserver_ro` | Read-only PostGIS role |
| `GEOSERVER_POSTGRES_HOST` | `postgres` | DB host (Docker network name) |

Bootstrap script: [`scripts/geoserver_bootstrap.py`](../scripts/geoserver_bootstrap.py)
