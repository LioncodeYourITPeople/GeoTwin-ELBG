# Compliance evidence checklist (PD1 / EU AI Act / GDPR)

**Last updated:** 2026-07-20  
**Related:** [PD1](../../deliverables/PD1-Data-Management-Plan.md), [PD2 MIMs / ISAQ](../../deliverables/PD2-Interoperability-Self-Assessment.md), [PD4 Governance](../../deliverables/PD4-Governance-Schema.md), [PD2 archive](../pd2/), [DGB review checklist](../../legal/DGB-review-checklist.md)

## Automated checks (CI)

| Check | Location | Status |
| --- | --- | --- |
| Catalog legal metadata | `catalog/validate_legal_metadata.py` via `tests/test_catalog.py` | CI `pytest tests/` |
| Transparency payload | `tests/ml/test_governance_transparency.py` | CI |
| Privacy API auth + RoPA slice | `tests/rest/test_privacy.py` | CI |
| AI notice endpoint | `tests/rest/test_compliance.py` | CI |
| Retention dry-run | `tests/rest/test_retention_job.py` | CI |
| Dashboard a11y (incl. `/ml` AI notice) | `dashboard/e2e/a11y.spec.ts` | CI `frontend.yml` |

## Manual evidence (quarterly DGB)

- [ ] Signed or templated DPA / DSA on file (`docs/legal/`)
- [ ] RoPA diff reviewed (`docs/legal/RoPA-register.yaml`)
- [ ] Sample DSAR export from `/my-data` or `GET /api/privacy/me/export`
- [ ] Retention job log (`RETENTION_DRY_RUN=1` then production run)
- [ ] Admin access audit sample (`GET /api/admin/audit/access`)
- [ ] AI notices visible on ML, map, scenarios, sensitivity, proposals

## Commands

```bash
# Legal metadata validator
PYTHONPATH=.:.venv/lib/python3.12/site-packages python catalog/validate_legal_metadata.py

# Retention dry-run
RETENTION_DRY_RUN=1 PYTHONPATH=.:storage:rest python -m app.jobs.retention

# GDPR retention (existing cron)
python cron/gdpr_retention.py
```

## Follow-ups (out of scope)

- Real SHAP attributions (TreeExplainer / GradientExplainer on risk-alert proposals)
- Municipal legal sign-off on DPA/DSA templates

## Completed

- [x] Full bias/fairness assessment (LabGeo M4) — `python -m ml assess-fairness` / `make ml.assess-fairness`; report at `artifacts/fairness/fairness_report.json`; tests in `tests/test_ml_fairness.py`
