---
title: "What-if scenario explorer"
description: "Service 2 policy sensitivity simulations on the Service 1 ML stack."
tags: [ml, scenarios, service-2]
order: 160
---

# What-If Scenario Explorer

The policy scenario explorer (`/scenarios`) lets municipal staff and researchers run **what-if simulations** against the Service 1 ML stack (LSTM air-quality forecast + Random Forest risk scoring).

## Workflow

1. **Define** — pick pilot cases, interventions, and forecast horizons (24/48/72 h). Use built-in templates or load a previous run definition.
2. **Run** — the dashboard checks model readiness, then calls `POST /api/ml/scenarios/run`.
3. **Review** — charts, map symbology, and impact tables show baseline vs scenario PM2.5, NO₂, and risk transitions.
4. **Compare** — select a baseline run and up to three scenarios for a side-by-side matrix and ranked summary.
5. **Export** — download CSV/JSON, open a printable decision brief, or follow the auto-created governance proposal link.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/ml/scenarios/readiness` | LSTM/RF artifact and dataset status |
| `GET` | `/api/ml/scenarios/interventions` | Schema-driven intervention types |
| `POST` | `/api/ml/scenarios/run` | Execute simulation (sync) |
| `GET` | `/api/ml/scenarios/runs` | List stored runs |
| `GET` | `/api/ml/scenarios/runs/{id}` | Run detail |
| `GET` | `/api/ml/scenarios/runs/{id}/export?format=csv\|json` | Download artifacts |
| `GET` | `/api/ml/scenarios/runs/{id}/brief` | HTML decision brief |
| `POST` | `/api/ml/scenarios/compare` | Compare runs |
| `POST` | `/api/ml/scenarios/compare/export?format=csv` | Comparison matrix CSV |

## Prerequisites

Train models and build the dataset before running scenarios:

```bash
make ml.dataset
make ml.train
```

If models are missing, the API returns **503** with an actionable message.

## Notes

- Results are **statistical estimates** from trained models, not physics-based CFD simulations.
- When `geometry` (GeoJSON Polygon or LineString) is present and feature rows have coordinates, perturbations apply to points inside the zone (or within a line buffer); otherwise the pilot-wide percent heuristic is used. Perturbation summary includes `spatial_coverage`.
- Twin Manager advertises `requiresGeometry: true` on traffic, greening, industrial, and road-closure levers via `GET /api/tm/platform/options`.
- Map markers use pilot municipality centroids; impact tables remain at pilot × horizon aggregation unless a zone is supplied.
- The `column_scale` intervention is visible only to **admin** users and does not require geometry.
- Form drafts persist in `sessionStorage` until cleared.
- Interventions that match **no** applicable feature columns fail loudly (`InvalidInterventionError`). Partial column skips are collected into `SimulationResult.warnings` (not logger-only).
- Sensitivity interactive defaults are **OAT-only**. Sobol is opt-in and costs **N×(D+2)** full model evaluations (default `N=64`).

## Related

- Dashboard: `/scenarios` (Run, History, Compare, Sensitivity tabs)
- Printable brief: `/scenarios/runs/{run_id}/brief`
- Sensitivity analysis: Sensitivity tab on the same page
- Governance proposals: `source_type=scenario_run` linked from run results
- Libraries / SALib notes: [Libraries.md](Libraries.md)
