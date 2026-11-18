---
title: "Training and using ML models"
description: "Admin guide: build training data, train models, and promote versions."
tags: [user-manual, en]
order: 60
minRole: "admin"
---

# Training and using ML models

This guide is for **administrators** who can run machine-learning (ML) jobs. It walks through building training data, training the models, promoting a version, and using the results in GeoTwin.

Training jobs and model promotion require the **admin** role. Other signed-in users can view status on the ML pages but cannot start training.

## What you will train

| Model | Where you run it | What it produces |
| --- | --- | --- |
| **LSTM forecaster** | **ML jobs** → **LSTM** | Short-term (48–72 hour) air quality forecasts |
| **Random Forest risk classifier** | **ML jobs** → **Risk classifier** | Health risk levels (low / moderate / high) and red-zone overlays |

Both models use the same **training dataset**, which you build first.

## Before you start

1. Sign in with an account that has the **admin** role.
2. Confirm that air quality and related data have been ingested for your pilots (Nestos and/or Sandanski). If the training dataset later shows very few train rows, go back to data ingestion or ask your technical coordinator.
3. Open **Machine learning → ML jobs** from the menu.

On the ML jobs page, check the three **artifact** cards at the top (training dataset, LSTM, Random Forest). Use **Refresh artifacts** after each major step.

## Step 1 — Build the training dataset

1. Open **ML jobs** (`/ml`).
2. Select the **Dataset** tab.
3. Review the default request body if shown (pilot cases, frequency, quality gates). Defaults are usually fine for a first run.
4. Select **Run** next to **Build training dataset**.
5. Wait for the job to finish — this can take several minutes.
6. Select **Refresh artifacts** and confirm the **Training dataset** card shows as ready, with train / validation / test row counts.

If training rows are very low (for example only a handful per pilot), stop and improve ingested history before training. LSTM training needs enough time series history to form lookback windows.

## Step 2 — Train the LSTM forecaster

1. Stay on **ML jobs** and open the **LSTM** tab.
2. Select **Run** next to **Train LSTM**.
3. Wait for training to complete (this often takes longer than the dataset build).
4. Refresh artifacts and confirm the **LSTM forecaster** card is ready (version, metrics, or trained timestamp).

Optional follow-ups on the same tab:

- **Tune LSTM** — search for better hyperparameters, then re-export.
- **Evaluate LSTM** — recalculate metrics on an existing model.
- **Backtest LSTM** — rolling check on the held-out test period.

## Step 3 — Train the risk classifier

1. Open the **Risk classifier** tab.
2. Select **Run** next to **Train risk classifier**.
3. Refresh artifacts and confirm the **Random Forest risk classifier** card is ready.

Optional follow-ups:

- **Evaluate classifier** — classification metrics on train / validation / test.
- **Score red zones** — export vulnerability scores and a red-zones map file for high-risk areas.

## Step 4 — Review and promote in MLOps

Training automatically records an experiment run and registers a model version.

1. Open **Machine learning → MLOps** (`/mlops`).
2. On **Experiment runs**, confirm the new run appears with parameters and metrics.
3. On **Model registry**, find the model (`lstm-forecast` or `random-forest-risk`) and the new version.
4. Promote when you are satisfied:
   - **Staging** — for review without making it the live production bundle.
   - **Production** — makes this version the one used by downstream forecasting and scoring (quality gates may apply).

Only administrators can promote. Prefer promoting after evaluate / backtest looks acceptable.

## Step 5 — Use the trained models

After models exist (and ideally after a production promotion), you can use them as follows.

### Forecasts and map / analytics

Published forecasts and risk scores appear as advisory outputs on the **map**, **analytics**, and related views. Production publishing is often scheduled automatically; your deployment may also expose inference through the API or operations tooling. If forecasts are missing after training, check **System health**, ML artifact readiness on **Analytics**, or ask your coordinator whether the inference schedule is running.

### What-if scenarios

1. Open **Scenarios**.
2. Confirm model readiness indicators if shown.
3. Define your baseline and policy levers, then run the scenario.
4. Compare projected air quality / risk changes against the baseline.

Any authenticated role can run scenarios; they rely on the trained models behind the scenes. See [Scenario planning](scenario-planning.md) for the end-user flow.

### Sensitivity analysis

Open **Scenarios → Sensitivity analysis** to see which levers matter most. This also uses the ML stack once models are available.

### Proposals and human review

High-risk alerts may create **proposals** for municipal review. AI outputs remain advisory — operators approve, adapt, or reject them. See [AI transparency](ai-transparency.md).

## Recommended order (checklist)

1. Ingest / verify historical data  
2. **Build training dataset**  
3. **Train LSTM** (optional: evaluate / backtest)  
4. **Train risk classifier** (optional: evaluate / score red zones)  
5. Review runs on **MLOps** and **promote** to staging, then production  
6. Confirm forecasts / scenarios / map outputs  

## If something goes wrong

| Symptom | What to try |
| --- | --- |
| Run button disabled / “requires admin” | Sign in with an admin account |
| Dataset build fails or status stays empty | Confirm ingestion and pilot history; refresh artifacts |
| LSTM training fails with “not enough windows” | Rebuild dataset after more history is available |
| RF score fails | Train the risk classifier first |
| No runs on MLOps | Complete a successful train job first |
| Scenarios say models are not ready | Finish Steps 1–3 (and promote if your site expects production artifacts) |

## Related guides

- [Scenario planning](scenario-planning.md) — using models in what-if tools  
- [AI transparency](ai-transparency.md) — limitations and human oversight  
- [Getting started](getting-started.md) — finding ML jobs in the menu  
