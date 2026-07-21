# PD1 — Data Management Plan & Ethics

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Deliverable:** PD1 (M2)  
**Version:** 1.1  
**Status:** Pilot operation  
**Related:** [Data Management Plan (summary)](Data-Management-Plan.md), [PD2 Interoperability](PD2-Interoperability-Self-Assessment.md), [PD3 Pilot Scope & Architecture](PD3-Pilot-Scope-and-Architecture.md), [PD4 Governance Schema](PD4-Governance-Schema.md), [Backup & Retention](../platform/Backup-Retention-DR.md), [Ethics Impact Assessment](Ethics-Impact-Assessment.md), [legal templates](../legal/)

---

## 1. Purpose

This document is the formal **PD1** deliverable. It describes how GeoTwin collects, classifies, processes, shares, retains, and deletes data, and how the platform meets:

- **GDPR** (Regulation 2016/679) — personal data protection and data-subject rights
- **EU AI Act** (Regulation 2024/1689) — limited-risk transparency (Art. 50)
- **Grant Description §3.5.1 / §3.8** — Data Management Plan & Ethics

Operational detail for backups and DR remains in [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md). Machine-readable processing records live in [legal/RoPA-register.yaml](../legal/RoPA-register.yaml) and per-dataset fields in [`catalog/datasets.yaml`](../../catalog/datasets.yaml).

---

## 2. Data inventory and classification

Inventory is derived from the DCAT catalog (`catalog/datasets.yaml`). Classification:

| Class | Meaning | Examples |
| --- | --- | --- |
| **open** | Publicly redistributable environmental / reference data | CAMS, EEA stations, Sentinel indicators, OSM |
| **internal** | Consortium operational data without direct PII | ML model cards, scenario aggregates |
| **personal** | Linked to a natural person (Keycloak account) | Account `sub`, username, email, name, roles |
| **sensitive** | Restricted municipal observations; access via ODRL grants | Nestos / Sandanski municipal history |

| Dataset ID | Class | Contains PII | Cross-border | AI-generated |
| --- | --- | --- | --- | --- |
| `geotwin-cams-air-quality` | open | No | No | Partial (forecasts) |
| `geotwin-eea-stations` | open | No | No | No |
| `geotwin-sentinel-*` | open | No | No | No |
| `geotwin-osm-roads` | open | No | No | No |
| `geotwin-reference-geodata` | open | No | No | No |
| `geotwin-eurostat-demographics` | open | No | No | No |
| `nestos-municipal-observations` | sensitive | No (aggregate) | Via DSA + ODRL | No |
| `sandanski-municipal-observations` | sensitive | No (aggregate) | Via DSA + ODRL | No |
| `geotwin-model-card-lstm` | internal | No | No | Yes (metadata) |
| `geotwin-model-card-rf-risk` | internal | No | No | Yes (metadata) |

Operational tables (proposals, audit events, share grants) are **personal / pseudonymized** and are not DCAT datasets; they are listed in the RoPA.

---

## 3. Legal bases (GDPR Art. 6)

| Processing | Legal basis | Notes |
| --- | --- | --- |
| Authentication & RBAC | Art. 6(1)(e) public task | Necessary for municipal platform access |
| Audit / access logs | Art. 6(1)(e) / (c) | Accountability; retention then pseudonymization |
| AI advisory proposals | Art. 6(1)(e) | Environmental health decision support |
| Cross-pilot data sharing | Art. 6(1)(e) + DSA | ODRL workflow in `sharing/`; template in [legal/cross-border-DSA-template.md](../legal/cross-border-DSA-template.md) |

**Art. 9 special categories:** not processed.

Controllers and processors are defined in [legal/DPA-template.md](../legal/DPA-template.md) (placeholders for municipal legal sign-off).

---

## 4. Retention

| Data type | Retention | Enforcement |
| --- | --- | --- |
| Environmental observations | Indefinite (TimescaleDB) | Catalog `retention_days: null` |
| Catalogued datasets | Per `retention_days` in catalog / RoPA | `cron/gdpr_retention.py`, `rest/app/jobs/retention.py` |
| Proposal & share audit events | Pseudonymize after `GDPR_RETENTION_MONTHS` (default 12) | `storage/db/gdpr.py` |
| Data share grants | Until `expires_at` (typically ≤90 days) | Auto-revoke on retention job |
| Security access audit | 12 months then purge/pseudonymize | `security_audit_events` |
| Backups | See Backup-Retention-DR | `make backup.*` |

Cutoff for optional historical backfill of `actor_sub_hash`: **2026-07-01** (new writes always store hashed actor identifiers).

---

## 5. Cross-border transfers

Cross-municipality (Nestos ↔ Sandanski) exchange uses:

1. Internal REST dataspace + ODRL policies under [`catalog/policies/`](../../catalog/policies/)
2. Request → approve → time-boxed grant → audit (`sharing/workflow.py`)
3. Signed **Data Sharing Agreement** template: [legal/cross-border-DSA-template.md](../legal/cross-border-DSA-template.md)

No transfers outside the EEA without an adequacy decision or SCCs (not used in the pilot).

---

## 6. Ethics and EU AI Act (limited risk)

| Requirement | Implementation |
| --- | --- |
| Transparency (Art. 50) | Dashboard AI notices; `build_transparency()` on proposals; [AI transparency manual](../user-manuals/en/ai-transparency.md) |
| Human oversight | Proposal workflow — approve / adapt / reject before municipal action |
| Explainability | Model cards in catalog; SHAP on RF/LSTM risk and forecast paths — `shap_available=true` when artifacts support it |
| Bias / fairness | LabGeo M4 assessment complete (`ml assess-fairness`; geographic, demographic-context, vulnerability coverage); report at `artifacts/fairness/fairness_report.json` |

Risk classification: **limited risk** (advisory environmental decision support; no automated legal effects).

---

## 7. Technical measures (Art. 32)

| Measure | Status |
| --- | --- |
| TLS in transit | Production reverse proxy (see Backup-Retention-DR §11) |
| Encryption at rest | IONOS / Postgres volume encryption (production checklist) |
| Secrets | Env / K8s secrets; `AUDIT_PEPPER` for audit hashing |
| Access control | Keycloak OIDC + RBAC + pilot scoping |
| Access audit | Structured logs + `security_audit_events` |
| Pseudonymization | SHA-256(`sub` + pepper) for audit actor fields |
| Minimization | No third-party analytics; session cookies only |

---

## 8. Data-subject rights

| Right | Channel |
| --- | --- |
| Access / portability | `GET /api/privacy/me/export` and dashboard **My data** (`/my-data`) |
| Erasure | `POST /api/privacy/me/erasure-request` (ticket) or `DELETE /api/me` (immediate anonymization) |
| Processing info | `GET /api/privacy/me/processing-info` (RoPA slice) |
| Rectification | Keycloak account + municipal coordinator |

---

## 9. Governance (DGB)

The **Data Governance Board (DGB)** terms are in [legal/DGB-Terms-of-Reference.md](../legal/DGB-Terms-of-Reference.md). Quarterly reviews use [legal/DGB-review-checklist.md](../legal/DGB-review-checklist.md).

Incident handling: [legal/incident-response-playbook.md](../legal/incident-response-playbook.md).

---

## 10. Processors / sub-processors

| Party | Role | Template |
| --- | --- | --- |
| {{CONTROLLER_MUNICIPALITY}} | Controller | DPA |
| {{PROCESSOR_PLATFORM_OPERATOR}} | Processor (hosting / ops) | DPA |
| IONOS (production) | Infrastructure sub-processor | Listed in DPA Annex |

---

## 11. Review cadence

- Quarterly DGB review
- On introduction of new personal-data categories
- On material change to AI surfaces or retention
- Annually during pilot operation

Evidence folder: [compliance/evidence/](../compliance/evidence/).
