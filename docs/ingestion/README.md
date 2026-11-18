---
title: "Data ingestion architecture"
description: "Bonobo ETL pipelines, scheduling, error handling, and Scorpio publication."
tags: [ingestion, bonobo, etl]
order: 200
---

# Αυτόματη συλλογή δεδομένων — GeoTwin-ELBG

Αυτό το έγγραφο περιγράφει την αρχιτεκτονική εισαγωγής δεδομένων από εξωτερικές πηγές, τον χρονοπρογραμματισμό, το error handling και τη τροφοδοσία στον Scorpio Context Broker και τις βάσεις.

## Επισκόπηση

```mermaid
flowchart TB
  subgraph sources [Εξωτερικές πηγές]
    CAMS[Copernicus CAMS]
    S2[Sentinel-2 / -5P]
    EEA[EEA]
    OSM[OpenStreetMap]
    EURO[Eurostat]
    INSPIRE[INSPIRE boundaries]
  end

  subgraph etl [Bonobo ETL — storage/pipelines/]
    G1a[cams_air_quality]
    G1b[cams_weather]
    G2[sentinel_catalog]
    G2b[sentinel_openeo]
    G3[eea_stations]
    G4[osm_roads]
    G5[eurostat_context]
    G6[reference_geodata]
    G7[scorpio_to_postgis]
  end

  subgraph targets [Αποθήκευση]
    SCORPIO[Scorpio NGSI-LD]
    TS[TimescaleDB]
    GARAGE[Garage S3]
    PG[PostGIS geotwin]
  end

  CAMS --> G1a
  CAMS --> G1b
  S2 --> G2
  S2 --> G2b
  EEA --> G3
  OSM --> G4
  EURO --> G5
  OSM --> G6
  EEA --> G6
  INSPIRE --> G6
  SCORPIO --> G7

  G1a --> SCORPIO
  G1a --> TS
  G1a --> GARAGE
  G1b --> SCORPIO
  G1b --> TS
  G1b --> GARAGE
  G3 --> SCORPIO
  G3 --> TS
  G3 --> GARAGE
  G2 --> GARAGE
  G2b --> GARAGE
  G2b --> PG
  G4 --> GARAGE
  G5 --> GARAGE
  G6 --> PG
  G7 --> PG
```

| Πηγή | Graph | Smart Data Model | Scorpio | TimescaleDB | Garage |
| --- | --- | --- | --- | --- | --- |
| CAMS | `cams_air_quality` | `AirQualityObserved` | ✓ | ✓ | ✓ |
| CAMS | `cams_weather` | `WeatherObserved` | ✓ | ✓ | ✓ |
| EEA | `eea_stations` | `PointOfInterest` (monitoring station) | ✓ | ✓ | ✓ |
| EEA | `eea_measurements` | `AirQualityObserved` (`dataSource=EEA`) | ✓ | ✓ | ✓ |
| Sentinel STAC | `sentinel_catalog` | metadata sidecar | — | — | ✓ |
| Sentinel openEO | `sentinel_openeo` | raster layer catalog | — | PostGIS | ✓ |
| DEM openEO | `dem_openeo` | Copernicus DEM GLO-30 COG | — | PostGIS | ✓ |
| OSM | `osm_roads` | road-network summary sidecar | — | — | ✓ |
| Eurostat | `eurostat_context` | demographic sidecar | — | — | ✓ |
| Reference geodata | `reference_geodata` | vector features (roads, land use, admin) | — | PostGIS | — |
| Scorpio sync | `scorpio_to_postgis` | entity locations for WFS | — | PostGIS | — |

**Σημείωση για Apache NiFi:** Το NiFi αναφέρεται στον κατάλογο πηγών (`sources/registry.py`) ως εργαλείο ενορχήστρωσης. Η υλοποίηση του GeoTwin-ELBG χρησιμοποιεί **Bonobo** (Python ETL graphs) που εκτελούνται ως CLI jobs ή μέσω του host cron daemon (`cron/`) — ισοδύναμη λειτουργικότητα με NiFi flows. Βλ. [nifi-flows.md](./nifi-flows.md) για αντιστοίχιση processor ανά πηγή.

## Εκτέλεση

```bash
make infra.up migrate
make pipelines.all          # όλα τα graphs
make pipelines.cams-aq      # CAMS ποιότητα αέρα
make pipelines.cams-weather # CAMS μετεωρολογία
make pipelines.cams         # και τα δύο (ξεχωριστά graphs)
make pipelines.eea          # μόνο EEA
make pipelines.osm          # μόνο OSM
make pipelines.eurostat     # μόνο Eurostat
make pipelines.sentinel     # Sentinel STAC catalog
make pipelines.sentinel-openeo  # Sentinel openEO indicator composites
make pipelines.reference-geodata  # OSM / EEA / INSPIRE vectors → PostGIS
make pipelines.scorpio-sync       # Scorpio entity locations → PostGIS
```

Ή απευθείας:

```bash
PYTHONPATH=.:storage python -m pipelines.run all
PYTHONPATH=.:storage python -m pipelines.run cams_air_quality
PYTHONPATH=.:storage python -m pipelines.run cams_weather
```

## Χρονοπρογραμματισμός (τοπικός cron daemon)

Ο scheduler τρέχει στο host ως background process (`cron/`):

```bash
make cron.start          # detach — logs στο .geotwin/cron.log
make cron.status
make cron.list
make cron.stop
make cron.run-now JOB=cams
make cron.run-now JOB=cams-weather
```

Ή απευθείας:

```bash
PYTHONPATH=.:storage python -m cron start
PYTHONPATH=.:storage python -m cron start --foreground   # χωρίς detach
PYTHONPATH=.:storage python -m cron stop
```

| Job | Graph | Προγραμματισμός (UTC) | Σκοπός |
| --- | --- | --- | --- |
| `cams` | `cams_air_quality` | κάθε 6 ώρες | πρόβλεψη ατμοσφαιρικής ρύπανσης |
| `cams-weather` | `cams_weather` | κάθε 6 ώρες | πρόβλεψη μετεωρολογίας |
| `sentinel` | `sentinel_catalog` | κάθε 12 ώρες (:15) | κατάλογος STAC S2/S5P |
| `sentinel-indicators` | `sentinel_openeo` | κάθε Δευτέρα 05:00 | NDVI, NO₂, aerosol, LST composites |
| `eea` | `eea_stations` | καθημερινά 02:30 | σταθμοί αναφοράς |
| `eea-measurements` | `eea_measurements` | καθημερινά 02:45 | σειρές ρύπων EEA |
| `dem` | `dem_openeo` | μηνιαία 1η 05:00 | Copernicus DEM |
| `osm` | `osm_roads` | κάθε Κυριακή 03:00 | οδικό δίκτυο |
| `eurostat` | `eurostat_context` | 1η του μήνα 04:00 | δημογραφικά |
| `reference-geodata` | `reference_geodata` | κάθε Κυριακή 03:00 | χωρικά επίπεδα αναφοράς → PostGIS |
| `scorpio-sync` | `scorpio_to_postgis` | καθημερινά 02:30 | συγχρονισμός Scorpio → PostGIS (WFS) |

Οι προγραμματισμοί ορίζονται στο [`cron/schedules.py`](../../cron/schedules.py). Τοπική εκτέλεση: `make cron.start`.

## Error handling & retries

| Επίπεδο | Μηχανισμός |
| --- | --- |
| HTTP clients | Exponential backoff (`SOURCES_HTTP_MAX_RETRIES`, default 3) σε `sources/client.py` |
| CAMS ADS | Polling task status (`PIPELINES_CAMS_POLL_INTERVAL`, `PIPELINES_CAMS_POLL_TIMEOUT`) |
| Pipelines | Live sources only — raise when credentials / paths are missing |
| Broker | Conflict retry στο `storage/broker/flow.py` |
| Scheduler | Επόμενο cron tick — χωρίς επικάλυψη runs (`cron/` daemon) |

## Μεταβλητές περιβάλλοντος

Βλ. [`storage/pipelines/README.md`](../../storage/pipelines/README.md) και [`.env.example`](../../.env.example).

## NGSI-LD / Smart Data Models

- Builders: `storage/broker/smart_models.py`
- Τεκμηρίωση μοντέλων: [`docs/smart-data-models/`](../smart-data-models/)
- Context URLs: `storage/broker/contexts/`

## Επόμενα βήματα

- Μετρήσεις EEA σε πραγματικό χρόνο όταν διαθέσιμες από το downloads API
- Apache NiFi flows ως εναλλακτικό UI orchestrator (προαιρετικό, πάνω από τα ίδια Python nodes)
