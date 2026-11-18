# Project Deliverable 3 — Pilot Scope and Architecture

## Title page

| Field | Response |
| --- | --- |
| Reporting period | [Consortium input: state the project month and phase, for example Month 6 during VALIDATE.] |
| Due date | [Consortium input: contractual due date from the grant agreement or amendment.] |
| Submission date | [Consortium input: actual submission date of this version.] |
| Grant Agreement | [Consortium input: grant agreement identifier and project number.] |
| Project title | GeoTwin-ELBG is a cross-border Local Digital Twin for environmental health and urban resilience, linking the Greek municipality of Nestos and the Bulgarian municipality of Sandanski. |
| Related work strand | LDT4SSC Work Strand 2 (Open Call 2 pilots for Local Digital Twins in smart and sustainable communities). |
| Related task(s) | Work Package 3, Task 3.4 (delivery of PD3 during VALIDATE); Work Package 4 provides the architecture baseline for the two LDT services. |
| Lead organisation | LIONCODE PC (Greece), consortium leader and technical implementer of the GeoTwin platform. |
| Contributing partner(s) | Nestos Municipality and Sandanski Municipality as operating authorities; Kavala Chamber of Commerce for dissemination; LabGeo at Aristotle University of Thessaloniki for scientific validation of downscaling and earth-observation use. |

| Name | Organisation |
| --- | --- |
| Chrysafis Nathanailidis | LIONCODE PC |
| [Consortium input: co-author name] | [Consortium input: organisation] |

## Document information

This Project Deliverable defines the pilot by outlining its priority use cases, key stakeholders, and functional requirements, and sets out the high-level system architecture needed. This includes identifying technical requirements and specifications, data sources and models, relevant standards, and the component framework necessary to develop an interoperable Local Digital Twin (LDT) aligned with the LDT4SSC blueprint.

In the case of use of proprietary components, applicants are expected to provide a clear development plan describing how the solution can be deployed using purely open-source technology. This document, including executive summary, title page, table of contents, and annexes, must not exceed 35 pages.

### Disclaimer

Co-funded by the European Union. Views and opinions expressed are however those of the author(s) only and do not necessarily reflect those of the European Union or European Commission. Neither the European Union nor the granting authority can be held responsible for them.

### Document history

| Date | Version | Edited by | Reviewed by | Description |
| --- | --- | --- | --- | --- |
| [Consortium input] | 0.1 | LIONCODE PC | [Consortium input] | Draft PD3 describing the implemented GeoTwin-ELBG scope and architecture for the VALIDATE milestone. |

### Abbreviations and acronyms

| Abbr. | Description |
| --- | --- |
| ADS | Atmosphere Data Store used to access Copernicus CAMS products. |
| API | Application Programming Interface; the pilot exposes a documented OpenAPI REST API. |
| CAMS | Copernicus Atmosphere Monitoring Service supplying regional air-quality forecasts. |
| CA | Consortium Agreement governing partner roles and intellectual property. |
| CDSE | Copernicus Data Space Ecosystem for Sentinel STAC catalogues and openEO processing. |
| DCAT-AP | EU application profile for open data catalogues used to describe GeoTwin datasets. |
| EEA | European Environment Agency providing reference monitoring station data. |
| EIF | European Interoperability Framework guiding legal, organisational, semantic, and technical layers. |
| GA | Grant Agreement under which GeoTwin-ELBG is funded. |
| GDPR | General Data Protection Regulation; hosting and sharing are EU-only with facility-level POI data. |
| IAM | Identity and Access Management implemented with Keycloak (OAuth2 / OpenID Connect). |
| LDES | Linked Data Event Streams for time-ordered publication of raster and catalogue updates. |
| LDT | Local Digital Twin; the shared GeoTwin platform serves two federated pilot instances. |
| ML | Machine Learning; LSTM forecasting and Random Forest risk classification for Service 1. |
| MIM | Minimal Interoperability Mechanism under MIMs Plus (Living-in.EU). |
| NGSI-LD | ETSI linked-data context information management API implemented with Scorpio. |
| ODRL | Open Digital Rights Language for cross-pilot data-sharing policies and grants. |
| OIDC | OpenID Connect for dashboard and API authentication. |
| OGC | Open Geospatial Consortium standards reflected in map and vector services. |
| POI | Point of Interest Smart Data Model used for vulnerable facilities and EEA stations. |
| RF | Random Forest classifier for environmental health risk levels. |
| SaaS | Software as a Service; each municipality operates a logical pilot instance on shared cloud infrastructure. |
| SHAP | Explainability method applied to machine-learning outputs shown in the governance UI. |
| STAC | SpatioTemporal Asset Catalog metadata for Sentinel products in object storage. |
| WP | Work Package in the GeoTwin-ELBG work plan. |

## Executive Summary

| Element | Response |
| --- | --- |
| Aim of the document | This deliverable records the priority use cases, stakeholders, and high-level architecture of GeoTwin-ELBG at the VALIDATE phase. It is the technical baseline for DEFINE and IMPLEMENT and supports PD4 governance and the second PD2 interoperability assessment. |
| Summary of content | The pilot is a Greece–Bulgaria cross-border LDT for Nestos and Sandanski without reliance on new municipal sensors. EU open data (Copernicus CAMS and Sentinel, EEA, OpenStreetMap, Eurostat) feeds Bonobo ingestion into NGSI-LD entities, historized analytics, and machine-learning services. Service 1 delivers 48–72 h forecasts and vulnerability-weighted alerts; Service 2 delivers policy sensitivity and what-if exploration with mandatory human approval. The stack is open source (Docker Compose, Scorpio, FastAPI, Next.js, PostGIS, Garage, Keycloak, DCAT-AP, LDES, in-process ODRL sharing). |
| Conclusions and next steps | The architecture is demonstrated in the project repository with automated API and dashboard validation. Next steps are production hardening on Hetzner Cloud, municipal user acceptance testing, asset publication to LDT4SSC, PD4 formalisation, and optional Eclipse Dataspace Connector integration if federation tests require it. |

## 1. Introduction

GeoTwin-ELBG is an 18-month LDT4SSC pilot led by LIONCODE PC. Nestos and Sandanski are operating municipalities; LabGeo/AUTh is the scientific partner; the Kavala Chamber supports dissemination. The consortium follows Explore, Validate, Define, and Implement. PD3 is delivered in month 6 under Work Package 3, Task 3.4.

PD3 records the technical and functional design at the end of VALIDATE: use cases, architecture, data, standards, and interoperability. It builds on PD1 and the first PD2 and feeds PD4 and PD5.

Day-to-day behaviour is defined in consortium technical guides (services, ingestion, machine learning, data sharing). PD3 summarises that implementation for the grant template and does not replace those living documents.

Municipalities seldom afford dense air-quality sensor networks. GeoTwin combines Copernicus downscaling, LSTM forecasting, federated NGSI-LD twins, and prescriptive analytics with human-in-the-loop governance, moving from descriptive dashboards to actionable foresight.

## 2. Pilot Overview

### 2.1 Pilot description

Nestos and Sandanski face shared transboundary air-quality pressures. Neither has neighbourhood-scale monitoring or tools to warn schools, clinics, and care homes before pollution peaks. The pilot offers a shared digital twin built on EU earth observation and open geodata instead of new municipal IoT.

Nestos runs citizen digital services and some IoT that may link later. Sandanski has mature e-government but no environmental data platform. Both provide political backing and co-financing.

The twin addresses missing local air-quality intelligence, reactive policy, lack of quantitative “what-if” evidence, and weak cross-border alert coordination.

### 2.2 Pilot objectives

Strategic objectives are cross-border environmental intelligence, contribution to EU air-quality goals, and open-source LDT assets for LDT4SSC reuse.

Operational objectives are 48–72 hour forecasts, vulnerability-aware alerts, scenario and sensitivity tools for planners, and ODRL-governed sharing between pilots.

Technical objectives are MIMs Plus maturity (PD2 score at least 3), NGSI-LD Smart Data Models, a DCAT-AP catalogue, LDES where applicable, and GDPR-compliant EU hosting.

Expected impact is better protection of vulnerable groups, less manual monitoring, and evidence-based mobility and environment decisions. KPIs use MLflow, dashboard logs, and governance metrics.

### 2.3 Pilot constraints and assumptions

Personal data are avoided in core ML flows. Hosting stays in the EU (Hetzner Cloud, Germany/Finland regions). Vulnerability data are facility-level points of interest. Cross-pilot access relies on audited ODRL grants on the REST sharing API, consistent with GDPR Article 44.

Copernicus use depends on registered ADS and CDSE access, pipeline quality checks, and redundant CAMS and Sentinel sources.

Data stewards start in month 1. INSPIRE and OpenStreetMap can substitute if municipal vulnerability data are late.

Nestos IoT and e-Nestos are optional; pilot KPIs do not require new hardware.

All AI outputs are advisory. Municipal staff must approve, adapt, or reject proposals before any external action.

### 2.4 Scope of the Pilot

Geographically, the pilot covers Nestos and Sandanski and the Copernicus context needed for downscaling. It does not cover national LDT federation beyond these two sites.

The project runs eighteen months; PD3 closes VALIDATE at month 6. Post-pilot hosting economics are for PD5.

Domains include environment, public-health vulnerability, and urban mobility policy scenarios. Building-information modelling, cadastre twins, and live traffic telematics are excluded initially.

In scope are the GeoTwin SaaS stack: API, dashboard, Scorpio, pipelines, ML, catalogue, and sovereign sharing. Replacing municipal back-office systems is out of scope.

Hardware is EU cloud virtual machines with Docker Compose. A municipal IoT roll-out remains optional after the pilot.

## 3. Use case definitions

The pilot delivers one cross-domain use case expressed as two grant services, documented below with the MIM8 identification fields.

### 3.1 Use case identification 1 — Service 1

| Field | Response |
| --- | --- |
| Use case title | Predictive environmental health risk assessment. |
| Application area / domain | Environment combined with public health: air quality, vulnerability of sensitive facilities, and operational alerting. |
| Geography | Federated pilot regions Nestos (Greece) and Sandanski (Bulgaria), exposed in the platform as pilot cases nestos and sandanski. |
| Brownfield / Greenfield | Brownfield municipalities with emerging digital services; greenfield construction of the open-source GeoTwin-ELBG LDT platform. |
| Lead organisation | LIONCODE PC for platform engineering; LabGeo/AUTh for validation of downscaling against EEA reference measurements. |
| Purpose of the LDT | Deliver neighbourhood-scale forecasts and vulnerability-weighted risk intelligence without deploying local sensor networks. |
| Problem that is addressed | No affordable local monitoring, reactive governance, and vulnerable populations without advance warning of pollution episodes. |
| How the LDT solves this (type of analysis) | Ingest Copernicus and Sentinel data with EEA and OSM context; apply statistical downscaling; train and run LSTM 48–72 h forecasts and Random Forest risk scoring with SHAP explainability; publish NGSI-LD entities; surface maps, analytics, and proposals; propagate high-severity alerts across the border. |

**Sources.** Grant narrative and Service 1 definition: `docs/Description.md` (§1.8 use cases, §2.1 relevance). Machine-learning scope: `docs/ml/README.md`, `docs/ml/Prediction.md`, `docs/ml/RiskClassification.md`, `docs/ml/Downscaling.md`. Pipeline and entity types: `docs/ingestion/README.md`, `storage/pipelines/README.md`. Smart Data Models: `docs/smart-data-models/AirQualityObserved.md`, `WeatherObserved.md`, `PointOfInterest.md`. Cross-border alerts and sharing: `docs/platform/Data-Sharing.md`. Pilot regions and roles: `README.md` (Keycloak realms), `docs/platform/Services.md`.

### 3.2 Use case identification 2 — Service 2

| Field | Response |
| --- | --- |
| Use case title | Prescriptive policy sensitivity and scenario explorer. |
| Application area / domain | Urban planning, mobility, and environment: exploring interventions before physical implementation. |
| Geography | Same federated pilots; scenarios are per municipality with optional regional comparison for researcher roles. |
| Brownfield / Greenfield | Existing municipal planning processes (brownfield) augmented by a new analytics layer built on Service 1 outputs (greenfield capability). |
| Lead organisation | LIONCODE PC for software; municipal planning and environment staff as domain owners and validators. |
| Purpose of the LDT | Quantify expected air-quality effects of policy levers and rank options with uncertainty bounds before commitment. |
| Problem that is addressed | Costly trial-and-error policies and absence of shared quantitative evidence for cross-border coordination. |
| How the LDT solves this (type of analysis) | Analyse historized CAMS and Sentinel series with SALib sensitivity and asynchronous what-if jobs; present results in MapLibre-backed UI; create proposals for human review. Outputs are statistical sensitivity estimates, not physics-based CFD simulation. |

**Sources.** Service 2 narrative: `docs/Description.md` (§1.8, Service 2). What-if and sensitivity implementation: `docs/ml/WhatIf.md`, `docs/ml/README.md` (scenario API, jobs worker). Operator experience: `docs/user-manuals/en/scenario-planning.md`, `docs/user-manuals/en/getting-started.md`. Governance linkage: `docs/platform/Services.md` (human oversight and proposals). REST surface: `rest/app/routers/scenarios` (OpenAPI via `/docs`).

### 3.3 Use case workflows

For Service 1, scheduled Bonobo pipelines collect Copernicus CAMS air-quality and weather products, Sentinel catalogue and openEO indicators from the Copernicus Data Space, European Environment Agency station data, OpenStreetMap road context, Eurostat demographics, and reference vectors (including INSPIRE-aligned boundaries). These flows normalise observations into FIWARE Smart Data Models, write current state to the Scorpio NGSI-LD broker, historize time series in TimescaleDB, and store rasters and sidecars in Garage. A unified dataset build feeds LSTM 48–72 hour forecasts and Random Forest environmental health risk scoring; inference results are published back as entities and exposed on the map, analytics views, and notification paths.

The Service 1 operator journey begins with Keycloak sign-in to the home pilot realm. The municipal employee reviews the layers map and machine-learning jobs, receives alerts when thresholds are exceeded, and acts on governance proposals by approving, adapting, or rejecting recommendations. Outputs include NGSI-LD observations, historical trends, GeoJSON risk zones, CSV exports for reporting, and high-severity alerts propagated to the partner municipality when configured.

For Service 2, the operator defines a what-if scenario or sensitivity study in the dashboard or through the scenario API. A background jobs worker executes analysis on historized environmental series and Service 1 forecasts, using policy parameters such as mobility proxies within the pilot boundary. Results are presented as ranked sensitivities with confidence intervals and automatically open a proposal in pending review status.

The Service 2 operator reads results as statistical estimates (not physics-based dispersion simulation), confirms transparency and disclaimer text in the review user interface, and records a formal decision with audit events. Approved content does not trigger external municipal systems automatically in the pilot phase.

[Consortium input: attach Service 1 data-flow and federated architecture figures in the Word template where figure placeholders are provided.]

**Sources.** Ingestion flow and graph names: `docs/ingestion/README.md`, `storage/pipelines/README.md`, `cron/README.md`. Runtime stack and operator routes: `docs/platform/Services.md`, `README.md`. ML publish path: `docs/ml/README.md`. Alerts and proposals: `docs/platform/Services.md` (governance), `ml/inference/alerts.py`, `ml/whatif/orchestrator.py` (referenced in Services guide). Dashboard journey: `docs/user-manuals/en/getting-started.md`, `reading-the-map.md`, `ml-operations.md`.

### 3.4 Key stakeholders of the use case

**Plan for involvement and scale**

Engagement follows Explore–Validate–Define–Implement. In months 1–6, co-design workshops in Nestos and Sandanski involve environment, health, and planning staff; the target is about ten municipal officials (roughly five per municipality).

From month 2, the Data Governance Board meets quarterly with one representative per partner (LIONCODE PC, Nestos, Sandanski, Kavala Chamber, LabGeo/AUTh), chaired by the LIONCODE project manager.

LIONCODE’s core team (about seven roles: architecture, backend, ML, full stack, frontend, UX) delivers the platform. LabGeo/AUTh supports validation from month 4 with senior and doctoral researchers. EU data agencies are reached through automated pipelines, not standing meetings.

In months 7–11, municipalities receive dashboard training, integration testing, and at least four acceptance sessions per site (project KPI). Month 14 adds a bilateral validation workshop. The Kavala Chamber runs at least two citizen consultations in months 14–15. Schools and care homes are consulted on vulnerability and alerts; facility counts match municipal POI data [consortium input: final POI counts].

**Roles and value added**

Nestos and Sandanski operate the twin, supply vulnerability data, validate outputs, approve sharing, and decide on AI proposals. They gain cross-border, neighbourhood-scale foresight without new sensors.

LIONCODE builds and runs the platform and trains users. LabGeo/AUTh validates models and downscaling. LDT4SSC supplies methodology and a repository for reusable assets.

Copernicus, EEA, Eurostat, OSM, and INSPIRE-related data feed the twin automatically. Municipalities add local vulnerability sites EU data cannot capture.

Municipal staff in environment, health, and planning are the main users; researchers may access partner data under ODRL. The dashboard delivers maps, forecasts, scenarios, and governance—not raw API feeds.

Citizens, schools, and care homes benefit when staff act on warnings. The Kavala Chamber disseminates results to business and civil society. Personal data are not held in the twin core.

**Sources.** Stakeholder roster and roles: `docs/Description.md` (§1.2–1.3, §1.6 coordination, §3.3 project team). Engagement phases and deliverable anchors: `docs/Description.md` (§3.1 work plan, PD1–PD5 mapping). KPI counts (acceptance sessions, consultations, trained staff): `docs/Description.md` (§4.1 KPI table). Data Governance Board and 5W2H: `docs/Description.md` (§3.5.1). Ethics and POI-only vulnerability: PD1 narrative summarised in `docs/Description.md` (§3.8).

## 4. LDT Interconnection

### 4.1 High-level LDT interconnection

GeoTwin-ELBG realises the LDT4SSC seven-layer blueprint as federated software-as-a-service. One shared codebase supports two logical pilot instances, distinguished by Keycloak realms, dataset ownership, and map regions. Scorpio, the DCAT-AP catalogue, LDES publication, and the in-process ODRL dataspace form a common interoperability layer. Municipal employees work in their home pilot; administrators and researchers may access partner data only under explicit policy.

Alignment with the European Interoperability Framework is expressed across four layers. The legal layer combines the consortium agreement, PD1 data-governance classes, and machine-readable ODRL templates. The organisational layer relies on municipal data stewards, the Data Governance Board, and mandatory human-in-the-loop review of advisory AI outputs. The semantic layer standardises on NGSI-LD Smart Data Models and DCAT-AP 3.0 catalogue metadata. The technical layer exposes REST and OpenAPI, OpenID Connect, public open-data routes, LDES streams, and the NGSI-LD broker in line with EIF technical guidance.

**Sources.** Seven-layer and SaaS deployment: `docs/Description.md` (§3.6 technical implementation). Federated instances and IAM: `docs/platform/Services.md`, `README.md`. EIF and MIMs mapping: `docs/platform/MIMs-Compliance.md`, `docs/Description.md` (§2.4). Platform health and public APIs: `docs/platform/Services.md` (`/health`, OpenAPI). ODRL dataspace: `docs/platform/Data-Sharing.md`, `sharing/`, `catalog/policies/`.

### 4.2 Technical requirements covering data sources, models, and standards

Copernicus CAMS is retrieved through the Atmosphere Data Store and ingested via dedicated Bonobo graphs into AirQualityObserved and WeatherObserved entities with matching historized tables. The Copernicus Data Space supplies Sentinel STAC metadata and openEO composite indicators (for example vegetation, nitrogen dioxide, aerosol, land-surface temperature) stored in object storage and PostGIS, with digital elevation context where required.

The European Environment Agency contributes station metadata and measurements used both as entities and as validation references. OpenStreetMap provides road-network summaries and reference geometries. Eurostat contributes demographic sidecars. INSPIRE and EEA vector products populate administrative and land-use layers. Each municipality ingests vulnerability sites as PointOfInterest entities. Ingestion is scheduled through the project cron daemon or run on demand through standard make targets.

Information is modelled with FIWARE Smart Data Models on NGSI-LD, extended where necessary and documented in consortium model guides. The open-data catalogue implements DCAT-AP 3.0. Cross-pilot sharing uses ODRL 2.2 policy templates and grant enforcement in the REST API. Provenance follows W3C PROV-O with a planned extension to fuller MIM8 lineage by month 9. Time-ordered discovery of Sentinel and indicator updates is offered through LDES and TREE hypermedia on public routes.

External interfaces include the Scorpio NGSI-LD API proxied for authenticated management; Keycloak for OAuth 2.0 and OpenID Connect with role-based pilot scope; map services as GeoJSON and raster tiles without a proprietary map server; the DCAT-AP catalog API, OpenAPI documentation, and public open-data routes for discovery; and automated smoke, performance, and dashboard end-to-end tests before releases and user acceptance.

**Sources.** Data sources and pipeline matrix: `docs/ingestion/README.md`, `storage/pipelines/README.md`, `sources/registry.py`. Models and validation: `docs/smart-data-models/` (README and per-type guides). Catalogue: `docs/platform/Catalog.md`, `catalog/datasets.yaml`. LDES: `docs/platform/LDES.md`, `catalog/ldes.py`. Provenance: `docs/platform/Provenance.md`. Map API (no GeoServer): `docs/platform/Map-Layers.md`. External API references: `docs/References.md`, `.env.example`. Scorpio and broker: `storage/broker/README.md`.

### 4.3 Interoperability architecture

Service 1 composes reused open-source components (Scorpio, Keycloak, TimescaleDB, Garage) with adapted ingestion graphs, REST routes, dashboard modules, and per-pilot machine-learning training splits. It delivers forecasting, risk scoring, maps, LDES views, alerts, and proposals.

Service 2 reuses the environmental history and forecast outputs from Service 1 and adds asynchronous scenario jobs, sensitivity analysis, MapLibre scenario visualisation, and the same proposals governance path.

Data move from collection through normalisation, persistence in broker, time-series, and object stores, analysis and publication, and finally sharing on open routes or under ODRL grants, with audit logs and backups throughout. Operations rely on infrastructure-as-code (Docker Compose and Makefile), scheduled ingestion in production, and documented backup and restore procedures for the main data stores.

Quality assurance combines API and data-sharing automated tests, performance budgets, Playwright checks on critical dashboard paths, and broker health checks before demonstrations and municipal acceptance sessions.

**Sources.** Component inventory and ports: `docs/platform/Services.md`, `docker-compose.yml`, `Makefile`. Service composition: `docs/ml/README.md`, `docs/platform/Services.md`. Lifecycle and cron: `docs/ingestion/README.md`, `cron/schedules.py`. Backup and DR: `docs/platform/Backup-Retention-DR.md`. Tests: `docs/platform/Validation.md`, `tests/test_data_sharing.py`.

### 4.4 Challenges envisioned for interoperability

Optional Nestos IoT integration may diverge from the Copernicus-first roadmap; the pilot keeps IoT on a separate track so acceptance criteria depend only on EU open data. Grid-based CAMS products must align with municipal vector data; the platform standardises on WGS84 and performs transforms in PostGIS during ingestion and map publication.

Pilot isolation must coexist with cross-border research; Keycloak realms and pilot attributes scope municipal users, while researchers gain cross-pilot visibility only through approved ODRL grants. Extensions beyond canonical Smart Data Models are documented with validation rules and OpenAPI schemas so partners can implement compatible clients.

Programme expectations around EDC and SIMPL federation are met today by an in-process ODRL dataspace with auditable workflow; a containerised Eclipse Dataspace Connector remains an optional adjunct for external LDT connectors if federation tests require it. Cross-instance NGSI-LD synchronisation latency is mitigated with broker subscriptions, the sharing API for restricted histories, and documented cross-border alert propagation.

**Sources.** Risk register: `docs/Description.md` (§3.7). EDC versus REST dataspace: `docs/platform/Data-Sharing.md`, `TODO` (EDC implemented in REST), `docs/Description.md` (§3.6, PD4 note). CRS and PostGIS: `storage/pipelines/`, `docs/platform/Map-Layers.md`. Smart Data Model extensions: `docs/smart-data-models/validation-rules.md`. Alert federation: `docs/platform/Data-Sharing.md` (cross-border alerts section).

### 4.5 Proprietary components

All application software in the deployed stack is open source; licences are inventoried in the project FOSS list. Copyleft databases and object storage (ParadeDB, Garage) remain deployable from upstream sources without closed runtimes. Map delivery uses a native REST layer service; GeoServer is not required.

Hetzner Cloud hosting is a commercial service but does not prevent redeployment on any EU GDPR-compliant infrastructure running the same containers. Copernicus APIs require registration but are not proprietary products. Any municipality may reproduce the pilot from published compose files, automation targets, and documentation; optional federation may add the open-source Eclipse Dataspace Connector under EPL-2.0 if a standalone connector is mandated.

**Sources.** Licence inventory: `docs/FOSS.txt`. Open-source stack claim: `docs/Description.md` (§3.6), `README.md`. GeoServer removal: `docs/platform/Map-Layers.md`, `TODO`. Hosting: `docs/Description.md` (§3.5.1 WHERE, §3.5.2). Optional EDC: `docs/References.md`, `.env.example` (commented EDC variables).

### 4.6 Interconnection with other LDTs

Other Local Digital Twins can consume GeoTwin open routes without authentication for catalogue metadata, public observations, and LDES streams. NGSI-LD allows entity exchange with FIWARE-compatible brokers. DCAT-AP supports dataset discovery. LDES and TREE reduce the need for bulk raster downloads. OpenID Connect issuer metadata and OpenAPI describe authenticated service access for partner systems.

Restricted municipal histories require a consumer request, provider approval, and time-limited ODRL grant before access. Training artifacts, policies, and infrastructure templates are intended for publication to the LDT4SSC Assets Repository during later work packages. Deeper federation may proceed through the same grant workflow or, if required, through future EDC contract negotiation aligned with SIMPL dataspace principles.

**Sources.** Inter-LDT mechanisms: `docs/platform/MIMs-Compliance.md`, `docs/platform/Catalog.md`, `docs/platform/LDES.md`, `docs/platform/Data-Sharing.md`, `docs/platform/Services.md` (public `/api/open/*`, catalog). Asset publication intent: `docs/Description.md` (§4.2 expected results). Programme links: `docs/References.md` (LDT4SSC Knowledge Hub, SIMPL).

## 5. Conclusion

GeoTwin-ELBG demonstrates a feasible cross-border, sensor-free environmental Local Digital Twin. Two complementary services share a standards-based interoperability layer encompassing NGSI-LD, DCAT-AP, OpenID Connect, ODRL, and LDES. The component map is implemented and verified in the consortium repository.

During DEFINE, the consortium will harden production deployment on EU cloud infrastructure, complete end-to-end Service 1 and Service 2 paths, and extend provenance metadata. Month 9 delivers the PD4 governance schema. Months 10 and 11 focus on municipal user acceptance in Nestos and Sandanski. Month 15 refreshes PD2 interoperability scoring with a target of at least three. Months 17 and 18 emphasise asset publication and the PD5 exploitation report.

For exploitation, other European municipalities can adopt the zero-hardware model using published infrastructure definitions, Smart Data Models, and ingestion pipelines together with Copernicus credentials on EU-hosted infrastructure.

**Sources.** Milestone plan: `docs/Description.md` (§3.1 phases, PD3–PD5 schedule). Technical readiness statements: `docs/platform/Validation.md`, `docs/platform/MIMs-Compliance.md`. Exploitation and assets: `docs/Description.md` (§4.1–4.2). This PD3 text cross-checks implementation docs listed in `docs/README.md`.

## Bibliography

European Commission, European Interoperability Framework, https://interoperable-europe.ec.europa.eu/collection/iopeu-monitoring/european-interoperability-framework-detail.

LDT4SSC Knowledge Hub, https://knowledgehub.ldt4ssc.eu/.

Living-in.eu, MIMs Plus version 8, https://living-in.eu/group/7/commitments/mims-plus-version-8-2025.

ETSI and FIWARE, NGSI-LD, https://ngsild.org/.

FIWARE Smart Data Models, https://www.fiware.org/smart-data-models/.

SEMIC, DCAT-AP 3.0, https://semiceu.github.io/DCAT-AP/releases/3.0.0/.

W3C, ODRL 2.2, https://www.w3.org/TR/odrl-model/.

SEMIC, Linked Data Event Streams, https://semiceu.github.io/LinkedDataEventStreams/.

Copernicus Atmosphere Monitoring Service, https://atmosphere.copernicus.eu.

Copernicus Data Space Ecosystem, https://dataspace.copernicus.eu.

European Environment Agency, https://www.eea.europa.eu.

European Union, Artificial Intelligence Act, https://artificialintelligenceact.eu/the-act/.

GeoTwin-ELBG consortium, internal technical documentation (project description, services guide, MIMs compliance tracker).

## List of figures

[Consortium input: EU and programme branding images on the title page per grant guidelines.]

[Consortium input: Figure showing Service 1 data flow from EU sources through ingestion, broker, databases, machine learning, and dashboard — section 3.3.]

[Consortium input: Figure showing federated LDT architecture for Nestos and Sandanski with interoperability layer — section 4.1.]

## Disclaimer (report)

The content of this report reflects only the author’s view. The European Commission is not responsible for any use that may be made of the information it contains.
