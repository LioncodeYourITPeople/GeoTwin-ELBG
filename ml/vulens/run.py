"""Build neighbourhood records, call VuLens, and save the clusters."""

from __future__ import annotations

import json
from typing import Any

from ml.vulens.client import cluster_entries
from ml.vulens.paths import clusters_path
from ml.vulens.records import VulensInputError, build_vulens_records


def run_vulens_clustering(
    *,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
    epochs: int = 200,
) -> dict[str, Any]:
    built = build_vulens_records(pilot_cases, load_external=True)
    collection = cluster_entries(built.entries, epochs=epochs)
    _restore_cell_identity(collection, built.entries)
    collection["geotwin"] = {
        "indicator_labels": built.indicator_labels,
        "missing_sources": built.missing_sources,
        "epochs": int(epochs),
        "n_cells": len(built.entries),
    }
    path = clusters_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(collection), encoding="utf-8")

    return {
        "output_path": str(path),
        "n_cells": len(built.entries),
        "n_clusters": _cluster_count(collection),
        "clusters": _cluster_summaries(collection, built.indicator_labels),
        "missing_sources": built.missing_sources,
        "status": "completed",
    }


def _restore_cell_identity(collection: dict[str, Any], entries: list[dict]) -> None:
    by_bounds = {_bounds_key(entry["geometry"]): entry for entry in entries}
    for feature in collection.get("features") or []:
        entry = by_bounds.get(_bounds_key(feature.get("geometry") or {}))
        if entry is None:
            continue
        props = feature.setdefault("properties", {})
        props["cell_id"] = entry["cell_id"]
        props["pilot_case"] = entry["pilot_case"]


def _bounds_key(geometry: dict) -> tuple[float, float, float, float] | None:
    coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if not coordinates:
        return None
    ring = coordinates[0]
    if not ring:
        return None
    lons = [float(point[0]) for point in ring]
    lats = [float(point[1]) for point in ring]
    return (
        round(min(lons), 5),
        round(min(lats), 5),
        round(max(lons), 5),
        round(max(lats), 5),
    )


def _cluster_count(collection: dict[str, Any]) -> int:
    labels = {
        (feature.get("properties") or {}).get("cluster_label")
        for feature in collection.get("features") or []
    }
    labels.discard(None)
    return len(labels)


def _cluster_summaries(
    collection: dict[str, Any],
    labels: dict[str, str],
) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for feature in collection.get("features") or []:
        props = feature.get("properties") or {}
        label = props.get("cluster_label")
        if label is None or str(label) in seen:
            continue
        kpis = props.get("kpis") or {}
        seen[str(label)] = {
            "cluster_label": label,
            "higher": [_plain(code, labels) for code in kpis.get("concentrated_vulnerabilities") or []],
            "lower": [_plain(code, labels) for code in kpis.get("relative_strengths") or []],
        }
    return [seen[key] for key in sorted(seen, key=lambda item: float(item))]


def _plain(code: str, labels: dict[str, str]) -> str:
    return labels.get(str(code), str(code))


__all__ = ["VulensInputError", "run_vulens_clustering"]
