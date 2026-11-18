---
title: "Provenance (W3C PROV-O)"
description: "Partial MIM8 lineage as compact PROV-O JSON-LD."
tags: [platform, provenance, mim8]
order: 60
---

# Provenance (W3C PROV-O)

GeoTwin publishes **partial MIM8** lineage as compact PROV-O JSON-LD — no triple store. Satellite temporality also uses [LDES](LDES.md) TREE views.

## Dataset lineage

| Route | Auth | Description |
| --- | --- | --- |
| `GET /api/catalog/datasets/{id}/provenance` | Public (open + restricted) | PROV-O `prov:Bundle` for the dataset |
| `GET /catalog.jsonld` | Public | DCAT datasets include `prov:*` links + `geotwin:provenance` URL |

Implementation: [`catalog/prov.py`](../../catalog/prov.py) (`dataset_provenance`, `dcat_provenance_links`).

Each bundle typically contains:

- `prov:Entity` — the catalog dataset
- `prov:Activity` — Bonobo `pipeline_graph` (when set)
- `prov:Entity` — upstream source (`upstream_source` / URL)
- `prov:Agent` — GeoTwin platform; plus SoftWareAgent for model-card datasets; plus pilot org for `owner_pilot`

## ML inference lineage

When inference publishes forecasts or risk scores, entities carry NGSI-LD Properties:

| Property | Meaning |
| --- | --- |
| `generatedByRun` | Inference `run_id` |
| `modelName` / `modelVersion` | Registry / artifact version |
| `softwareCommit` | Git HEAD when available |
| `provenance` | Compact PROV-O summary (`wasGeneratedBy` activity) |

Wired from [`ml/inference/orchestrator.py`](../../ml/inference/orchestrator.py) → [`ml/inference/publish.py`](../../ml/inference/publish.py) via `InferenceProvenance`.

Extension terms are registered in [`storage/broker/extensions.py`](../../storage/broker/extensions.py).

## Related

- Catalog overview: [Catalog.md](Catalog.md)
- LDES satellite streams: [LDES.md](LDES.md)
- Cross-border alert origin fields: [Data-Sharing.md](Data-Sharing.md)
- Deferred: sealed LDES page materialisation / push subscriptions
