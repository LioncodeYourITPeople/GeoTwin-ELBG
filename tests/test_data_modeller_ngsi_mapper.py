"""Map Data Modeller synthetic rows to NGSI-LD entities."""

from __future__ import annotations

from sources.data_modeller.ngsi_mapper import (
    flatten_synthetic_sections,
    map_row_to_entity,
    map_sections_to_entities,
)


def test_flatten_synthetic_sections() -> None:
    sections = {
        "main": [{"pm25": 12.0}, {"pm25": 15.0}],
        "ignored": "not-a-list",
    }
    rows = flatten_synthetic_sections(sections)
    assert len(rows) == 2


def test_map_air_quality_row_validates() -> None:
    entity = map_row_to_entity(
        "geotwin_air_quality_observed",
        {"pm25": 18.2, "airQualityIndex": 40, "pilotCase": "nestos"},
        row_index=0,
        pilot_case="nestos",
    )
    assert entity["type"] == "AirQualityObserved"
    assert "synthetic-dm-nestos-0" in entity["id"]
    assert entity["pm25"]["value"] == 18.2

    entities, warnings = map_sections_to_entities(
        "geotwin_air_quality_observed",
        {"data": [{"pm25": 20.0, "airQualityIndex": 45}]},
        pilot_case="sandanski",
    )
    assert not warnings
    assert len(entities) == 1
    assert entities[0]["pilotCase"]["value"] == "sandanski"


def test_map_unknown_reference_warns() -> None:
    entities, warnings = map_sections_to_entities(
        "unknown_ref",
        {"data": [{}]},
    )
    assert entities == []
    assert warnings