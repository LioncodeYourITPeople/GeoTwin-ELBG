"""Integration-style tests for the ML dataset builder."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

import pandas as pd
import pytest

from ml.data.builder import DatasetBuildError, build_training_dataset
from ml.data.config import DatasetBuildConfig, QualityGates
from ml.data.load_sources import SourceFrames
from ml.data.quality import QualityGateError, validate_quality
from ml.data.split import split_and_scale
from tests.test_ml_dataset import _build_config, _pollution_frame

pytest.importorskip("geopandas")
pytest.importorskip("sklearn")


def _source_frames(
    pollution: pd.DataFrame,
    *,
    weather: pd.DataFrame | None = None,
) -> SourceFrames:
    if weather is None:
        weather = pollution[["observed_at", "pilot_case"]].copy()
        weather["temperature"] = 20.0
        weather["relative_humidity"] = 55.0
        weather["wind_speed"] = 3.0

    satellite = pd.DataFrame(
        [
            {
                "observed_at": datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                "pilot_case": "nestos",
                "sat_ndvi_mean": 0.42,
                "sat_ndvi_std": 0.05,
            },
        ],
    )
    osm = pd.DataFrame([{"pilot_case": "nestos", "osm_road_count": 10.0}])
    eurostat = pd.DataFrame([{"pilot_case": "sandanski", "eurostat_0": 500.0}])
    return SourceFrames(
        pollution=pollution,
        weather=weather,
        satellite=satellite,
        osm=osm,
        eurostat=eurostat,
        warnings=(),
        source_row_counts={
            "air_quality": len(pollution),
            "meteorology": len(weather),
            "satellite": len(satellite),
            "osm": len(osm),
            "eurostat": len(eurostat),
        },
    )


@contextmanager
def _mock_load_all_sources(sources: SourceFrames):
    async def _load(_config: DatasetBuildConfig) -> SourceFrames:
        return sources

    with patch("ml.data.builder.load_all_sources", _load):
        yield


def test_build_training_dataset_end_to_end(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    sources = _source_frames(_pollution_frame())

    with _mock_load_all_sources(sources):
        result = build_training_dataset(config)

    assert result.train_rows > 0
    assert (config.output_dir / "train.parquet").exists()
    assert (config.output_dir / "dataset_manifest.json").exists()


def test_strict_quality_gate_rejects_small_dataset(tmp_path: Path) -> None:
    config = DatasetBuildConfig(
        start=datetime(2025, 6, 1, tzinfo=UTC),
        end=datetime(2025, 6, 2, tzinfo=UTC),
        output_dir=tmp_path / "out",
        pilot_cases=("nestos",),
        freq="6h",
        min_history_steps=1,
        quality_gates=QualityGates.strict(),
    )
    pollution = _pollution_frame()
    pollution = pollution[pollution["pilot_case"] == "nestos"].reset_index(drop=True)
    sources = _source_frames(pollution)

    with _mock_load_all_sources(sources):
        with pytest.raises(DatasetBuildError, match="Training split"):
            build_training_dataset(config)


def test_validate_quality_weather_coverage_warning(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 20.0
    frame["relative_humidity"] = 50.0
    frame["wind_speed"] = 3.0
    frame.loc[frame.index[:6], ["temperature", "relative_humidity", "wind_speed"]] = float(
        "nan",
    )
    from ml.data.features import engineer_features

    featured = engineer_features(frame, config)
    splits = split_and_scale(featured, config)
    warnings = validate_quality(featured, splits, config)
    assert any("Weather coverage" in warning for warning in warnings)


def test_validate_quality_raises_without_weather_when_required(tmp_path: Path) -> None:
    config = DatasetBuildConfig(
        start=datetime(2025, 6, 1, tzinfo=UTC),
        end=datetime(2025, 6, 3, tzinfo=UTC),
        output_dir=tmp_path / "out",
        quality_gates=QualityGates(
            min_train_rows=1,
            require_weather_columns=True,
            min_weather_coverage=0.5,
        ),
    )
    frame = _pollution_frame()
    from ml.data.features import engineer_features

    featured = engineer_features(frame, config)
    splits = split_and_scale(featured, config)
    with pytest.raises(QualityGateError, match="Weather columns required"):
        validate_quality(featured, splits, config)


@pytest.mark.skipif(
    os.getenv("GEOTWIN_INTEGRATION") != "1",
    reason="Set GEOTWIN_INTEGRATION=1 to run live dataset build",
)
def test_build_training_dataset_live(tmp_path: Path) -> None:
    start = datetime.now(UTC) - timedelta(days=30)
    end = datetime.now(UTC)
    config = DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=tmp_path / "live",
        min_history_steps=1,
        quality_gates=QualityGates(min_train_rows=1),
    )
    try:
        result = build_training_dataset(config)
    except DatasetBuildError as exc:
        pytest.skip(f"No production data available: {exc}")

    assert result.train_rows >= 1
