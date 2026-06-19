from unittest.mock import AsyncMock, patch

import pytest

from broker.context import ENTITY_TYPE_AIR_QUALITY
from broker.extensions import CountryCode, DataSource, PilotCase
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract import extract_cams_readings, mock_cams_readings
from pipelines.nodes.load import LoadResult, load_air_quality_entity
from pipelines.nodes.transform import transform_cams_reading


@pytest.fixture(autouse=True)
def _clear_pipeline_settings_cache() -> None:
    get_pipeline_settings.cache_clear()
    yield
    get_pipeline_settings.cache_clear()


def test_mock_cams_readings_cover_pilot_municipalities() -> None:
    readings = mock_cams_readings()
    assert len(readings) == 2
    municipalities = {reading.municipality for reading in readings}
    assert municipalities == {"Nestos", "Sandanski"}


def test_extract_cams_readings_yields_all_rows() -> None:
    rows = list(extract_cams_readings())
    assert len(rows) == 2
    assert rows[0].local_id == "nestos-aq-001"
    assert rows[1].local_id == "sandanski-aq-001"


def test_transform_cams_reading_builds_air_quality_entity() -> None:
    reading = mock_cams_readings()[0]
    entity = transform_cams_reading(reading)

    assert entity["type"] == ENTITY_TYPE_AIR_QUALITY
    assert entity["id"] == "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001"
    assert entity["municipality"]["value"] == "Nestos"
    assert entity["pilotCase"]["value"] == PilotCase.NESTOS.value
    assert entity["countryCode"]["value"] == CountryCode.GR.value
    assert entity["dataSource"]["value"] == DataSource.CAMS.value
    assert entity["location"]["value"]["coordinates"] == [24.692, 41.129]
    assert entity["pm25"]["value"] == 18.4


def test_load_air_quality_entity_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    reading = mock_cams_readings()[0]
    entity = transform_cams_reading(reading)
    result = load_air_quality_entity(entity)

    assert result == LoadResult(
        entity_id=entity["id"],
        scorpio=False,
        timescale=False,
        garage_key=None,
    )


@patch("pipelines.nodes.load.run_pipeline_async")
def test_load_air_quality_entity_calls_services(mock_run_pipeline_async) -> None:
    expected = LoadResult(
        entity_id="urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
        scorpio=True,
        timescale=True,
        garage_key="pipelines/cams/nestos-aq-001/example.json",
    )
    mock_run_pipeline_async.return_value = expected

    reading = mock_cams_readings()[0]
    entity = transform_cams_reading(reading)
    result = load_air_quality_entity(entity)

    assert result == expected
    mock_run_pipeline_async.assert_called_once()


@patch("pipelines.nodes.load.upload_object", new_callable=AsyncMock)
@patch("pipelines.nodes.load.upsert_entity", new_callable=AsyncMock)
@patch("pipelines.nodes.load.record_entity_observation", new_callable=AsyncMock)
@patch("pipelines.nodes.load.broker_is_configured", return_value=True)
@patch("pipelines.nodes.load.garage_is_configured", return_value=True)
async def test_load_entity_async_persists_to_all_targets(
    _mock_garage_configured,
    _mock_broker_configured,
    mock_record,
    mock_upsert,
    mock_upload,
) -> None:
    from pipelines.nodes.load import _load_entity_async

    reading = mock_cams_readings()[0]
    entity = transform_cams_reading(reading)
    session = AsyncMock()

    result = await _load_entity_async(entity, session)

    mock_upsert.assert_awaited_once_with(entity)
    mock_record.assert_awaited_once_with(session, entity, source="pipeline")
    mock_upload.assert_awaited_once()
    assert result.scorpio is True
    assert result.timescale is True
    assert result.garage_key is not None
    assert result.garage_key.startswith("pipelines/cams/nestos-aq-001/")
