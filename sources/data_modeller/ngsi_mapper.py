"""Map Data Modeller flat synthetic rows to NGSI-LD entities."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from broker.context import (
    ENTITY_TYPE_AIR_QUALITY,
    ENTITY_TYPE_POINT_OF_INTEREST,
    ENTITY_TYPE_WEATHER,
)
from broker.extensions import (
    CountryCode,
    DataSource,
    FacilityType,
    PilotCase,
)
from broker.smart_models import (
    GeoCoordinates,
    build_air_quality_observed,
    build_point_of_interest,
    build_weather_observed,
)
from broker.validation import validate_entity
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES
from sources.pilot_regions import PILOT_REGIONS

REFERENCE_ENTITY_TYPES: dict[str, str] = {
    "geotwin_air_quality_observed": ENTITY_TYPE_AIR_QUALITY,
    "geotwin_weather_observed": ENTITY_TYPE_WEATHER,
    "geotwin_point_of_interest": ENTITY_TYPE_POINT_OF_INTEREST,
}

_PILOT_BY_CASE = {region.pilot_case.value: region for region in PILOT_REGIONS}


def flatten_synthetic_sections(sections: dict[str, list[Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for values in sections.values():
        if not isinstance(values, list):
            continue
        for item in values:
            if isinstance(item, dict):
                rows.append(item)
    return rows


def _pilot_centroid(region_id: str) -> GeoCoordinates:
    region = _PILOT_BY_CASE.get(region_id)
    if region is None:
        region = PILOT_REGIONS[0]
    box = region.bbox
    return ((box.west + box.east) / 2, (box.south + box.north) / 2)


def _resolve_pilot_for_index(
    row: dict[str, Any],
    index: int,
    explicit: str | None,
) -> tuple[PilotCase, CountryCode, str]:
    if explicit:
        region = _PILOT_BY_CASE.get(explicit.lower())
        if region:
            return region.pilot_case, region.country_code, region.municipality
    raw_pilot = row.get("pilotCase")
    if isinstance(raw_pilot, str) and raw_pilot.lower() in _PILOT_BY_CASE:
        region = _PILOT_BY_CASE[raw_pilot.lower()]
        return region.pilot_case, region.country_code, region.municipality
    region = PILOT_REGIONS[index % len(PILOT_REGIONS)]
    return region.pilot_case, region.country_code, region.municipality


def _as_float(value: object, default: float) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: object, default: int) -> int:
    if value is None:
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _as_bool(value: object, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes"}
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _parse_facility_type(value: object) -> FacilityType | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower().replace(" ", "_")
    for member in FacilityType:
        if member.value == normalized:
            return member
    return None


def _parse_date_observed(row: dict[str, Any]) -> datetime | None:
    raw = row.get("dateObserved")
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def map_row_to_entity(
    reference_name: str,
    row: dict[str, Any],
    *,
    row_index: int,
    pilot_case: str | None = None,
) -> dict[str, Any]:
    pilot, country, municipality = _resolve_pilot_for_index(row, row_index, pilot_case)
    coords = _pilot_centroid(pilot.value)
    local_id = f"synthetic-dm-{pilot.value}-{row_index}"
    data_source = DataSource.MUNICIPAL
    observed = _parse_date_observed(row)

    if reference_name == "geotwin_air_quality_observed":
        pm25 = _as_float(row.get("pm25"), 20.0)
        return build_air_quality_observed(
            local_id,
            municipality=municipality,
            pilot_case=pilot,
            country_code=country,
            data_source=data_source,
            coordinates=coords,
            pm25=pm25,
            air_quality_index=_as_int(row.get("airQualityIndex"), int(pm25 * 2)),
            pm10=_as_float(row.get("pm10"), pm25 * 1.4),
            no2=_as_float(row.get("no2"), 18.0),
            o3=_as_float(row.get("o3"), 45.0),
            so2=_as_float(row.get("so2"), 5.0),
            is_forecast=_as_bool(row.get("isForecast")),
            forecast_horizon_hours=_as_int(row.get("forecastHorizonHours"), 0) or None,
            date_observed=observed,
        )

    if reference_name == "geotwin_weather_observed":
        return build_weather_observed(
            local_id,
            municipality=municipality,
            pilot_case=pilot,
            country_code=country,
            data_source=data_source,
            coordinates=coords,
            temperature=_as_float(row.get("temperature"), 22.0),
            relative_humidity=_as_float(row.get("relativeHumidity"), 50.0),
            wind_speed=_as_float(row.get("windSpeed"), 2.0),
            date_observed=observed,
        )

    if reference_name == "geotwin_point_of_interest":
        name = row.get("name")
        label = name if isinstance(name, str) and name.strip() else f"Synthetic POI {row_index + 1}"
        category = row.get("category")
        category_str = category if isinstance(category, str) and category.strip() else "environmentalMonitoring"
        facility = _parse_facility_type(row.get("facilityType")) or FacilityType.SCHOOL
        score = _as_float(row.get("vulnerabilityScore"), 0.5)
        return build_point_of_interest(
            local_id,
            name=label,
            municipality=municipality,
            pilot_case=pilot,
            country_code=country,
            coordinates=coords,
            category=category_str,
            facility_type=facility,
            vulnerability_score=min(max(score, 0.0), 1.0),
            data_source=data_source,
        )

    raise ValueError(f"Unknown Data Modeller reference: {reference_name}")


def map_sections_to_entities(
    reference_name: str,
    sections: dict[str, list[Any]],
    *,
    pilot_case: str | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    if reference_name not in REFERENCE_ENTITY_TYPES:
        return [], [f"Unsupported reference_name: {reference_name}"]

    entities: list[dict[str, Any]] = []
    warnings: list[str] = []
    rows = flatten_synthetic_sections(sections)
    if not rows:
        warnings.append(f"No synthetic rows returned for {reference_name}")
        return entities, warnings

    for index, row in enumerate(rows):
        try:
            entity = map_row_to_entity(
                reference_name,
                row,
                row_index=index,
                pilot_case=pilot_case,
            )
        except ValueError as exc:
            warnings.append(f"Row {index}: {exc}")
            continue
        result = validate_entity(entity)
        if not result.valid:
            warnings.append(f"Row {index}: {'; '.join(result.errors)}")
            continue
        entities.append(entity)
    return entities, warnings


def default_reference_names() -> tuple[str, ...]:
    return GEOTWIN_DM_REFERENCE_NAMES