# broker (under storage/)

Client and helpers for the Scorpio NGSI-LD context broker.

Located at `storage/broker/`; import as `broker` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
| --- | --- |
| `config.py` | `SCORPIO_URL`, timeout, optional JSON-LD context |
| `client.py` | `httpx` async client factory |
| `service.py` | Entity & subscription CRUD, health ping |
| `schemas/` | `EntityQuery`, `NgsiEntity`, subscription query params |
| `fastapi.py` | Map broker exceptions to HTTP responses |

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `SCORPIO_URL` | `http://localhost:9090` | Scorpio broker base URL |
| `SCORPIO_ENABLED` | `true` | Set `false` to skip broker integration |
| `SCORPIO_TIMEOUT` | `10` | HTTP timeout (seconds) |
| `SCORPIO_JSON_LD_CONTEXT` | — | Optional default `@context` URL (`Link` header) |

## Usage

```python
from broker import (
    broker_is_configured,
    create_entity,
    query_entities,
    EntityQuery,
    ping_broker,
)

if broker_is_configured():
    await ping_broker()
    entities = await query_entities(EntityQuery(type="AirQualityObserved", limit=10))
```

REST routes can use `rest/app/dependencies/broker.py` re-exports and `broker_http_exception` for error mapping.

## Operations

| Function | NGSI-LD endpoint |
| --- | --- |
| `query_entities` | `GET /entities` |
| `get_entity` | `GET /entities/{id}` |
| `create_entity` | `POST /entities` |
| `upsert_entity` | `POST /entityOperations/upsert` |
| `update_entity_attributes` | `PATCH /entities/{id}/attrs` |
| `delete_entity` | `DELETE /entities/{id}` |
| `create_subscription` | `POST /subscriptions` |
| `query_subscriptions` | `GET /subscriptions` |
| `delete_subscription` | `DELETE /subscriptions/{id}` |
