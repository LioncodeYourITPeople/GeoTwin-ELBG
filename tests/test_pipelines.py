from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from broker.context import ENTITY_TYPE_AIR_QUALITY, ENTITY_TYPE_WEATHER
from broker.extensions import CountryCode, DataSource, PilotCase
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract import (
    CamsReading,
    CamsWeatherReading,
    extract_cams_ingestion_rows,
    extract_cams_readings,
)
from pipelines.nodes.load import LoadResult, load_air_quality_entity, load_cams_entity
from pipelines.nodes.transform import (
    transform_cams_ingestion_row,
    transform_cams_reading,
    transform_cams_weather_reading,
)


def _sample_aq_reading() -> CamsReading:
    return CamsReading(
        local_id="nestos-aq-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        coordinates=(24.692, 41.129),
        pm25=18.4,
        pm10=28.0,
        no2=22.5,
        o3=48.0,
        so2=6.2,
        air_quality_index=42,
        observed_at=datetime.now(UTC),
    )


def _sample_weather_reading() -> CamsWeatherReading:
    return CamsWeatherReading(
        local_id="nestos-weather-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        coordinates=(24.692, 41.129),
        temperature=24.5,
        relative_humidity=58.0,
        wind_speed=2.4,
        observed_at=datetime.now(UTC),
    )


@pytest.fixture(autouse=True)
def _clear_pipeline_settings_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "")
    get_pipeline_settings.cache_clear()
    yield
    get_pipeline_settings.cache_clear()


def test_extract_cams_readings_requires_configuration() -> None:
    with pytest.raises(RuntimeError, match="CAMS ADS client is not configured"):
        list(extract_cams_readings())


@patch("pipelines.nodes.extract.fetch_pilot_observations", new_callable=AsyncMock)
@patch("pipelines.nodes.extract.fetch_pilot_meteorology", new_callable=AsyncMock)
def test_extract_cams_ingestion_rows_include_air_quality_and_weather(
    mock_met: AsyncMock,
    mock_obs: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sources.cams.models import CamsObservation
    from sources.health import clear_settings_cache

    monkeypatch.setenv("CAMS_API_KEY", "12345:test-token")
    get_pipeline_settings.cache_clear()
    clear_settings_cache()

    observed_at = datetime.now(UTC)
    mock_obs.return_value = [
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
            observed_at=observed_at,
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
            observed_at=observed_at,
        ),
    ]
    mock_met.return_value = [
        {
            "site_id": "nestos-aq-001",
            "municipality": "Nestos",
            "longitude": 24.692,
            "latitude": 41.129,
            "temperature": 24.5,
            "relative_humidity": 58.0,
            "wind_speed": 2.4,
            "observed_at": observed_at,
        },
        {
            "site_id": "sandanski-aq-001",
            "municipality": "Sandanski",
            "longitude": 23.271,
            "latitude": 41.567,
            "temperature": 26.0,
            "relative_humidity": 50.0,
            "wind_speed": 1.8,
            "observed_at": observed_at,
        },
    ]

    rows = list(extract_cams_ingestion_rows())
    assert len(rows) == 4
    assert [row.kind for row in rows] == [
        "air_quality",
        "air_quality",
        "weather",
        "weather",
    ]


def test_transform_cams_weather_reading_builds_weather_entity() -> None:
    reading = _sample_weather_reading()
    entity = transform_cams_weather_reading(reading)

    assert entity["type"] == ENTITY_TYPE_WEATHER
    assert entity["id"] == "urn:ngsi-ld:WeatherObserved:GeoTwin:local:nestos-weather-001"
    assert entity["temperature"]["value"] == 24.5
    assert entity["relativeHumidity"]["value"] == 58.0
    assert entity["windSpeed"]["value"] == 2.4
    assert entity["pilotCase"]["value"] == PilotCase.NESTOS.value


def test_transform_cams_weather_reading_converts_kelvin_to_celsius() -> None:
    reading = _sample_weather_reading()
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
    from pipelines.nodes.extract import CamsIngestionRow

    aq_entity = transform_cams_ingestion_row(
        CamsIngestionRow(kind="air_quality", payload=_sample_aq_reading()),
    )
    assert aq_entity["type"] == ENTITY_TYPE_AIR_QUALITY

    weather_entity = transform_cams_ingestion_row(
        CamsIngestionRow(kind="weather", payload=_sample_weather_reading()),
    )
    assert weather_entity["type"] == ENTITY_TYPE_WEATHER


def test_load_cams_entity_routes_weather_entities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_DRY_RUN", "true")
    get_pipeline_settings.cache_clear()

    weather_entity = transform_cams_weather_reading(_sample_weather_reading())
    result = load_cams_entity(weather_entity)
    assert result.entity_id == weather_entity["id"]
    assert result.timescale is False


@patch("pipelines.nodes.extract.fetch_pilot_observations", new_callable=AsyncMock)
def test_extract_cams_readings_uses_live_source_when_configured(
    mock_fetch: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sources.cams.models import CamsObservation
    from sources.health import clear_settings_cache

    monkeypatch.setenv("CAMS_API_KEY", "12345:test-token")
    get_pipeline_settings.cache_clear()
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
    reading = _sample_aq_reading()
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

    reading = _sample_aq_reading()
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

    reading = _sample_aq_reading()
    entity = transform_cams_reading(reading)
    result = load_air_quality_entity(entity)

    assert result == expected
    mock_run_pipeline_async.assert_called_once()


@patch("pipelines.nodes.load.upload_object", new_callable=AsyncMock)
@patch("pipelines.nodes.load._upsert_scorpio_best_effort", new_callable=AsyncMock)
@patch("pipelines.nodes.load.record_entity_observation", new_callable=AsyncMock)
@patch("pipelines.nodes.load.garage_is_configured", return_value=True)
async def test_load_entity_async_persists_timescale_first(
    _mock_garage_configured,
    mock_record,
    mock_upsert,
    mock_upload,
) -> None:
    from pipelines.nodes.load import _load_entity_async

    reading = _sample_aq_reading()
    entity = transform_cams_reading(reading)
    session = AsyncMock()
    mock_record.return_value = object()
    mock_upsert.return_value = True

    result = await _load_entity_async(entity, session, sidecar_prefix="pipelines/cams")

    mock_record.assert_awaited_once_with(session, entity, source="pipeline")
    mock_upsert.assert_awaited_once_with(entity)
    mock_upload.assert_awaited_once()
    assert result.scorpio is True
    assert result.timescale is True
    assert result.garage_key is not None
    assert result.garage_key.startswith("pipelines/cams/nestos-aq-001/")
