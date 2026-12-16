"""Tests for production ML inference."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

pytest.importorskip("torch")
import torch

from ml.forest.risk import RiskThresholds
from ml.inference.alerts import collect_threshold_breaches
from ml.inference.config import InferenceConfig
from ml.inference.features import (
    align_inference_columns,
    build_inference_windows,
    scale_features,
)
from ml.inference.lstm import ForecastPoint, run_lstm_forecast
from ml.inference.orchestrator import run_inference_pipeline
from ml.inference.publish import forecast_entity, publish_forecasts, risk_entity
from ml.inference.risk import RiskScorePoint, run_risk_scoring
from ml.prediction.config import DatasetPaths, LstmConfig
from ml.prediction.export import export_model_bundle
from ml.prediction.sequences import build_sequences
from ml.prediction.train import train_lstm
from tests.test_ml_prediction import _synthetic_frame, _write_synthetic_dataset


def _featured_frame(*, n_rows: int = 120) -> pd.DataFrame:
    return _synthetic_frame(n_rows=n_rows)


def test_align_inference_columns_fills_missing_with_training_medians() -> None:
    frame = pd.DataFrame(
        {
            "pilot_case": ["nestos"],
            "feat_a": [1.0],
            "feat_b": [2.0],
        },
    )
    fill_values = pd.Series({"eurostat_1": 800.0, "eurostat_children_share": 0.18})
    aligned, warnings = align_inference_columns(
        frame,
        ("feat_a", "feat_b", "eurostat_1", "eurostat_children_share"),
        fill_values=fill_values,
    )
    assert aligned["eurostat_1"].iloc[0] == 800.0
    assert aligned["eurostat_children_share"].iloc[0] == 0.18
    assert len(warnings) == 2


def test_scale_features_coerces_integer_columns() -> None:
    frame = pd.DataFrame(
        {
            "feat_a": [1.0, 2.0, 3.0],
            "month": pd.Series([6, 7, 8], dtype=np.int32),
        },
    )
    scaler = StandardScaler()
    scaler.fit(frame[["feat_a", "month"]].astype(float))
    scaled = scale_features(frame, ("feat_a", "month"), scaler)
    assert scaled["month"].dtype == np.float64
    assert not np.isnan(scaled["month"]).any()


def test_build_inference_windows_latest_only() -> None:
    frame = _featured_frame(n_rows=80)
    config = LstmConfig(lookback_steps=12, forecast_steps=8, min_train_windows=1)
    windows = build_inference_windows(
        frame,
        feature_columns=("feat_a", "feat_b", "hour_sin", "hour_cos"),
        config=config,
    )
    assert windows.n_samples == 1
    assert windows.pilot_cases == ("nestos",)
    assert windows.features.shape == (1, 12, 4)


def test_build_inference_windows_single_per_pilot() -> None:
    frame = _featured_frame(n_rows=80)
    feature_columns = ("feat_a", "feat_b", "hour_sin", "hour_cos")
    config = LstmConfig(lookback_steps=12, forecast_steps=8, min_train_windows=1)
    all_windows = build_sequences(
        frame,
        feature_columns=feature_columns,
        target_columns=("pm25", "no2", "pm10", "o3"),
        config=config,
    )
    latest = build_inference_windows(frame, feature_columns=feature_columns, config=config)
    assert latest.n_samples == 1
    assert all_windows.n_samples > 1
    assert latest.features.shape[1] == config.lookback_steps


def test_forecast_entity_shape() -> None:
    point = ForecastPoint(
        pilot_case="nestos",
        horizon_hours=48,
        pm25=42.0,
        no2=30.0,
        pm10=None,
        o3=None,
        origin_at=datetime(2025, 6, 1, tzinfo=UTC),
        forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
        longitude=24.692,
        latitude=41.129,
        municipality="Nestos",
        country_code="GR",
    )
    entity = forecast_entity(point)
    assert entity["id"].endswith("forecast-nestos-48h")
    assert entity["isForecast"]["value"] is True
    assert entity["forecastHorizonHours"]["value"] == 48
    assert entity["pm25"]["value"] == 42.0


def test_risk_entity_includes_extensions() -> None:
    point = RiskScorePoint(
        pilot_case="nestos",
        predicted_risk_level="high",
        vulnerability_score=0.85,
        pm25=40.0,
        no2=55.0,
        pm10=None,
        o3=None,
        observed_at=datetime(2025, 6, 1, tzinfo=UTC),
        longitude=24.692,
        latitude=41.129,
        municipality="Nestos",
        country_code="GR",
    )
    entity = risk_entity(point)
    assert entity["vulnerabilityScore"]["value"] == 0.85
    assert entity["predictedRiskLevel"]["value"] == "high"


def test_publish_forecasts_skips_unknown_pilot_without_nestos_fallback() -> None:
    from ml.inference.lstm import LstmForecastResult

    forecast = LstmForecastResult(
        model_dir=Path("."),
        model_version="1",
        forecasts=[
            ForecastPoint(
                pilot_case="unknown-city",
                horizon_hours=48,
                pm25=42.0,
                no2=30.0,
                pm10=None,
                o3=None,
                origin_at=datetime(2025, 6, 1, tzinfo=UTC),
                forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
                longitude=24.692,
                latitude=41.129,
                municipality="Unknown",
                country_code="GR",
            ),
        ],
    )
    result = publish_forecasts(forecast)
    assert result.entities_published == 0
    assert result.entity_ids == []
    assert any("unknown pilot_case" in err for err in result.errors)
    assert not any("nestos" in err.lower() for err in result.errors)


def test_forecast_entity_rejects_unknown_pilot() -> None:
    point = ForecastPoint(
        pilot_case="not-a-pilot",
        horizon_hours=48,
        pm25=42.0,
        no2=30.0,
        pm10=None,
        o3=None,
        origin_at=datetime(2025, 6, 1, tzinfo=UTC),
        forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
        longitude=24.692,
        latitude=41.129,
        municipality="Unknown",
        country_code="GR",
    )
    with pytest.raises(ValueError, match="unknown pilot_case"):
        forecast_entity(point)


def test_alert_entity_rejects_unknown_pilot() -> None:
    from ml.inference.alerts import ThresholdBreach, alert_entity

    breach = ThresholdBreach(
        pilot_case="not-a-pilot",
        pollutant="pm25",
        value=48.0,
        threshold=35.0,
        risk_level="high",
        source="lstm-forecast",
        municipality="Unknown",
        country_code="GR",
        longitude=24.692,
        latitude=41.129,
        observed_at=datetime(2025, 6, 1, tzinfo=UTC),
    )
    with pytest.raises(ValueError, match="unknown pilot_case"):
        alert_entity(breach)


def test_check_risk_thresholds_skips_unknown_pilot_without_nestos_fallback() -> None:
    from ml.inference.alerts import ThresholdBreach, check_risk_thresholds
    from ml.inference.lstm import LstmForecastResult

    forecast = LstmForecastResult(
        model_dir=Path("."),
        model_version="1",
        forecasts=[
            ForecastPoint(
                pilot_case="unknown-city",
                horizon_hours=48,
                pm25=80.0,
                no2=30.0,
                pm10=None,
                o3=None,
                origin_at=datetime(2025, 6, 1, tzinfo=UTC),
                forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
                longitude=24.692,
                latitude=41.129,
                municipality="Unknown",
                country_code="GR",
            ),
        ],
    )
    with patch(
        "ml.inference.alerts.collect_threshold_breaches",
        return_value=[
            ThresholdBreach(
                pilot_case="unknown-city",
                pollutant="pm25",
                value=80.0,
                threshold=35.0,
                risk_level="high",
                source="lstm-forecast",
                municipality="Unknown",
                country_code="GR",
                longitude=24.692,
                latitude=41.129,
                observed_at=datetime(2025, 6, 3, tzinfo=UTC),
            ),
        ],
    ), patch("ml.inference.alerts._recent_alert_entity_ids", return_value=False):
        result = check_risk_thresholds(forecasts=forecast)

    assert result.alerts_published == 0
    assert any("unknown pilot_case" in err for err in result.errors)
    assert not any("nestos" in err.lower() for err in result.errors)


def test_collect_threshold_breaches_from_forecast() -> None:
    from ml.inference.lstm import LstmForecastResult

    forecast = LstmForecastResult(
        model_dir=Path("."),
        model_version="1",
        forecasts=[
            ForecastPoint(
                pilot_case="nestos",
                horizon_hours=48,
                pm25=40.0,
                no2=20.0,
                pm10=None,
                o3=None,
                origin_at=datetime(2025, 6, 1, tzinfo=UTC),
                forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
                longitude=24.692,
                latitude=41.129,
                municipality="Nestos",
                country_code="GR",
            ),
        ],
    )
    breaches = collect_threshold_breaches(
        forecasts=forecast,
        thresholds=RiskThresholds(),
    )
    assert len(breaches) == 1
    assert breaches[0].pollutant == "pm25"


def test_run_lstm_forecast_roundtrip(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        hidden_units=16,
        batch_size=8,
        max_epochs=2,
        patience=2,
        min_train_windows=1,
    )
    model_dir = tmp_path / "lstm"
    train_lstm(paths, config, output_dir=model_dir)
    export_model_bundle(paths, model_dir, output_dir=model_dir)

    # Train parquet is already scaled; inverse to simulate live unscaled features.
    scaled_frame = pd.read_parquet(paths.train_path)
    manifest = json.loads(paths.manifest_path.read_text(encoding="utf-8"))
    feature_columns = tuple(manifest["feature_columns"])
    scaler = joblib.load(paths.scaler_path)
    unscaled = scaled_frame.copy()
    unscaled.loc[:, list(feature_columns)] = scaler.inverse_transform(
        scaled_frame[list(feature_columns)].astype(float),
    )

    result = run_lstm_forecast(
        unscaled,
        model_dir=model_dir,
        dataset_dir=paths.dataset_dir,
        forecast_horizons_hours=(48,),
    )
    assert result.forecasts
    assert result.forecasts[0].pm25 > 0


def test_run_risk_scoring_with_trained_model(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    scaled_frame = pd.read_parquet(paths.train_path)
    feature_columns = tuple(
        json.loads((paths.dataset_dir / "dataset_manifest.json").read_text())["feature_columns"],
    )
    from ml.forest.risk import classifier_feature_columns

    clf_features = classifier_feature_columns(feature_columns)
    labels = np.random.randint(0, 3, len(scaled_frame))
    model = RandomForestClassifier(n_estimators=10, random_state=42)
    model.fit(scaled_frame[list(clf_features)], labels)

    model_dir = tmp_path / "rf"
    model_dir.mkdir()
    joblib.dump(model, model_dir / "model.joblib")

    scaler = joblib.load(paths.scaler_path)
    unscaled = scaled_frame.copy()
    unscaled.loc[:, list(feature_columns)] = scaler.inverse_transform(
        scaled_frame[list(feature_columns)].astype(float),
    )

    result = run_risk_scoring(
        unscaled,
        model_dir=model_dir,
        dataset_dir=paths.dataset_dir,
    )
    assert len(result.scores) == 1
    assert result.scores[0].pilot_case == "nestos"


def test_run_risk_scoring_scales_unscaled_live_frame(tmp_path: Path) -> None:
    """RF inference must apply the training scaler; caller passes unscaled features."""
    from ml.forest.risk import classifier_feature_columns
    from ml.forest.score import score_risk_zones
    from ml.inference.features import latest_rows_per_pilot

    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    scaled_frame = pd.read_parquet(paths.train_path)
    feature_columns = tuple(
        json.loads((paths.dataset_dir / "dataset_manifest.json").read_text())["feature_columns"],
    )
    clf_features = classifier_feature_columns(feature_columns)
    labels = np.random.default_rng(0).integers(0, 3, len(scaled_frame))
    model = RandomForestClassifier(n_estimators=20, random_state=0)
    model.fit(scaled_frame[list(clf_features)], labels)

    model_dir = tmp_path / "rf"
    model_dir.mkdir()
    joblib.dump(model, model_dir / "model.joblib")

    scaler = joblib.load(paths.scaler_path)
    unscaled = scaled_frame.copy()
    unscaled.loc[:, list(feature_columns)] = scaler.inverse_transform(
        scaled_frame[list(feature_columns)].astype(float),
    )
    # Distinctive physical pollutant for display parity.
    unscaled.loc[:, "pm25"] = 37.5

    expected = score_risk_zones(
        model,
        latest_rows_per_pilot(scaled_frame),
        clf_features,
    )
    result = run_risk_scoring(
        unscaled,
        model_dir=model_dir,
        dataset_dir=paths.dataset_dir,
    )
    assert len(result.scores) == 1
    assert result.scores[0].predicted_risk_level == str(
        expected["predicted_risk_level"].iloc[0],
    )
    assert result.scores[0].pm25 == pytest.approx(37.5)


@patch("ml.inference.orchestrator.build_inference_frame")
@patch("ml.inference.orchestrator.run_lstm_forecast")
@patch("ml.inference.orchestrator.run_risk_scoring")
@patch("ml.inference.orchestrator.publish_forecasts")
@patch("ml.inference.orchestrator.publish_risk_scores")
@patch("ml.inference.orchestrator.check_risk_thresholds")
@patch("ml.inference.orchestrator.persist_run")
def test_run_inference_pipeline_orchestrates_steps(
    mock_persist,
    mock_alerts,
    mock_publish_risk,
    mock_publish_forecast,
    mock_rf,
    mock_lstm,
    mock_features,
) -> None:
    from ml.inference.alerts import AlertResult
    from ml.inference.lstm import LstmForecastResult
    from ml.inference.publish import PublishResult
    from ml.inference.risk import RiskScoreResult

    mock_features.return_value = _featured_frame()
    mock_lstm.return_value = LstmForecastResult(
        model_dir=Path("."),
        model_version="v1",
        forecasts=[],
    )
    mock_rf.return_value = RiskScoreResult(model_dir=Path("."), scores=[])
    mock_publish_forecast.return_value = PublishResult()
    mock_publish_risk.return_value = PublishResult()
    mock_alerts.return_value = AlertResult()

    with (
        patch("ml.inference.orchestrator._model_available", return_value=True),
        patch("ml.inference.orchestrator.start_run") as mock_start_run,
    ):
        mock_start_run.return_value.__enter__.return_value.log_param = lambda *a, **k: None
        mock_start_run.return_value.__enter__.return_value.log_metrics = lambda *a, **k: None
        result = run_inference_pipeline(
            InferenceConfig(mode="full", publish=True),
        )

    mock_lstm.assert_called_once()
    mock_rf.assert_called_once()
    mock_publish_forecast.assert_called_once()
    mock_publish_risk.assert_called_once()
    mock_alerts.assert_called_once()
    mock_persist.assert_called_once()
    assert result.run.status in {"success", "partial", "failed"}
