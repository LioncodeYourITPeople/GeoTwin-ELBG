# GeoTwin Dashboard

Next.js frontend for the GeoTwin Local Digital Twin platform. Uses [shadcn/ui](https://ui.shadcn.com) and Keycloak for authentication.

## Quick start

```bash
# From repo root
make keycloak.up
make keycloak.wait           # wait until Keycloak is actually listening
make keycloak.reimport       # if nestos/sandanski realms are missing (recreates container + imports realms)
make keycloak.setup          # optional: update clients via Admin API
make dev.dashboard           # http://localhost:3000
```

If signup/login time out or mention a missing realm, run `make keycloak.reimport` then retry.

On first run, `make dev.dashboard` copies `dashboard/.env.example` to `dashboard/.env.local`.

At login, enter username and password only — the dashboard tries each pilot realm until credentials match. Admins see all pilots. On **Create account**, choose Nestos or Sandanski (your home pilot). The sidebar shows account type and pilot scope.

## Pages

| Route | Description |
| --- | --- |
| `/login` | Sign in |
| `/signup` | Create account |
| `/forgot-password` | Password reset |
| `/` | Home dashboard (protected) — quick links to operations and data views |
| `/analytics` | Municipal analytics & reports — role-based charts, regional comparison, CSV export |
| `/map` | MapLibre map — raster tiles, reference vectors, AQ heatmap / station symbology, vulnerability POIs |
| `/catalog` | Open data catalog (DCAT-AP datasets) |
| `/ml` | ML jobs — dataset build, LSTM training, RF training, inference runs |
| `/mlops` | MLOps — experiment runs, model registry, promote to staging/production |
| `/scenarios` | What-if policy scenarios — define interventions, run simulations, charts/map (model sites + facility overlay), compare, export |
| `/scenarios/runs/[id]/brief` | Printable decision brief for a scenario run (browser print → PDF) |
| `/scenarios/sensitivity` | Redirects to Sensitivity tab on `/scenarios` (same panel) |
| `/proposals` | Human-in-the-loop AI proposal review queue |
| `/proposals/[id]` | Single proposal review, comments, audit trail |
| `/audit` | Admin audit log — API access events and data-sharing audit (governance nav) |
| `/health` | System health panel (API + infrastructure status) |
| `/tools` | Operator tools (admin) — CAMS gap backfill, queue ingestion graphs, broker setup, preflight checks, reset collected data, backup & restore (Docker on worker) |
| `/jobs` | Background job queue (admin) — live status, tail `.geotwin/jobs.log` (whole worker or filtered by `job_id`), deep link `?job=123` |

## Auth flow

- **Sign in** — password grant against Keycloak (`geotwin-dashboard` client).
- **Sign up** — creates a user via the Keycloak Admin API, then signs in.
- **Post-login redirect** — unauthenticated visits to a protected route redirect to `/login?next=<path>`; after sign-in the dashboard returns to that path (e.g. `/login?next=%2Fmap` → `/map`).
- Session is stored in an httpOnly cookie (`geotwin_session`) for up to 7 days. Access tokens are refreshed automatically while the Keycloak SSO session remains valid.

### Demo logins

After `make keycloak.reimport`, sign in with username/password (no pilot picker). Choose a pilot only when creating an account:

| User | Password | Role | Analytics scope |
| --- | --- | --- | --- |
| `demo` | `demo1234` | `municipal-employee` | Home pilot of the account's realm |
| `researcher` | `researcher1234` | `researcher` | Home pilot of the account's realm |
| `admin` | `admin1234` | `admin` | All pilots |

## Keycloak requirements

Run `make keycloak.setup` after starting Keycloak. It configures **both** pilot realms:

- Realms: `nestos`, `sandanski`
- Client `geotwin-dashboard` — public client with direct access grants (dev login form)
- Client `geotwin-api` — bearer-only (REST API JWT validation)
- `pilotCase` user attribute mapped into JWT claims (matches the realm)

For production, prefer the authorization code flow with PKCE instead of direct access grants.

## Development

```bash
cd dashboard
npm install
npm run dev
```

Build:

```bash
make dashboard.build   # from repo root
# or
cd dashboard
npm ci
npm run build
```

CI runs lint and build on dashboard changes via `.github/workflows/frontend.yml`.
