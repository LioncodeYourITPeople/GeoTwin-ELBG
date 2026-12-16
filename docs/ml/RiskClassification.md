---
title: "Health risk classification"
description: "Random Forest risk levels and red zones for vulnerability scoring."
tags: [ml, random-forest, risk]
order: 140
---

# Health risk classification (Random Forest)

> **Start here:** [Training and using ML models](README.md) — end-to-end guide.

The `ml/forest` package converts pollution observations into understandable health risk levels (low / moderate / high) per region and vulnerable population context.

## Risk categories

Rule-based labels are derived before training. The classifier learns to predict these labels from environmental context features (without current pollutant readings, to avoid leakage).

### Pollution thresholds (24h exposure, μg/m³)

| Pollutant | Low | Moderate | High |
| --- | --- | --- | --- |
| PM2.5 | &lt; 15 | 15 – 35 | &gt; 35 |
| NO2 | &lt; 25 | 25 – 50 | &gt; 50 |
| PM10 | &lt; 30 | 30 – 50 | &gt; 50 |
| O3 | &lt; 60 | 60 – 100 | &gt; 100 |

The base tier is the **worst** primary pollutant tier (PM2.5, NO₂, PM10, O₃) for each observation.

### Vulnerable populations

When Eurostat demographic sidecar columns are present, risk is upgraded by one tier when:

| Column | Threshold |
| --- | --- |
| `eurostat_elderly_share` | ≥ 0.20 |
| `eurostat_children_share` | ≥ 0.18 |

Each exceeded threshold adds one tier (capped at `high`).

## Model

- **Algorithm:** `RandomForestClassifier` (`class_weight="balanced"`)
- **Features:** scaled dataset features excluding current pollutant columns (`pm25`, `no2`, `pm10`, `o3`, `so2`, `air_quality_index`), pollutant lag/rolling features, demographic columns used in label rules (`eurostat_elderly_share`, `eurostat_children_share`), and unscaled `label_raw_*` snapshot columns
- **Target:** integer labels `0=low`, `1=moderate`, `2=high` derived from **unscaled** `label_raw_*` snapshots captured at dataset build time (before `StandardScaler`)
- **Outputs:** `model.joblib`, `metrics.json` (accuracy, precision/recall/F1, confusion matrix, feature importance)

## CLI

```bash
# Train classifier
python -m ml train-rf \
  --dataset-dir .geotwin/data/processed/training \
  --output .geotwin/data/processed/models/random_forest

# Evaluate on train/val/test
python -m ml evaluate-rf \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest

# Score test split and export red zones
python -m ml score-rf \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest \
  --split test
```

`make ml.train` runs `train-rf` with default paths.

## REST API

| Endpoint | Description |
| --- | --- |
| `POST /api/ml/models/random-forest/train` | Train classifier |
| `POST /api/ml/models/random-forest/evaluate` | Evaluate train/val/test splits |
| `POST /api/ml/models/random-forest/score` | Score split and write `red_zones.geojson` |
| `GET /api/ml/models/random-forest/status` | Read `metrics.json` |

## Red-zone artifacts

Scoring writes:

| File | Description |
| --- | --- |
| `risk_scores.parquet` | Full scored split with `predicted_risk_level` and `vulnerability_score` (0–1) |
| `red_zones.geojson` | GeoJSON points where predicted risk is `high` |

`vulnerability_score` maps class probabilities to 0–1 (`low=0`, `moderate=0.5`, `high=1`), compatible with NGSI-LD `vulnerabilityScore` on `PointOfInterest`.

## Scheduling

Cron job `ml-train` (Mondays 06:30 UTC) runs `python -m ml train-rf`.
