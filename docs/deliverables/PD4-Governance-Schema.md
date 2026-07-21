# PD4 — Governance Schema

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Deliverable:** PD4 (M9)  
**Version:** 1.0  
**Status:** DEFINE freeze — ODRL policies, IP framework, and post-pilot exploitation rights  
**Related:** [PD1 Data Management Plan](PD1-Data-Management-Plan.md), [PD2 Interoperability](PD2-Interoperability-Self-Assessment.md), [PD3 Pilot Scope & Architecture](PD3-Pilot-Scope-and-Architecture.md), [Data Sharing](../platform/Data-Sharing.md), [Sustainability & Adoption](Sustainability-and-Adoption.md), [legal templates](../legal/)

---

## 1. Purpose

This document is the formal **PD4** deliverable. It freezes the operational and legal governance conditions for the Nestos (GR) and Sandanski (BG) pilots at mid-DEFINE (M9), once cross-pilot data exchange is operational via the REST ODRL dataspace:

| PD4 element (grant) | This document |
| --- | --- |
| Consortium Agreement governance clauses (operationalisation) | §2 |
| ODRL data-use policies (frozen catalogue) | §3 |
| IP management framework | §4 |
| Post-pilot exploitation rights | §5 |
| Long-term retention / archive path | §6 |
| Roles, change control, evidence | §7 |

**Scope boundary**

| In PD4 | Remains elsewhere |
| --- | --- |
| Policy IDs, constraints, grant defaults | Runtime enforcement: `sharing/` + [Data-Sharing.md](../platform/Data-Sharing.md) |
| IP / licence matrix for code & data | Signed Consortium Agreement (legal original) |
| Post-pilot reuse rights for OSS assets | Marketplace registration process (M15–M18) |
| DGB oversight of policy changes | [legal/DGB-Terms-of-Reference.md](../legal/DGB-Terms-of-Reference.md) |
| GDPR classification, DPA/DSA templates | [PD1](PD1-Data-Management-Plan.md), [legal/](../legal/) |

Municipal signature of DPA/DSA remains a **legal action**; this schema is the technical and contractual *reference* those signatures bind to.

---

## 2. Consortium governance (operationalised)

The Consortium Agreement (CA) remains the binding instrument among partners. PD4 maps CA intent onto platform controls:

| CA theme | Platform / process control | Owner |
| --- | --- | --- |
| Pilot sovereignty over municipal data | Keycloak realms `nestos` / `sandanski`; home-pilot scope; restricted catalogs | Municipal admin + LIONCODE ops |
| Cross-border sharing only under agreement | DSA template + ODRL request → decide → grant → revoke | Provider municipal + DGB |
| Personal-data processing under GDPR | DPA template; RoPA; retention jobs | Controllers + processor |
| Human oversight of AI advice | Proposal workflow (`/api/proposals/*`); no auto-actuation | Municipal reviewers |
| Ethics & transparency | DGB quarterly review; AI notices; model cards | DGB + LabGeo |
| Open-source delivery | Public GitHub baseline; asset inventory for Marketplace | LIONCODE PC + WP6 |

Escalation path for unresolved governance disputes: DGB → consortium steering group (per DGB ToR §3.6).

---

## 3. Frozen ODRL policy catalogue

### 3.1 Policy inventory (M9 freeze)

Machine-readable templates live under [`catalog/policies/`](../../catalog/policies/). Loader and offer materialisation: [`sharing/odrl.py`](../../sharing/odrl.py). **These three policy IDs are frozen for the remainder of the pilot** unless changed under §7.2.

| Policy ID | File | Purpose | Max grant / constraint | Typical assignee |
| --- | --- | --- | --- | --- |
| `cross-pilot-municipal` | `cross-pilot-municipal.jsonld` | Nestos ↔ Sandanski municipal / research exchange | `odrl:elapsedTime` ≤ **P90D**; purpose `cross-border-research`; consumer ≠ provider pilot | Cross-pilot `researcher` / `municipal-employee` after approval |
| `consortium-research` | `consortium-research.jsonld` | Consortium research on restricted datasets | `geotwin:role` = `researcher`; purpose `research`; ≤ **P90D** | Researcher role |
| `confidential-admin` | `confidential-admin.jsonld` | Confidential tier; admin-only read | Role `admin`; prohibition on `geotwin:public` | Owner-pilot admin |

Default policy for restricted municipal share requests when `dataset.policy_id` is unset: **`cross-pilot-municipal`** (`sharing/workflow.py`).

### 3.2 Access tiers (binding)

| Tier | Catalog / data | ODRL / enforcement |
| --- | --- | --- |
| **open** | Public `/api/open/*`, open DCAT distributions | No share grant required |
| **restricted** | `nestos-municipal-observations`, `sandanski-municipal-observations` | Owner-pilot municipal/admin **or** approved grant under frozen policy |
| **confidential** | Not listed in public catalog | Owner-pilot admin / municipal only; `confidential-admin` |

### 3.3 Workflow obligations (normative)

1. Consumer creates request: `POST /api/sharing/requests` (own pilot only).  
2. Provider `admin` or `municipal-employee` decides: `POST /api/sharing/requests/{id}/decide`.  
3. On approve: time-boxed grant (≤ policy duration, default 90 days).  
4. Distribution access audited; provider may revoke: `POST /api/sharing/grants/{id}/revoke`.  
5. Grants expire automatically; retention job cleans expired grants (PD1 §4).

Legal cover for steps 1–5: signed [cross-border DSA](../legal/cross-border-DSA-template.md) referencing the dataset IDs and policy IDs in §3.1.

### 3.4 Alert federation (out of ODRL dataset grants)

Federated pollution/risk alerts (`sharing/federation.py`) are **awareness-only**. They do **not** constitute a dataset grant and do not waive DSA/ODRL for restricted historized observations. Origin pilot alone creates governance proposals for federated copies.

### 3.5 Permitted and prohibited uses (policy layer)

Aligned with DSA §3 and enforced operationally:

| Permitted | Prohibited |
| --- | --- |
| Research and municipal operational analysis within GeoTwin pilots | Re-identification attempts |
| Aggregation / visualisation under granted scope | Onward transfer to third parties without a new DSA |
| Publication of non-personal aggregated open outputs where licences allow | Use for automated decisions with legal effects on individuals |

---

## 4. Intellectual property framework

### 4.1 Background vs foreground

| Category | Definition | Rights |
| --- | --- | --- |
| **Background IP** | Pre-existing partner assets (municipal GIS, LabGeo methods, LIONCODE frameworks) | Remain with originating party; pilot licence to use as needed for GeoTwin |
| **Foreground IP — software** | Code and configs produced in this repository for the grant | Open-source release under §4.2; partners retain copyright as contributors |
| **Foreground IP — data products** | Forecasts, risk scores, scenario outputs, model cards generated by the platform | Municipal controllers own operational copies for their pilot; redistributable aggregates follow catalog licences |
| **Third-party / upstream** | CAMS, Sentinel/CDSE, EEA, OSM, Eurostat, FIWARE, Keycloak, etc. | Upstream licence / terms only; no re-licensing by GeoTwin |

### 4.2 Software licensing (repository freeze)

| Component class | Expected licence posture | Location |
| --- | --- | --- |
| GeoTwin application code (`rest/`, `dashboard/`, `ml/`, `sharing/`, `storage/`, …) | Apache-2.0 or MIT (match contribution / default project licence on release packaging) | GitHub `LioncodeYourITPeople/GeoTwin-ELBG` |
| ODRL policy JSON-LD | Same as repository (machine-readable governance artefacts) | `catalog/policies/` |
| Documentation under `docs/` | Same as repository unless marked otherwise | `docs/` |
| Upstream dependencies | Apache-2.0 / MIT / EPL / vendor terms | Declared by package managers |

Release packaging for LDT4SSC Marketplace (M15–M18) must declare SPDX identifiers per asset; inventory: [Sustainability-and-Adoption.md](Sustainability-and-Adoption.md) §3.

### 4.3 Dataset licences (catalog freeze)

Authoritative fields: `license_id` / `license_uri` in [`catalog/datasets.yaml`](../../catalog/datasets.yaml). Summary:

| Dataset class | Licence posture |
| --- | --- |
| Open Copernicus / EEA / OSM / Eurostat / reference layers | Upstream open / attribution licences as catalogued |
| Restricted municipal observations | Not open redistribution; access via ODRL + DSA only |
| Model cards / internal ML metadata | Consortium operational; public model-card summaries may be published without training weights unless separately released |

Changing a catalogued `license_*` field is a **governance change** (DGB + data steward).

### 4.4 Trademarks and branding

“GeoTwin”, municipal coats of arms, and partner logos are not licensed for commercial rebranding of forks without written permission. Technical forks may state “derived from GeoTwin-ELBG” with attribution.

---

## 5. Post-pilot exploitation rights

After the grant period (≤ M18), the following rights apply unless the CA or a signed DSA states stricter terms:

### 5.1 Software and documentation

| Right | Who | Condition |
| --- | --- | --- |
| Use, modify, operate | Any party under the OSS licence | Compliance with Apache-2.0 / MIT (or declared SPDX) |
| Redistribute forks | Any party | Preserve licence notices; no implication of municipal endorsement |
| Register in LDT4SSC Repository / Toolbox Marketplace | Consortium (WP5/WP6) | ≥8 assets from Sustainability §3 |
| Commercial SaaS hosting of the stack | LIONCODE or designated operator | Separate DPA with each municipal controller; EU hosting preferred |

### 5.2 Data and models

| Asset | Post-pilot rule |
| --- | --- |
| Open catalogued datasets | Continue under upstream licences; re-ingestion allowed |
| Restricted municipal historization | Remains under municipal control; grants expire; new DSA required for continued cross-border access |
| Trained model artefacts | May be published as OSS assets with model cards; retrain on municipal data only with controller approval |
| Personal data (Keycloak, audit) | Controllers decide retention / erasure; processor assists per DPA |

### 5.3 Municipal replication

Another municipality may stand up a pilot using the replication package in [PD3](PD3-Pilot-Scope-and-Architecture.md) §8.3 and [Sustainability-and-Adoption.md](Sustainability-and-Adoption.md) §4, subject to:

1. Accepting OSS licence terms  
2. Configuring its own Keycloak realm / `pilotCase`  
3. Executing its own DPA (and DSA if joining an existing federation)  
4. Not claiming Nestos/Sandanski operational data without a new grant

---

## 6. Long-term retention and archive (starts M9)

PD1 defines operational retention. PD4 starts the **post-pilot archive path** (completed after M18):

| Artefact | During pilot | Post-pilot target |
| --- | --- | --- |
| Environmental observations | Indefinite Timescale (PD1) | Municipal archive or re-ingest from open sources |
| Share grants / audit | Pseudonymize after retention window | Export summary for DGB then purge personal identifiers |
| ODRL policy freeze | Git-tagged `catalog/policies/` at M9 | Immutable release tag referenced by Marketplace metadata |
| Model cards & fairness reports | Catalog + `artifacts/` | Archived with PD5 / Marketplace assets |
| Signed DPA/DSA | Legal vault + link in `compliance/` | Retain per national municipal retention rules |

Offsite backup and RPO/RTO remain governed by [Backup-Retention-DR.md](../platform/Backup-Retention-DR.md); production Keycloak mode and IONOS runbooks are tracked as separate ops TODOs.

---

## 7. Roles, change control, and evidence

### 7.1 Roles

| Role | Governance duty |
| --- | --- |
| Municipal controller | Approve DSA scope; decide share requests for own datasets |
| Platform processor (LIONCODE) | Operate ODRL enforcement; assist DSAR; propose policy PRs |
| DGB | Approve PD1/PD4 material changes; quarterly checklist |
| LabGeo | Validation / fairness evidence feeding governance reports |
| Kavala Chamber / WP6 | Dissemination and exploitation narrative (PD5) |

### 7.2 Change control for frozen policies

1. Propose change via PR touching `catalog/policies/*.jsonld` and this document.  
2. Technical review (LIONCODE) + impact note on active grants.  
3. DGB assent (or documented steering escalation).  
4. Bump PD4 version; record in document control (§8).  
5. Notify peer pilot before deploying if cross-border grants are affected.

Breaking changes to `uid` / purpose / duration require **revoking or migrating** active grants.

### 7.3 Evidence pack

| Evidence | Location |
| --- | --- |
| Policy JSON-LD (frozen) | `catalog/policies/` |
| Workflow tests | `tests/test_data_sharing.py` |
| DSA / DPA templates | `docs/legal/` |
| DGB ToR + checklist | `docs/legal/DGB-*.md` |
| MIM / ISAQ narrative | [PD2](PD2-Interoperability-Self-Assessment.md) |
| Compliance checklist | [compliance/evidence/](../compliance/evidence/) |
| KPI reporting | `GET /api/platform/kpi-evidence` |

---

## 8. Document control

| Version | Date | Notes |
| --- | --- | --- |
| 1.0 | 2026-07-20 | Initial M9 freeze: three ODRL policies, IP matrix, post-pilot rights, archive path |

*Technical owner: LIONCODE PC. Municipal legal offices adopt DPA/DSA against this schema. DGB confirms policy freeze at the M9 quarterly review.*
