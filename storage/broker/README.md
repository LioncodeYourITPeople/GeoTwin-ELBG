# broker (under storage/)

Client and helpers for the Scorpio NGSI-LD context broker.

Located at `storage/broker/`; import as `broker` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
| --- | --- |
| `config.py` | `SCORPIO_URL`, timeout, validation flags |
| `client.py` | `httpx` async client factory |
| `service.py` | Entity & subscription CRUD, health ping |
| `context.py` | FIWARE context URLs, entity types, `GEOTWIN_SUPPORTED_MODELS` |
| `extensions.py` | GeoTwin extension namespace and enums |
| `json_ld.py` | Per-entity-type `@context` composition |
| `contexts/` | Vendored FIWARE context snapshots |
| `smart_models.py` | Builders for Smart Data Model entities |
| `validation.py` | Entity validation (`validate_entity`) |
| `schemas/` | Pydantic models per entity type |
| `subscriptions.py` | Scorpio subscription payloads |
| `historization.py` | Persist notifications to TimescaleDB |
| `flow.py` | End-to-end seed → subscribe → publish → historize |
| `fastapi.py` | Map broker exceptions to HTTP responses |

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `SCORPIO_URL` | `http://localhost:9090` | Scorpio broker base URL |
| `SCORPIO_ENABLED` | `true` | Set `false` to skip broker integration |
| `SCORPIO_TIMEOUT` | `10` | HTTP timeout (seconds) |
| `SCORPIO_USE_REMOTE_CONTEXT` | `false` | Prepend remote FIWARE context URL on writes |
| `NGSI_STRICT_VALIDATION` | `false` | Reject invalid notification payloads with HTTP 400 |
| `NGSI_NOTIFICATION_CALLBACK_URL` | — | Scorpio subscription callback (Docker: `host.docker.internal`) |

## Smart Data Models

Documentation: [`docs/smart-data-models/`](../../docs/smart-data-models/README.md)

| Model | Builder | Status |
| --- | --- | --- |
| `AirQualityObserved` | `build_air_quality_observed()` | Core |
| `WeatherObserved` | `build_weather_observed()` | Core |
| `PointOfInterest` | `build_point_of_interest()` | Core |

GeoTwin extensions (`municipality`, `pilotCase`, `dataSource`, …) are defined in `extensions.py`.

## Usage

```python
from broker import (
    broker_is_configured,
    create_entity,
    query_entities,
    EntityQuery,
    ping_broker,
)
from broker.smart_models import build_air_quality_observed
from broker.extensions import CountryCode, DataSource, PilotCase
from broker.validation import validate_entity

entity = build_air_quality_observed(
    "nestos-aq-001",
    municipality="Nestos",
    pilot_case=PilotCase.NESTOS,
    country_code=CountryCode.GR,
    data_source=DataSource.CAMS,
    coordinates=(24.692, 41.129),
    pm25=18.4,
    air_quality_index=42,
)
validate_entity(entity)

if broker_is_configured():
    await ping_broker()
    entities = await query_entities(EntityQuery(type="AirQualityObserved", limit=10))
```

REST API routes live under `/api/ngsi-ld/*`, `/api/files/*`, `/api/pipelines/*`, `/api/sources/*`, and `/api/platform/*` (see `rest/app/routers/`).
Flow test endpoint: `POST /api/ngsi-ld/flow-test` (admin; also available via TM adapter).
