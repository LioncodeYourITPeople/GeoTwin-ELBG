"""PostGIS vector layers as GeoJSON FeatureCollections."""

from __future__ import annotations

import json
from typing import Any

from geoalchemy2.shape import to_shape
from shapely.geometry import mapping
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from catalog.map_layers import get_map_layer
from db.models.geospatial_publication import (
    ReferenceAdminBoundary,
    ReferenceLanduse,
    ReferenceOsmRoad,
    ScorpioLocation,
)
from map.facility_alerts import (
    DEFAULT_ALERT_MAX_AGE_HOURS,
    enrich_facility_features_with_alerts,
    fetch_active_alerts,
)

MAX_FEATURES = 10_000


def _vulens_clusters_geojson() -> dict[str, Any]:
    from ml.vulens.paths import clusters_path

    path = clusters_path()
    if not path.is_file():
        raise KeyError("VuLens clusters have not been built")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("VuLens clusters file is not a GeoJSON object")
    return payload

_TABLE_MODELS = {
    "reference_osm_roads": ReferenceOsmRoad,
    "reference_landuse": ReferenceLanduse,
    "reference_admin_boundaries": ReferenceAdminBoundary,
    "scorpio_locations": ScorpioLocation,
}


def _row_properties(row: Any, *, layer_id: str) -> dict[str, Any]:
    if isinstance(row, ScorpioLocation):
        return {
            "layer_id": layer_id,
            "entity_id": row.entity_id,
            "entity_type": row.entity_type,
            "pilot_region": row.pilot_region,
            "vulnerability_score": row.vulnerability_score,
            "pm25": row.pm25,
            "no2": row.no2,
            "pm10": row.pm10,
            "o3": row.o3,
            "observed_at": row.observed_at.isoformat() if row.observed_at else None,
            **(row.properties or {}),
        }
    return {
        "layer_id": layer_id,
        "pilot_region": row.pilot_region,
        "source": row.source,
        "source_id": row.source_id,
        **(row.properties or {}),
    }


async def fetch_vector_geojson(
    session: AsyncSession,
    layer_id: str,
    *,
    include_alerts: bool = False,
    alert_max_age_hours: int = DEFAULT_ALERT_MAX_AGE_HOURS,
    allowed_pilots: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    layer = get_map_layer(layer_id)
    if layer is None:
        raise KeyError(f"Unknown map layer: {layer_id}")
    if layer.source == "vulens_geojson":
        return _vulens_clusters_geojson()
    if layer.kind not in ("vector_reference", "vector_points"):
        raise ValueError(f"Layer {layer_id} is not a vector layer")
    if not layer.source:
        raise ValueError(f"Layer {layer_id} is missing source table")

    model = _TABLE_MODELS.get(layer.source)
    if model is None:
        raise ValueError(f"Unsupported source table: {layer.source}")

    query = select(model)
    if layer.pilot_region and hasattr(model, "pilot_region"):
        query = query.where(model.pilot_region == layer.pilot_region)
    if layer.filter:
        for key, value in layer.filter.items():
            column = getattr(model, key, None)
            if column is None:
                raise ValueError(f"Unsupported filter field: {key}")
            query = query.where(column == value)
    if layer_id == "poi_vulnerability" and model is ScorpioLocation:
        query = query.where(ScorpioLocation.vulnerability_score.is_not(None))
    query = query.limit(MAX_FEATURES)

    result = await session.execute(query)
    rows = result.scalars().all()
    features: list[dict[str, Any]] = []
    for row in rows:
        geom = to_shape(row.geom)
        features.append(
            {
                "type": "Feature",
                "geometry": mapping(geom),
                "properties": _row_properties(row, layer_id=layer_id),
            },
        )

    collection: dict[str, Any] = {"type": "FeatureCollection", "features": features}
    # Always enrich vulnerability POIs so the public layers map can show alerts.
    if layer_id == "poi_vulnerability" or include_alerts:
        alerts = await fetch_active_alerts(
            session,
            max_age_hours=alert_max_age_hours,
            allowed_pilots=allowed_pilots,
        )
        collection = enrich_facility_features_with_alerts(collection, alerts)
    return collection
