# Data sharing (REST dataspace)

Cross-pilot sovereign data exchange is implemented in the FastAPI REST layer — no separate Eclipse Dataspace Connector (EDC) service.

## Components

| Piece | Location |
| --- | --- |
| ODRL policy templates | [`catalog/policies/`](../catalog/policies/) |
| Policy loader | [`sharing/odrl.py`](../sharing/odrl.py) |
| Access decisions | [`sharing/access.py`](../sharing/access.py) |
| Share workflow | [`sharing/workflow.py`](../sharing/workflow.py) |
| REST API | `GET/POST /api/sharing/*` ([`rest/app/routers/sharing.py`](../rest/app/routers/sharing.py)) |
| DB tables | `data_share_requests`, `data_share_grants`, `data_share_audit_events` |

## Access tiers

| Tier | Enforcement |
| --- | --- |
| **open** | Public `/api/open/*` and catalog |
| **restricted** | Owner-pilot municipal employees, or cross-pilot users with an approved grant |
| **confidential** | Owner-pilot admin/municipal only (not in public catalog) |

Restricted municipal datasets:

- `nestos-municipal-observations` (`owner_pilot: nestos`)
- `sandanski-municipal-observations` (`owner_pilot: sandanski`)

## Workflow

1. Consumer pilot user (`researcher` or `municipal-employee`) creates a share request:
   `POST /api/sharing/requests`
2. Provider-pilot `admin` or `municipal-employee` approves or rejects:
   `POST /api/sharing/requests/{id}/decide`
3. On approval, a time-boxed grant is created (default 90 days from ODRL policy).
4. Consumer accesses protected distributions:
   `GET /api/sharing/datasets/{dataset_id}/distribution/{distribution_id}`
5. Provider admin may revoke: `POST /api/sharing/grants/{id}/revoke`
6. Audit trail (admin): `GET /api/sharing/audit`

## API reference

### Create request

```http
POST /api/sharing/requests
Authorization: Bearer <JWT>
Content-Type: application/json

{
  "dataset_id": "nestos-municipal-observations",
  "consumer_pilot": "sandanski",
  "purpose": "cross-border-research"
}
```

### Decide request

```http
POST /api/sharing/requests/{request_id}/decide
Authorization: Bearer <JWT>

{
  "action": "approve",
  "rationale": "Approved for regional air-quality study"
}
```

### Protected distribution (observation history)

```http
GET /api/sharing/datasets/nestos-municipal-observations/distribution/nestos-municipal-history
Authorization: Bearer <JWT>
```

### Check access

```http
GET /api/sharing/datasets/{dataset_id}/access
Authorization: Bearer <JWT>
```

## Platform health

`/health` reports internal dataspace status:

```json
{
  "dataspace": {
    "mode": "internal",
    "grants_active": 2,
    "status": "ok"
  }
}
```

## Migration

```bash
cd storage && alembic upgrade head
```

Revision: `007_data_sharing`

## Tests

```bash
pytest tests/test_data_sharing.py -v
```

Covers Nestos↔Sandanski isolation, request/approve/revoke, expiry, and public-route safety.
