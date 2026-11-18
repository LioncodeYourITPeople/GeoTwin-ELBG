---
title: "Fairness assessment"
description: "LabGeo M4 bias evaluation across demographic and geographic subgroups."
tags: [ml, fairness, ethics]
order: 150
---

# Fairness Assessment (LabGeo M4)

**Module:** `ml/fairness/`
**CLI:** `python -m ml assess-fairness`
**Make:** `make ml.assess-fairness`
**Report:** `artifacts/fairness/fairness_report.json`

## Purpose

Automated, reproducible bias and fairness diagnostics for GeoTwin ML models. Evaluates vulnerability coverage and model performance across geographic and demographic sub-groups. This is a **disparity/coverage diagnostic** — not a protected-attribute discrimination score.

## Assessment Scope

### A. Geographic Fairness (RF Risk)

Per-pilot Random Forest classification performance:

- **Metrics:** macro F1, per-class precision/recall/F1, label distribution, baseline accuracy (pilot_case memorization check)
- **Disparity flags:** F1 gap > 10% vs overall; cross-pilot relative F1 spread > 15%; subgroups with n < 30
- **Pilots:** Nestos (GR) and Sandanski (BG)

### B. Demographic-Context Slices (Aggregate Only)

Performance sliced by municipality-level Eurostat aggregates — **no individual profiling**:

- **Elderly share** bins (default thresholds: 0.18, 0.22)
- **Children share** bins (default thresholds: 0.15, 0.18)
- **Metrics:** risk-label distribution per bin, high-risk share, macro F1 per bin (when RF model available)
- **Minimum n:** 30 rows per bin (configurable); bins below threshold marked `insufficient_n`

### C. Vulnerability Coverage

Facility-level alert and risk coverage:

- **By pilot:** share of facilities with active alert **or** high/critical `risk_level`
- **By facility type:** hospital, school, care_home coverage rates
- **Disparity flags:** coverage gap > 20% between pilots (configurable via `coverage_gap_threshold`)

### D. LSTM Forecast

The report always includes a `models.lstm_forecast` section. When no LSTM evaluation artifacts exist, the section is emitted as:

```json
"lstm_forecast": { "status": "skipped", "reason": "no evaluation artifacts", "by_pilot": {} }
```

When per-pilot LSTM evaluation metrics are available, they populate `by_pilot` and any disparity flags.

### E. Report Artifact

```json
{
  "generated_at": "...",
  "git_commit": "...",
  "scope": ["geographic", "demographic_context", "vulnerability_coverage"],
  "models": {
    "random_forest_risk": { "overall": {}, "by_pilot": {}, "by_demo_bin": {}, "flags": [] },
    "lstm_forecast": { "status": "skipped", "reason": "no evaluation artifacts", "by_pilot": {} }
  },
  "demographic_risk_rates": { "elderly": {}, "children": {} },
  "vulnerability_coverage": { "by_pilot": {}, "by_facility_type": {}, "flags": [] },
  "flags": [],
  "limitations": []
}
```

## Running

```bash
# Live path (auto-exports poi_vulnerability with fairness aliases when --facility-geojson omitted)
python -m ml assess-fairness \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest \
  --output .geotwin/ml/fairness-reports
# or
make ml.assess-fairness.live

# Explicit facility GeoJSON
python -m ml assess-fairness \
  --facility-geojson .geotwin/ml/fairness-facilities/poi_vulnerability.geojson

# CI/fixtures mode (packaged demo facilities; still needs dataset + RF model)
python -m ml assess-fairness --fixtures --output /tmp/fairness
make ml.assess-fairness

# Fail CI on any disparity flag
python -m ml assess-fairness --fixtures --fail-on-flags
```

Live facilities come from PostGIS map layer `poi_vulnerability` (alert-enriched via `scorpio_to_postgis`), exported under `.geotwin/ml/fairness-facilities/` with aliases `facility_type`, `pilot_case`, `alert_active`, `risk_level`.

LSTM `by_pilot` RMSE/MAE is loaded from `evaluation_report.json` (written by `evaluate_lstm` / backtest) and flagged when the max/min RMSE ratio exceeds `error_ratio_threshold` (default 1.5).

## Thresholds and Flags

All thresholds are configurable via `FairnessConfig` fields.

| Flag | Config field | Default | Rationale |
|---|---|---|---|
| Pilot F1 gap | `f1_gap_threshold` | 0.10 | Material geographic performance disparity |
| Cross-pilot F1 spread | `cross_pilot_spread_threshold` | 0.15 | Unequal model quality across municipalities |
| Small subgroup | `min_subgroup_n` | 30 | Unreliable per-pilot estimates |
| Demo-bin F1 spread | `f1_gap_threshold` (reused) | 0.10 | Performance varies by demographic context |
| High-risk share spread | `high_risk_spread_threshold` | 0.15 | Unequal risk assignment by demographic context |
| Coverage gap | `coverage_gap_threshold` | 0.20 | Unequal alert/facility coverage |
| LSTM error ratio | `error_ratio_threshold` | 1.5 | Unequal forecast error across pilots |

## Limitations

- Uses aggregate Eurostat municipality-level shares, not individual demographics
- Synthetic fixtures in CI mode (`--fixtures`); live path auto-resolves `poi_vulnerability`
- Vulnerability coverage counts facilities with active alert or high/critical `risk_level` from GeoJSON properties; joining RF risk scores onto POIs by proximity is not implemented
- LSTM section emits `skipped` unless `evaluation_report.json` contains `by_pilot` metrics
- Does not retrain or modify models — report and flags only
- All flags propagate from nested sub-blocks (including demographic risk-rate bins) to the top-level `flags` array and affect `--fail-on-flags`

## Ethics Alignment

- Aligned with project ethics / bias-monitoring practice (see [AI transparency](../user-manuals/en/ai-transparency.md))
- No GDPR Art. 9 special-category processing
- No individual demographic profiling
- Open data sources only (Copernicus, EEA, OSM, Eurostat aggregates)
