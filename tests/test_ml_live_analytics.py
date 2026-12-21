"""Tests for live ML analytics paths (EEA measurements, covariates, temporal pairing, fairness)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("pyarrow")

from broker.extensions import CountryCode, DataSource, PilotCase
from ml.downscaling.features import FEATURE_COLUMNS, attach_covariates, require_live_covariates
from ml.downscaling.reference import require_live_eea_measurements
from ml.fairness.facilities_export import apply_fairness_aliases, export_poi_vulnerability_geojson
from ml.fairness.geographic import lstm_geographic_breakdown, rf_geographic_breakdown
from ml.validation.pairing import pair_reference_to_predictions
from pipelines.nodes.extract_eea_measurements import EeaMeasurementReading
from pipelines.nodes.transform_eea_measurements import transform_eea_measurement
from sources.eea.service import parse_measurement_parquet
from sklearn.ensemble import RandomForestClassifier


def test_parse_measurement_parquet_filters_stations() -> None:
    frame = pd.DataFrame(
        [
            {
                "Samplingpoint": "SPO-GR_0101A",
                "Pollutant": "PM2.5",
                "Value": 12.5,
                "Start": "2026-01-01 06:00:00",
                "Unit": "ug/m3",
            },
            {
                "Samplingpoint": "SPO-OTHER",
                "Pollutant": "NO2",
                "Value": 30.0,
                "Start": "2026-01-01 06:00:00",
                "Unit": "ug/m3",
            },
        ],
    )
    rows = parse_measurement_parquet(
        frame,
        station_ids={"GR0101A"},
        station_coords={"GR0101A": (24.7, 41.1)},
    )
    assert len(rows) == 1
    assert rows[0].pollutant == "pm25"
    assert rows[0].station_id == "GR0101A"
    assert rows[0].value == 12.5


def test_transform_eea_measurement_entity_shape() -> None:
    reading = EeaMeasurementReading(
        local_id="eea-aq-gr0101a-20260101T060000Z",
        station_id="GR0101A",
        name="Kavala",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        coordinates=(24.7, 41.1),
        observed_at=datetime(2026, 1, 1, 6, tzinfo=UTC),
        pm25=15.0,
        no2=22.0,
    )
    entity = transform_eea_measurement(reading)
    assert entity["type"] == "AirQualityObserved"
    assert entity["dataSource"]["value"] == DataSource.EEA.value
    assert entity["pm25"]["value"] == 15.0
    assert entity["no2"]["value"] == 22.0


def test_require_live_eea_measurements_from_fixture_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    frame = pd.DataFrame(
        [
            {
                "observed_at": datetime(2026, 1, 1, 6, tzinfo=UTC),
                "pilot_case": "nestos",
                "longitude": 24.7,
                "latitude": 41.1,
                "municipality": "Nestos",
                "pm25": 14.0,
                "no2": 20.0,
                "pm10": 28.0,
                "o3": 48.0,
                "data_source": "EEA",
                "entity_id": "urn:ngsi-ld:AirQualityObserved:eea-aq-gr0101a-20260101T060000Z",
            },
            {
                "observed_at": datetime(2026, 1, 1, 6, tzinfo=UTC),
                "pilot_case": "nestos",
                "longitude": 24.7,
                "latitude": 41.1,
                "municipality": "Nestos",
                "pm25": 13.0,
                "no2": 19.0,
                "data_source": "CAMS",
                "entity_id": "urn:ngsi-ld:AirQualityObserved:nestos-aq-001",
            },
        ],
    )

    async def _fake_load(_config):
        return frame, []

    monkeypatch.setattr(
        "ml.downscaling.reference.load_air_quality_async",
        _fake_load,
    )
    result = require_live_eea_measurements(lookback_hours=24)
    assert not result.empty
    assert set(result["pollutant"]) == {"pm25", "no2", "pm10", "o3"}
    assert (result["data_source"] == "EEA").all()
    assert "cams_baseline" in result.columns


def test_attach_live_covariates_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    grid = pd.DataFrame(
        [
            {
                "cell_id": "c1",
                "pilot_case": "nestos",
                "municipality": "Nestos",
                "longitude": 24.7,
                "latitude": 41.1,
                "west": 24.695,
                "south": 41.095,
                "east": 24.705,
                "north": 41.105,
            },
        ],
    )

    def _fake_attach(frame: pd.DataFrame) -> pd.DataFrame:
        out = frame.copy()
        for col in FEATURE_COLUMNS:
            out[col] = 1.0
        return out

    monkeypatch.setattr(
        "ml.downscaling.live_covariates.attach_live_covariates",
        _fake_attach,
    )
    featured = attach_covariates(grid, use_synthetic=False)
    require_live_covariates(featured)
    assert list(FEATURE_COLUMNS) == [c for c in FEATURE_COLUMNS if c in featured.columns]


def test_temporal_pairing_multi_time_not_glued_to_one_snapshot() -> None:
    t0 = datetime(2026, 1, 1, 0, tzinfo=UTC)
    t1 = t0 + timedelta(hours=6)
    reference = pd.DataFrame(
        [
            {
                "station_id": "S1",
                "pollutant": "pm25",
                "value": 10.0,
                "longitude": 24.7,
                "latitude": 41.1,
                "pilot_case": "nestos",
                "observed_at": t0,
            },
            {
                "station_id": "S1",
                "pollutant": "pm25",
                "value": 20.0,
                "longitude": 24.7,
                "latitude": 41.1,
                "pilot_case": "nestos",
                "observed_at": t1,
            },
        ],
    )
    predictions = pd.DataFrame(
        [
            {
                "cell_id": "c1",
                "pollutant": "pm25",
                "value": 11.0,
                "longitude": 24.7,
                "latitude": 41.1,
                "pilot_case": "nestos",
                "cams_baseline": 9.0,
                "observed_at": t0,
            },
            {
                "cell_id": "c1",
                "pollutant": "pm25",
                "value": 21.0,
                "longitude": 24.7,
                "latitude": 41.1,
                "pilot_case": "nestos",
                "cams_baseline": 18.0,
                "observed_at": t1,
            },
        ],
    )
    pairs = pair_reference_to_predictions(reference, predictions, max_distance_km=5.0)
    assert len(pairs) == 2
    assert set(pd.to_datetime(pairs["observed_at"], utc=True)) == {pd.Timestamp(t0), pd.Timestamp(t1)}
    assert sorted(pairs["downscaled_value"].tolist()) == [11.0, 21.0]


def test_facility_export_aliases(tmp_path: Path) -> None:
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [24.7, 41.1]},
                "properties": {
                    "pilot_region": "nestos",
                    "facilityType": "school",
                    "has_active_alert": True,
                    "alert_level": "high",
                },
            },
        ],
    }
    aliased = apply_fairness_aliases(collection)
    props = aliased["features"][0]["properties"]
    assert props["pilot_case"] == "nestos"
    assert props["facility_type"] == "school"
    assert props["alert_active"] is True
    assert props["risk_level"] == "high"
    path = export_poi_vulnerability_geojson(tmp_path / "fac.geojson", collection=collection)
    assert path.is_file()


def test_lstm_geographic_breakdown_flags_error_ratio() -> None:
    report = {
        "by_pilot": {
            "nestos": {"n": 20, "rmse": 2.0, "mae": 1.0},
            "sandanski": {"n": 20, "rmse": 4.0, "mae": 2.0},
        },
    }
    section = lstm_geographic_breakdown(report, error_ratio_threshold=1.5)
    assert section["status"] == "ok"
    assert section["by_pilot"]["nestos"]["rmse"] == 2.0
    assert any("error ratio" in f.lower() for f in section["flags"])


def test_rf_predict_uses_training_column_order() -> None:
    frame = pd.DataFrame(
        {
            "pilot_case": ["nestos", "nestos", "sandanski", "sandanski"] * 10,
            "pm25": list(range(40)),
            "no2": list(range(40, 80)),
            "temperature": [18.0] * 40,
            "label_raw_pm25": list(range(40)),
            "label_raw_no2": list(range(40, 80)),
            "label_raw_eurostat_elderly_share": [0.2] * 40,
            "label_raw_eurostat_children_share": [0.15] * 40,
        },
    )
    # Intentionally pass columns in a specific order and keep an extra unused numeric col.
    feature_columns = ("temperature", "no2", "pm25")
    model = RandomForestClassifier(n_estimators=5, max_depth=3, random_state=0)
    model.fit(frame[list(feature_columns)].values, [0, 1, 0, 1] * 10)
    with patch.object(model, "predict", wraps=model.predict) as wrapped:
        result = rf_geographic_breakdown(model, frame, feature_columns=feature_columns)
        assert result["overall"]["n"] == 40
        # First predict call must use the exact column order.
        called = wrapped.call_args[0][0]
        assert called.shape[1] == 3
        assert list(called[0]) == list(frame.loc[0, list(feature_columns)].values)
