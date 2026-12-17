---
title: "EDC federation layer"
description: "Eclipse Dataspace Connector bridge on top of REST ODRL grants."
tags: [platform, edc, dataspace, odrl]
order: 31
---

# EDC federation layer

GeoTwin implements **cross-pilot governance in REST** (ODRL templates, share requests,
grants, audit) and an optional **Eclipse Dataspace Connector (EDC)** facade for
dataspace protocol interoperability (WP4 T4.6 / T4.9, SIMPL-aligned narrative).

| Layer | Responsibility |
| --- | --- |
| REST `/api/sharing/*` | Human approve/reject, grant truth, protected distributions |
| ODRL [`catalog/policies/`](../../catalog/policies/) | Canonical policy templates |
| EDC [`sharing/edc/`](../../sharing/edc/) | Assets, contract definitions, negotiations, transfer JWT |
| Postgres `data_share_grants` | `edc_agreement_id`, `edc_asset_id` when sync succeeds |

See also [Data-Sharing.md](Data-Sharing.md) and [docker/edc/README.md](../../docker/edc/README.md).

## Architecture

```mermaid
sequenceDiagram
  participant UI as Dashboard
  participant REST as GeoTwin_API
  participant DB as Grants
  participant EDC as EDC_Management
  UI->>REST: Approve share request
  REST->>DB: Insert grant
  REST->>EDC: Contract negotiation
  EDC->>REST: HttpData GET with transfer JWT
```

## Configuration

| Variable | Purpose |
|----------|---------|
| `EDC_ENABLED` | Turn bridge on (defaults to `true`; set `false` to disable). When on, missing `EDC_*` vars fail approve/revoke and report `dataspace.status: misconfigured` in health |
| `EDC_PARTICIPANT_ID` | `nestos` or `sandanski` on this stack |
| `EDC_MANAGEMENT_URL` | Management API base URL |
| `EDC_PEER_PROTOCOL_URL` | Peer connector for cross-border dev |
| `EDC_TRANSFER_JWT_SECRET` | HMAC secret for grant-scoped transfer tokens |
| `EDC_REQUIRED` | When `true`, approve/revoke fail if EDC sync fails |
| `API_PUBLIC_URL` | HttpData base for asset bootstrap |

## Local development

```bash
make infra.up
make edc.up
# Set EDC_* in .env (see docker/edc/README.md)
make edc.bootstrap
```

`GET /api/platform/status` reports `dataspace.mode: edc` when the bridge is enabled
and management is reachable.

## Pilot rollout

1. Deploy one connector per pilot VM (`EDC_PARTICIPANT_ID` matches municipality).
2. Run `make edc.bootstrap` after catalog changes (every **restricted** DCAT dataset with a protected API distribution and matching `owner_pilot`).
3. Exchange peer DSP URLs per [Minimum Viable Dataspace](https://github.com/eclipse-edc/MinimumViableDataspace) (pin `0.10.0` in ops docs).
4. Verify REST approve → `edc_agreement_id` on grant → EDC transfer returns municipal history JSON.

## Transfer authentication

GeoTwin mints a short-lived **transfer JWT** (HS256) on demand for active grants.
EDC HttpData requests (and local dev smoke scripts) use:

```http
Authorization: Bearer <transfer-jwt>
```

The protected distribution endpoint accepts either a Keycloak user token or a valid
transfer JWT ([`sharing/access.py`](../../sharing/access.py)).

### Obtain credentials (after approve)

1. `GET /api/sharing/grants` — find `grant_id` for the approved request.
2. `GET /api/sharing/grants/{grant_id}/transfer-credentials` — as the consumer (or admin).
3. `GET {distribution_url}` with `Authorization: Bearer {transfer_token}` only (no user JWT).

Example:

```bash
curl -s -H "Authorization: Bearer <consumer-keycloak-jwt>" \
  "http://localhost:8000/api/sharing/grants/<grant_id>/transfer-credentials"

curl -s -H "Authorization: Bearer <transfer_token>" \
  "http://localhost:8000/api/sharing/datasets/nestos-municipal-observations/distribution/nestos-municipal-history"
```

Or: `make edc.pull-dev GRANT_ID=<grant_id>` (mints via DB, no Keycloak required).

## Local verification checklist

```bash
make edc.verify          # EDC env + management ping
make edc.up && make edc.bootstrap
# Approve a cross-pilot share request in the dashboard or via REST
make edc.pull-dev GRANT_ID=<grant_id>
```