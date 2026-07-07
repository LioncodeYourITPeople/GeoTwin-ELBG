"""Flatten historized NGSI-LD observations for readable API responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from db.models.ngsi_history import NgsiObservationHistory


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    return None


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def flatten_observation(row: NgsiObservationHistory) -> dict[str, Any]:
    """Convert a historized row into a flat, display-friendly dict."""
    entity = row.payload if isinstance(row.payload, dict) else {}
    entity_type = row.entity_type

    flat: dict[str, Any] = {
        "id": row.id,
        "entity_id": row.entity_id,
        "entity_type": entity_type,
        "observed_at": row.observed_at,
        "source": row.source,
        "created_at": row.created_at,
        "pilot_case": infer_pilot_case(entity),
        "municipality": _as_str(
            ngsi_property_value(entity, "municipality", entity_type=entity_type),
        ),
        "data_source": _as_str(
            ngsi_property_value(entity, "dataSource", entity_type=entity_type),
        ),
    }

    if entity_type == "AirQualityObserved":
        flat.update(
            {
                "pm25": _as_float(ngsi_property_value(entity, "pm25", entity_type=entity_type)),
                "pm10": _as_float(ngsi_property_value(entity, "pm10", entity_type=entity_type)),
                "no2": _as_float(ngsi_property_value(entity, "no2", entity_type=entity_type)),
                "o3": _as_float(ngsi_property_value(entity, "o3", entity_type=entity_type)),
                "so2": _as_float(ngsi_property_value(entity, "so2", entity_type=entity_type)),
                "air_quality_index": _as_float(
                    ngsi_property_value(entity, "airQualityIndex", entity_type=entity_type),
                ),
                "is_forecast": _as_bool(
                    ngsi_property_value(entity, "isForecast", entity_type=entity_type),
                ),
                "forecast_horizon_hours": _as_int(
                    ngsi_property_value(entity, "forecastHorizonHours", entity_type=entity_type),
                ),
            },
        )
    elif entity_type == "WeatherObserved":
        flat.update(
            {
                "temperature": _as_float(
                    ngsi_property_value(entity, "temperature", entity_type=entity_type),
                ),
                "relative_humidity": _as_float(
                    ngsi_property_value(entity, "relativeHumidity", entity_type=entity_type),
                ),
                "wind_speed": _as_float(
                    ngsi_property_value(entity, "windSpeed", entity_type=entity_type),
                ),
            },
        )
    elif entity_type == "PointOfInterest":
        flat.update(
            {
                "name": _as_str(ngsi_property_value(entity, "name", entity_type=entity_type)),
                "category": _as_str(
                    ngsi_property_value(entity, "category", entity_type=entity_type),
                ),
                "facility_type": _as_str(
                    ngsi_property_value(entity, "facilityType", entity_type=entity_type),
                ),
                "vulnerability_score": _as_float(
                    ngsi_property_value(entity, "vulnerabilityScore", entity_type=entity_type),
                ),
            },
        )

    return flat


def flatten_observations(rows: list[NgsiObservationHistory]) -> list[dict[str, Any]]:
    return [flatten_observation(row) for row in rows]
