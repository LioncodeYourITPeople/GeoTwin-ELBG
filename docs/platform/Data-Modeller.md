---
title: "EU LDT Data Modeller"
description: "Municipality access to GeoTwin NGSI-LD data models via Tool 9."
tags: [ldt, data-modeller, ngsi-ld]
order: 45
---

# EU LDT Data Modeller

GeoTwin publishes its **FIWARE Smart Data Models** (with GeoTwin extensions) into the [EU LDT Data Modeller](https://interoperable-europe.ec.europa.eu/collection/ldttoolbox/solution/eu-ldt-data-modeller) so Nestos and Sandanski staff can browse fields, generate synthetic samples, and export schemas to the LDT Toolbox Marketplace.

Runtime validation and Scorpio entities remain defined in [smart data models](../smart-data-models/README.md) and [`storage/broker/schemas/`](../../storage/broker/schemas/).

## Start the sidecar

```bash
make data-modeller.up      # Nestos UI :5001, Sandanski UI :5002
make keycloak.setup        # tool9 client in both realms (once)
make data-modeller.seed    # import three GeoTwin presets (idempotent)
```

Preset source: [`data-modeller/presets/geotwin-schemas.json`](../../data-modeller/presets/geotwin-schemas.json). Regenerate after field changes:

```bash
python3 data-modeller/presets/build_geotwin_schemas.py
```

| Endpoint | URL |
| --- | --- |
| Nestos UI | `http://localhost:5001` |
| Nestos API | `http://127.0.0.1:3010` |
| Sandanski UI | `http://localhost:5002` |
| Sandanski API | `http://127.0.0.1:3011` |

Sign in with your municipality Keycloak user (`demo` in local dev). The dashboard **Data Modeller** page (`/data-modeller`) links to both UIs when the sidecars are running.

Both backends share one Postgres database (`dm-postgres`); seeding once is enough for both pilots.

### Login callback loop (Sandanski or Nestos)

The Data Modeller API validates JWTs against Keycloak at `http://localhost:8080/...` via a **socat** sidecar that shares the backend network namespace. If you `docker restart` only `geotwin-dm-backend-sandanski` (or Nestos), the proxy can stay attached to an old netns and the SPA will loop on `/auth/callback` with API `401` / `fetch failed`.

Fix:

```bash
make data-modeller.up   # recreates keycloak-proxy sidecars after backends
# or:
docker compose -f docker-compose.data-modeller.yml up -d --force-recreate \
  dm-keycloak-proxy dm-keycloak-proxy-sandanski
```

Also run `make keycloak.setup` so both realms have `tool9` with the **User** client role (without it the API returns `403` and the SPA may retry login).

## Seeded models

| Reference name | NGSI-LD type |
| --- | --- |
| `geotwin_air_quality_observed` | AirQualityObserved |
| `geotwin_weather_observed` | WeatherObserved |
| `geotwin_point_of_interest` | PointOfInterest |

## Marketplace publication (manual)

Use this checklist for LDT4SSC deliverables (no automation in CI):

1. Start the modeller and seed presets (`make data-modeller.up && make data-modeller.seed`).
2. Sign in to the **Nestos** UI as a steward (`admin` or `researcher` with `tool9` **User** role).
3. Open each GeoTwin schema; complete evaluation / approval in the Tool 9 UI if required.
4. Choose **Export to Marketplace** — data standard **NGSI-LD**, licence **EUPL-1.2**, ownership **GeoTwin-ELBG / LIONCODE**.
5. Save Marketplace URLs in your pilot asset tracker and PD3 documentation.
6. Keep preset JSON and [smart-data-models](../smart-data-models/README.md) in sync when attributes change.

See also [LDT Toolbox Marketplace listing](../marketplace/Listing.md) for KServe models and platform code (separate from Tool 9 schemas).

## Environment

| Variable | Purpose |
| --- | --- |
| `DM_SEED_USERNAME` / `DM_SEED_PASSWORD` | Nestos user for `make data-modeller.seed` (default `demo` / `demo1234`; needs `tool9` **User** role) |
| `DM_API_URL` | API base for seed script (default `http://127.0.0.1:3010`) |
| `NEXT_PUBLIC_DATA_MODELLER_URL` | Dashboard link for Nestos UI |
| `NEXT_PUBLIC_DATA_MODELLER_SANDANSKI_URL` | Dashboard link for Sandanski UI |