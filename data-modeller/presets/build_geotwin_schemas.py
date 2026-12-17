#!/usr/bin/env python3
"""Regenerate geotwin-schemas.json from GeoTwin NGSI-LD validator field lists."""

from __future__ import annotations

import json
from pathlib import Path

from _synth import schema_entry

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "geotwin-schemas.json"

_NUMERIC_AQ = frozenset(
    {
        "pm25",
        "pm10",
        "no2",
        "o3",
        "so2",
        "airQualityIndex",
        "forecastHorizonHours",
    }
)

PRESETS = [
    schema_entry(
        name="GeoTwin AirQualityObserved",
        reference_name="geotwin_air_quality_observed",
        description=(
            "FIWARE AirQualityObserved with GeoTwin extensions for cross-border pilots "
            "(pilotCase, countryCode, dataSource, isForecast, forecastHorizonHours)."
        ),
        field_names=[
            "location",
            "dateObserved",
            "pm25",
            "pm10",
            "no2",
            "o3",
            "so2",
            "airQualityIndex",
            "municipality",
            "pilotCase",
            "countryCode",
            "dataSource",
            "isForecast",
            "forecastHorizonHours",
        ],
        numeric=_NUMERIC_AQ,
        doc_path="docs/smart-data-models/AirQualityObserved.md",
    ),
    schema_entry(
        name="GeoTwin WeatherObserved",
        reference_name="geotwin_weather_observed",
        description="FIWARE WeatherObserved with GeoTwin municipal and pilot metadata.",
        field_names=[
            "location",
            "dateObserved",
            "temperature",
            "relativeHumidity",
            "windSpeed",
            "municipality",
            "pilotCase",
            "countryCode",
            "dataSource",
        ],
        numeric=frozenset({"temperature", "relativeHumidity", "windSpeed"}),
        doc_path="docs/smart-data-models/WeatherObserved.md",
    ),
    schema_entry(
        name="GeoTwin PointOfInterest",
        reference_name="geotwin_point_of_interest",
        description=(
            "FIWARE PointOfInterest for vulnerability assets and Random Forest risk scores "
            "(facilityType, vulnerabilityScore)."
        ),
        field_names=[
            "location",
            "name",
            "category",
            "municipality",
            "pilotCase",
            "countryCode",
            "facilityType",
            "vulnerabilityScore",
        ],
        numeric=frozenset({"vulnerabilityScore"}),
        doc_path="docs/smart-data-models/PointOfInterest.md",
    ),
]

if __name__ == "__main__":
    OUT.write_text(json.dumps(PRESETS, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")