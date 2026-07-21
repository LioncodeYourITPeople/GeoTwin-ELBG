# PD3 — Pilot Scope & Architecture

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Deliverable:** PD3 (M6)  
**Version:** 1.0  
**Status:** VALIDATE complete — technical baseline for DEFINE (M7–M11)  
**Related:** [Description](Description.md), [Services](../platform/Services.md), [PD1 Data Management Plan](PD1-Data-Management-Plan.md), [PD4 Governance Schema](PD4-Governance-Schema.md), [Smart Data Models](../smart-data-models/README.md), [Sustainability & Adoption](Sustainability-and-Adoption.md)

---

## 1. Purpose

This document is the formal **PD3** deliverable. It closes the LDT4SSC **VALIDATE** phase (M4–M6) by freezing the technical and operational plan for the Nestos (GR) and Sandanski (BG) pilots:

| PD3 element (grant) | This document |
| --- | --- |
| Priority use cases | §2 |
| Stakeholder map | §3 |
| Functional requirements | §4 |
| High-level architecture | §5 |
| Data sources & NGSI-LD models | §6 |
| Standards selection | §7 |
| Open-source development roadmap | §8 |

Operational ethics, GDPR classification, and DPA/DSA templates remain in [PD1](PD1-Data-Management-Plan.md). ODRL policy freeze, IP framework, and post-pilot exploitation rights are in [PD4](PD4-Governance-Schema.md). Consortium dissemination and business model belong to **PD5 (M17)**; technical reuse evidence is summarised in [Sustainability-and-Adoption.md](Sustainability-and-Adoption.md).

---

## 2. Priority use cases

Cross-border environmental health and urban resilience across Nestos and Sandanski. Domains: **Environment × Public Health × Planning/Mobility**. Core path requires **no new municipal IoT hardware**.

### 2.1 Service 1 — Predictive environmental health risk

| Aspect | Scope |
| --- | --- |
| **Goal** | 48–72 h neighbourhood-scale air-quality forecasts overlaid with vulnerable facilities; threshold-driven alerts |
| **Inputs** | Copernicus CAMS, Sentinel indicators, EEA stations, DEM/OSM covariates, municipal POIs (schools, hospitals, care homes) |
| **Models** | LSTM forecaster (`lstm-forecast`); Random Forest risk (`random-forest-risk`); residual downscaling |
| **Outputs** | NGSI-LD `AirQualityObserved` (`isForecast=true`); POI `vulnerabilityScore`; active alerts on map overlay |
| **Governance** | Advisory only; human-in-the-loop proposals; SHAP attributions where available |
| **Validation** | LabGeo EEA nearest-cell RMSE/MAE/bias (`make ml.validate-eea`); fairness assessment (`make ml.assess-fairness`) |

### 2.2 Service 2 — Prescriptive policy sensitivity & scenario explorer

| Aspect | Scope |
| --- | --- |
| **Goal** | What-if interventions (traffic, industrial activity, green cover) with ranked levers and confidence intervals |
| **Inputs** | Multi-year CAMS/Sentinel covariates; OSM road density; NDVI / NO₂ / aerosol features |
| **Engines** | `ml/whatif`, `ml/sensitivity` |
| **Outputs** | Scenario impact summaries (site lon/lat); narrative + CI for planners; proposal workflow |
| **Constraint** | Statistical estimates, not physics CFD; no auto-actuation of municipal systems |

### 2.3 Cross-cutting use cases

| Use case | Scope at M6 |
| --- | --- |
| Cross-border alert federation | Pollution/risk events propagate between Nestos and Sandanski (shared broker / federation path) |
| Split-pilot IAM | Keycloak realms `nestos` and `sandanski`; home-pilot scope; ODRL grants expand cross-pilot access |
| Open catalog | DCAT-AP 3.0 publication of open datasets and model cards |
| Map visualisation | AQ heatmap, station/POI symbology, scenario map with facility deltas |

**Out of priority scope (documented deferred):** e-Nestos IoT / `WaterLevelObserved` ingest; production IONOS/DR hardening (post-VALIDATE operations track). LDES satellite views are available as partial TREE streams ([LDES.md](../platform/LDES.md)).

---

## 3. Stakeholder map

Categories follow Living-in.EU / LDT4SSC (Government, Industry, Academia, Civil society).

```mermaid
flowchart TB
  subgraph gov [Government / public authorities]
    Nestos[Municipality of Nestos GR]
    Sandanski[Municipality of Sandanski BG]
    Drama[Drama Chamber - LoI observer]
  end
  subgraph ind [Industry / technology]
    Lioncode[LIONCODE PC - Lead]
    Kavala[Kavala Chamber of Commerce]
  end
  subgraph aca [Academia]
    LabGeo[LabGeo AUTH]
  end
  subgraph civ [Civil society / beneficiaries]
    Schools[Schools and care facilities]
    Citizens[Citizens - indirect]
  end
  Lioncode -->|builds LDT| Nestos
  Lioncode -->|builds LDT| Sandanski
  LabGeo -->|validation downscaling| Lioncode
  Kavala -->|dissemination consultation| Nestos
  Kavala -->|dissemination consultation| Sandanski
  Nestos -->|vulnerability GIS| Lioncode
  Sandanski -->|vulnerability GIS| Lioncode
  Schools -.->|consultation Validate| Nestos
  Schools -.->|consultation Validate| Sandanski
```

| Stakeholder | Category | Role in LDT | Engagement |
| --- | --- | --- | --- |
| **LIONCODE PC** | Industry | System architecture, AI/ML, Copernicus ingest, platform, MIMs Plus | Lead partner; day-to-day delivery |
| **Municipality of Nestos** | Government | Greek pilot operator; Service 1/2 end user; vulnerability data | Co-design workshops; UAT |
| **Municipality of Sandanski** | Government | Bulgarian pilot operator; mirror role; cross-border validation | Workshops; UAT |
| **LabGeo / AUTH** | Academia | Downscaling methodology; EEA validation; LSTM co-development | Scientific QA (M4+) |
| **Kavala Chamber of Commerce** | Industry / civil bridge | Dissemination, citizen consultation, post-pilot exploitation narrative | WP6 activities |
| **Drama Chamber** | Government (LoI) | Regional relevance observer | Monitoring / dissemination channel |
| **Local schools & care homes** | Civil society | Indirect beneficiaries of Service 1 vulnerability overlays | Consultation in Explore/Validate |
| **LDT4SSC / Living-in.EU** | Programme | Interoperability self-assessment (PD2); asset repository | M2 / M15 submissions |

Governance bodies (Steering Committee monthly; Data Governance Board quarterly) are defined in [Description.md](Description.md) §1.6 and [legal/DGB-Terms-of-Reference.md](../legal/DGB-Terms-of-Reference.md).

---

## 4. Functional requirements

Requirements below are the **VALIDATE-frozen** baseline implemented in this repository (evidence paths in parentheses).

### 4.1 Service 1

| ID | Requirement | Evidence |
| --- | --- | --- |
| FR-S1-01 | Ingest CAMS / EEA / Sentinel / OSM / reference geodata into Scorpio, TimescaleDB, Garage, PostGIS | `storage/pipelines/`, `make pipelines.*` |
| FR-S1-02 | Train and run LSTM 48–72 h forecasts for PM2.5 / NO₂ | `ml/prediction/`, `ml/inference/` |
| FR-S1-03 | Publish forecasts as NGSI-LD `AirQualityObserved` with `isForecast` / `forecastHorizonHours` | `ml/inference/publish.py` |
| FR-S1-04 | Score facility vulnerability with Random Forest; map to `vulnerabilityScore` | `ml/forest/`, POI schema |
| FR-S1-05 | Overlay active alerts on vulnerability GeoJSON by pilot | Dashboard layers; `GET /api/alerts/active` |
| FR-S1-06 | Expose SHAP attributions and model cards | `ml/` explainability; catalog model-card datasets |
| FR-S1-07 | LabGeo-style validation vs EEA reference cells | `make ml.validate-eea` |
| FR-S1-08 | Bias / fairness assessment across subgroups | `ml/fairness/`, `make ml.assess-fairness` |

### 4.2 Service 2

| ID | Requirement | Evidence |
| --- | --- | --- |
| FR-S2-01 | What-if scenario runs with site-level impact summaries | `ml/whatif/`, dashboard scenario UI |
| FR-S2-02 | Sensitivity ranking of policy levers with covariate completeness | `ml/sensitivity/` |
| FR-S2-03 | Confidence intervals on prescriptive recommendations | API + dashboard narrative |
| FR-S2-04 | Human-in-the-loop proposal review before any advisory action | `/api/proposals/*` |

### 4.3 Platform & interoperability

| ID | Requirement | Evidence |
| --- | --- | --- |
| FR-P-01 | Dual-realm Keycloak IAM (`nestos`, `sandanski`) with home-pilot scope | `auth/`, dashboard login |
| FR-P-02 | ODRL-governed cross-pilot data share requests/grants | `sharing/`, [Data-Sharing.md](../platform/Data-Sharing.md) |
| FR-P-03 | DCAT-AP 3.0 open catalog from YAML manifest | `catalog/`, `GET /api/open/catalog` |
| FR-P-04 | Map layers via REST (vectors + COG tiles) without GeoServer | [Map-Layers.md](../platform/Map-Layers.md) |
| FR-P-05 | Cross-border alert federation between pilots | `sharing/federation.py` |
| FR-P-06 | WCAG-oriented dashboard coverage for authenticated routes | `dashboard/docs/accessibility-audit.md` |
| FR-P-07 | KPI evidence endpoint for M9/M18 reporting | `GET /api/platform/kpi-evidence` |

### 4.4 Non-functional

| ID | Requirement | Notes |
| --- | --- | --- |
| NFR-01 | EU-hosted deployment path (IONOS referenced) | Compose + Makefile IaC; production runbook still open |
| NFR-02 | GDPR retention & audit | PD1; `cron/gdpr_retention.py` |
| NFR-03 | Limited-risk AI Act transparency | Advisory role, bilingual disclaimers, model cards |
| NFR-04 | Reproducible local/CI smoke train+infer | `tests/test_ml_train_infer_smoke.py` |

---

## 5. High-level architecture

### 5.1 Logical layers (LDT blueprint)

| Layer | GeoTwin realisation |
| --- | --- |
| 1. Data sources | Copernicus CAMS, Sentinel (STAC/openEO), EEA, OSM, Eurostat, INSPIRE, municipal GIS |
| 2. Acquisition | Bonobo ETL graphs + host cron (`cron/`) |
| 3. Knowledge | TimescaleDB history, Garage objects/COGs, PostGIS vectors, native MLOps registry |
| 4. Interoperability | Scorpio NGSI-LD, DCAT-AP catalog API, REST ODRL dataspace |
| 5. Services | FastAPI REST (`:8000`): forecasts, risk, scenarios, sharing, map, catalog |
| 6. Orchestration | Docker Compose + Makefile; optional Kafka Scorpio profile |
| 7. Visualisation | Next.js dashboard + MapLibre GL (`:3000`) |

### 5.2 Runtime topology

```mermaid
flowchart TB
  subgraph host [Host processes]
    API[FastAPI REST]
    Dash[Next.js dashboard]
    Cron[Cron scheduler]
    ML[ML train / infer CLI]
  end
  subgraph docker [Docker Compose]
    PG[(Postgres Timescale / PostGIS)]
    Garage[Garage S3]
    Scorpio[Scorpio NGSI-LD]
    KC[Keycloak nestos + sandanski]
  end
  subgraph external [External]
    CAMS[CAMS ADS]
    CDSE[CDSE STAC / openEO]
    EEA[EEA]
    OSM[OSM]
  end
  Dash --> KC
  Dash --> API
  API --> KC
  API --> PG
  API --> Garage
  API --> Scorpio
  Cron --> Pipelines[Bonobo pipelines]
  Pipelines --> external
  Pipelines --> Scorpio
  Pipelines --> PG
  Pipelines --> Garage
  ML --> PG
  ML --> Scorpio
  ML --> Garage
```

Detailed ports, profiles, and Makefile targets: [Services.md](../platform/Services.md).

### 5.3 Pilot scoping model

| Concern | Design |
| --- | --- |
| Identity | Separate Keycloak realms per municipality |
| Data tagging | NGSI-LD `pilotCase` ∈ {`nestos`, `sandanski`} |
| Default access | Municipal/researcher users see home pilot |
| Expansion | Admins see all; ODRL grants unlock restricted municipal datasets |
| Federation | Alert entities copied/propagated with distinct URNs |

### 5.4 Deviations from original grant narrative (intentional)

Documented so PD3 reflects **as-built** VALIDATE architecture:

| Grant text | As-built (M6) | Rationale |
| --- | --- | --- |
| GeoServer OGC WMS/WFS/WCS | Native REST map API over PostGIS + COG tiles | Simpler ops; same consumption path for MapLibre |
| Eclipse Dataspace Connector (EDC) | REST ODRL share requests/grants inside FastAPI | SIMPL-aligned policy semantics without separate connector runtime |
| MLflow as sole MLOps | Native `ml/ops` registry (+ optional MLflow elsewhere) | Lightweight promotion gates in-repo |
| LDES for satellite streams | Partial | [LDES.md](../platform/LDES.md) — TREE views; sealed pages / push deferred |

---

## 6. Data sources and NGSI-LD models

### 6.1 Data sources

| Source | Role | Access |
| --- | --- | --- |
| Copernicus CAMS (ADS) | AQ pollutants + meteorology | Restricted ADS credentials; open redistributable products |
| Sentinel-2 / Sentinel-5P (CDSE) | NDVI, NO₂, aerosol, LST indicators | STAC + openEO pipelines → Garage COGs |
| EEA stations | Reference validation POIs | Open |
| OpenStreetMap | Road density / reference vectors | Open |
| Eurostat | Demographic context | Open |
| INSPIRE / EEA land use | Admin boundaries, land use | Open |
| Municipal GIS | Schools, hospitals, care homes | Internal → NGSI-LD POI |

Catalog inventory: `catalog/datasets.yaml`. Classification: [PD1](PD1-Data-Management-Plan.md) §2.

### 6.2 NGSI-LD Smart Data Models

| Model | Status | Use |
| --- | --- | --- |
| **AirQualityObserved** | Core | CAMS observations, historization, LSTM forecasts |
| **WeatherObserved** | Core | Atmospheric covariates |
| **PointOfInterest** | Core | Facilities, EEA stations, RF vulnerability |
| *WaterLevelObserved* | Deferred | e-Nestos IoT (Phase 2) |

GeoTwin extensions (`pilotCase`, `dataSource`, `isForecast`, `vulnerabilityScore`, …): [smart-data-models/README.md](../smart-data-models/README.md).

URN pattern:

```text
urn:ngsi-ld:{type}:GeoTwin:local:{local_id}
```

Validation: Pydantic schemas in `storage/broker/schemas/`; optional `NGSI_STRICT_VALIDATION=true`.

### 6.3 AI artefacts referenced by PD3 ethics note

Description §3.8 links PD3 to AI technical documentation. At M6 these are in-repo:

| Artefact | Location |
| --- | --- |
| Model cards (DCAT) | Catalog datasets `geotwin-model-card-*`; API enrichment |
| SHAP explainability | RF TreeExplainer + LSTM GradientExplainer; `shap_available=true` |
| Fairness assessment | `docs/ml/Fairness.md`, `ml/fairness/` |
| Training data lineage | Dataset builder docs; catalog distributions |

Full W3C PROV-O (MIM8) is delivered as **partial** JSON-LD bundles and inference Properties — see [Provenance.md](../platform/Provenance.md). LDES satellite views: [LDES.md](../platform/LDES.md). Post-pilot extensions (ingestion-time PROV activities, sealed LDES pages) remain open.

---

## 7. Standards selection

| Standard | Adoption level | Implementation |
| --- | --- | --- |
| **NGSI-LD** (ETSI GS CIM 009) | Full | Scorpio broker; Smart Data Models |
| **FIWARE Smart Data Models** | Full (selected set) | AirQualityObserved, WeatherObserved, PointOfInterest |
| **DCAT-AP 3.0** | Full | `catalog/` → REST DCAT export |
| **ODRL** | Full (policy templates) | `catalog/policies/`, `sharing/odrl.py` |
| **OAuth2 / OIDC** (MIM5) | Full | Keycloak dual realm |
| **OGC** | Partial | GeoJSON FeatureCollections + XYZ PNG tiles via REST (MapLibre); not a full OGC API Features / WMS server |
| **LDES** | Partial | `GET /api/open/ldes/*` over STAC sidecars + PostGIS indicators — [LDES.md](../platform/LDES.md) |
| **MIMs Plus** | Target ≥3 at PD2 M15 | MIM0/1/2/3/5/6 primary; MIM4/7/8 partial |

References: [References.md](../References.md). Interoperability scoring: **PD2** (M2 baseline, M15 re-assessment) — evidence pack [PD2-Interoperability-Self-Assessment.md](PD2-Interoperability-Self-Assessment.md).

### 7.1 ODRL & dataspace

Cross-pilot sovereign exchange uses REST workflows equivalent in *intent* to a dataspace connector (request → decide → time-boxed grant → audited distribution access). Legal DSA/DPA templates: [legal/](../legal/). Formal IP/exploitation clauses and frozen ODRL catalogue: [PD4](PD4-Governance-Schema.md).

### 7.2 LDES roadmap note

LDES Linked Data Event Streams for Sentinel/Copernicus temporal feeds are implemented as **read-only TREE views** over existing artefacts ([LDES.md](../platform/LDES.md)):

1. `GET /api/open/ldes/sentinel` — Garage STAC sidecars (`pipelines/sentinel`)
2. `GET /api/open/ldes/indicators` — PostGIS openEO indicator rasters
3. Scorpio current entities + Timescale historization for AQ/weather (non-LDES path)

Immutable sealed page materialisation and push subscriptions remain post-pilot enhancements.
---

## 8. Open-source development roadmap

All pilot software is developed as open source in [LioncodeYourITPeople/GeoTwin-ELBG](https://github.com/LioncodeYourITPeople/GeoTwin-ELBG). Component licences follow upstream defaults (Apache-2.0 / MIT / EPL for dependencies); repository release packaging for LDT4SSC Marketplace is scheduled M15–M18.

### 8.1 Component roadmap

| Component | Repo path | VALIDATE (≤M6) | DEFINE (M7–M11) | IMPLEMENT (M12–M18) |
| --- | --- | --- | --- | --- |
| Infrastructure Compose | `docker-compose.yml`, `docker/` | Complete | Production secrets / IONOS | Live pilot stacks |
| Scorpio + schemas | `storage/broker/` | Complete | Strict validation ops | Federated scale-out if needed |
| Ingestion graphs | `storage/pipelines/` | Complete | Live ADS/CDSE defaults | Ops hardening |
| REST API | `rest/` | Complete | UAT fixes | KPI / DR endpoints mature |
| Dashboard | `dashboard/` | Complete | Planner UX polish | Citizen consultation surfaces |
| Catalog DCAT | `catalog/` | Complete | Extra distributions | ≥8 LDT4SSC assets listed |
| Sharing / ODRL | `sharing/` | Complete | [PD4](PD4-Governance-Schema.md) policy freeze | Post-pilot rights |
| ML forecast / risk | `ml/` | Complete | Retrain on live data | Continuous ops |
| What-if / sensitivity | `ml/whatif`, `ml/sensitivity` | Complete | Planner workshops | Exploitation demos |
| Map API | `storage/map/`, map routers | Complete | Layer pack expansion | Optional OGC API Features |
| Auth | `auth/` | Dual realm done | Production Keycloak mode | DR-aligned IdP |
| Cron | `cron/` | Schedules defined | Prod cadence | Monitoring alerts |
| Docs / manuals | `docs/` | PD1+PD3+user manuals | [PD4](PD4-Governance-Schema.md) | PD5 + marketplace |

### 8.2 Publication targets

| Milestone | Open-source action |
| --- | --- |
| M6 (this deliverable) | Architecture and roadmap frozen; public GitHub baseline |
| M9 | [PD4](PD4-Governance-Schema.md) governance schema; [PROV-O](../platform/Provenance.md) increments |
| M14 | Cross-border validation workshop artefacts |
| M15–M18 | Register ≥8 assets in LDT4SSC Repository / Toolbox Marketplace |

Asset inventory suitable for registration: [Sustainability-and-Adoption.md](Sustainability-and-Adoption.md) §3.

### 8.3 Replication package (minimum)

Another municipality can stand up a pilot by:

1. Cloning the repository and copying `.env.example` → `.env`  
2. `make infra.up`, `make install`, migrations, `make pipelines.all` (or mocks)  
3. Configuring Keycloak realm / `pilotCase` bbox for the new municipality  
4. Training or importing ML bundles; publishing forecasts  
5. Extending `catalog/datasets.yaml` and map layer registry  

---

## 9. Traceability

| Work package / task | PD3 coverage |
| --- | --- |
| WP3 / T3.4 PD3 | This document |
| WP3 / T3.1–T3.3 | §5–§6 infrastructure & validation evidence |
| WP4 services | §2, §4 functional baseline |
| Description §3.1 PD3 definition | §§1–8 |
| Description §3.8 AI note | §6.3 |

---

## 10. Document control

| Version | Date | Notes |
| --- | --- | --- |
| 1.0 | 2026-07-20 | Initial PD3 — VALIDATE freeze reflecting as-built repository |

*Owners: LIONCODE PC (technical). Municipal and LabGeo partners review for operational accuracy of §2–§3.*
