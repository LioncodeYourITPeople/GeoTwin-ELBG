"""Shared helpers for normalizing ingested payloads into tabular rows."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pandas as pd

from sources.cams.pilot import PILOT_SITES

SITE_ID_TO_PILOT: dict[str, str] = {
    "nestos-aq-001": "nestos",
    "sandanski-aq-001": "sandanski",
    "nestos-weather-001": "nestos",
    "sandanski-weather-001": "sandanski",
}

PILOT_TO_SITE: dict[str, str] = {pilot: site_id for site_id, pilot in SITE_ID_TO_PILOT.items()}


def ngsi_property_value(entity: dict[str, Any], key: str) -> Any:
    raw = entity.get(key)
    if isinstance(raw, dict):
        return raw.get("value")
    return raw


def parse_observed_at(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(normalized)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def extract_coordinates(entity: dict[str, Any]) -> tuple[float | None, float | None]:
    location = entity.get("location")
    if not isinstance(location, dict):
        return None, None
    coords = location.get("value", location)
    if isinstance(coords, dict) and coords.get("type") == "Point":
        point = coords.get("coordinates")
        if isinstance(point, (list, tuple)) and len(point) >= 2:
            return float(point[0]), float(point[1])
    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
        return float(coords[0]), float(coords[1])
    return None, None


def flatten_air_quality_entity(entity: dict[str, Any]) -> dict[str, Any] | None:
    if entity.get("type") != "AirQualityObserved":
        return None

    observed_at = parse_observed_at(ngsi_property_value(entity, "dateObserved"))
    if observed_at is None:
        return None

    pilot_case = ngsi_property_value(entity, "pilotCase")
    if not pilot_case:
        entity_id = entity.get("id", "")
        local_id = str(entity_id).rsplit(":", maxsplit=1)[-1]
        pilot_case = SITE_ID_TO_PILOT.get(local_id)

    if not pilot_case:
        return None

    longitude, latitude = extract_coordinates(entity)
    if longitude is None or latitude is None:
        for site in PILOT_SITES:
            if SITE_ID_TO_PILOT.get(site.site_id) == pilot_case:
                longitude = site.longitude
                latitude = site.latitude
                break

    row: dict[str, Any] = {
        "observed_at": observed_at,
        "pilot_case": str(pilot_case),
        "longitude": longitude,
        "latitude": latitude,
        "municipality": ngsi_property_value(entity, "municipality"),
        "country_code": ngsi_property_value(entity, "countryCode"),
        "pm25": _to_float(ngsi_property_value(entity, "pm25")),
        "pm10": _to_float(ngsi_property_value(entity, "pm10")),
        "no2": _to_float(ngsi_property_value(entity, "no2")),
        "o3": _to_float(ngsi_property_value(entity, "o3")),
        "so2": _to_float(ngsi_property_value(entity, "so2")),
        "air_quality_index": _to_float(ngsi_property_value(entity, "airQualityIndex")),
        "data_source": ngsi_property_value(entity, "dataSource"),
        "entity_id": entity.get("id"),
    }
    return row


def flatten_weather_entity(entity: dict[str, Any]) -> dict[str, Any] | None:
    if entity.get("type") != "WeatherObserved":
        return None

    observed_at = parse_observed_at(ngsi_property_value(entity, "dateObserved"))
    if observed_at is None:
        return None

    pilot_case = ngsi_property_value(entity, "pilotCase")
    if not pilot_case:
        entity_id = entity.get("id", "")
        local_id = str(entity_id).rsplit(":", maxsplit=1)[-1]
        pilot_case = SITE_ID_TO_PILOT.get(local_id)

    if not pilot_case:
        return None

    row: dict[str, Any] = {
        "observed_at": observed_at,
        "pilot_case": str(pilot_case),
        "temperature": _to_float(ngsi_property_value(entity, "temperature")),
        "relative_humidity": _to_float(ngsi_property_value(entity, "relativeHumidity")),
        "wind_speed": _to_float(ngsi_property_value(entity, "windSpeed")),
    }
    return row


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def rows_to_dataframe(rows: list[dict[str, Any]]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    if "observed_at" in frame.columns:
        frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
        frame = frame.sort_values("observed_at")
    return frame.reset_index(drop=True)
