---
title: "Smart data model validation rules"
description: "Cross-cutting validation rules for GeoTwin NGSI-LD entities."
tags: [ngsi-ld, validation]
order: 340
---

# Validation rules

Cross-cutting validation rules for GeoTwin NGSI-LD Smart Data Model entities.

Implementation: [`storage/broker/validation.py`](../../storage/broker/validation.py) and [`storage/broker/schemas/`](../../storage/broker/schemas/).

## Entity identity

| Rule | Constraint |
| --- | --- |
| URN format | `urn:ngsi-ld:{Type}:{namespace}:{local_id}` |
| GeoTwin URN | Must contain `:{entity_type}:` matching the `type` field |
| Supported types | `AirQualityObserved`, `WeatherObserved`, `PointOfInterest` |

## GeoProperty

| Rule | Constraint |
| --- | --- |
| Type | Must be `GeoProperty` |
| Geometry | `Point` with exactly 2 coordinates |
| Coordinate order | `[longitude, latitude]` (GeoJSON) |
| Longitude | -180 to 180 |
| Latitude | -90 to 90 |

## Property attributes

| Rule | Constraint |
| --- | --- |
| Type | Must be `Property` |
| unitCode | Must be one of: `UGM3`, `CEL`, `P1`, `MTS` when present |
| dateObserved | ISO 8601 UTC string recommended (`YYYY-MM-DDTHH:MM:SSZ`) |

## Enum values

| Field | Allowed values |
| --- | --- |
| `pilotCase` | `nestos`, `sandanski` |
| `countryCode` | `GR`, `BG` |
| `dataSource` | `CAMS`, `EEA`, `forecast`, `municipal`, `iot` |
| `facilityType` | `school`, `hospital`, `care_home`, `park`, `monitoring_station` |
| `vulnerabilityScore` | 0.0 to 1.0 inclusive |

## Errors vs warnings

| Severity | Examples |
| --- | --- |
| **Error** | Missing required field, invalid URN, bad coordinates, unknown enum |
| **Warning** | Unknown attribute not in standard or GeoTwin extension set |

## Ingest behaviour

| `NGSI_STRICT_VALIDATION` | On validation error |
| --- | --- |
| `false` (default) | Log warning; historize to TimescaleDB |
| `true` | HTTP 400; do not historize |

## Flow test / seed

`seed_demo_entities()` calls `validate_entity_or_raise()` before upserting to Scorpio — invalid demo data fails fast during development.
