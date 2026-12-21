---
title: "LDT Toolbox Marketplace listing"
description: "How GeoTwin code, algorithms, and models are packaged for the EU LDT Toolbox Marketplace."
tags: [marketplace, ldt, kserve]
order: 40
---

# LDT Toolbox Marketplace listing

GeoTwin-ELBG publishes its own code, algorithms, and trained models on the [EU LDT Toolbox Marketplace](https://interoperable-europe.ec.europa.eu/collection/ldttoolbox/solution/eu-ldt-marketplace). This page is the catalogue card for that publication. The licence is **EUPL v1.2** (see the repository `LICENSE`).

Upstream Toolbox components that already live in the Marketplace are not published again:

- VuLens / NEVULA (`eu_ldt_vulnerability_mitigation`) is already a KServe model.
- The Data Modeller (`eu_ldt_data_modeller`) publishes schemas through its own **Submit to Marketplace** action. GeoTwin NGSI-LD presets are seeded locally; see [Data-Modeller.md](../platform/Data-Modeller.md) for the manual Marketplace checklist.

## Use case

Nestos (Greece) and Sandanski (Bulgaria) need a neighbourhood view of air-quality health risk over the next two to three days. GeoTwin ingests air quality, weather, Sentinel indicators, OSM, and Eurostat sidecars, then:

1. Forecasts PM2.5, NO₂, PM10, and O₃ with an encoder-decoder LSTM.
2. Classifies health risk as low, moderate, or high with a Random Forest that does not see the current pollutant reading.
3. Downscales CAMS fields, runs what-if and Sobol sensitivity, and checks geographic fairness.

A second city can reuse the containers and the KServe manifests without taking the Nestos or Sandanski databases.

## Models

These models were trained in GeoTwin, not inside the EU LDT AI Notebook. Each one is a KServe custom container with a V2 inference route, an `InferenceService` manifest, and a model card.

| Model | Endpoint | Card |
| --- | --- | --- |
| `lstm-forecast` | `/v2/models/lstm-forecast/infer` | [kserve/lstm-forecast](../../kserve/lstm-forecast/README.md) |
| `random-forest-risk` | `/v2/models/random-forest-risk/infer` | [kserve/random-forest-risk](../../kserve/random-forest-risk/README.md) |

The container image is the artefact the notebook resolves (the same pattern as VuLens). Copy the trained `artifacts/` bundle in before `make bd`. Image names:

- `ain-registry-int.ldttoolbox.app/user1/ai-models-registry/geotwin-lstm-forecast:v1`
- `ain-registry-int.ldttoolbox.app/user1/ai-models-registry/geotwin-random-forest-risk:v1`

Apply the matching `model_deploy.yml` after the image is in the registry. The notebook can then open the model and call the V2 route.

## Algorithms and platform code

These are not inference models. They are published as this repository, under EUPL v1.2, with the guides below.

| Asset | Where | What it does |
| --- | --- | --- |
| Platform | `docker compose up -d --build` | API, dashboard, Postgres, Garage, Scorpio, Keycloak |
| Statistical downscaling | `ml/downscaling`, [Downscaling](../ml/Downscaling.md) | Neighbourhood air quality from CAMS plus covariates |
| What-if scenarios | `ml/whatif`, [WhatIf](../ml/WhatIf.md) | Intervention effects on the forecast and risk score |
| Sobol sensitivity | `ml/sensitivity` | Which inputs move the forecast |
| Fairness | `ml/fairness`, [Fairness](../ml/Fairness.md) | Geographic and demographic coverage of the risk score |

Source for this listing: the GeoTwin-ELBG git repository that contains this file.

## Deploy

Platform:

```bash
docker compose up -d --build
```

One model, from its directory (for example `kserve/lstm-forecast`):

```bash
make check
make bd
docker login ain-registry-int.ldttoolbox.app
make push
kubectl apply -f model_deploy.yml
```

`make check` curls the V2 route and compares it with the in-process inference used by the API. `make bd` builds the image with Cloud Native Buildpacks when `pack` is installed, and with Docker otherwise.

## Publish

`make publish` in a model directory pushes the image only when Docker already has credentials for `ain-registry-int.ldttoolbox.app`. Without those credentials the image stays local. After a successful push, open the model in the EU LDT AI Notebook and use **Publish to Marketplace** in the KServe Models app. That step needs the Toolbox `tool8-marketplace` client configured for the notebook environment.
