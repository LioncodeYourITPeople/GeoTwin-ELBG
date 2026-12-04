---
title: "Platform validation"
description: "E2E smoke tests, performance budgets, and Playwright critical-path checks."
tags: [platform, testing, qa]
order: 80
---

# Platform validation (E2E smoke, hot-endpoint performance, dashboard critical path)

Programme steps **1–2** before municipal deployment: integration testing across services, then bug-fix / performance checks. This doc is the in-repo checklist and how to run it.

## What is covered

| Layer | Tool | What it proves |
| --- | --- | --- |
| API critical routes (CI) | `pytest tests/test_smoke_hot_endpoints.py` | Catalog, map, LDES, `/health`, JSON-LD respond |
| Live stack smoke | `scripts/smoke_stack.py` / `make smoke.stack` | Running REST (+ optional Keycloak) against real infra |
| Hot-endpoint latency | `scripts/perf_hot_endpoints.py` / `make perf.endpoints` | Median latency under budgets |
| System audit | `scripts/perf_audit.py` / `make perf.audit` | Idle baseline plus a short read-load, exported for analysis |
| Dashboard critical path | Playwright `e2e/critical-path.spec.ts` | Login, map, catalog, scenarios, sharing, health, ML notice |
| Accessibility | Playwright `e2e/a11y.spec.ts` | WCAG serious/critical empty on public + auth routes |

Run dashboard E2E against a **fresh** `next build` (`npm run e2e:build` or `make validate.dashboard`). Playwright no longer reuses an existing `:3001` server by default (set `PLAYWRIGHT_REUSE_SERVER=1` to opt in).

Full Compose (Postgres + Garage + Scorpio + Keycloak + API + dashboard) is still a **local / staging** concern; GitHub Actions runs Postgres + pytest smoke and dashboard Playwright with mock auth.

## Quick commands

```bash
# Python unit + API smoke (always)
make test

# Against a running API (make infra.up && make migrate && make dev.backend)
make smoke.stack
make perf.endpoints
make perf.audit           # writes .geotwin/perf/ (needs the running stack; not a CI gate)

# Full local infra (fail if Garage/Scorpio unhealthy)
SMOKE_STRICT_INFRA=1 make smoke.stack

# Dashboard a11y + critical path (CI uses PLAYWRIGHT_MOCK_AUTH=1)
cd dashboard && PLAYWRIGHT_MOCK_AUTH=1 npm run e2e

# One-shot local validation helpers
make validate.api          # smoke + perf (API must be up)
make validate.dashboard    # Playwright e2e with mock auth
```

## Latency budgets (defaults)

| Endpoint | Median budget |
| --- | --- |
| `GET /health` | 800 ms |
| `GET /api/catalog/datasets` | 2000 ms |
| `GET /api/open/map/layers` | 2000 ms |
| `GET /api/open/ldes` | 2000 ms |
| `GET /catalog.jsonld` | 3000 ms |

Override with `PERF_BUDGET_*_MS` env vars. Write JSON: `PERF_REPORT_JSON=artifacts/perf.json make perf.endpoints`.

## System audit

`make perf.audit` samples the machine twice and writes `.geotwin/perf/audit-*.json` plus a short `.md` summary. The first pass is the idle baseline: host load, memory on Linux, `docker stats` for `geotwin-*` containers, an emulation flag when an amd64 image is running on arm64, and one timed request to the API hot paths, Keycloak, Scorpio, the dashboard, and the optional sidecars. The second pass repeats the container samples while a few concurrent readers call every service that answered. The summary shows the CPU change and the idle latency next to the load median and max. A down service is skipped for the load and stays a row in the idle probe table. The command exits 0 once the files are written.

`PERF_AUDIT_SAMPLES` and `PERF_AUDIT_INTERVAL_S` change both Docker windows. `PERF_AUDIT_LOAD_CONCURRENCY` defaults to 4. `PERF_AUDIT_LOAD=0` keeps the idle sample only. This audit is not part of `make validate.api` or CI, because those jobs have no Compose stack. `make perf.endpoints` stays the pass/fail latency gate.

## CI

- `.github/workflows/test.yml` — pytest (includes smoke tests) + live uvicorn smoke/perf against the job Postgres.
- `.github/workflows/frontend.yml` — lint, build, Playwright a11y + critical path (`PLAYWRIGHT_MOCK_AUTH=1`).

## Sign-off checklist (steps 1–2)

- [ ] `make test` green
- [ ] `make smoke.stack` green against staging or local full stack (`SMOKE_STRICT_INFRA=1` preferred)
- [ ] `make perf.endpoints` green (budgets met)
- [ ] `make validate.dashboard` green (or CI frontend job)
- [ ] Known defects triaged; no open P0 on critical path
- [ ] Ready for **step 3** — deploy Nestos & Sandanski (Hetzner / production runbook)

## Related

- [Services.md](Services.md) — startup profiles
- [Backup-Retention-DR.md](Backup-Retention-DR.md) — production monitoring / DR (later steps)
- Root [`TODO`](../../TODO) — Hetzner production + DR still open for pilot go-live
