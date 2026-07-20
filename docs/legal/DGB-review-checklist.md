# DGB Quarterly Review Checklist

**Period:** {{QUARTER}} / {{YEAR}}  
**Date of review:** {{REVIEW_DATE}}  
**Attendees:** {{ATTENDEES}}

Use with [DGB Terms of Reference](DGB-Terms-of-Reference.md) and evidence under [docs/compliance/evidence/](../compliance/evidence/).

---

## 1. RoPA and catalog

- [ ] Diff `docs/legal/RoPA-register.yaml` vs previous quarter  
- [ ] `catalog/datasets.yaml` legal fields pass `catalog/validate_legal_metadata.py`  
- [ ] New datasets have `legal_basis`, `retention_days`, `contains_pii`, `cross_border`, `ai_generated`  

## 2. AI transparency (EU AI Act)

- [ ] AI notices present on ML, map, scenarios, sensitivity, proposals, analytics  
- [ ] `build_transparency()` / `/api/compliance/ai-notice` match actual capabilities (`shap_available` honest)  
- [ ] Model cards catalogued and linked from help manuals  

## 3. GDPR operations

- [ ] Retention job dry-run / production run logged  
- [ ] Sample DSAR export verified (Art. 15/20)  
- [ ] Erasure requests processed or queued  
- [ ] Access audit queryable by admin  

## 4. Sharing and cross-border

- [ ] Active ODRL grants within DSA scope  
- [ ] Expired grants revoked  
- [ ] No undocumented external transfers  
- [ ] PD4 frozen policy IDs still match `catalog/policies/` (or change control recorded)  

## 5. Incidents and security

- [ ] Incident log reviewed (or “none”)  
- [ ] Secrets rotation schedule confirmed  
- [ ] Production TLS / encryption checklist still accurate  

## 6. Decisions and actions

| Action | Owner | Due |
| --- | --- | --- |
| {{ACTION_1}} | {{OWNER_1}} | {{DUE_1}} |

**Outcome:** ☐ Approved as-is ☐ Approved with actions ☐ Escalated

**Chair signature:** ________________  **Date:** ________
