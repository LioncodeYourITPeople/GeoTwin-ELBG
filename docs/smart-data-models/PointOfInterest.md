---
title: "PointOfInterest"
description: "Vulnerability assets and RF risk scores as NGSI-LD POI entities."
tags: [ngsi-ld, vulnerability]
order: 330
---

# PointOfInterest

**FIWARE spec:** [dataModel.PointOfInterest/PointOfInterest](https://github.com/smart-data-models/dataModel.PointOfInterest/tree/master/PointOfInterest)

**Context URL:** [PointOfInterest context.jsonld](https://raw.githubusercontent.com/smart-data-models/dataModel.PointOfInterest/master/context.jsonld)

## Purpose

Vulnerability-sensitive facilities and AI-derived risk scores for environmental health alerting.

## Required attributes

| Attribute | NGSI-LD type | Description |
| --- | --- | --- |
| `id` | — | URN: `urn:ngsi-ld:PointOfInterest:GeoTwin:local:{id}` |
| `type` | — | `PointOfInterest` |
| `location` | GeoProperty | Point `[longitude, latitude]` |
| `name` | Property | Facility name |
| `category` | Property | FIWARE category (default: `environmentalMonitoring`) |

## GeoTwin extensions

| Attribute | Values | Description |
| --- | --- | --- |
| `municipality` | string | Municipality name |
| `pilotCase` | `nestos`, `sandanski` | Pilot site identifier |
| `countryCode` | `GR`, `BG` | ISO country code |
| `facilityType` | `school`, `hospital`, `care_home`, `park`, `monitoring_station` | Vulnerability facility class |
| `vulnerabilityScore` | float 0–1 | Random Forest risk score |

## Example

```json
{
  "id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:nestos-school-001",
  "type": "PointOfInterest",
  "location": {
    "type": "GeoProperty",
    "value": { "type": "Point", "coordinates": [24.695, 41.131] }
  },
  "name": { "type": "Property", "value": "Nestos primary school" },
  "category": { "type": "Property", "value": "environmentalMonitoring" },
  "municipality": { "type": "Property", "value": "Nestos" },
  "pilotCase": { "type": "Property", "value": "nestos" },
  "countryCode": { "type": "Property", "value": "GR" },
  "facilityType": { "type": "Property", "value": "school" },
  "vulnerabilityScore": { "type": "Property", "value": 0.72 }
}
```

Builder: `build_point_of_interest()` in [`storage/broker/smart_models.py`](../../storage/broker/smart_models.py).
