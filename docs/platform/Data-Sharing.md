---
title: "Data sharing (REST dataspace)"
description: "Cross-pilot ODRL data exchange via the FastAPI REST layer."
tags: [platform, odrl, dataspace]
order: 30
---

# Data sharing (REST dataspace)

Cross-pilot sovereign data exchange is implemented in the FastAPI REST layer: ODRL
policies, share requests, grants, and protected distributions. An optional
**[EDC federation layer](EDC.md)** sits on top for dataspace protocol interoperability
without replacing REST governance.

**Governance:** ODRL policy templates live in [`catalog/policies/`](../../catalog/policies/). This page is the operational API reference for REST.

## Components

| Piece | Location |
| --- | --- |
| ODRL policy templates | [`catalog/policies/`](../../catalog/policies/) |
| Policy loader | [`sharing/odrl.py`](../../sharing/odrl.py) |
| Access decisions | [`sharing/access.py`](../../sharing/access.py) |
| Share workflow | [`sharing/workflow.py`](../../sharing/workflow.py) |
| REST API | `GET/POST /api/sharing/*` ([`rest/app/routers/sharing.py`](../../rest/app/routers/sharing.py)) |
| EDC bridge (optional) | [`sharing/edc/`](../../sharing/edc/) — see [EDC.md](EDC.md) |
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

## Cross-border alert federation

High/critical pollution or risk alerts are automatically propagated across pilot municipalities. When a threshold breach fires in Nestos, Sandanski operators (and vice versa) are notified in near-real time.

### How it works

1. ML inference evaluates risk thresholds and publishes a local alert entity (source `ml-inference-alert`).
2. After successful local publish, `sharing.federation.federate_alert` publishes a **federated copy** to the peer pilot with source `ml-inference-alert-federated`.
3. In-app notifications are created for peer-pilot `admin` and `municipal-employee` roles.
4. `GET /api/alerts/active` returns both local and federated alerts with provenance metadata.

### Entity conventions

| Kind | Entity ID | Source | NGSI `pilotCase` | `originPilot` |
|------|-----------|--------|-------------------|---------------|
| Local | `urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-{pilot}` | `ml-inference-alert` | Origin pilot | — |
| Federated | `urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-federated-{origin}-to-{peer}` | `ml-inference-alert-federated` | **Peer** (visibility) | Origin pilot |

Federated entities carry additional properties: `originPilot`, `federatedFrom`, `federationKind=federated`.

**Note:** The NGSI `pilotCase` on federated entities is set to the **peer** (visibility) pilot so that standard `infer_pilot_case` / `allowed_pilots` filtering works correctly. `originPilot` records where the breach actually occurred.

### API response fields

Every item in `GET /api/alerts/active` now includes:

```json
{
  "pilot_case": "sandanski",
  "origin_pilot": "nestos",
  "federation_kind": "federated",
  "entity_id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-federated-nestos-to-sandanski",
  "pollutant": "pm25",
  "risk_level": "high",
  "value": 48.0,
  "threshold": 35.0,
  "source": "ml-inference-alert-federated",
  "observed_at": "2026-07-17T06:00:00+00:00"
}
```

- `pilot_case` — the **visibility** pilot (who should see this alert). For local alerts this is the origin pilot; for federated alerts it is the peer pilot.
- `origin_pilot` — where the breach actually occurred. Always the origin pilot, even for federated copies.
- `federation_kind` — `"local"` or `"federated"`.

### Auth rules

- **Listing federated alerts:** Authenticated users whose `pilotCase`/realm is the peer pilot (or admin).  No ODRL dataset grant is required — federated alerts are awareness-only, not dataset access.
- **Publishing federation:** System/ML path only (existing inference credentials). Not a public client endpoint.
- **Notifications:** Created for `admin` and `municipal-employee` roles **scoped to the peer pilot** via a `pilot_case` column on `user_notifications`.  Researchers are intentionally excluded (following the same product choice as governance proposal notifications).

### What is NOT federated

- Full municipal time-series data (alerts are summary events only).
- Auto-approved cross-pilot data access (grants remain on the sharing workflow).
- Proposals from federated copies (only the origin pilot creates governance proposals to avoid double oversight).

### Tests

```bash
pytest tests/test_alert_federation.py -v
```

### Migration

```bash
cd storage && alembic upgrade head
```

Revision: `009_federation_notifications` (adds `pilot_case` column to `user_notifications`).
