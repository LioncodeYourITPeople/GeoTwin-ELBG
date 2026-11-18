---
title: "LSTM pollution forecasting"
description: "48–72 h neighbourhood-scale PM2.5 / NO2 forecaster in ml/prediction."
tags: [ml, lstm, forecast]
order: 120
---

# LSTM pollution forecasting (`ml/prediction`)

> **Start here:** [Training and using ML models](README.md) — end-to-end guide.

The `ml/prediction` package implements **Service 1 core**: an encoder–decoder LSTM that forecasts neighbourhood-scale air pollution **48–72 hours ahead** from the unified training dataset produced by [`ml/data`](Dataset.md).

Default targets are `pm25` and `no2` (μg/m³). The model is trained on 6-hourly sequences and evaluated with RMSE/MAE at the 48h and 72h horizons.

## Prerequisites

| Dependency | Purpose |
| --- | --- |
| Training dataset | `train/val/test.parquet`, `scaler.joblib`, `dataset_manifest.json` from `python -m ml build-dataset` |
| PyTorch | `torch>=2.2` (listed in `ml/requirements.txt`) |
| Sufficient history | Enough rows per pilot case to build sliding windows (see [Sequence windows](#sequence-windows)) |

Build the dataset first:

```bash
make infra.up migrate
make pipelines.all
make ml.build-dataset
```

See [Dataset.md](Dataset.md) for data-quality gates, source coverage, and troubleshooting.

### Minimum data for training

Each pilot case needs at least `lookback_steps + forecast_steps` rows in a split before any windows can be created. With defaults (`24 + 12 = 36` rows), a single window is possible; practical training needs many more.

| Check | Default threshold | Where |
| --- | --- | --- |
| Training windows | ≥ 50 recommended | `LstmConfig.min_train_windows` — emits a warning, does not abort |
| Validation windows | > 0 preferred | Early stopping uses train loss if validation is empty |

Production training typically requires months of ingested CAMS/air-quality history per pilot case, plus working meteorology features.

## Quick start

```bash
# 1. Build dataset (if not already done)
python -m ml build-dataset \
  --start 2024-01-01T00:00:00Z \
  --end 2026-06-01T00:00:00Z \
  --output .geotwin/data/processed/training

# 2. Train LSTM (evaluates and exports production bundle)
python -m ml train-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --output .geotwin/data/processed/models/lstm

# 3. Evaluate on held-out test split
python -m ml evaluate-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/lstm

# 4. Rolling-origin backtest on test windows
python -m ml backtest-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/lstm
```

Optional hyperparameter search:

```bash
python -m ml tune-lstm \
  --dataset-dir .geotwin/data/processed/training \
  --output .geotwin/data/processed/models/lstm
```

`train-lstm` and `tune-lstm` automatically run evaluation and write the [production bundle](#production-bundle) after training.

## CLI reference

### `train-lstm`

Trains the encoder–decoder LSTM with early stopping, then evaluates and exports artifacts.

| Flag | Default | Description |
| --- | --- | --- |
| `--dataset-dir` | `.geotwin/data/processed/training` | Directory with parquet splits and manifest |
| `--output` | `.geotwin/data/processed/models/lstm` | Checkpoint and export directory |
| `--lookback-steps` | `24` | Input window length (144h at 6h resolution) |
| `--forecast-steps` | `12` | Output horizon (72h at 6h resolution) |
| `--encoder-layers` | `2` | Stacked encoder LSTM layers |
| `--decoder-layers` | `2` | Stacked decoder LSTM layers |
| `--hidden-units` | `128` | LSTM hidden size |
| `--learning-rate` | `0.001` | Adam learning rate |
| `--batch-size` | `32` | Mini-batch size |
| `--epochs` | `100` | Maximum training epochs |
| `--patience` | `10` | Early-stopping patience (epochs) |
| `--seed` | `42` | Random seed |

### `tune-lstm`

Grid search over encoder/decoder depth, hidden units, and learning rate. Re-trains with the best configuration and exports the final bundle.

| Flag | Default | Description |
| --- | --- | --- |
| `--tune-epochs` | `50` | Max epochs per trial |
| `--tune-patience` | `8` | Early-stopping patience per trial |

Search space (code default in `TuneConfig`):

| Parameter | Values |
| --- | --- |
| `encoder_layers` | 1, 2, 3 |
| `decoder_layers` | 1, 2 |
| `hidden_units` | 64, 128, 256 |
| `learning_rate` | 1e-4, 5e-4, 1e-3 |

Objective: minimise validation `eval_horizon_rmse_mean` (mean RMSE at 48h and 72h horizons).

### `evaluate-lstm`

Runs inference on train, validation, and test sequence windows. Writes `evaluation_report.json` to `--model-dir`.

### `backtest-lstm`

Rolling-origin evaluation on every test window (one forecast origin per 6h step). Writes `backtest_report.json` to `--model-dir`.

## Architecture

```mermaid
flowchart TB
  subgraph dataset [Dataset artifacts]
    PQ[train/val/test.parquet]
    MAN[dataset_manifest.json]
    SCL[scaler.joblib]
  end
  subgraph seq [Sequence construction]
    WIN[Sliding windows per pilot_case]
  end
  subgraph model [EncoderDecoderLSTM]
    ENC[Encoder LSTM]
    DEC[Decoder LSTM autoregressive]
    OUT[pm25 + no2 per step]
  end
  subgraph artifacts [Output]
    CKPT[best_model.pt]
    TS[model_scripted.pt]
    PM[prediction_manifest.json]
  end
  PQ --> WIN
  MAN --> WIN
  WIN --> ENC --> DEC --> OUT
  OUT --> CKPT
  CKPT --> TS
  CKPT --> PM
  SCL --> PM
```

### Model design

`EncoderDecoderLSTM` (`ml/prediction/model.py`) is a sequence-to-sequence LSTM:

1. **Encoder** reads `[batch, lookback, n_features]` and produces hidden state `(h, c)`.
2. **Decoder** autoregressively generates `[batch, forecast_steps, n_targets]`.
3. During training, **teacher forcing** (default 0.5) feeds ground-truth targets as decoder inputs with some probability.
4. At inference, the decoder always uses its own previous prediction (teacher forcing = 0).

| Tensor | Shape | Notes |
| --- | --- | --- |
| Input features | `[B, lookback, F]` | Scaled columns from `dataset_manifest.json` → `feature_columns` |
| Output targets | `[B, forecast, T]` | Unscaled `pm25`, `no2` in μg/m³ |

Loss: `MSELoss` over all forecast steps. Optimizer: Adam. Checkpoint selection: lowest validation RMSE at eval horizons (falls back to train loss when validation windows are empty).

### Sequence windows

`ml/prediction/sequences.py` converts tabular splits into tensors:

- Rows are grouped by `pilot_case` — **no cross-pilot windows**.
- For each origin time `t`: `X = features[t-lookback:t]`, `y = targets[t:t+forecast]`.
- Windows with NaN targets are skipped.
- Feature NaN ratio above `feature_nan_threshold` (default 0.5) skips the window; otherwise features are zero-filled.

At 6h resolution:

| Step index | Wall-clock horizon |
| --- | --- |
| 8 | 48 hours |
| 12 | 72 hours |

`eval_horizons` uses **1-based step indices** (8 and 12 by default). Horizons beyond `forecast_steps` are silently dropped.

### Scaling convention

Only **features** are scaled (`StandardScaler` from the dataset build). **Targets remain in original units** so RMSE/MAE are directly interpretable in μg/m³. The production bundle copies `scaler.joblib` for inference-time feature scaling.

## Package layout

```
ml/prediction/
├── config.py       # LstmConfig, TuneConfig, DatasetPaths
├── io.py           # Manifest/scaler loading, JSON helpers
├── sequences.py    # Sliding-window construction
├── dataset.py      # PyTorch Dataset and DataLoader
├── model.py        # EncoderDecoderLSTM
├── train.py        # Training loop and early stopping
├── tune.py         # Hyperparameter grid search
├── metrics.py      # RMSE, MAE per target and horizon
├── backtest.py     # Evaluate and rolling backtest
└── export.py       # Production bundle export
```

## Output artifacts

### Training directory (`--output`)

| File | Description |
| --- | --- |
| `best_model.pt` | Best checkpoint (`state_dict`) by validation RMSE |
| `training_meta.json` | Hyperparameters, epoch history, best validation score |
| `tuning_results.json` | Grid-search trials (after `tune-lstm` only) |
| `evaluation_report.json` | Metrics on train/val/test (after `evaluate-lstm` or train) |
| `backtest_report.json` | Rolling backtest on test origins (after `backtest-lstm`) |

### Production bundle

Written by `export_model_bundle` after `train-lstm` / `tune-lstm`:

| File | Description |
| --- | --- |
| `model.pt` | PyTorch `state_dict` |
| `model_scripted.pt` | TorchScript traced model (inference-only wrapper) |
| `scaler.joblib` | Feature scaler (copied from dataset dir) |
| `prediction_manifest.json` | Model metadata, config, columns, training and evaluation metrics |

`prediction_manifest.json` includes:

- `model_version`, `trained_at`, `git_commit`
- Full `LstmConfig` snapshot
- `feature_columns`, `target_columns`, `pilot_cases`, `freq`
- Training history and evaluation report

Load TorchScript for inference:

```python
from pathlib import Path
from ml.prediction.export import load_scripted_model

model = load_scripted_model(Path(".geotwin/data/processed/models/lstm"))
# features: float tensor [1, lookback_steps, n_features]
predictions = model(features)  # [1, forecast_steps, n_targets]
```

## Evaluation metrics

`ml/prediction/metrics.py` reports:

| Section | Content |
| --- | --- |
| `overall` | RMSE, MAE across all steps; `eval_horizon_rmse_mean` at 48h/72h |
| `by_target` | Per-pollutant RMSE/MAE (`pm25`, `no2`) |
| `by_horizon` | Per-horizon RMSE/MAE with per-target breakdown |

Early stopping and tuning optimise `eval_horizon_rmse_mean`.

## Configuration (`LstmConfig`)

Programmatic defaults (`ml/prediction/config.py`):

| Field | Default | Description |
| --- | --- | --- |
| `lookback_steps` | 24 | Input sequence length |
| `forecast_steps` | 12 | Output sequence length |
| `eval_horizons` | `(8, 12)` | 1-based steps for 48h / 72h metrics |
| `encoder_layers` | 2 | Encoder depth |
| `decoder_layers` | 2 | Decoder depth |
| `hidden_units` | 128 | LSTM hidden size |
| `dropout` | 0.2 | Dropout after LSTM |
| `teacher_forcing` | 0.5 | Training-only decoder feedback |
| `learning_rate` | 1e-3 | Adam learning rate |
| `batch_size` | 32 | DataLoader batch size |
| `max_epochs` | 100 | Training epoch cap |
| `patience` | 10 | Early-stopping patience |
| `min_train_windows` | 50 | Warning threshold for small training sets |
| `feature_nan_threshold` | 0.5 | Max allowed NaN fraction in input window |

## End-to-end flow

```mermaid
flowchart LR
  BUILD["build-dataset"]
  TRAIN["train-lstm / tune-lstm"]
  EVAL["evaluate-lstm"]
  BT["backtest-lstm"]
  INFER["run-inference"]
  PUB["NGSI-LD publish"]
  BUILD --> TRAIN --> EVAL
  TRAIN --> BT
  TRAIN --> INFER --> PUB
```

## Production inference and publish

Forecast outputs are published as `AirQualityObserved` entities with `isForecast=true` and `forecastHorizonHours` of 48 or 72 (see [AirQualityObserved](../smart-data-models/AirQualityObserved.md)). Implementation lives in `ml/inference/`:

| Module | Role |
| --- | --- |
| `ml/inference/lstm.py` | Load TorchScript bundle, build `ForecastPoint` rows at 48h/72h |
| `ml/inference/publish.py` | Map points to NGSI-LD entities, upsert to Scorpio, historize in TimescaleDB |
| `ml/inference/orchestrator.py` | Coordinate feature build, LSTM/RF inference, publish, and optional alerts |

**CLI**

```bash
python -m ml run-inference --mode lstm --publish
```

**REST** — `POST /api/ml/inference/forecast` with `{ "publish": true }` (admin).

**Cron** — `ml-forecast` runs daily at 06:30 UTC with `--mode full --publish` (LSTM + RF). See [README.md](README.md#scheduling).

Published entities use local ids `forecast-{pilot_case}-{horizon}h`, `dataSource=forecast`, and source tag `ml-inference` in TimescaleDB historization. Run records are stored under `.geotwin/ml/inference-runs/`.

## Tests

```bash
pytest tests/test_ml_prediction.py -v
```

Covers sequence windowing, model shapes, metrics, mini training loop, TorchScript export roundtrip, tuning, and error handling for empty windows. Uses synthetic data — no live database required.

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `No training sequence windows available` | Too few rows per pilot for `lookback + forecast` | Widen date range; run ingestion pipelines; reduce `--lookback-steps` / `--forecast-steps` for experiments |
| `train: only N training windows (recommended >= 50)` | Sparse history | Backfill CAMS; extend `--start` / `--end` on `build-dataset` |
| `val: no sequence windows could be built` | Validation split shorter than window size | Increase data volume or adjust split ratios in `DatasetBuildConfig` |
| High RMSE / unstable training | Missing weather or heavy imputation | Fix meteorology loader; inspect `dataset_manifest.json` warnings |
| `Missing dataset artifacts` | Dataset not built | Run `python -m ml build-dataset` |
| `Checkpoint not found` | Training failed or wrong `--model-dir` | Check `training_meta.json` and CLI exit code |
| TorchScript trace warnings | Expected for dynamic RNN traces | Use `model.pt` + eager `EncoderDecoderLSTM` if trace issues arise in production |

## Related documentation

- [Dataset pipeline](Dataset.md) — upstream feature engineering and parquet export
- [AirQualityObserved](../smart-data-models/AirQualityObserved.md) — NGSI-LD schema for forecast entities
- [Project description](../Description.md) — Service 1 KPIs (48–72h forecasts, RMSE validation)
