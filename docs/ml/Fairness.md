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

- **By pilot:** share of facilities with active alert or high/critical risk
- **By facility type:** hospital, school, care_home coverage rates
- **Disparity flags:** coverage gap > 20% between pilots

### D. Report Artifact

```json
{
  "generated_at": "...",
  "git_commit": "...",
  "scope": ["geographic", "demographic_context", "vulnerability_coverage"],
  "models": {
    "random_forest_risk": { "overall": {}, "by_pilot": {}, "by_demo_bin": {}, "flags": [] }
  },
  "demographic_risk_rates": { "elderly": {}, "children": {} },
  "vulnerability_coverage": { "by_pilot": {}, "by_facility_type": {}, "flags": [] },
  "flags": [],
  "limitations": []
}
```

## Running

```bash
# With existing dataset and model
python -m ml assess-fairness \
  --dataset-dir .geotwin/data/processed/training \
  --model-dir .geotwin/data/processed/models/random_forest \
  --output .geotwin/ml/fairness-reports

# CI/fixtures mode (synthetic data, no live ingestion)
python -m ml assess-fairness --fixtures --output /tmp/fairness

# Make target
make ml.assess-fairness

# Fail CI on any disparity flag
python -m ml assess-fairness --fail-on-flags
```

## Thresholds and Flags

| Flag | Threshold | Rationale |
|---|---|---|
| Pilot F1 gap | > 0.10 absolute vs overall | Material geographic performance disparity |
| Cross-pilot F1 spread | > 15% relative | Unequal model quality across municipalities |
| Small subgroup | n < 30 | Unreliable per-pilot estimates |
| Demo-bin F1 spread | > 0.10 absolute | Performance varies by demographic context |
| High-risk share spread | > 0.15 absolute across bins | Unequal risk assignment by demographic context |
| Coverage gap | > 0.20 absolute between pilots | Unequal alert/facility coverage |

Thresholds are configurable via `FairnessConfig`.

## Limitations

- Uses aggregate Eurostat municipality-level shares, not individual demographics
- Synthetic fixtures in CI mode; re-run with live data for production conclusions
- Vulnerability coverage depends on available GeoJSON fixtures and alert state at assessment time
- Does not retrain or modify models — report and flags only

## Ethics Alignment

- Aligned with `docs/Ethics-Impact-Assessment.md` Section 6 (Bias Monitoring)
- No GDPR Art. 9 special-category processing
- No individual demographic profiling
- Open data sources only (Copernicus, EEA, OSM, Eurostat aggregates)
