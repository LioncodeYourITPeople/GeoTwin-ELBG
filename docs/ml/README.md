---
title: "Training and using ML models"
description: "End-to-end workflow for LSTM forecasting and Random Forest risk scoring."
tags: [ml, training, service-1]
order: 100
---

# Training and using ML models

GeoTwin ships two machine-learning models for **Service 1 — environmental health risk forecasting**:

| Model | Package | Purpose | Typical output |
| --- | --- | --- | --- |
| **LSTM forecaster** | `ml/prediction` | 48–72 h neighbourhood-scale `pm25` / `no2` forecasts | `best_model.pt`, `prediction_manifest.json` |
| **Random Forest classifier** | `ml/forest` | Health risk levels (low / moderate / high) and red zones | `model.joblib`, `red_zones.geojson` |

Both models consume the **same unified training dataset** built by `ml/data` from ingested air quality, historized weather, Sentinel indicators, OSM, and Eurostat sidecars.

Deep dives:

- [Dataset pipeline](Dataset.md) — sources, quality gates, parquet layout
- [LSTM forecasting](Prediction.md) — architecture, hyperparameters, export bundle
- [Statistical downscaling](Downscaling.md) — neighbourhood AQ + LabGeo/EEA validation
- [Random Forest risk classification](RiskClassification.md) — labels, scoring, NGSI-LD mapping
- [ML libraries](Libraries.md) — which ML libraries are used for which purpose

## End-to-end workflow

```mermaid
flowchart LR
  ING[Ingestion pipelines]
  DB[(TimescaleDB + Garage)]
  BUILD[build-dataset]
  DS[train/val/test.parquet]
  LSTM[train-lstm]
  RF[train-rf]
  SCORE[score-rf]
  INFER[run-inference]
  PUB[Scorpio + TimescaleDB]
  ING --> DB --> BUILD --> DS
  DS --> LSTM
  DS --> RF --> SCORE
  LSTM --> INFER
  RF --> INFER
  INFER --> PUB
```

1. **Ingest** environmental observations and sidecars.
2. **Build** the unified dataset (parquet splits + manifest).
3. **Train** one or both models.
4. **Evaluate / score** and inspect artifacts (CLI, REST API, or dashboard).
5. **Run inference** and optionally **publish** LSTM forecasts and RF risk scores as NGSI-LD entities (CLI, REST API, or cron).

## Prerequisites

| Requirement | Why |
| --- | --- |
| `make infra.up migrate` | Postgres/TimescaleDB, Garage, Scorpio |
| Ingestion pipelines | Air-quality rows and covariates for dataset build |
| Python env | `make install` (includes `ml/requirements.txt` and PyTorch) |
| Keycloak (API / dashboard) | ML routes require a JWT with `researcher` or `admin` |
| Ingested weather history | `WeatherObserved` rows from the CAMS pipeline or backfill (TimescaleDB, Garage fallback) |

Minimum viable data for **LSTM** training (defaults `lookback_steps=24`, `forecast_steps=12`):

- At least **36 train rows per pilot** (Nestos, Sandanski) after the 70/15/15 chronological split
- **50+ training windows per pilot** recommended for stable results
- In practice: **months** of 6-hourly `AirQualityObserved` history, not just a few seeded entities

**Random Forest** is more forgiving on row count but still needs a non-empty train split with valid feature columns.

## Step 1 — Ingest data

```bash
make infra.up migrate
make pipelines.all
```

Or run individual graphs (`make pipelines.cams`, `make pipelines.eea`, …). See `storage/pipelines/README.md`.

Verify air-quality history exists:

```bash
# REST (with JWT)
curl -s -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/ngsi-ld/history?entity_type=AirQualityObserved&limit=10"
```

Optional: seed demo entities and verify historization via the REST API (`POST /api/ngsi-ld/seed`, `GET /api/ngsi-ld/history`) or Scorpio subscriptions.

## Step 2 — Build the training dataset

### CLI

```bash
make ml.build-dataset
```

Equivalent:

```bash
python -m ml build-dataset \
  --start 2024-01-01T00:00:00Z \
  --end 2026-06-01T00:00:00Z \
  --output .geotwin/data/processed/training
```

### REST API

`POST /api/ml/datasets/build` (admin role)

```json
{
  "pilot_cases": ["nestos", "sandanski"],
  "freq": "6h",
  "strict_quality": false
}
```

### Dashboard

Open **ML jobs** (`/ml`) → **Build training dataset**.

### Output artifacts

| Path | Description |
| --- | --- |
| `.geotwin/data/processed/training/train.parquet` | Train split (per pilot, chronological) |
| `.geotwin/data/processed/training/val.parquet` | Validation split |
| `.geotwin/data/processed/training/test.parquet` | Test split |
| `.geotwin/data/processed/training/scaler.joblib` | `StandardScaler` fit on train features |
| `.geotwin/data/processed/training/dataset_manifest.json` | Row counts, feature list, warnings |

Check build success:

```bash
python -m ml build-dataset   # prints train/val/test row counts
# or
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/ml/datasets/status
```

Inspect `row_counts` in the manifest. If `train` is in single digits per pilot, training will fail — go back to Step 1.

## Step 3 — Train models

### LSTM forecaster (48–72 h pollution)

**CLI**

```bash
python -m ml train-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --output .geotwin/data/processed/models/lstm \
  --lookback-steps 24 \
  --forecast-steps 12 \
  --epochs 100
```

`train-lstm` runs evaluation and writes the production bundle automatically.

**REST API** — `POST /api/ml/models/lstm/train` (admin)

```json
{
  "lookback_steps": 24,
  "forecast_steps": 12,
  "max_epochs": 100
}
```

**Dashboard** — ML jobs → **Train LSTM**.

**Status** — `GET /api/ml/models/lstm/status` or dashboard artifact card.

| Artifact | Location |
| --- | --- |
| `best_model.pt` | `.geotwin/data/processed/models/lstm/` |
| `training_meta.json` | Epoch history, best validation RMSE |
| `prediction_manifest.json` | Model metadata + evaluation summary |
| `evaluation_report.json` | Per-split RMSE/MAE at 48h and 72h horizons |

Optional follow-ups:

```bash
python -m ml tune-lstm      # hyperparameter search
python -m ml evaluate-lstm  # re-run metrics on existing checkpoint
python -m ml backtest-lstm  # rolling-origin backtest on test split
```

### Random Forest risk classifier

**CLI**

```bash
make ml.train
# or
python -m ml train-rf \
  --dataset-dir .geotwin/data/processed/training \
  --output .geotwin/data/processed/models/random_forest
```

**REST API** — `POST /api/ml/models/random-forest/train` (admin)

```json
{
  "n_estimators": 200,
  "max_depth": 12,
  "random_state": 42
}
```

**Dashboard** — ML jobs → **Train risk classifier**.

**Status** — `GET /api/ml/models/random-forest/status` (reads `metrics.json`).

## Model verification

After training, run the unified quality gate before publishing or promoting a model version:

```bash
# Random Forest (health risk) — fixture mode for CI / offline
python -m ml verify-model --model random-forest-risk --fixtures

# Live fairness + EEA validation
make ml.verify-model.live

# LSTM forecaster (fairness is skipped; EEA still runs unless --skip-eea)
python -m ml verify-model --model lstm-forecast --fixtures --skip-fairness
```

Reports are written under `.geotwin/ml/quality-reports/` (`quality_report.json` + markdown per run, plus `quality_report_latest.json`).

Optional flags:

| Flag | Purpose |
| --- | --- |
| `--fail-on-warnings` | Fail when training metrics contain warnings |
| `--promote-on-pass` | Promote the registry version to `production` when all gates pass |
| `--version N` | Registry version to promote (default: latest) |
| `--skip-fairness` | Skip geographic/demographic fairness checks |
| `--skip-eea` | Skip EEA station validation |

Verification thresholds (env):

| Variable | Applies to | Default |
| --- | --- | --- |
| `ML_OPS_RF_MIN_VAL_ACCURACY` | RF val gate | `0.5` |
| `ML_OPS_LSTM_MAX_VAL_RMSE` | LSTM val RMSE | unset (present-only) |
| `ML_OPS_MIN_TEST_F1` | RF test split | unset (no gate) |
| `ML_OPS_MAX_TRAIN_TEST_GAP` | RF generalization | unset (no gate) |
| `ML_OPS_MIN_HIGH_RISK_RECALL` | RF high-risk recall | unset (no gate) |
| `ML_OPS_FAIL_ON_TRAINING_WARNINGS` | All models | `false` |

`--promote-on-pass` uses the same production gates as `python -m ml ops promote`.

## Step 4 — Use model outputs

### LSTM — forecasts and evaluation

After training, read metrics from the model directory:

```bash
cat .geotwin/data/processed/models/lstm/evaluation_report.json
cat .geotwin/data/processed/models/lstm/prediction_manifest.json
```

Re-evaluate without retraining:

```bash
python -m ml evaluate-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/lstm
```

Or `POST /api/ml/models/lstm/evaluate` / `POST /api/ml/models/lstm/backtest`.

### Production inference and publish

After a trained LSTM bundle exists (`model_scripted.pt` in the model directory), run the inference pipeline to generate 48h/72h forecasts and publish them as NGSI-LD `AirQualityObserved` entities with `isForecast=true` and `forecastHorizonHours` set. Publishing is implemented in `ml/inference/publish.py` and orchestrated by `ml/inference/orchestrator.py`.

**CLI**

```bash
python -m ml run-inference --mode full --publish
```

Modes: `full` (LSTM + RF), `lstm` (forecasts only), `rf` (risk scores only). Omit `--publish` for a dry run that writes an inference run record without upserting to Scorpio.

**REST API** — `POST /api/ml/inference/run` (admin, full pipeline)

```json
{
  "publish": true,
  "check_alerts": true
}
```

Forecast-only: `POST /api/ml/inference/forecast`. RF-only: `POST /api/ml/inference/score`.

**Status** — `GET /api/ml/inference/status` (model availability, latest run, next cron slot) or `GET /api/ml/inference/runs`.

Each published forecast becomes an `AirQualityObserved` entity with `dataSource=forecast`, local id `forecast-{pilot_case}-{horizon}h`, and `dateObserved` at the forecast valid time. Entities are upserted to Scorpio (when configured) and historized in TimescaleDB with source `ml-inference`. See [Prediction.md](Prediction.md#production-inference-and-publish) and [AirQualityObserved](../smart-data-models/AirQualityObserved.md).

### Random Forest — scoring and red zones

Score a split and export GeoJSON for high-risk areas:

```bash
python -m ml score-rf \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest \
  --split test
```

Or `POST /api/ml/models/random-forest/score`:

```json
{ "split": "test" }
```

**Outputs** (under the model or score output directory):

| File | Use |
| --- | --- |
| `risk_scores.parquet` | All rows with `predicted_risk_level` and `vulnerability_score` (0–1) |
| `red_zones.geojson` | Point features where risk is **high** — map overlays, WFS, further analysis |
| `metrics.json` | Accuracy, precision/recall, confusion matrix, feature importance |

`vulnerability_score` aligns with NGSI-LD `vulnerabilityScore` on `PointOfInterest` entities. See [RiskClassification.md](RiskClassification.md).

Evaluate classification metrics:

```bash
python -m ml evaluate-rf \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest
```

## Dashboard quick reference

| Page | URL | What to do |
| --- | --- | --- |
| ML jobs | `/ml` | Build dataset, train/tune/evaluate LSTM and RF, check artifact status |
| Home | `/` | Platform overview stats (dataset counts, model trained/not trained) |
| Operator tools | `/tools` | CAMS history gaps and targeted backfill |
| System health | `/health` | Data volume checks and remediation actions |

Admin role is required for **build dataset** and **train** actions. Researchers can read job lists and artifact status.

## REST API summary

| Method | Path | Role | Action |
| --- | --- | --- | --- |
| `GET` | `/api/ml/jobs` | authenticated | List batch job endpoints |
| `POST` | `/api/ml/datasets/build` | admin | Build training dataset |
| `GET` | `/api/ml/datasets/status` | authenticated | Dataset manifest status |
| `POST` | `/api/ml/models/lstm/train` | admin | Train LSTM |
| `POST` | `/api/ml/models/lstm/tune` | admin | Tune LSTM |
| `POST` | `/api/ml/models/lstm/evaluate` | admin | Evaluate LSTM |
| `POST` | `/api/ml/models/lstm/backtest` | admin | Backtest LSTM |
| `GET` | `/api/ml/models/lstm/status` | authenticated | LSTM artifact status |
| `POST` | `/api/ml/models/random-forest/train` | admin | Train Random Forest |
| `POST` | `/api/ml/models/random-forest/evaluate` | admin | Evaluate classifier |
| `POST` | `/api/ml/models/random-forest/score` | admin | Score + `red_zones.geojson` |
| `GET` | `/api/ml/models/random-forest/status` | authenticated | RF metrics status |
| `POST` | `/api/ml/inference/run` | admin | Run full inference pipeline |
| `POST` | `/api/ml/inference/forecast` | admin | LSTM forecast inference |
| `POST` | `/api/ml/inference/score` | admin | RF risk scoring inference |
| `GET` | `/api/ml/inference/status` | authenticated | Model availability and latest run |
| `GET` | `/api/ml/inference/runs` | authenticated | List inference run history |
| `GET` | `/api/ml/inference/runs/{run_id}` | authenticated | Inference run detail |
| `GET` | `/api/ml/ops/runs` | authenticated | List MLOps experiment runs |
| `GET` | `/api/ml/ops/models/{name}/versions` | authenticated | List registered model versions |
| `POST` | `/api/ml/ops/models/{name}/versions/{version}/promote` | admin | Promote model version |

OpenAPI: http://localhost:8000/docs

## MLOps lifecycle

GeoTwin ships a **native model registry** in `ml/ops/` (SQLite + filesystem under `.geotwin/ml/`). No external MLflow server is required.

### What gets tracked

| Layer | Path | Contents |
| --- | --- | --- |
| Registry DB | `.geotwin/ml/registry.db` | Experiments, runs, metrics, model versions, stages |
| Run artifacts | `.geotwin/ml/runs/<run_id>/` | `run.json`, copied training artifacts |
| Registered versions | `.geotwin/ml/models/<name>/versions/<n>/` | Immutable model snapshots |
| Production alias | `.geotwin/data/processed/models/lstm/` or `random_forest/` | Synced on production promotion |

Registered models: `lstm-forecast`, `random-forest-risk`. Stages: `none` → `staging` → `production`.

Version numbers are allocated inside a single SQLite transaction (`BEGIN IMMEDIATE`) with retry on `UNIQUE(model_name, version)` conflicts. Artifacts are copied to a staging UUID directory, then renamed to `versions/<n>/` after the version is assigned.

Training via CLI or REST automatically opens an MLOps run, logs params/metrics, and registers a new version.

### CLI

```bash
# List experiment runs
python -m ml ops list-runs --experiment lstm-forecast

# List registered versions
python -m ml ops list-versions --model lstm-forecast

# Promote to production (quality gates apply)
python -m ml ops promote --model lstm-forecast --version 2 --stage production

# Promote to staging without gates (manual review)
python -m ml ops promote --model lstm-forecast --version 2 --stage staging
```

### REST

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| `GET` | `/api/ml/ops/runs` | researcher+ | List experiment runs |
| `GET` | `/api/ml/ops/models/{name}/versions` | researcher+ | List registered versions |
| `POST` | `/api/ml/ops/models/{name}/versions/{version}/promote` | admin | Promote version to staging/production |

Train responses now include `run_id` and `model_version`.

### Dashboard

Open **MLOps** (`/mlops`) to browse experiment runs, inspect registered versions, and promote models to staging or production (admin). Training jobs remain on **ML jobs** (`/ml`).

### Promotion gates (env)

| Variable | Default | Model |
| --- | --- | --- |
| `ML_OPS_LSTM_MAX_VAL_RMSE` | unset (no gate) | LSTM production promotion |
| `ML_OPS_RF_MIN_VAL_ACCURACY` | `0.5` | Random Forest production promotion |

Production promotion copies registered artifacts into the canonical model directory so existing status endpoints keep working.

## Default paths

All runtime artifacts live under `.geotwin/` (gitignored):

| Artifact | Path |
| --- | --- |
| Training dataset | `.geotwin/data/processed/training/` |
| LSTM model | `.geotwin/data/processed/models/lstm/` |
| Random Forest model | `.geotwin/data/processed/models/random_forest/` |
| MLOps registry | `.geotwin/ml/` |
| Inference run records | `.geotwin/ml/inference-runs/` |

## Scheduling

Cron jobs in `cron/schedules.py`:

| Job ID | Schedule (UTC) | Command |
| --- | --- | --- |
| `ml-dataset` | Daily 06:00 | `python -m ml build-dataset --strict` |
| `ml-train` | Mondays 06:30 | `python -m ml train-rf` |
| `ml-forecast` | Daily 06:30 | `python -m ml run-inference --mode full --publish` |
| `ml-score` | Mondays 07:00 | `python -m ml run-inference --mode rf --publish` |

```bash
make cron.start
make cron.run-now JOB=ml-dataset
make cron.run-now JOB=ml-train
make cron.run-now JOB=ml-forecast
make cron.run-now JOB=ml-score
```

LSTM training is not on the default cron schedule; run it manually or add a job after dataset builds stabilize. Daily `ml-forecast` publishes LSTM forecasts and RF risk scores; weekly `ml-score` re-publishes RF scores after Monday retraining.

## Troubleshooting

| Error / symptom | Likely cause | Fix |
| --- | --- | --- |
| `No air-quality observations available` on build | Empty TimescaleDB + Garage | Run `make pipelines.all`; check NGSI-LD history |
| `No training sequence windows available` | Too few rows per pilot for LSTM windows | Ingest more data; check `dataset_manifest.json` `row_counts`; need ~36+ train rows per pilot minimum |
| `eval_horizons must be within 1..forecast_steps` | `forecast_steps` &lt; 12 with default horizons | Use `forecast_steps: 12` (or code must adjust horizons — not exposed in API today) |
| `Missing dataset artifacts` | Dataset not built | Run Step 2 first |
| `train: only N training windows` (warning) | Sparse but non-zero data | Extend date range; more CAMS history |
| LSTM status `exists: false` | Training never succeeded | Fix data, then re-run train |
| RF score fails | Model not trained | Run `train-rf` first |

### Checking whether you have enough data

1. `GET /api/ml/datasets/status` → `row_counts.train` (want **50+** per pilot ideally)
2. `GET /api/ngsi-ld/history?entity_type=AirQualityObserved&limit=20`
3. Home page → **NGSI-LD entity types** (live vs historized counts)

## Tests

```bash
pytest tests/test_ml_train.py tests/test_ml_prediction.py -v
```

Synthetic tests do not require a live database.
