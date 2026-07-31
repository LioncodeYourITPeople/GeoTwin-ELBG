"""Tests for multi-source ingestion pipelines."""

from unittest.mock import patch

import pytest

from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.extensions import CountryCode, FacilityType, PilotCase
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_eea import EeaStationReading, extract_eea_stations
from pipelines.nodes.extract_eurostat import extract_eurostat_context
from pipelines.nodes.extract_osm import OsmRoadNetworkReading, extract_osm_road_networks
from pipelines.nodes.extract_sentinel import SentinelCatalogReading, extract_sentinel_catalog
from pipelines.nodes.extract_vulnerable_facilities import extract_vulnerable_facilities
from pipelines.nodes.load import load_eea_entity, load_sidecar
from pipelines.nodes.load_sidecars import load_osm_sidecar
from pipelines.nodes.transform_eea import transform_eea_station
from pipelines.nodes.transform_osm import transform_osm_road_network
from pipelines.nodes.transform_sentinel import transform_sentinel_catalog_item
from pipelines.nodes.transform_vulnerable_facility import transform_vulnerable_facility
from sources.copernicus import SENTINEL_2_COLLECTION
from sources.municipal_gis.models import MunicipalFacilityReading
from sources.pilot_regions import PILOT_BBOX


def _sample_eea_station() -> EeaStationReading:
    return EeaStationReading(
        local_id="eea-gr-nestos-ref",
        station_id="GR-NESTOS-REF",
        name="Nestos reference",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        coordinates=(24.704, 41.196),
    )


def _sample_osm_reading() -> OsmRoadNetworkReading:
    return OsmRoadNetworkReading(
        region_id="nestos",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        road_count=842,
        highway_types={"residential": 520, "primary": 48},
    )


def _sample_sentinel_reading() -> SentinelCatalogReading:
    return SentinelCatalogReading(
        collection=SENTINEL_2_COLLECTION,
        item_id="S2A_MSIL2A_20240601T092031",
        municipality="Nestos-Sandanski",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        datetime="2024-06-01T09:20:31Z",
        bbox=PILOT_BBOX.to_stac_bbox(),
        asset_hrefs={"visual": "https://example.invalid/sentinel-2-visual.tif"},
        properties={"eo:cloud_cover": 12.4},
    )


def _sample_facility() -> MunicipalFacilityReading:
    return MunicipalFacilityReading(
        local_id="sandanski-school-1",
        name="Sandanski school",
        municipality="Sandanski",
        pilot_case=PilotCase.SANDANSKI,
        country_code=CountryCode.BG,
        longitude=23.28,
        latitude=41.56,
        facility_type=FacilityType.SCHOOL,
        vulnerability_score=0.65,
        data_source="municipal",
    )


@pytest.fixture(autouse=True)
def _pipeline_env(monkeypatch: pytest.MonkeyPatch) -> None:
    get_pipeline_settings.cache_clear()
    yield
    get_pipeline_settings.cache_clear()


def test_extract_eea_stations_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EEA_BASE_URL", "")
    monkeypatch.setenv("EEA_STATIONS_QUERY_URL", "")
    from sources.config import get_eea_settings

    get_eea_settings.cache_clear()
    with pytest.raises(RuntimeError, match="EEA client is not configured"):
        list(extract_eea_stations())


def test_extract_osm_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OSM_OVERPASS_URL", "")
    from sources.config import get_osm_settings

    get_osm_settings.cache_clear()
    with pytest.raises(RuntimeError, match="OpenStreetMap client is not configured"):
        list(extract_osm_road_networks())


def test_extract_eurostat_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EUROSTAT_BASE_URL", "")
    from sources.config import get_eurostat_settings

    get_eurostat_settings.cache_clear()
    with pytest.raises(RuntimeError, match="Eurostat client is not configured"):
        list(extract_eurostat_context())


def test_extract_sentinel_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "pipelines.nodes.extract_sentinel.copernicus_is_configured",
        lambda: False,
    )
    with pytest.raises(RuntimeError, match="Copernicus CDSE is not configured"):
        list(extract_sentinel_catalog())


def test_extract_vulnerable_facilities_requires_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MUNICIPAL_GIS_NESTOS_PATH", raising=False)
    monkeypatch.delenv("MUNICIPAL_GIS_SANDANSKI_PATH", raising=False)
    monkeypatch.setenv("OSM_OVERPASS_URL", "")
    from sources.config import get_municipal_gis_settings, get_osm_settings

    get_municipal_gis_settings.cache_clear()
    get_osm_settings.cache_clear()
    with pytest.raises(RuntimeError, match="No municipal GIS file"):
        list(extract_vulnerable_facilities())


def test_transform_vulnerable_facility_builds_poi() -> None:
    reading = _sample_facility()
    validated = transform_vulnerable_facility(reading)
    assert validated["type"] == "PointOfInterest"
    assert validated["facilityType"]["value"] == reading.facility_type.value
    assert validated["vulnerabilityScore"]["value"] == reading.vulnerability_score


def test_vulnerable_facilities_graph_dry_run_with_file(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pipelines._compat  # noqa: F401
    import bonobo

    from pipelines.graphs.vulnerable_facilities import get_vulnerable_facilities_graph
    from sources.config import get_municipal_gis_settings, get_osm_settings

    geojson = tmp_path / "nestos.geojson"
    geojson.write_text(
        """
        {
          "type": "FeatureCollection",
          "features": [
            {
              "type": "Feature",
              "geometry": {"type": "Point", "coordinates": [24.70, 41.19]},
              "properties": {
                "sourceId": "nestos-school-1",
                "name": "Nestos school",
                "facilityType": "school"
              }
            }
          ]
        }
        """,
        encoding="utf-8",
    )
    sandanski = tmp_path / "sandanski.geojson"
    sandanski.write_text(
        """
        {
          "type": "FeatureCollection",
          "features": [
            {
              "type": "Feature",
              "geometry": {"type": "Point", "coordinates": [23.28, 41.56]},
              "properties": {
                "sourceId": "sandanski-school-1",
                "name": "Sandanski school",
                "facilityType": "school"
              }
            }
          ]
        }
        """,
        encoding="utf-8",
    )
    monkeypatch.setenv("MUNICIPAL_GIS_NESTOS_PATH", str(geojson))
    monkeypatch.setenv("MUNICIPAL_GIS_SANDANSKI_PATH", str(sandanski))
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_municipal_gis_settings.cache_clear()
    get_osm_settings.cache_clear()
    get_pipeline_settings.cache_clear()

    bonobo.run(get_vulnerable_facilities_graph())


def test_transform_eea_station_builds_monitoring_poi() -> None:
    reading = _sample_eea_station()
    entity = transform_eea_station(reading)

    assert entity["type"] == ENTITY_TYPE_POINT_OF_INTEREST
    assert entity["facilityType"]["value"] == FacilityType.MONITORING_STATION.value
    assert entity["pilotCase"]["value"] == PilotCase.NESTOS.value


def test_transform_osm_road_network_includes_local_id() -> None:
    reading = _sample_osm_reading()
    payload = transform_osm_road_network(reading)
    assert payload["localId"] == "osm-roads-nestos"
    assert payload["roadCount"] == 842


def test_transform_sentinel_catalog_item_sets_local_id() -> None:
    reading = _sample_sentinel_reading()
    payload = transform_sentinel_catalog_item(reading)
    assert payload["localId"].startswith("sentinel-sentinel-2-l2a-")


@patch("pipelines.nodes.load.run_pipeline_async")
def test_load_eea_entity_uses_eea_prefix(mock_run_pipeline_async) -> None:
    reading = _sample_eea_station()
    entity = transform_eea_station(reading)
    mock_run_pipeline_async.return_value = None

    load_eea_entity(entity)
    mock_run_pipeline_async.assert_called_once()


def test_load_sidecar_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    payload = transform_osm_road_network(_sample_osm_reading())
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
    payload = transform_osm_road_network(_sample_osm_reading())
    result = load_sidecar(payload, prefix="pipelines/osm", local_id="osm-roads-nestos")

    assert result.garage_key is not None
