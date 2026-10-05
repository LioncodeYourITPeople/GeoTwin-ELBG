# MIMs Plus compliance tracker

Working log of GeoTwin against the MIMs Plus requirements we are checking. Numbering and titles follow the checklist used in this review (not the older mapping in [Description.md](../Description.md)).

**Legend:** `met` · `partial` · `gap` · `n/a` · `not reviewed`

| MIM | Capability | Requirement | Status |
| --- | --- | --- | --- |
| MIM0 Accessing Data | 1. Machine-readable data is retrievable through the web | 1. At least one machine-readable format | **met** |
| MIM0 Accessing Data | 1 | 2. Retrievable via a standard web-based mechanism | **met** |
| MIM0 Accessing Data | 1 | 3. Access mechanism(s) formally described | **met** |
| MIM0 Accessing Data | 1 | 4. Payload data models specified (see MIM2) | **met** |
| MIM0 Accessing Data | 2. Access is structured and queryable | 1. Structured and consistent interface | **met** |
| MIM0 Accessing Data | 2 | 2. Basic querying and/or filtering | **met** |
| MIM0 Accessing Data | 3. Changes in data can be subscribed to | 1. Mechanism to receive updates on data changes | **met** |
| MIM0 Accessing Data | 3 | 2. Multiple subscription mechanisms | **met** |
| MIM2 Representing Data | 1. Consistent data models for interoperability | 1. Explicit, documented, catalogued models | **met** |
| MIM2 Representing Data | 1 | 2a. Based on standardised data models | **met** |
| MIM2 Representing Data | 1 | 2b. Extend closest standard when needed | **met** |
| MIM2 Representing Data | 1 | 3. Support Accessing and Interlinking MIMs | **met** |
| MIM2 Representing Data | 2. Transformable to a common data model | 1. Explicit, documented, catalogued models | **met** |
| MIM2 Representing Data | 3. Open standardised serialisation | 1. At least one machine-readable open format | **met** |
| MIM2 Representing Data | 3 | 2. Documentation sufficient for independent interpreters | **met** |
| MIM2 Representing Data | 3 | 3. Multi-format serialisations preserve meaning | **met** |
| MIM2 Representing Data | 3 | 4. Validation via open schemas / constraints | **met** |

Source: [MIMs Plus (Living-in.EU)](https://living-in.eu/group/7/commitments/mims-plus-version-8-2025).

---

## MIM0: Accessing Data

### Capability 1: Machine-readable data is retrievable through the web

#### Requirement 1. Retrieval in at least one machine-readable format

> Systems MUST allow retrieval of data in at least one machine-readable format. Formats can be specified through HTTP Content-Negotiation.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** JSON (`application/json`) satisfies the MUST. Content negotiation (`Accept` / `?f=`) is optional (“can”), not a second requirement.

**Evidence**

- FastAPI REST returns JSON with `Content-Type: application/json` on catalog, open data, map metadata, sharing, NGSI-LD proxy, and most other APIs (`rest/app/`).
- Public examples: `GET /api/catalog/datasets`, `GET /api/open/ngsi-ld/entities`, `GET /api/open/ldes`, `GET /api/map/layers`.
- Extra machine-readable distributions exist (JSON-LD, GeoJSON payloads, CSV, GeoTIFF) but are not required for this item.

**Out of scope for this item**

- HTTP `Accept` negotiation on the same URL (not implemented on GeoTwin REST; Scorpio supports `Accept: application/ld+json` when called directly).
- OGC-style `?f=` fallback.

**Related**

- [Catalog.md](Catalog.md)
- [LDES.md](LDES.md)
- OpenAPI: `GET /openapi.json` / `GET /docs`

#### Requirement 2. Retrievable via a standard web-based mechanism

> Data MUST be retrievable via at least one standard web-based mechanism.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** HTTP REST is a standard web-based access mechanism. Open datasets are reachable with unauthenticated `GET`; restricted datasets use the same HTTP API with OAuth2/OIDC.

**Evidence**

- FastAPI HTTP API (`rest/app/main.py`), documented at `GET /openapi.json` and `GET /docs`.
- Public retrieval: `GET /api/catalog/datasets`, `GET /catalog.jsonld`, `GET /api/open/ngsi-ld/entities`, `GET /api/open/ldes`, `GET /api/open/layers`.
- Same stack also exposes NGSI-LD over HTTP (Scorpio, proxied at `/api/open/ngsi-ld/*` and `/api/ngsi-ld/*`).
- Distributions in the catalog resolve to HTTP URLs (Garage, REST, NGSI-LD).

**Out of scope for this item**

- Which HTTP API style (REST vs OGC vs SPARQL) — any one standard web mechanism is enough.
- Formal description of the mechanism (OpenAPI) — Capability 1 Requirement 3.

**Related**

- [Catalog.md](Catalog.md)
- [Services.md](Services.md)
- README REST API table

#### Requirement 3. Access mechanism(s) formally described

> Access mechanism(s) MUST be formally described.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** The HTTP REST access mechanism is formally described as machine-readable OpenAPI (FastAPI-generated) at a well-known URL. That is sufficient; a second description format is not required.

**Evidence**

- OpenAPI JSON: public `GET /openapi.json` (default FastAPI schema for `GeoTwin API` in `rest/app/main.py`).
- Human-readable views of the same spec: `GET /docs` (Swagger UI), `GET /redoc`.
- Twin self-description points at the spec: `GET /api/twin` → `links.openapi` = `/openapi.json` (`rest/app/twin_descriptor.py`).
- Security is part of the description: protected routes use HTTP Bearer (`auth/fastapi.py`).
- DCAT-AP (`GET /catalog.jsonld`) describes datasets and distribution URLs; it complements OpenAPI but is not the access-mechanism spec.

**Out of scope for this item**

- Perfect Pydantic schemas on every loosely typed `dict` endpoint.
- A separately published AsyncAPI for NGSI-LD subscriptions.
- Formal OpenAPI for Garage/S3 or Scorpio’s native broker UI (those are not the GeoTwin access mechanism claimed for Requirements 1–2).

**Related**

- OpenAPI: `GET /openapi.json` / `GET /docs` / `GET /redoc`
- Twin descriptor: `GET /api/twin`

#### Requirement 4. Payload data models specified

> Data Models used by payloads should be specified (see MIM2).

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** This is a SHOULD, not a MUST. Core observation payloads are specified as FIWARE Smart Data Models on NGSI-LD (the MIM2 pointer). Other access payloads use named specs (DCAT-AP, LDES/TREE, OpenAPI/Pydantic). A full MIM2 review is still separate.

**Evidence**

- NGSI-LD entity types `AirQualityObserved`, `WeatherObserved`, `PointOfInterest` with FIWARE spec URLs in `GEOTWIN_SUPPORTED_MODELS` (`storage/broker/context.py`).
- Per-entity `@context` (ETSI + FIWARE + GeoTwin terms) in `storage/broker/json_ld.py`; vendored contexts under `storage/broker/contexts/`.
- Pydantic validation schemas in `storage/broker/schemas/`; docs in [smart-data-models/](../smart-data-models/README.md).
- Catalog records `ngsi_entity_type` on datasets; DCAT export `dct:conformsTo` DCAT-AP 3.0.
- Twin descriptor lists `entityTypes` (`GET /api/twin`).
- REST request/response bodies are described in OpenAPI via Pydantic models (Capability 1 Requirement 3).

**Out of scope for this item**

- Completeness of MIM2 (context information management, subscriptions, federation).
- Every loosely typed JSON envelope (health, jobs) having a published ontology.

**Related**

- [smart-data-models/README.md](../smart-data-models/README.md)
- [Catalog.md](Catalog.md)

### Capability 2: Access is structured and queryable

#### Requirement 1. Structured and consistent interface

> Systems MUST provide data through a structured and consistent interface.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** Data is served through HTTP resource APIs with stable paths, HTTP methods, and JSON (or NGSI-LD) payloads — not ad-hoc file dumps. That meets the MUST. Query expressiveness is a later Capability 2 requirement.

**Evidence**

- Resource-oriented REST under `/api/…` (catalog, open data, NGSI-LD, map, sharing, observations) with list/detail URLs and Pydantic response models (`rest/app/routers/`).
- Twin Manager surface `/api/tm/…` with a declared capability set (`GET /api/twin`, `rest/app/tm/router.py`).
- NGSI-LD entity interface (Scorpio + GeoTwin proxy): typed entities, `id` / `type` / `limit` / `offset`.
- Recurring collection envelope `{ items, total }` on catalog, observations, jobs, scenarios, sharing.
- OpenAPI enumerates the same interface (Capability 1 Requirement 3).

**Out of scope for this item**

- Identical JSON envelopes on every route (open NGSI-LD entities return a bare array).
- Dual `/api` vs `/api/tm` prefixes — both are structured HTTP APIs.
- Filter/search power (pagination, spatial, temporal) — Capability 2 Requirement 2.

**Related**

- OpenAPI: `GET /openapi.json`
- Twin descriptor: `GET /api/twin`
- [Catalog.md](Catalog.md)

#### Requirement 2. Basic querying and/or filtering

> Systems MUST support basic querying and/or filtering (e.g. by time, location, attributes).

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** The MUST is **basic** query/filter, with time, location, and attributes as examples — not a full OGC Filter or NGSI-LD `q`/`georel` on every resource. Those three dimensions are all available on the data APIs.

**Evidence**

- **Time:** `GET /api/ngsi-ld/observations?since=&until=` (`rest/app/routers/ngsi_ld.py`); LDES `after` on `/api/open/ldes/sentinel` and `/indicators`.
- **Location / region:** catalog and observations `pilot_case`; map `pilot_region` / `group`; raster `GET /api/layers/{id}/bbox`; map PNG tiles by `z/x/y`.
- **Attributes:** catalog `q`, `theme`, `format`, `upstream_source`; NGSI-LD / open entities `type` / `id`; observations `entity_type`; raster `indicator`.
- Pagination: `limit` / `offset` on observations and open entity queries.

**Out of scope for this item**

- A single query language across all datasets.
- Full geospatial predicates (`georel`, bbox-on-entities) on the public NGSI-LD proxy.
- Advanced search (full text, faceted Solr/Elastic).

**Related**

- [Catalog.md](Catalog.md)
- [Map-Layers.md](Map-Layers.md)
- [LDES.md](LDES.md)

### Capability 3: Changes in data can be subscribed to

#### Requirement 1. Mechanism to receive updates on data changes

> Systems for use cases that require notifications SHALL provide at least one mechanism to receive updates on data changes.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** Use cases that need change notifications exist (entity historization, threshold alerts, cross-border alerts, governance). At least one mechanism is in place: NGSI-LD subscriptions on Scorpio that POST entity updates to GeoTwin. That satisfies the SHALL.

**Evidence**

- Scorpio NGSI-LD subscriptions for `AirQualityObserved`, `WeatherObserved`, `PointOfInterest` (`storage/broker/subscriptions.py`, `POST /api/ngsi-ld/subscriptions/geotwin`).
- Callback `POST /api/ngsi-ld/notifications` historizes changed entities into TimescaleDB.
- Conditional subscriptions (`build_threshold_subscription`) for attribute-based alert queries.
- In-app notifications for proposal workflow and federated alerts (`GET /api/notifications`, `user_notifications`).
- Pull-based change feed: LDES `after` on Sentinel/indicator streams (polling, not push).

**Out of scope for this item**

- Public webhook API for arbitrary third-party subscribers.
- MQTT / WebSockets / AsyncAPI.
- LDES as a push event broker (explicitly out of LDES scope).

**Related**

- [LDES.md](LDES.md)
- [Data-Sharing.md](Data-Sharing.md) (federated alert notifications)
- [Services.md](Services.md) (in-app notification bell)

#### Requirement 2. Multiple subscription mechanisms

> Systems MAY support multiple subscription mechanisms depending on use case.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** This is a MAY, so a single mechanism would already comply. GeoTwin goes further and uses different channels per use case.

**Evidence**

- **NGSI-LD push** — Scorpio subscriptions → `POST /api/ngsi-ld/notifications` (entity historization, threshold `q` filters).
- **In-app notifications** — `GET /api/notifications` for governance proposals and cross-border alerts.
- **Pull / polling** — LDES `after` for Sentinel STAC and indicator rasters.

**Out of scope for this item**

- MQTT, WebSockets, or email as extra channels.
- A unified subscriber API covering all three mechanisms.

**Related**

- Capability 3 Requirement 1
- [LDES.md](LDES.md)

---

## MIM2: Representing Data

### Capability 1: Consistent data models for interoperability

All entities included in data sources are described using consistent data models to enable interoperability for applications and systems.

#### Requirement 1. Explicit, documented, unambiguous models

> Data models used for all entities in any data source shall be made explicit. They shall be well documented and have descriptive metadata, where the terms used shall be semantically unambiguous. For attributes related to units of measurement, time formats etc, the units, formats etc, used shall be made explicit. The data models should be catalogued so that they can be easily findable.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** NGSI-LD *entities* (the MIM2 subject) use FIWARE Smart Data Models with published specs, JSON-LD `@context` URIs, CEFACT `unitCode`, and ISO 8601 timestamps. Models are documented and findable (the SHOULD). Other artefacts (STAC, GeoJSON, GeoTIFF) use those named specs rather than FIWARE entity types, which is appropriate.

**Evidence**

- Explicit types: `AirQualityObserved`, `WeatherObserved`, `PointOfInterest` in `GEOTWIN_SUPPORTED_MODELS` with FIWARE `spec_url` (`storage/broker/context.py`).
- Docs with required/optional attributes, enums, examples: [smart-data-models/](../smart-data-models/README.md).
- Unambiguous terms: ETSI + FIWARE `@context` plus GeoTwin extension URIs (`storage/broker/json_ld.py`, `extensions.py`).
- Units: CEFACT codes on builders (`UGM3`, `CEL`, `P1`, `MTS`) and validation (`KNOWN_UNIT_CODES`).
- Time: `dateObserved` documented as ISO 8601 UTC; LDES `after` is ISO-8601.
- Findable: REST catalog `ngsi_entity_type`; `GET /api/twin` `entityTypes`; platform overview lists models; DCAT catalog of datasets.

**Out of scope for this item**

- Publishing FIWARE spec URLs as `dct:conformsTo` on every DCAT dataset (REST catalog already carries `ngsi_entity_type`).
- Treating STAC items / COG rasters / OSM GeoJSON as NGSI-LD entities.
- Replacing the placeholder GeoTwin namespace `https://geotwin-elbg.example/ns#`.

**Related**

- [smart-data-models/README.md](../smart-data-models/README.md)
- [Catalog.md](Catalog.md)
- MIM0 Capability 1 Requirement 4

#### Requirement 2a. Based on standardised data models

> Data models used shall be based (wherever possible) on commonly recognised standardised data models.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** Entity models are FIWARE Smart Data Models on ETSI NGSI-LD — the usual MIM2 standard. “Wherever possible” allows GeoTwin extensions for pilot-specific attributes. Other sources use STAC, GeoJSON, DCAT-AP, LDES/TREE, and PROV-O.

**Evidence**

- Core types from FIWARE Environment / PointOfInterest specs (`GEOTWIN_SUPPORTED_MODELS` `spec_url`).
- NGSI-LD serialization via Scorpio; `@context` from ETSI + Smart Data Models.
- Catalog metadata: DCAT-AP 3.0; lineage: W3C PROV-O; satellite events: LDES/TREE; map vectors: GeoJSON; Sentinel catalog: STAC.
- Custom attributes live in a GeoTwin namespace (FIWARE extension pattern), not a parallel entity type.

**Out of scope for this item**

- Zero custom properties (pilotCase, vulnerabilityScore, etc. are allowed).
- Contributing GeoTwin extensions back to the FIWARE catalogue.

**Related**

- [smart-data-models/README.md](../smart-data-models/README.md)
- [References.md](../References.md)

#### Requirement 2b. Extend closest standard when needed

> Where it is not possible to use existing standardised data models, efforts shall be made to extend existing standardised data models that are most closely aligned or to define new ones, following best practice and conventions of the community or organisation defining the data models.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** Pilot-specific needs are added as **NGSI-LD properties on existing FIWARE types**, in a GeoTwin namespace — the FIWARE extension convention. No parallel custom entity types were invented. A future river-level use case is planned as standard `WaterLevelObserved`, not a new type.

**Evidence**

- Extensions (`pilotCase`, `dataSource`, `isForecast`, `facilityType`, `vulnerabilityScore`, provenance fields) in `storage/broker/extensions.py` with URIs under `https://geotwin-elbg.example/ns#`.
- Same attributes documented as GeoTwin extensions on AirQualityObserved / WeatherObserved / PointOfInterest ([smart-data-models/README.md](../smart-data-models/README.md)).
- Serialized as NGSI-LD `Property` / `GeoProperty`; merged into per-type `@context` (`json_ld.py`).
- Unknown attributes flagged by validation (`GEOTWIN_EXTENSION_ATTRS`).
- `WaterLevelObserved` listed as deferred core SDM, not a homegrown model (`storage/broker/context.py`).

**Out of scope for this item**

- A production (non-example) namespace URI.
- Upstream contribution of extensions to the FIWARE Smart Data Models catalogue.

**Related**

- Requirement 2a
- [smart-data-models/README.md](../smart-data-models/README.md)

#### Requirement 3. Support Accessing and Interlinking MIMs

> Data models used shall support the exchange of data by using the relevant requirements of the MIMs on Accessing data and Interlinking data.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** The same NGSI-LD / JSON-LD models are the payloads of MIM0 (Accessing Data): HTTP REST, OpenAPI, query/filter, and subscriptions. They also carry linking primitives required for Interlinking (stable URNs, JSON-LD `@context`, DCAT identifiers). This item does not replace a later Interlinking MIM review.

**Evidence**

- **Accessing data (MIM0):** entities retrieved as JSON / JSON-LD via `/api/open/ngsi-ld/*`, `/api/ngsi-ld/*`, catalog distributions; filter by `type` / `id` / time / `pilot_case`; Scorpio subscriptions on these types.
- **Interlinking primitives:** entity `id` is `urn:ngsi-ld:{Type}:GeoTwin:local:…`; `@context` maps terms to HTTP URIs; DCAT `dct:identifier` and distribution URLs; NGSI-LD `Relationship` in the ETSI context map.
- Models are not UI-only or proprietary binary — they serialize on the access API.

**Out of scope for this item**

- Completing the Interlinking Data MIM (linksets, `owl:sameAs`, cross-dataset relationships).
- Extensive use of NGSI-LD `Relationship` attributes between entity types (most links today are URNs + catalog URLs).

**Related**

- MIM0 (all capabilities)
- [Catalog.md](Catalog.md)
- [smart-data-models/README.md](../smart-data-models/README.md)

### Capability 2: Transformable to a common data model

Different data models for the same entity that are used within a common data sharing ecosystem should be easily transformable into a common data model.

#### Requirement 1. Explicit, documented, catalogued models

> Data models used for all entities in any data source shall be made explicit. They shall be well documented and have descriptive metadata, where the terms used shall be semantically unambiguous. For attributes related to units of measurement, time formats etc, the units, formats etc, used shall be made explicit. The data models should be catalogued so that they can be easily findable.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** The SHALL text is the same as Capability 1 Requirement 1 and is already met there. Under this capability it is the prerequisite for mapping: source and target models are explicit so heterogeneous payloads can be (and are) transformed into FIWARE Smart Data Models as the common ecosystem model.

**Evidence**

- Same documentation, units, time formats, and catalogue as Capability 1 Requirement 1.
- Common target types: CAMS, EEA measurements, and LSTM forecasts all become `AirQualityObserved` (`dataSource` distinguishes origin); EEA stations and facilities become `PointOfInterest`.
- ETL builders: `storage/pipelines/nodes/transform.py`, `transform_eea_measurements.py`, `transform_eea.py`, `transform_vulnerable_facility.py`.
- JSON-LD expanded ↔ compact names: `compact_entity` in `storage/broker/entity_utils.py`.
- Catalog `ngsi_entity_type` names the common model per dataset.

**Out of scope for this item**

- A generic model-mapping engine or RML/SPARQL-Generate for arbitrary third-party schemas.
- Transforming STAC/COG/OSM into NGSI-LD entities (those stay in STAC/GeoJSON).

**Related**

- Capability 1 Requirement 1
- [ingestion/README.md](../ingestion/README.md)

### Capability 3: Open standardised serialisation

Data models can be serialised in open, standardised data formats so that data can be exchanged and interpreted consistently by different tools and implementations.

#### Requirement 1. At least one machine-readable open serialisation

> Each data model used shall have at least one defined machine-readable serialisation in an open, publicly available and implementation-independent data format.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** Every core entity model is serialised as NGSI-LD JSON-LD — an open, public, implementation-independent format (ETSI GS CIM 009 / W3C JSON-LD). That satisfies the SHALL (at least one). REST also exposes JSON for the same payloads.

**Evidence**

- Entity builders emit NGSI-LD Property/GeoProperty JSON (`storage/broker/smart_models.py`) with `@context` (`json_ld.py`).
- Scorpio exchange uses `Content-Type` / `Accept: application/ld+json` (`storage/broker/service.py`, `client.py`).
- Public/authenticated REST returns the same entities as JSON (`/api/open/ngsi-ld/*`, `/api/ngsi-ld/*`).
- Catalog distributions declare `application/ld+json` / `application/json` / `application/geo+json` (`catalog/datasets.yaml`).
- Other artefacts use open formats: DCAT-AP JSON-LD, GeoJSON, STAC JSON, GeoTIFF.

**Out of scope for this item**

- Multiple serialisations of the same model (e.g. RDF/XML, Turtle) — optional under Capability 3.
- Proprietary binary encodings for entities.

**Related**

- [smart-data-models/README.md](../smart-data-models/README.md)
- MIM0 Capability 1 Requirement 1

#### Requirement 2. Documentation sufficient for independent interpreters

> The documentation of the data format should be sufficient to allow the creation of non-proprietary application or interpretor that is able to reconstruct all the data stored in such a data format.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** This is a SHOULD. A third party can reconstruct entity payloads from public format specs (NGSI-LD / JSON-LD) plus GeoTwin model docs (attributes, units, enums, examples) and OpenAPI — without proprietary tools.

**Evidence**

- Format baseline: public ETSI NGSI-LD and W3C JSON-LD (linked from [References.md](../References.md)).
- Model specs: FIWARE Smart Data Models GitHub trees + GeoTwin attribute tables, `unitCode`, ISO 8601 time, and full JSON examples ([smart-data-models/](../smart-data-models/README.md)).
- Extension terms and enums: `storage/broker/extensions.py` + validation rules doc.
- Executable shape: Pydantic schemas in `storage/broker/schemas/` and OpenAPI (`GET /openapi.json`).
- Context snapshots under `storage/broker/contexts/` for offline term resolution.

**Out of scope for this item**

- Shipping a standalone SDK or reference client.
- Documenting every Garage sidecar field beyond STAC/JSON conventions already named in the catalog.

**Related**

- Capability 3 Requirement 1
- [smart-data-models/README.md](../smart-data-models/README.md)
- [validation-rules.md](../smart-data-models/validation-rules.md)

#### Requirement 3. Multi-format serialisations preserve meaning

> Where multiple data formats are supported for the same data model, they shall represent the same information content consistently and without loss of meaning.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** The requirement applies only when several formats encode the **same** data model. For NGSI-LD entities, JSON and JSON-LD carry the same Property / GeoProperty / `unitCode` content; `compact_entity` only renames expanded JSON-LD terms. Derived views (flat observations, map GeoJSON) are separate projections, not alternate serialisations of the full entity model.

**Evidence**

- Scorpio writes/reads entities as `application/ld+json`; REST returns the same NGSI-LD JSON structure (`smart_models.py`, `/api/open/ngsi-ld/entities`, `/api/ngsi-ld/history` `payload`).
- Expanded ↔ compact term mapping preserves values (`storage/broker/entity_utils.py`).
- Catalog `/catalog.jsonld` and `/catalog.rdf` emit the same DCAT-AP JSON-LD document (identical content).

**Out of scope for this item**

- Flat `GET /api/ngsi-ld/observations` (display projection; omits nested NGSI-LD structure by design).
- Map GeoJSON points vs full Scorpio entities (different resource shapes for different use cases).
- Scenario CSV vs JSON export (not the MIM2 entity models).

**Related**

- Capability 3 Requirement 1
- [smart-data-models/README.md](../smart-data-models/README.md)

#### Requirement 4. Validation via open schemas / constraints

> The representation should support validation using openly published schemas, grammars, or equivalent machine-readable constraints, where such validation mechanisms exist for the chosen format.

| | |
| --- | --- |
| **Status** | **met** |
| **Reviewed** | 2026-10-05 |

**Decision.** This is a SHOULD, qualified by “where such mechanisms exist.” JSON / JSON-LD have published constraints: FIWARE Smart Data Model JSON Schemas (upstream) and GeoTwin machine-readable Pydantic validators applied on ingest / seed. OpenAPI exposes REST payload schemas.

**Evidence**

- Upstream FIWARE model repos publish schema artefacts for AirQualityObserved, WeatherObserved, PointOfInterest (linked from [smart-data-models/](../smart-data-models/README.md)).
- GeoTwin constraints: `storage/broker/schemas/*.py` + `validate_entity()` (`storage/broker/validation.py`); rules documented in [validation-rules.md](../smart-data-models/validation-rules.md).
- Optional strict mode: `NGSI_STRICT_VALIDATION=true` rejects invalid notifications with HTTP 400.
- REST: FastAPI OpenAPI (`GET /openapi.json`) for API request/response models.

**Out of scope for this item**

- Hosting a public JSON Schema URL per GeoTwin extension field (Pydantic + docs suffice as equivalent constraints).
- SHACL shapes for every JSON-LD graph.

**Related**

- [validation-rules.md](../smart-data-models/validation-rules.md)
- [smart-data-models/README.md](../smart-data-models/README.md)
