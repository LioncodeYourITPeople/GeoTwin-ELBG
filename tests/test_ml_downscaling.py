"""Tests for neighbourhood statistical downscaling."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("pyarrow")

from ml.downscaling.config import DownscaleConfig
from ml.downscaling.features import FEATURE_COLUMNS, attach_synthetic_covariates
from ml.downscaling.grid import build_neighbourhood_grid
from ml.downscaling.pipeline import run_downscaling_pipeline


def test_build_neighbourhood_grid_covers_pilots() -> None:
    grid = build_neighbourhood_grid(("nestos", "sandanski"), grid_deg=0.05)
    assert not grid.empty
    assert set(grid["pilot_case"]) == {"nestos", "sandanski"}
    assert grid["cell_id"].is_unique


def test_synthetic_covariates_attach_feature_columns() -> None:
    grid = build_neighbourhood_grid(("nestos",), grid_deg=0.05)
    featured = attach_synthetic_covariates(grid)
    for column in FEATURE_COLUMNS:
        assert column in featured.columns
        assert featured[column].notna().all()


def test_run_downscaling_pipeline_writes_artifacts(tmp_path: Path) -> None:
    result = run_downscaling_pipeline(
        DownscaleConfig(
            output_dir=tmp_path,
            grid_deg=0.05,
            random_seed=0,
            min_training_rows=10,
            use_synthetic_covariates=True,
        ),
    )
    assert result.n_cells > 0
    assert result.n_training_rows >= 10
    assert result.model_path.is_file()
    assert result.predictions_path.is_file()
    assert result.geojson_path.is_file()
    assert result.reference_path.is_file()
    assert "pm25" in result.metrics
    assert result.metrics["pm25"]["residual_rmse"] >= 0
