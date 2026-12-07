# GeoTwin health-risk Random Forest

Neighbourhood health-risk classifier for Nestos and Sandanski. It maps weather, seasonality, and other non-pollutant context features to `low`, `moderate`, or `high` risk. Pollutant readings are labels, not inputs, so the score is not a copy of the current PM2.5 or NO2 value.

This package is the Marketplace form of `ml/forest`. The model was trained outside the EU LDT AI Notebook, so it ships as a KServe custom container the notebook can deploy.

## Runtime

| Field | Value |
| --- | --- |
| Framework | scikit-learn `RandomForestClassifier`, `model.joblib` |
| Version | scikit-learn >= 1.5 |
| Endpoint | `/v2/models/random-forest-risk/infer` |
| Protocol | KServe V2 |
| Licence | EUPL-1.2 |
| Image | `ain-registry-int.ldttoolbox.app/user1/ai-models-registry/geotwin-random-forest-risk:v1` |

## Inputs and outputs

Send one V2 input named `records` (`BYTES`). Each element is a JSON object whose keys are the `feature_columns` list in `metrics.json`. The sample uses `temperature`, `relative_humidity`, `wind_speed`, `hour_sin`, and `hour_cos`. A production bundle uses whatever columns training stored in `metrics.json`.

Scoring matches `ml.forest.score.score_risk_zones`: class name `low` / `moderate` / `high`, and a vulnerability score of `0 * P(low) + 0.5 * P(moderate) + 1 * P(high)`.

The response has:

- `predictions` (`BYTES`): a JSON list with `predicted_risk_level`, `vulnerability_score`, and `probabilities`
- `vulnerability_score` (`FP32`): one score per record

## Artefact

Copy the trained bundle into `artifacts/` before building the image:

- `artifacts/model.joblib`
- `artifacts/metrics.json` with `feature_columns`

The container image is the resolvable artefact (the same pattern as VuLens). [`model_deploy.yml`](model_deploy.yml) points KServe at that image.

## Hardware

A sample predict finished in 33 ms on CPU in the local V2 check. The InferenceService requests 1 CPU and 512Mi, with limits of 2 CPU and 1Gi.

## Provenance

Trained by `python -m ml train-rf` on the unified air-quality dataset for Nestos and Sandanski (`ml/data`). Labels are WHO/EU-inspired PM2.5 and NO2 bands, with an optional demographic boost. See `docs/ml/RiskClassification.md`.

## Run locally

```bash
make check
make bd
make publish
```

`make check` trains a tiny stand-in, curls `/v2/models/random-forest-risk/infer`, and checks the response against `score_risk_zones`. `make bd` uses Cloud Native Buildpacks when `pack` is installed, otherwise Docker. `make publish` pushes only when Docker is already logged in to the AI Notebook registry.
