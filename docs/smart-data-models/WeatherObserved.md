---
title: "WeatherObserved"
description: "NGSI-LD weather entity for downscaling and scenario covariates."
tags: [ngsi-ld, weather]
order: 320
---

# WeatherObserved

**FIWARE spec:** [dataModel.Environment/WeatherObserved](https://github.com/smart-data-models/dataModel.Environment/tree/master/WeatherObserved)

**Context URL:** [Environment context.jsonld](https://raw.githubusercontent.com/smart-data-models/dataModel.Environment/master/context.jsonld)

## Purpose

Atmospheric covariates for statistical downscaling, LSTM inputs, and policy scenario analysis.

## Required attributes

| Attribute | NGSI-LD type | unitCode | Description |
| --- | --- | --- | --- |
| `id` | — | — | URN: `urn:ngsi-ld:WeatherObserved:GeoTwin:local:{id}` |
| `type` | — | — | `WeatherObserved` |
| `location` | GeoProperty | — | Point `[longitude, latitude]` |
| `dateObserved` | Property | — | ISO 8601 UTC datetime |
| `temperature` | Property | `CEL` | Temperature (°C) |
| `relativeHumidity` | Property | `P1` | Relative humidity (%) |
| `windSpeed` | Property | `MTS` | Wind speed (m/s) |

## GeoTwin extensions

| Attribute | Values | Description |
| --- | --- | --- |
| `municipality` | string | Municipality name |
| `pilotCase` | `nestos`, `sandanski` | Pilot site identifier |
| `countryCode` | `GR`, `BG` | ISO country code |
| `dataSource` | `CAMS`, `EEA`, `forecast`, `municipal`, `iot` | Data provenance |

## Example

```json
{
  "id": "urn:ngsi-ld:WeatherObserved:GeoTwin:local:nestos-weather-001",
  "type": "WeatherObserved",
  "location": {
    "type": "GeoProperty",
    "value": { "type": "Point", "coordinates": [24.692, 41.129] }
  },
  "dateObserved": { "type": "Property", "value": "2026-06-19T10:00:00Z" },
  "temperature": { "type": "Property", "value": 24.5, "unitCode": "CEL" },
  "relativeHumidity": { "type": "Property", "value": 58.0, "unitCode": "P1" },
  "windSpeed": { "type": "Property", "value": 2.4, "unitCode": "MTS" },
  "municipality": { "type": "Property", "value": "Nestos" },
  "pilotCase": { "type": "Property", "value": "nestos" },
  "countryCode": { "type": "Property", "value": "GR" },
  "dataSource": { "type": "Property", "value": "CAMS" }
}
```

Builder: `build_weather_observed()` in [`storage/broker/smart_models.py`](../../storage/broker/smart_models.py).
