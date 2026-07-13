"""Tests for municipal GIS vulnerable-facility ingestion."""

from pathlib import Path

import pytest

from broker.extensions import FacilityType, PilotCase
from sources.config import get_municipal_gis_settings
from sources.municipal_gis.service import (
    baseline_vulnerability_score,
    fetch_region_facilities_from_file,
    load_fixture_facilities,
    parse_geojson_facilities,
)
from sources.pilot_regions import PILOT_REGIONS


@pytest.fixture(autouse=True)
def _clear_municipal_settings_cache() -> None:
    get_municipal_gis_settings.cache_clear()
    yield
    get_municipal_gis_settings.cache_clear()


def test_baseline_vulnerability_scores_by_facility_type() -> None:
    assert baseline_vulnerability_score(FacilityType.SCHOOL) == 0.65
    assert baseline_vulnerability_score(FacilityType.HOSPITAL) == 0.85
    assert baseline_vulnerability_score(FacilityType.CARE_HOME) == 0.90


def test_fixture_facilities_cover_both_pilots() -> None:
    nestos = load_fixture_facilities(PILOT_REGIONS[0])
    sandanski = load_fixture_facilities(PILOT_REGIONS[1])

    assert len(nestos) >= 1
    assert len(sandanski) >= 5
    assert all(item.pilot_case == PilotCase.NESTOS for item in nestos)
    assert all(item.pilot_case == PilotCase.SANDANSKI for item in sandanski)
    assert {item.facility_type for item in nestos + sandanski} <= {
        FacilityType.SCHOOL,
        FacilityType.HOSPITAL,
        FacilityType.CARE_HOME,
    }


def test_parse_geojson_facilities_accepts_municipal_export() -> None:
    region = PILOT_REGIONS[0]
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [24.695, 41.131]},
                "properties": {
                    "sourceId": "nestos-school-demo",
                    "name": "Nestos primary school",
                    "facilityType": "school",
                    "vulnerabilityScore": 0.72,
                },
            },
        ],
    }
    readings = parse_geojson_facilities(payload, region=region)
    assert len(readings) == 1
    assert readings[0].local_id == "nestos-school-demo"
    assert readings[0].vulnerability_score == 0.72


def test_fetch_region_facilities_from_custom_geojson_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    geojson_path = tmp_path / "nestos-municipal.geojson"
    geojson_path.write_text(
        """
        {
          "type": "FeatureCollection",
          "features": [
            {
              "type": "Feature",
              "geometry": {"type": "Point", "coordinates": [24.70, 41.19]},
              "properties": {
                "sourceId": "nestos-hospital-municipal",
                "name": "Municipal health centre",
                "facilityType": "hospital"
              }
            }
          ]
        }
        """,
        encoding="utf-8",
    )
    monkeypatch.setenv("MUNICIPAL_GIS_NESTOS_PATH", str(geojson_path))
    get_municipal_gis_settings.cache_clear()

    readings = fetch_region_facilities_from_file(PILOT_REGIONS[0], use_mock=False)
    assert len(readings) == 1
    assert readings[0].local_id == "nestos-hospital-municipal"
    assert readings[0].data_source == "municipal"
