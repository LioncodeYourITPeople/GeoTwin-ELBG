---
title: "Map layers API"
description: "PostGIS vector and Garage COG map overlays through the REST API."
tags: [platform, map, postgis]
order: 40
---

# Map layers API

GeoTwin serves map overlays through a native REST API backed by PostGIS vector tables and Garage COG rasters. GeoServer is no longer required.

## Architecture

```mermaid
flowchart LR
  Pipelines[Bonobo pipelines] --> PG[(PostGIS geotwin)]
  Pipelines --> Garage[Garage COGs]
  PG --> MapAPI[REST /api/map]
  Garage --> MapAPI
  Registry[catalog/map_layers.yaml] --> MapAPI
  MapAPI --> Dash[MapLibre dashboard]
```

| Component | Role |
| --- | --- |
| **PostGIS tables** | `reference_osm_roads`, `reference_landuse`, `reference_admin_boundaries`, `scorpio_locations` |
| **Garage COGs** | Sentinel indicator composites (`environmental_raster_layers.storage_key`) |
| **Layer registry** | [`catalog/map_layers.yaml`](../../catalog/map_layers.yaml) |
| **Map API** | [`rest/app/routers/map.py`](../../rest/app/routers/map.py) + [`storage/map/`](../../storage/map/) |
| **Dashboard** | GeoJSON vector overlays + PNG raster tiles via [`dashboard/lib/map-layers.ts`](../../dashboard/lib/map-layers.ts) |

## API endpoints

| Endpoint | Description |
| --- | --- |
| `GET /api/map/layers` | Layer registry (authenticated mirror of public route) |
| `GET /api/open/map/layers` | Public layer registry |
| `GET /api/open/map/vectors/{layer_id}` | GeoJSON FeatureCollection from PostGIS |
| `GET /api/open/map/raster/{layer_id}/tiles/{z}/{x}/{y}.png` | PNG tile from Garage COG |

## Local setup

```bash
make infra.up migrate
make pipelines.reference-geodata   # OSM / EEA / INSPIRE vectors → PostGIS
make pipelines.scorpio-sync        # Scorpio points → PostGIS
make dev.backend
```

Populate Sentinel COGs with `make pipelines.sentinel-openeo` when CDSE credentials are configured.

## Pipelines

| Graph | Makefile target | Schedule |
| --- | --- | --- |
| `reference_geodata` | `make pipelines.reference-geodata` | Weekly (Sunday 03:00 UTC) |
| `scorpio_to_postgis` | `make pipelines.scorpio-sync` | Daily (02:30 UTC) |
| `sentinel_openeo` | `make pipelines.sentinel-openeo` | Weekly (Monday 05:00 UTC) |

Reference geodata requires live OSM Overpass. Official Corine GeoJSON (`CORINE_*_PATH`) is optional; without it the pipeline fetches an OSM landuse/natural proxy.

## Dashboard integration

The `/map` page:

1. Lists Sentinel catalog layers from `/api/layers`.
2. Toggles reference vector overlays (roads, land use, boundaries) as GeoJSON.
3. Renders the selected Sentinel composite as raster PNG tiles from the map API.
4. Optionally loads POI vulnerability and air-quality station points as GeoJSON.

Tile and GeoJSON URLs are built in [`dashboard/lib/map-layers.ts`](../../dashboard/lib/map-layers.ts) and proxied through the Next.js BFF (`/api/backend/...`).

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `API_PUBLIC_URL` | `http://localhost:8000` | Base URL for catalog distribution links |

No GeoServer-specific environment variables are required.
