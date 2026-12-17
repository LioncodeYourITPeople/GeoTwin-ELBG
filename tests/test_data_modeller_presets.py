"""Preset import JSON stays aligned with NGSI-LD Pydantic validators."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from broker.schemas.air_quality import AirQualityObservedEntity
from broker.schemas.point_of_interest import PointOfInterestEntity
from broker.schemas.weather import WeatherObservedEntity

PRESETS_PATH = (
    Path(__file__).resolve().parents[1] / "data-modeller" / "presets" / "geotwin-schemas.json"
)

REFERENCE_TO_MODEL: dict[str, type] = {
    "geotwin_air_quality_observed": AirQualityObservedEntity,
    "geotwin_weather_observed": WeatherObservedEntity,
    "geotwin_point_of_interest": PointOfInterestEntity,
}

SKIP_ENTITY_KEYS = frozenset({"id", "type", "@context"})


def _expected_ngsi_attributes(model: type) -> set[str]:
    return {name for name in model.model_fields if name not in SKIP_ENTITY_KEYS}


def _preset_field_names(entry: dict) -> set[str]:
    raw_json = entry.get("JSON")
    if isinstance(raw_json, str):
        payload = json.loads(raw_json)
    else:
        payload = raw_json
    content = payload["content"]
    return {key for key in content if key != "type"}


@pytest.fixture
def presets() -> list[dict]:
    return json.loads(PRESETS_PATH.read_text(encoding="utf-8"))


def test_presets_file_has_three_models(presets: list[dict]) -> None:
    assert len(presets) == 3
    refs = {item["referenceName"] for item in presets}
    assert refs == set(REFERENCE_TO_MODEL)


@pytest.mark.parametrize("reference_name", sorted(REFERENCE_TO_MODEL))
def test_preset_fields_cover_pydantic_model(reference_name: str, presets: list[dict]) -> None:
    entry = next(item for item in presets if item["referenceName"] == reference_name)
    model = REFERENCE_TO_MODEL[reference_name]
    expected = _expected_ngsi_attributes(model)
    actual = _preset_field_names(entry)
    missing = expected - actual
    assert not missing, f"{reference_name} missing synth fields: {sorted(missing)}"