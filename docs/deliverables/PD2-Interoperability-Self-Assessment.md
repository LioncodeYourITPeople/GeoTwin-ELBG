# PD2 — Interoperability Self-Assessment (MIMs Plus evidence pack)

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Deliverable:** PD2 (M2 baseline + M15 re-assessment)  
**Version:** 1.0  
**Status:** Evidence pack ready — official ISAQ XLSX submissions archived under [compliance/pd2/](../compliance/pd2/)  
**Related:** [PD1](PD1-Data-Management-Plan.md), [PD3](PD3-Pilot-Scope-and-Architecture.md), [PD4](PD4-Governance-Schema.md), [Description §2.4](Description.md), [Sustainability & Adoption](Sustainability-and-Adoption.md), [References](../References.md)

---

## 1. Purpose

This document is the **in-repository evidence pack** for **PD2**. It does not replace the official LDT4SSC **Interoperability Self-Assessment Questionnaire (ISAQ)**; it maps each MIMs Plus capability to concrete code, APIs, tests, and docs so consortium staff can:

1. Fill ISAQ honestly at **M2** (baseline) and **M15** (target score **≥ 3**, Rq18 / payment condition).
2. Justify **Rq19** engagement levels (Initial / Partial / Full) for MIM0–MIM8.
3. Point reviewers at reproducible artefacts rather than grant narrative alone.

| Artefact | Location |
| --- | --- |
| This evidence pack | `docs/deliverables/PD2-Interoperability-Self-Assessment.md` |
| ISAQ archive folder | [`docs/compliance/pd2/`](../compliance/pd2/) |
| Official ISAQ tool | [LDT4SSC Knowledge Hub — ISAQ](https://knowledgehub.ldt4ssc.eu/resources_content/tech_resources/) |
| WS2 Call for Pilots Manual | [cpmws2.pdf](https://ldt4ssc.eu/documents/cpmws2.pdf) (Rq18, Rq19, PD2) |

---

## 2. Submission process

1. Download the current **ISAQ XLSX** from the Knowledge Hub.
2. Assess the **GeoTwin LDT as one solution** (shared Nestos + Sandanski stack), unless the Pilot Helpdesk instructs otherwise.
3. Use §4–§5 below as the answer key / evidence index.
4. Save the filled workbook and a one-page score summary into `docs/compliance/pd2/` using the naming in that folder’s README.
5. Submit through the LDT4SSC pilot reporting channel for the relevant period.
6. Update the score table in §3 of this file.

| Checkpoint | When | Expected outcome |
| --- | --- | --- |
| PD2 #1 | M1–M2 (Explore) | Baseline score recorded; gaps listed |
| Gap closure | M3–M14 | Close MIM gaps from ISAQ recommendations |
| PD2 #2 | M15 (second reporting) | Score **≥ 3**; evidence pack refreshed |

---

## 3. ISAQ score log

| Submission | Date | Overall score | Filled by | Archive file | Notes |
| --- | --- | --- | --- | --- | --- |
| M2 baseline | _TBD_ | _TBD_ | _TBD_ | `compliance/pd2/ISAQ-M2-*.xlsx` | Honest baseline; low score acceptable |
| M15 final | _TBD_ | _TBD_ (≥ 3 required) | _TBD_ | `compliance/pd2/ISAQ-M15-*.xlsx` | Payment condition (Rq18) |

ISAQ is based on European Commission toolkits (IMAPS, TIMAPS, SIMAPS, SIQAT). Treat the workbook’s own scoring rules as authoritative; this pack only supplies **GeoTwin evidence**.

---

## 4. MIMs Plus engagement matrix (Rq19)

Naming follows the **GeoTwin Description** (project commitment). The WS2 manual’s “five foundational MIMs” (MIM0, MIM1, MIM2, MIM3, MIM6 in call-manual numbering) are covered by the rows marked **Foundational**. Living-in.eu MIMs Plus labels evolve; if ISAQ uses different titles, match by **capability**, not number alone.

Levels: **Initial (1)** · **Partial (2)** · **Full (3)** — as defined in the Call for Pilots Manual.

| MIM | Capability (GeoTwin) | Foundational | M2 (planned) | M15 (target) | Primary evidence |
| --- | --- | --- | --- | --- | --- |
| **MIM0** | Governance / accessing & stewarding data | Yes | Partial | Full | PD1, DGB, DSA/DPA templates, RoPA |
| **MIM1** | Data interlinking — NGSI-LD / Smart Data Models | Yes | Partial–Full | Full | Scorpio, schemas, SDM docs |
| **MIM2** | Data processing & exchange framework | Yes | Partial | Full | Bonobo pipelines, DCAT-AP, federation |
| **MIM3** | Contracts / usage control — ODRL | Yes | Partial | Full | `sharing/`, ODRL JSON-LD policies |
| **MIM4** | Geospatial / open geospatial APIs | — | Initial–Partial | Partial | Map REST (GeoJSON + COG tiles) |
| **MIM5** | Security — OAuth2 / OIDC | Yes* | Partial–Full | Full | Keycloak dual realm, RBAC |
| **MIM6** | Indicators / smart-community metrics | Yes | Initial–Partial | Full | KPI evidence API, catalog, analytics |
| **MIM7** | Ecosystem / marketplace readiness | — | Initial | Partial | OSS repo, asset inventory (PD5 track) |
| **MIM8** | LDT provenance / twin semantics | — | Initial | Partial | PROV-O bundles + model cards + historization |

\*Description lists MIM5 for security; some LDT4SSC materials label security under MIM6. Answer ISAQ under whichever heading the questionnaire uses for **identity & access**.

---

## 5. Evidence by MIM

Paths are relative to the repository root unless noted.

### 5.1 MIM0 — Governance / accessing data

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| Formal DMP & ethics | [`docs/deliverables/PD1-Data-Management-Plan.md`](PD1-Data-Management-Plan.md) | Classification, legal bases, retention |
| DGB terms | [`docs/legal/DGB-Terms-of-Reference.md`](../legal/DGB-Terms-of-Reference.md) | Oversight body |
| DGB checklist | [`docs/legal/DGB-review-checklist.md`](../legal/DGB-review-checklist.md) | Quarterly review items |
| Cross-border DSA template | [`docs/legal/cross-border-DSA-template.md`](../legal/cross-border-DSA-template.md) | Nestos–Sandanski sharing agreement skeleton |
| DPA template | [`docs/legal/DPA-template.md`](../legal/DPA-template.md) | Controller/processor |
| RoPA | [`docs/legal/RoPA-register.yaml`](../legal/RoPA-register.yaml) | Processing records |
| Incident playbook | [`docs/legal/incident-response-playbook.md`](../legal/incident-response-playbook.md) | Breach / isolation |
| Compliance checklist | [`docs/compliance/evidence/README.md`](../compliance/evidence/README.md) | CI + manual GDPR/AI evidence |
| Catalog access tiers | [`catalog/datasets.yaml`](../../catalog/datasets.yaml), [`docs/platform/Catalog.md`](../platform/Catalog.md) | open / restricted / confidential |

**Gap for Full:** municipal **signed** DSA/DPA on file (templates alone stay Partial). Store signed PDFs outside git or under restricted legal archive; link from `compliance/pd2/README.md`.

### 5.2 MIM1 — Interlinking data (NGSI-LD)

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| Smart Data Models guide | [`docs/smart-data-models/README.md`](../smart-data-models/README.md) | Model selection + extensions |
| Per-model specs | `docs/smart-data-models/{AirQualityObserved,WeatherObserved,PointOfInterest}.md` | Attribute contracts |
| Context composition | `storage/broker/context.py`, `storage/broker/contexts/` | Inline + optional remote FIWARE context |
| Extensions | `storage/broker/extensions.py` | `pilotCase`, `isForecast`, `vulnerabilityScore`, … |
| Pydantic schemas | `storage/broker/schemas/` | Shape validation |
| Validation rules | [`docs/smart-data-models/validation-rules.md`](../smart-data-models/validation-rules.md) | Strict mode via `NGSI_STRICT_VALIDATION` |
| Broker service | Scorpio `:9090`; `storage/broker/` | NGSI-LD CRUD / subscriptions |
| REST proxy | `rest/app/routers/ngsi_ld.py`, `rest/app/routers/broker.py` | Authenticated + open entity APIs |
| Publish forecasts/risk | `ml/inference/publish.py` | Model outputs as NGSI-LD entities |
| Flow test | Dashboard `/flow-test`; `storage/broker/flow.py` | End-to-end write/read |

**Demo commands:** `make scorpio.up`, `make broker.check`, dashboard NGSI-LD flow test.

### 5.3 MIM2 — Processing & exchange framework

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| Pipeline graphs | `storage/pipelines/`, [`docs/ingestion/README.md`](../ingestion/README.md) | CAMS, EEA, OSM, Sentinel, reference geodata |
| Scheduler | `cron/schedules.py`, [`cron/README.md`](../../cron/README.md) | Repeatable acquisition |
| DCAT-AP 3.0 catalog | `GET /catalog.jsonld`, `GET /api/catalog/datasets` | Discoverability |
| Catalog docs | [`docs/platform/Catalog.md`](../platform/Catalog.md) | Distribution URLs, themes |
| Historization | `storage/broker/historization.py` | Time-series persistence in TimescaleDB |
| Alert federation | `sharing/federation.py`, `tests/test_alert_federation.py` | Cross-pilot event exchange |
| Platform dataspace status | `GET /api/platform/status` | Mode + active grants |

**As-built note:** exchange uses the **REST ODRL dataspace** (see MIM3), not a separate EDC runtime — document this in ISAQ free-text if asked about connectors.

### 5.4 MIM3 — Contracts / ODRL sharing

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| ODRL policy templates | `catalog/policies/*.jsonld` | consortium-research, cross-pilot-municipal, confidential-admin |
| Governance freeze (PD4) | [`docs/deliverables/PD4-Governance-Schema.md`](PD4-Governance-Schema.md) | Policy catalogue, IP, post-pilot rights |
| Policy loader | `sharing/odrl.py` | Offer construction |
| Access decisions | `sharing/access.py` | open / restricted / confidential enforcement |
| Workflow | `sharing/workflow.py` | request → decide → grant → revoke |
| API | `GET/POST /api/sharing/*` | [`docs/platform/Data-Sharing.md`](../platform/Data-Sharing.md) |
| Tests | `tests/test_data_sharing.py` | Automated regression |
| Audit | `GET /api/sharing/audit` | Accountability trail |

**Demo:** create share request as Sandanski researcher for Nestos municipal observations; approve as Nestos municipal; fetch distribution with grant.

**Gap for Full:** municipal **signed** DSA referencing frozen policy IDs; DGB M9 assent to PD4.

### 5.5 MIM4 — Geospatial interfaces

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| Map architecture | [`docs/platform/Map-Layers.md`](../platform/Map-Layers.md) | PostGIS + Garage COGs → REST |
| Layer registry | `catalog/map_layers.yaml` | Published layers |
| Vector API | `GET /api/open/map/vectors/{layer_id}` | GeoJSON FeatureCollection |
| Raster tiles | `GET /api/open/map/raster/{layer_id}/tiles/{z}/{x}/{y}.png` | XYZ PNG from COG |
| Sync pipelines | `make pipelines.reference-geodata`, `make pipelines.scorpio-sync` | OSM/INSPIRE + Scorpio → PostGIS |
| Dashboard | MapLibre layers (`dashboard/lib/map-layers.ts`) | Client consumption |

**Honest level:** **Partial** — OGC-*inspired* GeoJSON/tiles for MapLibre; **not** a full OGC API Features / WMS/WCS server (GeoServer removed by design). Optional upgrade path: OGC API Features wrapper (open TODO track).

### 5.6 MIM5 — Security (OAuth2 / OIDC)

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| IdP | Keycloak `:8080` — realms `nestos`, `sandanski` | Split-pilot identity |
| Auth package | `auth/` (`verifier.py`, `authorization.py`, `pilot_scope.py`) | JWT verify, RBAC, home-pilot scope |
| FastAPI integration | `auth/fastapi.py` | Route dependencies |
| Roles | `auth/keycloak_roles.py` | admin / municipal-employee / researcher / … |
| Privacy / DSAR | `GET /api/privacy/*`, dashboard `/my-data` | Data-subject rights |
| Access audit | `GET /api/admin/audit/access` | Security logging |
| Tests | `tests/rest/test_privacy.py`, pilot-scope tests | CI coverage |

**Gap for Full in production:** Keycloak production mode, secrets management, DR for IdP ([Backup-Retention-DR](../platform/Backup-Retention-DR.md) / IONOS TODO).

### 5.7 MIM6 — Indicators / metrics

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| KPI evidence | `GET /api/platform/kpi-evidence` (`rest/app/kpi_evidence.py`) | Forecasts/month, alerts/quarter, what-if, sensitivity, repo assets |
| Analytics | `GET /api/platform/analytics` (+ CSV export) | Operational metrics |
| Overview | `GET /api/platform/overview` | Live entity / catalog counts |
| Model cards in catalog | `catalog/model_cards.py`, `geotwin-model-card-*` datasets | AI transparency indicators |
| Fairness report | `make ml.assess-fairness`, `docs/ml/Fairness.md` | Equity metrics |
| Description KPI table | [`docs/deliverables/Description.md`](Description.md) § impact indicators | Programme-level targets |

**Tip for ISAQ:** map GeoTwin KPIs to Living-in.EU / MIM6 indicator categories in the workbook comments (air quality, resilience, digital service uptake).

### 5.8 MIM7 — Ecosystem / open assets

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| Public repository | [LioncodeYourITPeople/GeoTwin-ELBG](https://github.com/LioncodeYourITPeople/GeoTwin-ELBG) | Reusable OSS LDT |
| Asset inventory | [`docs/deliverables/Sustainability-and-Adoption.md`](Sustainability-and-Adoption.md) §3 | Candidate LDT4SSC marketplace assets |
| Replication steps | [PD3 §8.3](PD3-Pilot-Scope-and-Architecture.md) | Another municipality bootstrap |
| User manuals | `docs/user-manuals/{en,el,bg}/` | Non-technical adoption |
| Open catalog | `GET /catalog.jsonld` | Machine-discoverable datasets |

**Gap for Full:** formal registration of **≥ 8** assets in LDT4SSC Repository / Toolbox Marketplace (M15–M18 TODO).

### 5.9 MIM8 — Provenance / LDT semantics

| Evidence | Path / endpoint | What it shows |
| --- | --- | --- |
| PROV-O dataset bundles | `GET /api/catalog/datasets/{id}/provenance`, [`catalog/prov.py`](../../catalog/prov.py) | Entity / Activity / Agent JSON-LD |
| LDES satellite streams | `GET /api/open/ldes/*`, [`docs/platform/LDES.md`](../platform/LDES.md) | TREE members over STAC + indicators |
| DCAT `prov:*` links | `GET /catalog.jsonld`, [`docs/platform/Provenance.md`](../platform/Provenance.md) | Compact lineage on every open dataset |
| Inference entity Properties | `generatedByRun`, `modelVersion`, `provenance` on published forecasts/risk | Run-level lineage |
| Entity federation fields | Alert federation URN / pilot origin (`sharing/federation.py`) | Cross-border derivation hints |
| Historization | Timescale observation history | Temporal trail of NGSI-LD values |
| Model cards | Catalog ML datasets + SHAP flags | Training/limitation disclosure |
| Dataset builder docs | `docs/ml/Dataset.md`, `docs/ml/Prediction.md` | Feature/source lineage narrative |
| AI Act transparency | Proposal payloads, `tests/ml/test_governance_transparency.py` | Advisory / limited-risk metadata |

**Still open (do not claim Full):**

- End-to-end PROV for every historized observation write (ingestion-time activities)
- Sealed immutable LDES pages / push subscriptions (current LDES is read-only TREE views — [LDES.md](../platform/LDES.md))

Score MIM8 as **Initial** (M2) → **Partial** (M15) with PROV-O + LDES evidence above.

---

## 6. Cross-walk: ISAQ themes → GeoTwin demos

Use these demos when the questionnaire asks for “proof of interoperability in operation”:

| Theme | Demo | Commands / UI |
| --- | --- | --- |
| Semantic data | Seed & query NGSI-LD entities | Dashboard `/flow-test`; `GET /api/open/ngsi-ld/entities` |
| Discovery | Browse DCAT catalog | `GET /catalog.jsonld`; dashboard `/catalog` |
| Usage control | Cross-pilot share grant | `/api/sharing/*`; dashboard sharing UI |
| Security | Login to home pilot only | Keycloak realm select / auto realm try |
| Geospatial | Map layers | Dashboard Layers map; `/api/open/map/layers` |
| Indicators | KPI snapshot | `GET /api/platform/kpi-evidence` (admin) |
| Federation | Alert on both pilots | Trigger alert; `GET /api/alerts/active` |

Automated anchors: `tests/test_data_sharing.py`, `tests/test_alert_federation.py`, `tests/test_catalog.py`, `tests/test_ml_train_infer_smoke.py`.

---

## 7. Gap closure backlog (toward M15 ≥ 3)

Ordered by likely ISAQ impact:

| Priority | Gap | Owner track | Repo TODO / doc |
| --- | --- | --- | --- |
| P0 | Signed DSA/DPA + DGB minutes | Legal / municipalities | `docs/legal/` + archive link in `compliance/pd2/` |
| P0 | Live (non-mock) CAMS/CDSE in pilot env | Ops | ingestion README; `.env` |
| P1 | Production Keycloak + secrets | Ops | IONOS / DR TODOs |
| P1 | PD4 ODRL/IP freeze | Governance | [PD4](PD4-Governance-Schema.md) (done — await DGB M9 assent) |
| P2 | PROV-O lineage | Tech | [Provenance.md](../platform/Provenance.md) (partial — done) |
| P2 | LDES sealed pages / push (optional) | Tech | [LDES.md](../platform/LDES.md) (read-only views done) |
| P3 | OGC API Features (optional) | Tech | Map-Layers upgrade |
| P3 | ≥8 marketplace assets registered | WP5/WP6 | LDT4SSC asset publication TODO |

---

## 8. Document control

| Version | Date | Notes |
| --- | --- | --- |
| 1.0 | 2026-07-20 | Initial MIM evidence pack for ISAQ M2/M15 |

*Technical owner: LIONCODE PC. Municipal data stewards and LabGeo confirm operational accuracy of demos before M15 submission.*
