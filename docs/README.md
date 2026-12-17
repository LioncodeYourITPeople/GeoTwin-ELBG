---
title: "GeoTwin-ELBG documentation"
description: "Index of technical, platform, ML, and programme documentation."
tags: [index, navigation]
order: 1
---

# GeoTwin-ELBG documentation

Index for technical and programme docs. User-facing help lives under [user-manuals/](user-manuals/) (also in the dashboard at `/help`).

## Start here

| Audience | Start with |
| --- | --- |
| Local development | [platform/Services.md](platform/Services.md) |
| Grant / pilot narrative | [Description.md](Description.md) |
| External standards & APIs | [References.md](References.md) |
| End users (EN / EL / BG) | [user-manuals/en/](user-manuals/en/), [user-manuals/el/](user-manuals/el/), [user-manuals/bg/](user-manuals/bg/) |

Run the browsable docs site: `make dev.docs` → http://localhost:4000

Authoring rules for pages in this tree (front matter, links, structure): [AGENTS.md](AGENTS.md).

---

## Layout

```
docs/
  README.md                 ← this index
  Description.md            ← project / grant description
  References.md             ← external links hub
  platform/                 ← how the stack works (API, catalog, map, ops)
  ml/                       ← ML training & services
  ingestion/                ← Bonobo / NiFi pipelines
  smart-data-models/        ← NGSI-LD models
  user-manuals/             ← end-user guides (EN / EL / BG)
```

---

## Platform (`platform/`)

| Doc | Role |
| --- | --- |
| [Services.md](platform/Services.md) | Local services, ports, Makefile profiles |
| [Catalog.md](platform/Catalog.md) | DCAT-AP catalog API |
| [Data-Sharing.md](platform/Data-Sharing.md) | REST ODRL dataspace |
| [Data-Modeller.md](platform/Data-Modeller.md) | EU LDT Tool 9 — municipality data models |
| [EDC.md](platform/EDC.md) | EDC / MVD federation on top of REST grants |
| [Map-Layers.md](platform/Map-Layers.md) | Map / PostGIS / COG tiles |
| [LDES.md](platform/LDES.md) | Linked Data Event Streams |
| [Provenance.md](platform/Provenance.md) | W3C PROV-O lineage |
| [Backup-Retention-DR.md](platform/Backup-Retention-DR.md) | Backup, retention, DR |
| [Validation.md](platform/Validation.md) | E2E smoke, perf budgets, Playwright critical path |
| [MIMs-Compliance.md](platform/MIMs-Compliance.md) | MIMs Plus requirement tracker |

---

## Domains

| Folder | Contents |
| --- | --- |
| [ml/](ml/README.md) | Forecast, risk, what-if, fairness, downscaling |
| [marketplace/](marketplace/Listing.md) | LDT Toolbox Marketplace listing and KServe models |
| [ingestion/](ingestion/README.md) | Pipeline architecture; NiFi mapping |
| [smart-data-models/](smart-data-models/README.md) | AirQualityObserved, WeatherObserved, POI |

---

## Related outside `docs/`

| Path | Notes |
| --- | --- |
| [README.md](../README.md) | Repo quick start |
| [TODO](../TODO) | Tracked work items |
| `dashboard/docs/accessibility-audit.md` | Dashboard a11y |
| `storage/pipelines/README.md` | Bonobo graph inventory |
| `cron/README.md` | Scheduled jobs |
