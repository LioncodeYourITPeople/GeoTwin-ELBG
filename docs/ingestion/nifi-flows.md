---
title: "NiFi flow design by source"
description: "Apache NiFi processor mapping to existing Bonobo graphs per data source."
tags: [ingestion, nifi, reference]
order: 210
---

# Σχεδίαση NiFi flows ανά πηγή

Αυτό το έγγραφο αντιστοιχίζει τα **Apache NiFi processors** που θα χρησιμοποιούνταν σε production flows με την **υπάρχουσα υλοποίηση Bonobo** στο `storage/pipelines/`. Κάθε NiFi flow αντιστοιχεί σε ένα Bonobo graph με ίδια λογική E→T→L.

## Κοινό template flow

```mermaid
flowchart LR
  SCHED[GenerateFlowFile / Cron-Driven]
  EX[InvokeHTTP / ExecuteScript]
  RT[RetryFlowFile]
  TR[ExecuteScript Transform]
  VAL[ValidateRecord / RouteOnAttribute]
  LD[InvokeHTTP Scorpio / PutS3Object Garage]
  ERR[LogAttribute + PutEmail / DLQ]

  SCHED --> EX
  EX -->|failure| RT
  RT --> EX
  EX --> TR
  TR --> VAL
  VAL -->|valid| LD
  VAL -->|invalid| ERR
  LD -->|failure| RT
```

| NiFi processor | Bonobo αντίστοιχο | Ρόλος |
| --- | --- | --- |
| `GenerateFlowFile` / Cron | `cron/schedules.py` / `make cron.start` | Έναρξη ροής |
| `InvokeHTTP` | `sources/*/service.py` | Κλήση εξωτερικού API |
| `RetryFlowFile` | `sources/retry.py` | Επανάληψη σε transient σφάλματα |
| `ExecuteScript` (Python) | `pipelines/nodes/transform*.py` | Καθαρισμός, mapping NGSI-LD |
| `InvokeHTTP` (POST entity) | `broker/service.py` `upsert_entity` | Scorpio Context Broker |
| `PutS3Object` | `files/service.py` `upload_object` | Garage sidecar / COG |
| `RouteOnAttribute` | `PIPELINES_DRY_RUN`, validation | Δρομολόγηση / dry-run |

---

## 1. Copernicus CAMS (ατμοσφαιρική ρύπανση)

**Bonobo graphs:** `cams_air_quality` (AQ) and `cams_weather` (meteorology); `cams_demo` runs both sequentially for manual convenience.

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Extract | `InvokeHTTP` POST `/retrieve` | ADS API — υποβολή NetCDF zip job |
| Poll | `InvokeHTTP` GET `/retrieve/{id}` + `Wait` | `PIPELINES_CAMS_POLL_INTERVAL` / `TIMEOUT` |
| Download | `FetchFile` / `InvokeHTTP` GET | Λήψη zip, αποσυμπίεση |
| Transform | `ExecuteScript` | `parse_pilot_observations` → `AirQualityObserved` |
| Load Scorpio | `InvokeHTTP` POST `/ngsi-ld/v1/entities` | Upsert entity |
| Load TS | `PutDatabaseRecord` / sidecar callback | Historization μέσω subscription ή direct write |
| Load Garage | `PutS3Object` | `pipelines/cams/{local_id}/{timestamp}.json` |

**Προγραμματισμός:** κάθε 6 ώρες (`cams` + `cams-weather` jobs στο `cron/schedules.py`).

**Retries:** HTTP 429/5xx → `RetryFlowFile` (max 3, exponential backoff 1s→30s). ADS task timeout → alert + επόμενο schedule.

---

## 2. Sentinel-2 / Sentinel-5P (δορυφορικά)

**Bonobo graph:** `sentinel_catalog` (φάση 1: STAC metadata)

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Auth | `InvokeHTTP` OAuth2 client credentials | CDSE token |
| Search S2 | `InvokeHTTP` POST STAC `/search` | `sentinel-2-l2a`, pilot bbox |
| Search S5P | `InvokeHTTP` POST STAC `/search` | `sentinel-5p`, pilot bbox |
| Transform | `ExecuteScript` | STAC item → JSON sidecar |
| Load Garage | `PutS3Object` | `pipelines/sentinel/{collection}/{item_id}.json` |

**Bonobo graph:** `sentinel_openeo` (openEO indicator composites)

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Submit jobs | `InvokeHTTP` POST openEO `/jobs` | NDVI, NO₂, aerosol, LST × pilot region |
| Poll | `InvokeHTTP` GET job status + `Wait` | `PIPELINES_OPENEO_POLL_INTERVAL` / `TIMEOUT` |
| Download COG | `FetchFile` από signed URL | GeoTIFF asset |
| Transform | `ExecuteScript` | rasterio validation + stats |
| Load Garage | `PutS3Object` | `pipelines/sentinel/cog/{indicator}/{region}/{date}.tif` |
| Load PostGIS | `PutDatabaseRecord` / GDAL | `environmental_raster_layers` + raster tile |

**Προγραμματισμός:** κάθε 12 ώρες (catalog, `sentinel`) + κάθε Δευτέρα 05:00 UTC (indicators, `sentinel-indicators`) + μηνιαία 1η του μήνα 05:00 UTC (`dem` / `dem_openeo` για Copernicus DEM GLO-30).

---

## 3. EEA (περιβαλλοντικοί δείκτες / σταθμοί αναφοράς)

**Bonobo graphs:** `eea_stations`, `eea_measurements`

### 3a. Stations (`eea_stations`)

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| List stations | `InvokeHTTP` GET EEA MapServer `/query` | `AirQualityDownloadServiceEUMonitoringStations` (geometry + EoI codes) |
| Assign | `ExecuteScript` | Nearest station within `EEA_MAX_STATION_DISTANCE_KM` of each pilot centroid |
| Transform | `ExecuteScript` | → `PointOfInterest` (`facilityType: monitoring_station`) |
| Load | `InvokeHTTP` Scorpio + `PutS3Object` | Entity + sidecar |

**Προγραμματισμός:** καθημερινά 02:30 UTC.

**Σημείωση:** Το downloads API (`GetCountryCitySpos`) δεν επιστρέφει συντεταγμένες· η χωρική ανάθεση γίνεται από το ArcGIS MapServer. Οι σταθμοί Nestos/Sandanski είναι οι πλησιέστεροι εκτός δημοτικού bbox (Kavala / Blagoevgrad).

### 3b. Pollutant measurements (`eea_measurements`)

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Resolve stations | (reuse `eea_stations` nearest-station assignment) | EoI codes + coordinates per pilot |
| Download series | `InvokeHTTP` POST EEA Downloads `/ParquetFile` | UTD/E2a hourly PM2.5 / NO₂ (lookback `EEA_MEASUREMENTS_LOOKBACK_HOURS`) |
| Transform | `ExecuteScript` | → `AirQualityObserved` with `dataSource=EEA` |
| Load | Scorpio + Timescale historization + Garage sidecar | Same load path as CAMS AQ (`load_eea_entity`) |

**Προγραμματισμός:** καθημερινά 02:45 UTC (after stations).

**Σημείωση:** Τα measurements historize ως NGSI-LD `AirQualityObserved` (όχι μόνο parquet sidecars) ώστε το live downscaling / LabGeo validation να φορτώνει από Timescale.

---

## 4. OpenStreetMap (χωρικά δεδομένα)

**Bonobo graph:** `osm_roads`

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Overpass query | `InvokeHTTP` POST Overpass API | `way["highway"]` σε pilot bbox |
| Transform | `ExecuteScript` | Αθροίσματα ανά `highway` type, road count |
| Load | `PutS3Object` | `pipelines/osm/osm-roads-{region}/` |

**Προγραμματισμός:** εβδομαδιαία (Κυριακή 03:00 UTC) — OSM αλλάζει αργά.

**Rate limiting:** Υποχρεωτικό `User-Agent` (`OSM_USER_AGENT`), backoff σε 429.

---

## 5. EUROSTAT (στατιστικά)

**Bonobo graph:** `eurostat_context`

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Fetch | `InvokeHTTP` GET JSON-stat `/data/{dataset}` | `demo_r_pjangrp3`, φίλτρο `geo=EL|BG` |
| Transform | `ExecuteScript` | Demographic context sidecar |
| Load | `PutS3Object` | `pipelines/eurostat/eurostat-{region}/` |

**Προγραμματισμός:** μηνιαία (1η του μήνα).

---

## 6. Reference geodata (χωρικά επίπεδα αναφοράς)

**Bonobo graph:** `reference_geodata`

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Extract OSM | `InvokeHTTP` POST Overpass API | `way["highway"]` ανά pilot region |
| Extract EEA | `InvokeHTTP` GET land-use datasets | CORINE / urban atlas (ανά region) |
| Extract INSPIRE | `InvokeHTTP` GET WFS / shapefile | Διοικητικά όρια GR/BG |
| Transform | `ExecuteScript` | GeoJSON features + metadata |
| Load PostGIS | `PutDatabaseRecord` | `reference_osm_roads`, `reference_landuse`, `reference_admin_boundaries` |

**Προγραμματισμός:** εβδομαδιαία (Κυριακή 03:00 UTC) — ίδιο slot με `osm_roads`.

**Στόχος:** τροφοδοσία map API (`docs/platform/Map-Layers.md`).

---

## 7. Scorpio → PostGIS sync (WFS δημοσίευση)

**Bonobo graph:** `scorpio_to_postgis`

| Βήμα | NiFi processor | Λεπτομέρειες |
| --- | --- | --- |
| Query | `InvokeHTTP` GET `/ngsi-ld/v1/entities` | Φιλτράρισμα κατά `type` / pilot region |
| Transform | `ExecuteScript` | NGSI-LD location → GeoJSON point |
| Load PostGIS | `PutDatabaseRecord` | `scorpio_locations` (replace per run) |

**Προγραμματισμός:** καθημερινά 02:30 UTC — ίδιο slot με `eea_stations`.

**Στόχος:** δημοσίευση entity locations ως GeoJSON map layer (`docs/platform/Map-Layers.md`).

---

## Error handling matrix

| Σφάλμα | NiFi αντίδραση | Bonobo / cron αντίδραση |
| --- | --- | --- |
| HTTP 401/403 | Stop flow, alert | `SourceNotConfiguredError` — fix credentials |
| HTTP 404 | Route to failure | `SourceNotFoundError` — no retry |
| HTTP 429/5xx | `RetryFlowFile` | `sources/retry.py` exponential backoff |
| Transform validation | Route to DLQ | `NGSI_STRICT_VALIDATION` (broker callback) |
| Scorpio conflict 409 | Update entity | `BrokerConflictError` retry upsert |
| Job timeout (CAMS) | Alert + next schedule | `PIPELINES_CAMS_POLL_TIMEOUT` |