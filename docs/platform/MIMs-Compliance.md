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
- Filter/search power (pagination, spatial, temporal) — later Capability 2 items.

**Related**

- OpenAPI: `GET /openapi.json`
- Twin descriptor: `GET /api/twin`
- [Catalog.md](Catalog.md)
