"""Tests for LabGeo / EEA validation reporting."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("pyarrow")

from ml.downscaling.config import DownscaleConfig
from ml.downscaling.pipeline import run_downscaling_pipeline
from ml.validation.config import ValidationConfig
from ml.validation.pairing import pair_reference_to_predictions
from ml.validation.pipeline import run_eea_validation


def _synthetic_downscale_config(output_dir: Path) -> DownscaleConfig:
    return DownscaleConfig(
        output_dir=output_dir,
        grid_deg=0.05,
        min_training_rows=10,
        use_synthetic_covariates=True,
    )


def test_pair_reference_to_predictions_finds_nearest_cell(tmp_path: Path) -> None:
    down = run_downscaling_pipeline(_synthetic_downscale_config(tmp_path / "down"))
    import pandas as pd

    reference = pd.read_parquet(down.reference_path)
    predictions = pd.read_parquet(down.predictions_path)
    pairs = pair_reference_to_predictions(reference, predictions, max_distance_km=20.0)
    assert not pairs.empty
    assert (pairs["distance_km"] <= 20.0).all()
    assert {"reference_value", "downscaled_value", "cams_baseline"}.issubset(pairs.columns)
    # Multi-time apply should produce pairs across more than one observed_at when refs are a series.
    if "observed_at" in pairs.columns and pairs["observed_at"].notna().any():
        assert pairs["observed_at"].nunique() >= 2


def test_run_eea_validation_writes_report(tmp_path: Path) -> None:
    down_dir = tmp_path / "down"
    out_dir = tmp_path / "reports"
    # Offline CI uses synthetic covariates; live downscaling requires real DEM/OSM/EO.
    run_downscaling_pipeline(_synthetic_downscale_config(down_dir))
    result = run_eea_validation(
        ValidationConfig(downscaling_dir=down_dir, output_dir=out_dir),
        rebuild_downscaling=False,
    )
    assert result.report.n_pairs > 0
    assert result.report.report_path.is_file()
    metrics = result.report.report["metrics"]["overall"]["downscaled"]
    assert metrics["n"] == result.report.n_pairs
    assert metrics["rmse"] is not None
    # Residual model should beat or match raw CAMS on synthetic structured residuals.
    down_rmse = metrics["rmse"]
    cams_rmse = result.report.report["metrics"]["overall"]["cams_baseline"]["rmse"]
    assert down_rmse <= cams_rmse + 1e-6
