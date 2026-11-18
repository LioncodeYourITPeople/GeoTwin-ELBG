---
title: "Linked Data Event Streams"
description: "TREE-fragmented LDES views over Sentinel and Copernicus artefacts."
tags: [platform, ldes, linked-data]
order: 50
---

# Linked Data Event Streams (LDES)

GeoTwin publishes **minimal TREE-fragmented LDES** views over existing Sentinel / Copernicus artefacts. There is no separate event store — members are projected from Garage STAC sidecars and PostGIS indicator rasters.

## Public API

| Route | Description |
| --- | --- |
| `GET /api/open/ldes` | Stream index |
| `GET /api/open/ldes/sentinel` | STAC sidecar events (`pipelines/sentinel`) |
| `GET /api/open/ldes/sentinel/nodes/{member_id}` | Single STAC member |
| `GET /api/open/ldes/indicators` | openEO indicator rasters (PostGIS) |
| `GET /api/open/ldes/indicators/nodes/{member_id}` | Single indicator member (`indicator-{layerId}`) |

Query params:

| Param | Streams | Meaning |
| --- | --- | --- |
| `limit` | both | Max members (default 50) |
| `after` | both | ISO-8601 exclusive lower bound on `dct:created` |
| `indicator` / `pilot_region` | indicators | Filters passed to the raster catalog |

Implementation: [`catalog/ldes.py`](../../catalog/ldes.py), routes in [`rest/app/routers/open_data.py`](../../rest/app/routers/open_data.py).

## JSON-LD shape

Each stream document is typed as `ldes:EventStream` + `tree:Node` with:

- `ldes:timestampPath` → `dct:created`
- `ldes:versionOfPath` → `dct:isVersionOf` (catalog dataset IRI)
- `tree:member` — sidecar or raster events with `geotwin:storageKey` / `geotwin:publicUrl`
- optional `tree:relation` when `after` is used

Catalog distributions:

- `geotwin-sentinel-stac` → `open/ldes/sentinel`
- `geotwin-sentinel-indicators` → `open/ldes/indicators`

## Scope / honesty

| In scope | Out of scope |
| --- | --- |
| Read-only LDES views over existing artefacts | Separate LDES server / triple store |
| Chronological TREE members | Full immutable page materialisation / retention policies |
| Catalog + MIM evidence | Push/subscribe event brokers |

Related: [Catalog.md](Catalog.md), [Provenance.md](Provenance.md).
