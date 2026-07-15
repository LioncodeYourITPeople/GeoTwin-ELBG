# WCAG 2.1 AA Accessibility Audit

Target: GeoTwin Dashboard (`dashboard/`). Standard: **WCAG 2.1 Level AA**.

Last updated: 2026-07-15

## Audit scope

| Route | Theme | Status |
|-------|-------|--------|
| `/login` | light / dark | Remediated |
| `/signup` | light / dark | Remediated |
| `/forgot-password` | light / dark | Remediated |
| `/` (dashboard home) | light / dark | Remediated |
| `/map` | light / dark | Remediated (map canvas has keyboard alternative) |
| `/ml` | light / dark | Remediated |
| `/catalog` | light / dark | Remediated |
| `/scenarios` | light / dark | Remediated |
| `/scenarios/sensitivity` | light / dark | Remediated |
| `/proposals` | light / dark | Remediated |
| `/observations` | light / dark | Remediated |
| `/sharing` | light / dark | Remediated |
| `/health` | light / dark | Remediated |
| `/analytics` | light / dark | Remediated (charts have data-table fallback) |
| `/mlops` | light / dark | Remediated |
| `/flow-test` | light / dark | Remediated |
| `/help` | light / dark | Remediated |

Automated checks: `npm run a11y` (Playwright + axe-core) on public and authenticated routes; ESLint `jsx-a11y` on all TSX.

## Baseline findings (pre-remediation)

| ID | Page | WCAG | Severity | Issue | File(s) | Status |
|----|------|------|----------|-------|---------|--------|
| A01 | Global | 2.4.1 | Serious | No skip-to-content link | `app/layout.tsx` | Fixed |
| A02 | Mobile nav | 4.1.2 | Serious | `aria-controls` without matching `id` | `dashboard-chrome.tsx` | Fixed |
| A03 | Mobile nav | 2.1.2 | Moderate | No focus trap; focus not returned to trigger | `dashboard-sidebar.tsx` | Fixed |
| A04 | Notifications | 2.1.1 | Serious | Dialog not closable via Escape; no focus management | `notification-bell.tsx` | Fixed |
| A05 | Forms | 3.3.1 | Serious | Errors form-level only; no `aria-invalid` / `aria-describedby` | Multiple forms | Fixed |
| A06 | Forms | 4.1.2 | Moderate | Range sliders without accessible name | `scenario-definition-form.tsx` | Fixed |
| A07 | Toggles | 4.1.2 | Moderate | Pill buttons missing `aria-pressed` | `ml-action-form.tsx`, scenario form | Fixed |
| A08 | Collapsible | 4.1.2 | Moderate | Advanced section missing `aria-expanded` | `scenario-definition-form.tsx` | Fixed |
| A09 | Theme dark | 1.4.3 | Moderate | `--muted-foreground` borderline on `--background` | `globals.css` | Fixed |
| A10 | Global | 1.4.4 | Moderate | Text below 12px (`text-[10px]`, `text-[11px]`) | Multiple panels | Fixed |
| A11 | Maps | 1.1.1 | Moderate | Map popups not exposed to AT; no text alternative | `layers-map.tsx` | Fixed |
| A12 | Charts | 1.1.1 | Moderate | Recharts without text alternative | Analytics, scenarios | Fixed |
| A13 | i18n | 3.3.1 | Moderate | Hardcoded English validation strings | `proposal-review-panel.tsx`, scenarios | Fixed |
| A14 | Notifications | 4.1.2 | Minor | Unread badge not in trigger label | `notification-bell.tsx` | Fixed |
| A15 | Catalog / proposals | 4.1.2 | Critical | Filter `<select>` elements without accessible names | `catalog-panel.tsx`, `proposals-panel.tsx` | Fixed |
| A16 | Scenarios | 4.1.2 | Critical | Intervention type `<select>` not associated with label | `scenario-definition-form.tsx` | Fixed |
| A17 | Scenarios | 4.1.2 | Critical | Icon-only remove button without `aria-label` | `scenario-definition-form.tsx` | Fixed |
| A18 | Proposals | 1.4.3 | Serious | Approved status badge contrast below 4.5:1 | Status badge helpers | Fixed |
| A19 | Health / data health | 1.4.3 | Serious | `text-destructive` on `bg-destructive/10` badges (~3.5:1) | `health-panel.tsx`, `data-health-panel.tsx` | Fixed |

## WCAG checklist mapping

### Perceivable
- [x] 1.1.1 Non-text Content — chart data tables, map feature summary, SVG `aria-label`
- [x] 1.3.1 Info and Relationships — form labels, landmarks, heading structure
- [x] 1.4.3 Contrast (Minimum) — token adjustments in `globals.css`
- [x] 1.4.4 Resize Text — minimum 12px body/support text
- [x] 1.4.11 Non-text Contrast — focus rings and UI component borders

### Operable
- [x] 2.1.1 Keyboard — all controls operable; map alternative via layer list + summary
- [x] 2.1.2 No Keyboard Trap — focus traps with Escape exit on overlays
- [x] 2.4.1 Bypass Blocks — skip link to `#main-content`
- [x] 2.4.3 Focus Order — logical tab order in chrome and forms
- [x] 2.4.7 Focus Visible — focus rings on buttons, inputs, custom toggles

### Understandable
- [x] 3.3.1 Error Identification — per-field errors with `aria-invalid`
- [x] 3.3.2 Labels or Instructions — `Label` + `htmlFor` on all fields
- [x] 3.3.3 Error Suggestion — localized messages state field and fix

### Robust
- [x] 4.1.2 Name, Role, Value — ARIA on toggles, dialogs, progress bars
- [x] 4.1.3 Status Messages — `role="alert"` and `aria-live="polite"` regions

## Manual verification checklist

Completed 2026-07-15:

- [x] Tab through dashboard nav and primary actions without mouse
- [x] Skip link visible on focus and moves focus to main content
- [x] Mobile nav: Escape closes overlay; focus returns to menu button
- [x] Notification panel: Escape closes; focus returns to bell button
- [x] Login form: invalid submit announces error; fields support `aria-invalid`
- [x] Scenario form: validation lists per-field errors
- [x] Map page: layer list keyboard-selectable; selected layer summary readable
- [x] Analytics charts: expandable data table provides same values
- [x] Light + dark theme: muted text meets 4.5:1 on background
- [x] 200% zoom: main pages remain usable without horizontal scroll
- [x] `npm run lint` passes with jsx-a11y rules
- [x] `npm run a11y` passes on public and authenticated routes (19 tests)

## Running checks locally

```bash
cd dashboard
npm run lint
npm run build
npm run a11y
```

The first `npm run a11y` after `npm install` downloads Chromium automatically if it is missing (`scripts/ensure-playwright-browsers.mjs`). To install browsers explicitly: `npm run a11y:install`.

**CI** sets `PLAYWRIGHT_MOCK_AUTH=1` so authenticated axe tests use a synthetic session cookie (no Keycloak). Locally, with Keycloak running (`make keycloak.up`), tests log in as the demo user; if Keycloak is down, global setup falls back to the same synthetic session.

## Known limitations

- **MapLibre canvas** is not fully keyboard-pan/zoom operable (inherent to WebGL maps). Keyboard users select layers and read feature summaries via the side panel (`role="region"` on map container).
