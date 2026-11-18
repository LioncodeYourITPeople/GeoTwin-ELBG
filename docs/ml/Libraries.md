---
title: "ML libraries"
description: "Python ML and data libraries used in GeoTwin and their roles."
tags: [ml, dependencies]
order: 170
---

# ML libraries used in GeoTwin

Inventory of the machine-learning / data libraries GeoTwin depends on and what each one is used for. Runtime dependency list lives in [`ml/requirements.txt`](../../ml/requirements.txt).

| Library | Version | Purpose |
| --- | --- | --- |
| [PyTorch](https://pytorch.org) | `>=2.2` | Neural forecasting — LSTM model architecture, training, evaluation, inference, and attribution |
| [scikit-learn](https://scikit-learn.org) | `>=1.5` | Random Forest risk classifier, feature scaling, statistical downscaling, classification metrics |
| [SHAP](https://shap.readthedocs.io) | `>=0.46` | Model explainability — feature attributions for LSTM and Random Forest |
| [SALib](https://salib.readthedocs.io) | `>=1.5` | Global sensitivity analysis — Sobol indices for scenario / what-if studies |
| [geopandas](https://geopandas.org) | `>=1.0` | Spatial alignment — point-in-polygon enrichment of observations with GIS sidecars |
| [shapely](https://shapely.readthedocs.io) | via geopandas | Geometry primitives used by the alignment step |
| [joblib](https://joblib.readthedocs.io) | `>=1.4` | Model / scaler serialization (`.joblib` artifacts) |
| [pyarrow](https://arrow.apache.org) | `>=17.0` | Parquet backend for training-split I/O |
| [pandas](https://pandas.pydata.org) | `>=2.2` | Tabular data handling across the whole ML pipeline |
| [numpy](https://numpy.org) | `>=1.26` | Numerical arrays, sequence windows, scoring |

---

## PyTorch — LSTM forecaster

PyTorch backs the **48–72 h neighbourhood-scale `pm25` / `no2` forecaster** (Service 1).

| File | Use |
| --- | --- |
| `ml/prediction/model.py` | `EncoderDecoderLSTM` — sequence-to-sequence `nn.LSTM` encoder/decoder with `nn.Dropout` / `nn.Linear` layers |
| `ml/prediction/dataset.py` | `torch.utils.data.Dataset` / `DataLoader` for sequence windows |
| `ml/prediction/train.py` | Training loop (`torch` optimisers, loss, epoch tracking) |
| `ml/prediction/backtest.py` | Rolling-origin backtest on the test split |
| `ml/prediction/export.py` | TorchScript export / checkpoint bundle |
| `ml/inference/lstm.py` | Model reload for production inference |
| `ml/explainability/lstm_shap.py` | Gradient-based attributions on the network |

## scikit-learn — risk classifier, scaling, downscaling, metrics

The scikit-learn usage splits across four areas:

**Random Forest classifier** (`RandomForestClassifier`) — health-risk classification (low / moderate / high) and red zones:

- `ml/forest/train.py`, `ml/forest/score.py`, `ml/forest/evaluate.py`, `ml/forest/validate.py`, `ml/forest/risk.py`
- `ml/inference/risk.py` — risk scoring during production inference
- `ml/fairness/geographic.py` — geographic fairness analysis using a proxy classifier
- `ml/explainability/rf_shap.py` — the model SHAP explains

**Feature scaling** (`StandardScaler`) — standardised feature columns before training / inference:

- `ml/data/split.py`, `ml/data/dataset.py`, `ml/data/export.py`
- `ml/prediction/io.py`, `ml/inference/features.py`

**Statistical downscaling** (`Ridge`, `Pipeline`, `StandardScaler`):

- `ml/downscaling/model.py` — ridge regression for neighbourhood-level air quality estimates

**Metrics** (`accuracy_score`, `confusion_matrix`, `precision_recall_fscore_support`):

- `ml/forest/evaluate.py` — per-class precision / recall / F1, macro / weighted F1, confusion matrix

## SHAP — explainability

- `ml/explainability/rf_shap.py` — `shap.TreeExplainer` on the Random Forest (local + global attributions)
- `ml/explainability/lstm_shap.py` — `shap.GradientExplainer` on the LSTM encoder/decoder
- LSTM train/export writes `shap_background.npy` beside `best_model.pt`. At serve time the explainer loads that artifact, else samples from the current scaled windows, else zeros with a warning. `base_value` comes from the explainer expected value when available.
- Attribution results feed `ml/explainability/types.py` (`AttributionBundle`, `FeatureAttribution`)

## SALib — global sensitivity analysis

- `ml/sensitivity/sobol.py` — Sobol sampling (`SALib.sample.sobol`) and first/total-order indices (`SALib.analyze.sobol`) for parameter-sensitivity studies on scenarios / what-if runs.
- Interactive defaults are **OAT-only**; Sobol is opt-in (`--method sobol` / API body). Default `sobol_samples=64`. Saltelli sampling costs **N×(D+2)** full LSTM+RF evaluations.

## geopandas + shapely — spatial alignment

- `ml/data/align.py` — builds a `GeoDataFrame` (`crs=EPSG:4326`) from observation points and spatial sidecars; `shapely.geometry.Point` primitives; joins observations to pilot regions and OSM / Eurostat geographies before dataset assembly.

## joblib — model serialization

`.joblib` files are the on-disk format for trained artifacts:

- Random Forest models — `ml/forest/train.py`, `ml/inference/risk.py`
- `StandardScaler` — `ml/data/export.py`, `ml/data/dataset.py`, `ml/prediction/io.py`, `ml/downscaling/model.py`
- Reused by consumers — `ml/fairness/orchestrator.py`, `ml/prediction/io.py`, `ml/whatif/simulate.py`, `ml/sensitivity/evaluator.py`, `ml/inference/orchestrator.py`

## pyarrow — parquet I/O

Parquet is the storage format for dataset splits and scored output:

- `ml/data/export.py` — `train/val/test.parquet` splits
- `ml/data/dataset.py`, `ml/prediction/io.py` — `read_parquet` reload
- `ml/forest/score.py` — `risk_scores.parquet`
- `ml/downscaling/pipeline.py`, `ml/validation/report.py` — downscaling grids and EEA reference pairs

## pandas + numpy — general data handling

Used throughout `ml/` for data assembly, cleaning, feature engineering, sequence windowing, metric computation, and scenario perturbation. Nearly every module under `ml/` imports them (see `ml/data/*`, `ml/prediction/*`, `ml/sensitivity/*`, `ml/whatif/*`, `ml/fairness/*`, `ml/downscaling/*`).
