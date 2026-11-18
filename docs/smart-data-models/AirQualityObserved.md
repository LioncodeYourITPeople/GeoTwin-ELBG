---
title: "AirQualityObserved"
description: "NGSI-LD air quality entity: CAMS, forecasts, and GeoTwin properties."
tags: [ngsi-ld, air-quality]
order: 310
---

# AirQualityObserved

**FIWARE spec:** [dataModel.Environment/AirQualityObserved](https://github.com/smart-data-models/dataModel.Environment/tree/master/AirQualityObserved)

**Context URL:** [Environment context.jsonld](https://raw.githubusercontent.com/smart-data-models/dataModel.Environment/master/context.jsonld)

## Purpose

Air quality observations and forecasts for environmental health risk assessment in Nestos and Sandanski.

## Required attributes

| Attribute | NGSI-LD type | unitCode | Description |
| --- | --- | --- | --- |
| `id` | — | — | URN: `urn:ngsi-ld:AirQualityObserved:GeoTwin:local:{id}` |
| `type` | — | — | `AirQualityObserved` |
| `location` | GeoProperty | — | Point `[longitude, latitude]` |
| `dateObserved` | Property | — | ISO 8601 UTC datetime |
| `pm25` | Property | `UGM3` | PM2.5 concentration (µg/m³) |
| `airQualityIndex` | Property | — | Air quality index (integer) |

## Optional standard attributes

| Attribute | unitCode | Description |
| --- | --- | --- |
| `pm10` | `UGM3` | PM10 concentration |
| `no2` | `UGM3` | Nitrogen dioxide |
| `o3` | `UGM3` | Ozone |
| `so2` | `UGM3` | Sulphur dioxide |

## GeoTwin extensions

| Attribute | Values | Description |
| --- | --- | --- |
| `municipality` | string | Municipality name |
| `pilotCase` | `nestos`, `sandanski` | Pilot site identifier |
| `countryCode` | `GR`, `BG` | ISO country code |
| `dataSource` | `CAMS`, `EEA`, `forecast`, `municipal`, `iot` | Data provenance |
| `isForecast` | boolean | `true` for LSTM outputs |
| `forecastHorizonHours` | integer | Forecast lead time in hours |

## Example

```json
{
  "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
  "type": "AirQualityObserved",
  "location": {
    "type": "GeoProperty",
    "value": { "type": "Point", "coordinates": [24.692, 41.129] }
  },
  "dateObserved": { "type": "Property", "value": "2026-06-19T10:00:00Z" },
  "pm25": { "type": "Property", "value": 18.4, "unitCode": "UGM3" },
  "pm10": { "type": "Property", "value": 28.0, "unitCode": "UGM3" },
  "no2": { "type": "Property", "value": 22.5, "unitCode": "UGM3" },
  "o3": { "type": "Property", "value": 48.0, "unitCode": "UGM3" },
  "so2": { "type": "Property", "value": 6.2, "unitCode": "UGM3" },
  "airQualityIndex": { "type": "Property", "value": 42 },
  "municipality": { "type": "Property", "value": "Nestos" },
  "pilotCase": { "type": "Property", "value": "nestos" },
  "countryCode": { "type": "Property", "value": "GR" },
  "dataSource": { "type": "Property", "value": "CAMS" },
  "isForecast": { "type": "Property", "value": false }
}
```

Builder: `build_air_quality_observed()` in [`storage/broker/smart_models.py`](../../storage/broker/smart_models.py).
