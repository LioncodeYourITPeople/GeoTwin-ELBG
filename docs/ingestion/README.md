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
  end

  subgraph etl [Bonobo ETL — storage/pipelines/]
    G1[cams_demo]
    G2[sentinel_catalog]
    G3[eea_stations]
    G4[osm_roads]
    G5[eurostat_context]
  end

  subgraph targets [Αποθήκευση]
    SCORPIO[Scorpio NGSI-LD]
    TS[TimescaleDB]
    GARAGE[Garage S3]
  end

  CAMS --> G1
  S2 --> G2
  EEA --> G3
  OSM --> G4
  EURO --> G5

  G1 --> SCORPIO
  G1 --> TS
  G1 --> GARAGE
  G3 --> SCORPIO
  G3 --> TS
  G3 --> GARAGE
  G2 --> GARAGE
  G4 --> GARAGE
  G5 --> GARAGE
```

| Πηγή | Graph | Smart Data Model | Scorpio | TimescaleDB | Garage |
| --- | --- | --- | --- | --- | --- |
| CAMS | `cams_demo` | `AirQualityObserved` | ✓ | ✓ | ✓ |
| EEA | `eea_stations` | `PointOfInterest` (monitoring station) | ✓ | ✓ | ✓ |
| Sentinel STAC | `sentinel_catalog` | metadata sidecar | — | — | ✓ |
| OSM | `osm_roads` | road-network summary sidecar | — | — | ✓ |
| Eurostat | `eurostat_context` | demographic sidecar | — | — | ✓ |

**Σημείωση για Apache NiFi:** Το NiFi αναφέρεται στον κατάλογο πηγών (`sources/registry.py`) ως εργαλείο ενορχήστρωσης. Η υλοποίηση του GeoTwin-ELBG χρησιμοποιεί **Bonobo** (Python ETL graphs) που εκτελούνται ως CLI jobs ή Kubernetes CronJobs — ισοδύναμη λειτουργικότητα με NiFi flows. Βλ. [nifi-flows.md](./nifi-flows.md) για αντιστοίχιση processor ανά πηγή.

## Εκτέλεση

```bash
make infra.up migrate
make pipelines.all          # όλα τα graphs
make pipelines.cams         # μόνο CAMS
make pipelines.eea          # μόνο EEA
make pipelines.osm          # μόνο OSM
make pipelines.eurostat     # μόνο Eurostat
make pipelines.sentinel     # Sentinel STAC catalog
```

Ή απευθείας:

```bash
PYTHONPATH=.:storage python -m pipelines.run all
PYTHONPATH=.:storage python -m pipelines.run cams_demo
```

## Χρονοπρογραμματισμός (Kubernetes)

Manifests: [`deploy/k8s/cronjobs/ingestion.yaml`](../../deploy/k8s/cronjobs/ingestion.yaml)

| CronJob | Graph | Προγραμματισμός | Σκοπός |
| --- | --- | --- | --- |
| `geotwin-ingest-cams` | `cams_demo` | κάθε 6 ώρες | πρόβλεψη ατμοσφαιρικής ρύπανσης |
| `geotwin-ingest-sentinel` | `sentinel_catalog` | κάθε 12 ώρες | κατάλογος STAC S2/S5P |
| `geotwin-ingest-eea` | `eea_stations` | καθημερινά 02:30 UTC | σταθμοί αναφοράς |
| `geotwin-ingest-osm` | `osm_roads` | κάθε Κυριακή 03:00 UTC | οδικό δίκτυο |
| `geotwin-ingest-eurostat` | `eurostat_context` | 1η του μήνα 04:00 UTC | δημογραφικά |

Κάθε job έχει `backoffLimit: 2` και `restartPolicy: OnFailure`.

## Error handling & retries

| Επίπεδο | Μηχανισμός |
| --- | --- |
| HTTP clients | Exponential backoff (`SOURCES_HTTP_MAX_RETRIES`, default 3) σε `sources/client.py` |
| CAMS ADS | Polling task status (`PIPELINES_CAMS_POLL_INTERVAL`, `PIPELINES_CAMS_POLL_TIMEOUT`) |
| Pipelines | Mock fallback όταν λείπουν credentials (`PIPELINES_*_USE_MOCK`) |
| K8s | `backoffLimit` + CronJob re-run στο επόμενο schedule |
| Broker | Conflict retry στο `storage/broker/flow.py` |

## Μεταβλητές περιβάλλοντος

Βλ. [`storage/pipelines/README.md`](../../storage/pipelines/README.md) και [`.env.example`](../../.env.example).

## NGSI-LD / Smart Data Models

- Builders: `storage/broker/smart_models.py`
- Τεκμηρίωση μοντέλων: [`docs/smart-data-models/`](../smart-data-models/)
- Context URLs: `storage/broker/contexts/`

## Επόμενα βήματα

- openEO batch processing για πλήρη λήψη εικόνων Sentinel (COG) — επέκταση του `sentinel_catalog`
- Μετρήσεις EEA σε πραγματικό χρόνο όταν διαθέσιμες από το downloads API
- Apache NiFi flows ως εναλλακτικό UI orchestrator (προαιρετικό, πάνω από τα ίδια Python nodes)
