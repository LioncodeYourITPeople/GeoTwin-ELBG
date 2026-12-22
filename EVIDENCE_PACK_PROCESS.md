# Work Package evidence pack — process

Reusable procedure for filling Google Drive WP folders with proof of implementation. Used first for **GeoTwin-ELBG**; repeat for **AquaGuard** with the substitutions at the end.

## Drive folder contract

Each WP has five subfolders:

| Subfolder | Purpose |
| --- | --- |
| **01_Plans_and_Requirements** | Approved plans, requirements excerpts, workshop notes (redacted) |
| **02_Working_Files** | Config templates, schema excerpts, architecture diagrams — no secrets |
| **03_Evidence_and_Test_Results** | Test logs, smoke/perf reports, API samples, CI references |
| **04_Demos_and_Screenshots** | UI screenshots, OpenAPI captures, short demos |
| **05_Approved_Outputs** | Submitted deliverables, repo links, marketplace listings |

## Naming

`{Project}_WP{n}_{short-name}_v{NN}_{YYYY-MM-DD}.{ext}`

Examples:

- `GeoTwin_WP3_catalog_smoke_v01_2026-12-22.log`
- `GeoTwin_WP5_layers_map_v01_2026-12-22.png`

Increment `v02`, `v03` when replacing the same artefact.

## Redaction rules

Never upload:

- `.env`, API keys, tokens, JWT secrets, SMTP passwords
- Keycloak admin credentials or Playwright auth state
- Personal emails or phone numbers in consortium tables (redact or use role labels only)
- Citizen PII, raw audit rows with user identifiers

Safe to include:

- `.env.example` placeholders
- Public repo URLs and commit references
- Anonymised entity URNs and pilot ids (`nestos`, `sandanski`)
- Aggregate KPI JSON without per-user fields

## WP table (Drive) vs grant text

Drive folders may use a simplified WP table. Keep that structure on Drive. In each WP `*_index_*.md`, add a short crosswalk to official grant WPs when they differ.

**GeoTwin** (see `docs/Description.md`):

| Drive WP | Grant alignment (summary) |
| --- | --- |
| WP1 Management | WP1 + reporting (T1.3 interim/final) |
| WP2 Requirements & architecture | WP2 Explore + PD3 / architecture docs |
| WP3 Data & interoperability | WP3 infrastructure & data + WP4 T4.1, T4.6, T4.7 |
| WP4 AI models & services | WP4 T4.2–T4.5 + `ml/`, KServe |
| WP5 Interfaces & pilot app | WP5 deployment & validation + dashboard |
| WP6 Dissemination & compliance | WP6 + PD2/PD5, MIMs, GDPR |

## Regenerating logs (GeoTwin)

`make evidence.pack` runs `scripts/evidence_pack_run_tests.py` first (WP pytest slices +
`catalog/validate_legal_metadata.py`) and writes dated logs under each WP
`03_Evidence_and_Test_Results/`. It updates `GeoTwin_REDaction_verification_v01_<date>.md`
and fails the Make target if any recorded test command exits non-zero.

Playwright (`PLAYWRIGHT_MOCK_AUTH=1` by default) stubs `/analytics` API responses so
screenshots do not require a Postgres-backed API for the mock JWT. OpenAPI capture
still probes `EVIDENCE_API_BASE_URL` (default `http://127.0.0.1:8000`). For a live
analytics screenshot against the running API, use `EVIDENCE_LIVE_ANALYTICS=1` with
real dashboard login (`PLAYWRIGHT_MOCK_AUTH=0`).

From repo root with venv available (manual / ad hoc):

```bash
# Unit + API tests (or rely on evidence.pack WP1 full log)
make test 2>&1 | tee evidence-pack/.../GeoTwin_WP1_pytest_v01_$(date +%Y-%m-%d).log

# Stack must be running for smoke/perf
make smoke.stack
make perf.endpoints
make perf.audit

# Dashboard E2E (mock auth)
make validate.dashboard
```

WP-specific pytest slices:

```bash
pytest tests/test_catalog_api.py tests/test_ngsi_flow.py tests/test_edc_bridge.py -q
pytest tests/test_ml_train_infer_smoke.py tests/test_ml_fairness.py -q
pytest tests/test_gdpr_api.py tests/test_smoke_hot_endpoints.py -q
```

KPI evidence (admin API, redact before upload):

```bash
curl -s http://localhost:8000/api/platform/kpi-evidence
```

## Screenshot checklist

Run dashboard locally; use demo users; no filled password fields in images.

| WP | Routes |
| --- | --- |
| WP2 | `http://localhost:8000/docs` (auto-captured when API is up during `make evidence.pack`; set `EVIDENCE_API_BASE_URL` if not on `:8000`) |
| WP3 | `/catalog`, `/observations`, `/data-modeller`, `/sharing` |
| WP4 | `/ml`, `/mlops`, `/alerts`, `/scenarios`, `/scenarios/sensitivity`, `/proposals` |
| WP5 | `/`, `/map`, `/analytics`, `/facilities`, `/health`, `/help` |
| WP6 | `/my-data`, `/help` (privacy, AI transparency) |

After capture, open each image and confirm no secrets or personal data.

## Cadence

1. **Catch-up (January):** backfill all WPs for work already done.
2. **Ongoing:** before each technical sync, add new logs/screenshots for changes since the last drop.

## AquaGuard substitutions (later pass)

| GeoTwin | AquaGuard |
| --- | --- |
| `https://github.com/LioncodeYourITPeople/GeoTwin-ELBG` | `https://github.com/LioncodeYourITPeople/aqua-guard` |
| API `:8000`, dashboard `:3000` | API `:8018`, dashboard `:3003` |
| Nestos / Sandanski | Pangaion / Limanu |
| Air quality LSTM + RF | Flood CNN + LightGBM/RF |
| Manuals EN/EL/BG | Manuals EN/EL/RO |
| `ldt4ssc-geotwin` updates | `ldt4ssc-aquaguard` updates |
| Prefix `GeoTwin_` | Prefix `AquaGuard_` |

Copy this `PROCESS.md` into the AquaGuard pack root and adjust the index crosswalk to that project’s grant description.