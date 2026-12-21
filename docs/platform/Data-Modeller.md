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

## Synthetic samples into Scorpio (demo)

GeoTwin can call Tool 9’s data generator and upsert **validated** NGSI-LD entities into Scorpio (same validators as production). This does not change canonical schemas in `storage/broker/schemas/` — it is for workshops, flow tests, and operator demos.

1. `make data-modeller.up && make data-modeller.seed`
2. Set `DM_API_URL` (and seed credentials) in repo-root `.env` so the **platform API** can reach the Nestos API (`http://host.docker.internal:3010` when the API runs in Docker and the sidecar binds `127.0.0.1:3010`).
3. **Admin Tools → Broker**: **Load synthetic from Data Modeller**, or `POST /api/ngsi-ld/seed/synthetic` (operator role).
4. Optional body: `records_per_schema` (1–20), `pilot_case` (`nestos` \| `sandanski`), or `reference_names` for a subset of presets.

The dashboard **Data Modeller** page (`/data-modeller`) is the steward console when the Tool 9 sidecar is running: **catalog** (approval + repo sync per preset), **preview samples** (operator), **approve** (admin, score 80–100), and **load into Scorpio** (operator). It calls the platform API only (`GET /api/platform/data-modeller/catalog`, preview, approve)—not the Tool 9 SPA. Full row-by-row evaluation sliders and **Submit to Marketplace** remain in the Tool 9 UI (links at the bottom of the page).

Legacy admin-only drift: `GET /api/platform/data-modeller/status`. Prefer the catalog endpoint. If sync is **drift** or **missing**, run `python3 data-modeller/presets/build_geotwin_schemas.py && make data-modeller.seed`.

Infrastructure preflight includes a lightweight Data Modeller health check when credentials are configured.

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

### Evaluate schema shows “Invalid JSON payload”

Usually two causes:

1. **Backend not rebuilt** after the GeoTwin patch that parses Sequelize `json` columns (stored object vs string). Rebuild and recreate the API containers:
   `docker compose -f docker-compose.data-modeller.yml build dm-backend && make data-modeller.up`
2. **Outdated synth JSON** on seeded models (invalid `date` / faker types). Regenerate presets and refresh the DB:
   `python3 data-modeller/presets/build_geotwin_schemas.py && make data-modeller.seed`

`make data-modeller.seed` updates synth JSON on **every** schema row whose `referenceName` matches a preset (including duplicate uploads). Old synth definitions used invalid types (`date`, faker `word`) and always fail generation with **Schema is invalid**.

If duplicates are confusing, delete extra rows in the UI and keep one schema per `referenceName`.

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
| `DM_API_URL` | API base for seed script and platform API client (default `http://127.0.0.1:3010`; use `http://host.docker.internal:3010` from Docker) |
| `NEXT_PUBLIC_DATA_MODELLER_URL` | Dashboard link for Nestos UI |
| `NEXT_PUBLIC_DATA_MODELLER_SANDANSKI_URL` | Dashboard link for Sandanski UI |