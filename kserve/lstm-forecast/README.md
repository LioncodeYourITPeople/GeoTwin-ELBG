# GeoTwin LSTM pollution forecast

Encoder-decoder LSTM that forecasts neighbourhood-scale PM2.5, NO₂, PM10, and O₃ for Nestos and Sandanski. The production model uses a 24-step lookback and a 12-step forecast on 6-hourly data (48–72 h horizons). This service runs the TorchScript module exported by `ml/prediction/export.py`.

This package is the Marketplace form of `ml/prediction`. The model was trained outside the EU LDT AI Notebook, so it ships as a KServe custom container the notebook can deploy.

## Runtime

| Field | Value |
| --- | --- |
| Framework | PyTorch TorchScript (`model_scripted.pt`) |
| Version | torch >= 2.2 |
| Endpoint | `/v2/models/lstm-forecast/infer` |
| Protocol | KServe V2 |
| Licence | EUPL-1.2 |
| Image | `ain-registry-int.ldttoolbox.app/user1/ai-models-registry/geotwin-lstm-forecast:v1` |

## Inputs and outputs

Send one V2 input named `features` (`FP32`) with shape `[batch, lookback, n_features]`. Values are the **scaled** window that `ml.inference.lstm.run_lstm_forecast` passes to `load_scripted_model` after `scale_features`. Lookback, feature names, and target names come from `prediction_manifest.json`.

The sample payload is a `[1, 4, 4]` window so the contract is visible without a full training bundle. Replace that shape with the exported model's lookback and feature count before production calls.

The response has:

- `forecast` (`FP32`): shape `[batch, forecast_steps, n_targets]`
- `forecast_json` (`BYTES`): the same tensor plus `target_columns` (default `pm25`, `no2`, `pm10`, `o3`)

## Artefact

Copy the export bundle into `artifacts/` before building the image:

- `artifacts/model_scripted.pt`
- `artifacts/prediction_manifest.json`

The container image is the resolvable artefact (the same pattern as VuLens). [`model_deploy.yml`](model_deploy.yml) points KServe at that image.

## Hardware

A sample window finished in 35 ms on CPU in the local V2 check. No GPU is required. The InferenceService requests 1 CPU and 1Gi, with limits of 2 CPU and 2Gi, which covers loading the PyTorch runtime.

## Provenance

Trained by `python -m ml train-lstm` on the unified dataset built from ingested air quality, weather, Sentinel indicators, OSM, and Eurostat sidecars. See `docs/ml/Prediction.md`.

## Run locally

```bash
make check
make bd
make publish
```

`make check` traces a tiny encoder-decoder, curls `/v2/models/lstm-forecast/infer`, and checks the forecast against `load_scripted_model`. `make bd` uses Cloud Native Buildpacks when `pack` is installed, otherwise Docker. `make publish` pushes only when Docker is already logged in to the AI Notebook registry.
