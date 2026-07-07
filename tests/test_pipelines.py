from unittest.mock import AsyncMock, patch

import pytest

from broker.context import ENTITY_TYPE_AIR_QUALITY, ENTITY_TYPE_WEATHER
from broker.extensions import CountryCode, DataSource, PilotCase
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract import (
    CamsWeatherReading,
    extract_cams_ingestion_rows,
    extract_cams_readings,
    mock_cams_readings,
    mock_cams_weather_readings,
)
from pipelines.nodes.load import LoadResult, load_air_quality_entity, load_cams_entity, load_weather_entity
from pipelines.nodes.transform import (
    transform_cams_ingestion_row,
    transform_cams_reading,
    transform_cams_weather_reading,
)


@pytest.fixture(autouse=True)
def _clear_pipeline_settings_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "")
    monkeypatch.setenv("PIPELINES_CAMS_USE_MOCK", "true")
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


def test_mock_cams_weather_readings_cover_pilot_municipalities() -> None:
    readings = mock_cams_weather_readings()
    assert len(readings) == 2
    assert {reading.local_id for reading in readings} == {
        "nestos-weather-001",
        "sandanski-weather-001",
    }


def test_extract_cams_ingestion_rows_include_air_quality_and_weather() -> None:
    rows = list(extract_cams_ingestion_rows())
    assert len(rows) == 4
    assert [row.kind for row in rows] == [
        "air_quality",
        "air_quality",
        "weather",
        "weather",
    ]


def test_transform_cams_weather_reading_builds_weather_entity() -> None:
    reading = mock_cams_weather_readings()[0]
    entity = transform_cams_weather_reading(reading)

    assert entity["type"] == ENTITY_TYPE_WEATHER
    assert entity["id"] == "urn:ngsi-ld:WeatherObserved:GeoTwin:local:nestos-weather-001"
    assert entity["temperature"]["value"] == 24.5
    assert entity["relativeHumidity"]["value"] == 58.0
    assert entity["windSpeed"]["value"] == 2.4
    assert entity["pilotCase"]["value"] == PilotCase.NESTOS.value


def test_transform_cams_weather_reading_converts_kelvin_to_celsius() -> None:
    reading = mock_cams_weather_readings()[0]
    kelvin_reading = CamsWeatherReading(
        local_id=reading.local_id,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        coordinates=reading.coordinates,
        temperature=295.0,
        relative_humidity=0.58,
        wind_speed=reading.wind_speed,
        observed_at=reading.observed_at,
    )
    entity = transform_cams_weather_reading(kelvin_reading)
    assert entity["temperature"]["value"] == pytest.approx(21.85, rel=1e-3)
    assert entity["relativeHumidity"]["value"] == 58.0


def test_transform_cams_ingestion_row_dispatches_by_kind() -> None:
    aq_row = next(iter(extract_cams_ingestion_rows()))
    assert aq_row.kind == "air_quality"
    aq_entity = transform_cams_ingestion_row(aq_row)
    assert aq_entity["type"] == ENTITY_TYPE_AIR_QUALITY

    weather_row = list(extract_cams_ingestion_rows())[2]
    weather_entity = transform_cams_ingestion_row(weather_row)
    assert weather_entity["type"] == ENTITY_TYPE_WEATHER


def test_load_cams_entity_routes_weather_entities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    weather_entity = transform_cams_weather_reading(mock_cams_weather_readings()[0])
    result = load_cams_entity(weather_entity)
    assert result.entity_id == weather_entity["id"]
    assert result.timescale is False


@patch("pipelines.nodes.extract.fetch_pilot_observations", new_callable=AsyncMock)
def test_extract_cams_readings_uses_live_source_when_configured(
    mock_fetch: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import UTC, datetime

    from sources.cams.models import CamsObservation

    monkeypatch.setenv("CAMS_API_KEY", "12345:test-token")
    monkeypatch.setenv("PIPELINES_CAMS_USE_MOCK", "false")
    get_pipeline_settings.cache_clear()
    from sources.health import clear_settings_cache

    clear_settings_cache()
    mock_fetch.return_value = [
        CamsObservation(
            site_id="nestos-aq-001",
            municipality="Nestos",
            longitude=24.692,
            latitude=41.129,
            pm25=15.0,
            pm10=20.0,
            no2=10.0,
            o3=30.0,
            so2=4.0,
            observed_at=datetime.now(UTC),
        ),
        CamsObservation(
            site_id="sandanski-aq-001",
            municipality="Sandanski",
            longitude=23.271,
            latitude=41.567,
            pm25=16.0,
            pm10=21.0,
            no2=11.0,
            o3=31.0,
            so2=5.0,
            observed_at=datetime.now(UTC),
        ),
    ]

    rows = list(extract_cams_readings())
    assert rows[0].pm25 == 15.0
    assert rows[1].pm25 == 16.0
    mock_fetch.assert_awaited_once()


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


def test_observation_to_reading_keeps_missing_pollutants_optional() -> None:
    from datetime import UTC, datetime

    from pipelines.nodes.extract import _observation_to_reading
    from sources.cams.models import CamsObservation

    observation = CamsObservation(
        site_id="nestos-aq-001",
        municipality="Nestos",
        longitude=24.692,
        latitude=41.129,
        pm25=15.0,
        pm10=None,
        no2=None,
        o3=None,
        so2=None,
        observed_at=datetime.now(UTC),
    )
    reading = _observation_to_reading(observation)
    assert reading.pm25 == 15.0
    assert reading.pm10 is None
    assert reading.no2 is None

    entity = transform_cams_reading(reading)
    assert "pm10" not in entity
    assert "no2" not in entity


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

    result = await _load_entity_async(entity, session, sidecar_prefix="pipelines/cams")

    mock_upsert.assert_awaited_once_with(entity)
    mock_record.assert_awaited_once_with(session, entity, source="pipeline")
    mock_upload.assert_awaited_once()
    assert result.scorpio is True
    assert result.timescale is True
    assert result.garage_key is not None
    assert result.garage_key.startswith("pipelines/cams/nestos-aq-001/")
