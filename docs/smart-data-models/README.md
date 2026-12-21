---
title: "FIWARE Smart Data Models"
description: "NGSI-LD model selection, GeoTwin extensions, and context alignment."
tags: [ngsi-ld, smart-data-models]
order: 300
---

# GeoTwin FIWARE Smart Data Models

GeoTwin-ELBG uses [FIWARE Smart Data Models](https://www.fiware.org/smart-data-models/) for NGSI-LD entities published through the Scorpio context broker. This document describes model selection, GeoTwin extensions, and context alignment.

## Model selection

| Model | Status | GeoTwin use case | Primary data sources |
| --- | --- | --- | --- |
| **AirQualityObserved** | Core | CAMS observations, EEA validation, LSTM 48–72h forecasts | Copernicus CAMS, Sentinel-5P, forecast pipeline |
| **WeatherObserved** | Core | Atmospheric covariates for downscaling and scenario analysis | CAMS meteorology, satellite time series |
| **PointOfInterest** | Core | Vulnerability assets and RF risk scores | Municipal GIS, OSM, INSPIRE |
| *WaterLevelObserved* | Deferred (Phase 2) | Nestos e-Nestos river water-level sensors | Supplementary IoT — not in initial scope |

### Selection criteria

- **MIM1 / MIMs Plus** interoperability compliance
- **Cross-border reuse** between Nestos (GR) and Sandanski (BG)
- Alignment with **Service 1** (predictive environmental health risk) and **Service 2** (policy sensitivity scenarios)
- **Zero-hardware** core path — no new IoT required for primary indicators

Code registry: `GEOTWIN_SUPPORTED_MODELS` in [`storage/broker/context.py`](../../storage/broker/context.py).

Municipal stewards can browse the same models in the **EU LDT Data Modeller** (Tool 9): [`docs/platform/Data-Modeller.md`](../platform/Data-Modeller.md). Preset imports live in [`data-modeller/presets/geotwin-schemas.json`](../../data-modeller/presets/geotwin-schemas.json).

## GeoTwin extension namespace

Custom attributes use the GeoTwin namespace (FIWARE-recommended pattern for extensions):

```
https://geotwin-elbg.example/ns#
```

| Attribute | Type | Description |
| --- | --- | --- |
| `municipality` | string | Human-readable municipality name |
| `pilotCase` | enum | `nestos` \| `sandanski` |
| `countryCode` | enum | `GR` \| `BG` |
| `dataSource` | enum | `CAMS` \| `EEA` \| `forecast` \| `municipal` \| `iot` |
| `isForecast` | boolean | `true` for LSTM prediction outputs |
| `forecastHorizonHours` | integer | Forecast lead time (e.g. 48, 72) |
| `facilityType` | enum | `school` \| `hospital` \| `care_home` \| `park` \| `monitoring_station` |
| `vulnerabilityScore` | float 0–1 | Random Forest vulnerability score |

Defined in [`storage/broker/extensions.py`](../../storage/broker/extensions.py).

## NGSI-LD context strategy

Scorpio in local Docker cannot always fetch remote `@context` URLs. GeoTwin composes a **per-entity-type inline context** merging:

1. **ETSI NGSI-LD terms** (`Property`, `GeoProperty`, `unitCode`, …)
2. **FIWARE attribute terms** (`pm25`, `temperature`, …)
3. **GeoTwin extension terms**

Set `SCORPIO_USE_REMOTE_CONTEXT=true` in production to prepend the remote FIWARE context URL (Environment or PointOfInterest) while keeping inline ETSI and GeoTwin terms.

Vendored context snapshots live in [`storage/broker/contexts/`](../../storage/broker/contexts/). Refresh with:

```bash
./scripts/fetch_fiware_contexts.sh
```

## Per-model documentation

- [AirQualityObserved](AirQualityObserved.md)
- [WeatherObserved](WeatherObserved.md)
- [PointOfInterest](PointOfInterest.md)
- [Validation rules](validation-rules.md)

## Validation

Pydantic schemas in [`storage/broker/schemas/`](../../storage/broker/schemas/) validate entity shape at build time and on notification ingest.

| Mode | Env var | Behaviour |
| --- | --- | --- |
| Default | — | Warn on validation errors; still historize |
| Strict | `NGSI_STRICT_VALIDATION=true` | Reject invalid notifications with HTTP 400 |

## Entity URN convention

```
urn:ngsi-ld:{type}:GeoTwin:local:{local_id}
```

Example: `urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001`
