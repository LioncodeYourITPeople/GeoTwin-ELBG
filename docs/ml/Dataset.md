---
title: "ML training dataset pipeline"
description: "Unified training parquet from ingested air quality, weather, and covariates."
tags: [ml, data, pipeline]
order: 110
---

# ML training dataset pipeline

> **Start here:** [Training and using ML models](README.md) — end-to-end guide (ingestion → dataset → train → score).

The `ml/data` package builds a unified training dataset from ingested GeoTwin sources: air-quality observations, historized weather observations, Sentinel raster indicators, OSM road-network covariates, and Eurostat demographic context.

## Prerequisites

| Dependency | Purpose |
| --- | --- |
| Postgres + TimescaleDB | `NgsiObservationHistory` air-quality and weather rows; Sentinel raster catalog |
| Garage | CAMS / weather / OSM / Eurostat JSON sidecars (fallback when TimescaleDB is empty) |
| Ingestion pipelines | Run `make pipelines.all` (or individual jobs) before building |

Minimum viable data:

- At least one `AirQualityObserved` row per pilot case in the requested date range
- Matching `WeatherObserved` rows for meteorology features (from the CAMS pipeline or backfill)
- Optional: Sentinel openEO job for `sat_*` columns; OSM and Eurostat sidecars for static covariates

## Build a dataset

```bash
make infra.up migrate
make pipelines.all          # seed TimescaleDB + Garage sidecars
make ml.build-dataset       # default output: .geotwin/data/processed/training
```

CLI options:

```bash
python -m ml build-dataset \
  --start 2025-01-01T00:00:00Z \
  --end 2025-06-01T00:00:00Z \
  --output .geotwin/data/processed/training \
  --strict                    # production quality gates
  --no-garage-limit           # list all Garage sidecars (no 500-key cap)
  --drop-rows-without-weather
```

### Output artifacts

| File | Description |
| --- | --- |
| `train.parquet` / `val.parquet` / `test.parquet` | Chronological splits per pilot case |
| `scaler.joblib` | `StandardScaler` fit on train features |
| `dataset_manifest.json` | Config, row counts, feature list, warnings, clean report |

## Quality gates

Default gates are permissive (suitable for local dev). Use `--strict` or set `QualityGates.strict()` in code for production:

| Gate | Strict default |
| --- | --- |
| `min_train_rows` | 50 |
| `min_val_rows` | 10 |
| `min_weather_coverage` | 50% of rows with full meteorology |
| `require_weather_columns` | `true` |

Failed gates raise `DatasetBuildError`. Partial weather coverage emits a warning.

## Train a model

```bash
make ml.train
# or
python -m ml train-rf --dataset-dir .geotwin/data/processed/training --output .geotwin/data/processed/models/random_forest
```

Writes `model.joblib` and `metrics.json` (classification accuracy, precision/recall, confusion matrix, feature importance). See [RiskClassification.md](RiskClassification.md) for threshold and scoring details.

## Scheduling

Two cron jobs are registered in `cron/schedules.py`:

| Job ID | Schedule (UTC) | Command |
| --- | --- | --- |
| `ml-dataset` | Daily 06:00 | `python -m ml build-dataset --strict` |
| `ml-train` | Mondays 06:30 | `python -m ml train-rf` |

```bash
make cron.run-now JOB=ml-dataset
make cron.run-now JOB=ml-train
```

## Architecture

```mermaid
flowchart LR
  TS[(TimescaleDB)] --> AQ[Air quality]
  TS --> MET[Weather observations]
  GARAGE[Garage sidecars] --> AQ
  GARAGE --> MET
  GARAGE --> OSM[OSM features]
  GARAGE --> EURO[Eurostat features]
  PG[(PostGIS rasters)] --> SAT[Satellite layers]
  AQ --> ALIGN[Align + resample]
  MET --> ALIGN
  SAT --> ALIGN
  OSM --> ALIGN
  EURO --> ALIGN
  ALIGN --> CLEAN[Clean + impute]
  CLEAN --> FEAT[Lag / rolling / seasonality]
  FEAT --> SPLIT[Chronological split + scale]
  SPLIT --> OUT[Parquet + manifest]
  OUT --> RF[Random Forest risk classifier]
```

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| `No air-quality observations` | Pipelines not run or date range has no data |
| `No WeatherObserved rows` / empty meteorology | CAMS pipeline or backfill not run for the date range |
| `Weather coverage is X%` | Missing historized weather for some dates; inspect warnings in manifest |
| Strict build fails on row count | Increase date range or run pipelines more frequently |
| Garage sidecars truncated | Re-run with `--no-garage-limit` |
