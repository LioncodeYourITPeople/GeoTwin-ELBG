"""Tests for multi-source ingestion pipelines."""

from unittest.mock import AsyncMock, patch

import pytest

from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.extensions import FacilityType, PilotCase
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_vulnerable_facilities import extract_vulnerable_facilities
from pipelines.nodes.extract_eea import extract_eea_stations, mock_eea_stations
from pipelines.nodes.extract_eurostat import extract_eurostat_context, mock_eurostat_context
from pipelines.nodes.extract_osm import extract_osm_road_networks, mock_osm_road_networks
from pipelines.nodes.extract_sentinel import extract_sentinel_catalog, mock_sentinel_catalog
from pipelines.nodes.load import load_eea_entity, load_sidecar
from pipelines.nodes.load_sidecars import load_osm_sidecar
from pipelines.nodes.transform_eea import transform_eea_station
from pipelines.nodes.transform_osm import transform_osm_road_network
from pipelines.nodes.transform_sentinel import transform_sentinel_catalog_item
from pipelines.nodes.transform_vulnerable_facility import transform_vulnerable_facility


@pytest.fixture(autouse=True)
def _pipeline_mock_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_EEA_USE_MOCK", "true")
    monkeypatch.setenv("PIPELINES_OSM_USE_MOCK", "true")
    monkeypatch.setenv("PIPELINES_EUROSTAT_USE_MOCK", "true")
    monkeypatch.setenv("PIPELINES_SENTINEL_USE_MOCK", "true")
    monkeypatch.setenv("PIPELINES_MUNICIPAL_GIS_USE_MOCK", "true")
    get_pipeline_settings.cache_clear()
    yield
    get_pipeline_settings.cache_clear()


def test_extract_eea_stations_yields_pilot_regions() -> None:
    rows = list(extract_eea_stations())
    assert len(rows) == 2
    assert {row.municipality for row in rows} == {"Nestos", "Sandanski"}


def test_extract_vulnerable_facilities_yields_pilot_regions() -> None:
    rows = list(extract_vulnerable_facilities())
    assert len(rows) >= 2
    assert {row.municipality for row in rows} == {"Nestos", "Sandanski"}
    assert all(row.vulnerability_score is not None for row in rows)


from sources.municipal_gis.service import load_fixture_facilities
from sources.pilot_regions import PILOT_REGIONS


def test_transform_vulnerable_facility_builds_poi() -> None:
    reading = load_fixture_facilities(PILOT_REGIONS[1])[0]
    validated = transform_vulnerable_facility(reading)
    assert validated["type"] == "PointOfInterest"
    assert validated["facilityType"]["value"] == reading.facility_type.value
    assert validated["vulnerabilityScore"]["value"] == reading.vulnerability_score


def test_vulnerable_facilities_graph_runs_with_threadpool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pipelines._compat  # noqa: F401
    import bonobo

    from pipelines.graphs.vulnerable_facilities import get_vulnerable_facilities_graph

    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    bonobo.run(get_vulnerable_facilities_graph())


def test_transform_eea_station_builds_monitoring_poi() -> None:
    reading = mock_eea_stations()[0]
    entity = transform_eea_station(reading)

    assert entity["type"] == ENTITY_TYPE_POINT_OF_INTEREST
    assert entity["facilityType"]["value"] == FacilityType.MONITORING_STATION.value
    assert entity["pilotCase"]["value"] == PilotCase.NESTOS.value


def test_extract_osm_road_networks_yields_summaries() -> None:
    rows = list(extract_osm_road_networks())
    assert len(rows) == 2
    assert all(row.road_count > 0 for row in rows)


def test_transform_osm_road_network_includes_local_id() -> None:
    reading = mock_osm_road_networks()[0]
    payload = transform_osm_road_network(reading)
    assert payload["localId"] == "osm-roads-nestos"
    assert payload["roadCount"] == 842


def test_extract_eurostat_context_yields_country_snapshots() -> None:
    rows = list(extract_eurostat_context())
    assert len(rows) == 2
    assert rows[0].dataset == "demo_r_pjangrp3"


def test_extract_sentinel_catalog_yields_s2_and_s5p() -> None:
    rows = list(extract_sentinel_catalog())
    collections = {row.collection for row in rows}
    assert "sentinel-2-l2a" in collections
    assert "sentinel-5p" in collections


def test_transform_sentinel_catalog_item_sets_local_id() -> None:
    reading = mock_sentinel_catalog()[0]
    payload = transform_sentinel_catalog_item(reading)
    assert payload["localId"].startswith("sentinel-sentinel-2-l2a-")


@patch("pipelines.nodes.load.run_pipeline_async")
def test_load_eea_entity_uses_eea_prefix(mock_run_pipeline_async) -> None:
    reading = mock_eea_stations()[0]
    entity = transform_eea_station(reading)
    mock_run_pipeline_async.return_value = None

    load_eea_entity(entity)
    mock_run_pipeline_async.assert_called_once()


def test_load_sidecar_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    payload = transform_osm_road_network(mock_osm_road_networks()[0])
    result = load_osm_sidecar(payload)

    assert result.garage_key is None


@patch("pipelines.nodes.load.run_pipeline_async")
def test_load_sidecar_invokes_upload(mock_run_pipeline_async) -> None:
    from pipelines.nodes.load import LoadResult

    mock_run_pipeline_async.return_value = LoadResult(
        entity_id=None,
        scorpio=False,
        timescale=False,
        garage_key="pipelines/osm/osm-roads-nestos/example.json",
    )
    payload = transform_osm_road_network(mock_osm_road_networks()[0])
    result = load_sidecar(payload, prefix="pipelines/osm", local_id="osm-roads-nestos")

    assert result.garage_key is not None
    mock_run_pipeline_async.assert_called_once()
