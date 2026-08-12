"""Export alert-enriched poi_vulnerability features for fairness assessment."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from ml.data.async_bridge import run_async, run_with_session

logger = logging.getLogger(__name__)

DEFAULT_EXPORT_DIR = Path(".geotwin/ml/fairness-facilities")


def _alias_properties(props: dict[str, Any]) -> dict[str, Any]:
    """Normalize map-layer properties to fairness schema aliases."""
    out = dict(props)
    pilot = (
        props.get("pilot_case")
        or props.get("pilot_region")
        or props.get("pilotCase")
        or props.get("municipality")
    )
    if pilot is not None:
        out["pilot_case"] = str(pilot).lower()
        out.setdefault("pilot_region", out["pilot_case"])

    ftype = (
        props.get("facility_type")
        or props.get("facilityType")
        or props.get("category")
        or props.get("type")
        or "unknown"
    )
    out["facility_type"] = str(ftype).lower()

    alert_active = props.get("alert_active")
    if alert_active is None:
        alert_active = props.get("has_active_alert") or bool(props.get("alert"))
    out["alert_active"] = bool(alert_active)

    risk = props.get("risk_level") or props.get("alert_level") or props.get("riskLevel")
    if risk is not None:
        out["risk_level"] = str(risk).lower()
    elif out["alert_active"]:
        out["risk_level"] = "high"
    else:
        out.setdefault("risk_level", "low")
    return out


def apply_fairness_aliases(collection: dict[str, Any]) -> dict[str, Any]:
    features = []
    for feature in collection.get("features") or []:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        features.append(
            {
                **feature,
                "properties": _alias_properties(props if isinstance(props, dict) else {}),
            },
        )
    return {"type": "FeatureCollection", "features": features}


async def _fetch_poi_vulnerability() -> dict[str, Any]:
    from map.vectors import fetch_vector_geojson

    return await run_with_session(
        lambda session: fetch_vector_geojson(session, "poi_vulnerability", include_alerts=True),
    )


def export_poi_vulnerability_geojson(
    output_path: Path | None = None,
    *,
    collection: dict[str, Any] | None = None,
) -> Path:
    """Write fairness-ready poi_vulnerability FeatureCollection.

    When ``collection`` is omitted, loads live PostGIS map layer
    ``poi_vulnerability`` (alert-enriched).
    """
    path = Path(output_path) if output_path else DEFAULT_EXPORT_DIR / "poi_vulnerability.geojson"
    path.parent.mkdir(parents=True, exist_ok=True)
    if collection is None:
        collection = run_async(_fetch_poi_vulnerability())
    aliased = apply_fairness_aliases(collection)
    path.write_text(json.dumps(aliased, indent=2, default=str), encoding="utf-8")
    logger.info("Wrote fairness facilities GeoJSON (%d features) -> %s", len(aliased["features"]), path)
    return path


def resolve_facility_geojson_paths(
    explicit: tuple[Path, ...] | list[Path],
    *,
    use_fixtures: bool = False,
    fixtures_path: Path | None = None,
    auto_export: bool = True,
) -> tuple[Path, ...]:
    """Resolve facility GeoJSON inputs for fairness assessment."""
    paths = [Path(p) for p in explicit]
    if use_fixtures:
        fixture = fixtures_path or (
            Path(__file__).resolve().parent / "fixtures" / "demo_facilities.geojson"
        )
        if not fixture.is_file():
            raise FileNotFoundError(f"Fairness fixtures not found: {fixture}")
        paths.append(fixture)
        return tuple(paths)

    if paths:
        return tuple(paths)

    if not auto_export:
        raise ValueError(
            "facility_geojson_paths is required when fixtures/auto-export are disabled",
        )

    default_live = DEFAULT_EXPORT_DIR / "poi_vulnerability.geojson"
    if default_live.is_file():
        return (default_live,)
    try:
        return (export_poi_vulnerability_geojson(default_live),)
    except Exception as exc:
        raise ValueError(
            "Could not resolve live facility GeoJSON for fairness assessment. "
            "Provide --facility-geojson, run scorpio_to_postgis so poi_vulnerability "
            f"is available, or pass --fixtures for offline CI. Detail: {exc}",
        ) from exc
