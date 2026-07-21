# GeoTwin-ELBG documentation

Index for technical and programme docs. User-facing help lives under [user-manuals/](user-manuals/) (also in the dashboard at `/help`).

## Start here

| Audience | Start with |
| --- | --- |
| Local development | [platform/Services.md](platform/Services.md) |
| Grant / pilot narrative | [deliverables/Description.md](deliverables/Description.md) |
| External standards & APIs | [References.md](References.md) |
| End users (EN / EL; UI also BG) | [user-manuals/en/](user-manuals/en/), [user-manuals/el/](user-manuals/el/) — dashboard UI locales: EN, EL, BG |

Run the browsable docs site: `make dev.docs` → http://localhost:4000

---

## Layout

```
docs/
  README.md                 ← this index
  References.md             ← external links hub
  deliverables/             ← LDT4SSC pilot deliverables (PD*)
  platform/                 ← how the stack works (API, catalog, map, ops)
  ml/                       ← ML training & services
  ingestion/                ← Bonobo / NiFi pipelines
  smart-data-models/        ← NGSI-LD models
  legal/                    ← DPA, DSA, DGB, RoPA
  compliance/               ← ISAQ archives, evidence checklists, programme PDFs
  user-manuals/             ← end-user guides (EN / EL; BG UI falls back to EN help)
```

---

## Deliverables (`deliverables/`)

| Doc | Role |
| --- | --- |
| [Description.md](deliverables/Description.md) | Project / grant description |
| [PD1-Data-Management-Plan.md](deliverables/PD1-Data-Management-Plan.md) | Data management & ethics (M2) |
| [Data-Management-Plan.md](deliverables/Data-Management-Plan.md) | Short DMP summary → PD1 |
| [Ethics-Impact-Assessment.md](deliverables/Ethics-Impact-Assessment.md) | Ethics impact |
| [PD2-Interoperability-Self-Assessment.md](deliverables/PD2-Interoperability-Self-Assessment.md) | MIMs / ISAQ evidence pack |
| [PD3-Pilot-Scope-and-Architecture.md](deliverables/PD3-Pilot-Scope-and-Architecture.md) | Pilot scope & architecture (M6) |
| [PD4-Governance-Schema.md](deliverables/PD4-Governance-Schema.md) | ODRL / IP / post-pilot rights (M9) |
| [Sustainability-and-Adoption.md](deliverables/Sustainability-and-Adoption.md) | Technical input to PD5 |

Official ISAQ XLSX submissions: [compliance/pd2/](compliance/pd2/).

---

## Platform (`platform/`)

| Doc | Role |
| --- | --- |
| [Services.md](platform/Services.md) | Local services, ports, Makefile profiles |
| [Catalog.md](platform/Catalog.md) | DCAT-AP catalog API |
| [Data-Sharing.md](platform/Data-Sharing.md) | REST ODRL dataspace |
| [Map-Layers.md](platform/Map-Layers.md) | Map / PostGIS / COG tiles |
| [LDES.md](platform/LDES.md) | Linked Data Event Streams |
| [Provenance.md](platform/Provenance.md) | W3C PROV-O lineage |
| [Backup-Retention-DR.md](platform/Backup-Retention-DR.md) | Backup, retention, DR |
| [Validation.md](platform/Validation.md) | E2E smoke, perf budgets, Playwright critical path |

---

## Domains

| Folder | Contents |
| --- | --- |
| [ml/](ml/README.md) | Forecast, risk, what-if, fairness, downscaling |
| [ingestion/](ingestion/README.md) | Pipeline architecture; NiFi mapping |
| [smart-data-models/](smart-data-models/README.md) | AirQualityObserved, WeatherObserved, POI |
| [legal/](legal/DGB-Terms-of-Reference.md) | Templates and DGB process |
| [compliance/](compliance/evidence/README.md) | Evidence checklists & programme PDFs |

---

## Related outside `docs/`

| Path | Notes |
| --- | --- |
| [README.md](../README.md) | Repo quick start |
| [TODO](../TODO) | Tracked work items |
| `dashboard/docs/accessibility-audit.md` | Dashboard a11y |
| `storage/pipelines/README.md` | Bonobo graph inventory |
| `cron/README.md` | Scheduled jobs |
