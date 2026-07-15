"""Tests for sensitivity covariate completeness."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from ml.data.config import DatasetBuildConfig, QualityGates
from ml.data.quality import QualityGateError, validate_covariate_completeness
from ml.sensitivity.covariates import (
    assess_frame_covariates,
    check_sensitivity_covariate_readiness,
    covariate_status_dict,
    filter_sensitivity_problem,
)
from ml.sensitivity.problem import default_sensitivity_problem


def _complete_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "pilot_case": ["nestos", "sandanski"],
            "osm_road_count": [120.0, 95.0],
            "osm_hwy_primary": [8.0, 6.0],
            "sat_ndvi_mean": [0.42, 0.38],
            "sat_no2_mean": [0.00012, 0.0001],
            "sat_aerosol_mean": [0.08, 0.07],
        },
    )


def test_assess_frame_covariates_all_ready() -> None:
    statuses = assess_frame_covariates(_complete_frame())
    assert len(statuses) == 3
    assert all(status.ready for status in statuses)


def test_assess_frame_covariates_detects_missing_satellite() -> None:
    frame = _complete_frame().drop(columns=["sat_ndvi_mean", "sat_no2_mean", "sat_aerosol_mean"])
    statuses = assess_frame_covariates(frame)
    by_id = {status.lever_id: status for status in statuses}
    assert by_id["traffic_reduction"].ready is True
    assert by_id["greening"].ready is False
    assert by_id["industrial_reduction"].ready is False


def test_validate_covariate_completeness_warns_by_default() -> None:
    frame = _complete_frame().drop(columns=["sat_ndvi_mean"])
    warnings = validate_covariate_completeness(frame, QualityGates())
    assert len(warnings) == 1
    assert "Greening" in warnings[0]


def test_validate_covariate_completeness_strict_raises() -> None:
    frame = _complete_frame().drop(columns=["osm_road_count", "osm_hwy_primary"])
    with pytest.raises(QualityGateError, match="Sensitivity covariates incomplete"):
        validate_covariate_completeness(frame, QualityGates.strict())


def test_filter_sensitivity_problem_excludes_missing_levers() -> None:
    frame = _complete_frame().drop(columns=["sat_ndvi_mean"])
    problem = default_sensitivity_problem()
    filtered, warnings = filter_sensitivity_problem(problem, frame)
    assert len(filtered.parameters) == 2
    assert all(
        param.intervention_type != "greening" for param in filtered.parameters
    )
    assert any("Excluded sensitivity parameters" in warning for warning in warnings)


def test_covariate_status_dict_serializes_levers() -> None:
    statuses = assess_frame_covariates(_complete_frame())
    payload = covariate_status_dict(statuses)
    assert payload["traffic_reduction"]["ready"] is True
    assert "osm_road_count" in payload["traffic_reduction"]["columns_present"]


def test_check_sensitivity_covariate_readiness_from_manifest(tmp_path: Path) -> None:
    output_dir = tmp_path / "training"
    output_dir.mkdir()
    manifest = {
        "covariate_status": covariate_status_dict(assess_frame_covariates(_complete_frame())),
    }
    (output_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    readiness = check_sensitivity_covariate_readiness(dataset_dir=output_dir)
    assert readiness.all_ready is True
    assert readiness.source == "manifest"


def test_check_sensitivity_covariate_readiness_from_train_parquet(tmp_path: Path) -> None:
    output_dir = tmp_path / "training"
    output_dir.mkdir()
    frame = _complete_frame()
    frame["observed_at"] = datetime(2025, 6, 1, tzinfo=UTC)
    frame.to_parquet(output_dir / "train.parquet", index=False)

    readiness = check_sensitivity_covariate_readiness(dataset_dir=output_dir)
    assert readiness.all_ready is True
    assert readiness.source == "train_parquet"


def test_export_manifest_includes_covariate_status(tmp_path: Path) -> None:
    from sklearn.preprocessing import StandardScaler

    from ml.data.clean import CleanReport
    from ml.data.config import default_date_range, DatasetBuildConfig
    from ml.data.export import export_dataset
    from ml.data.split import SplitFrames

    start, end = default_date_range()
    config = DatasetBuildConfig(start=start, end=end, output_dir=tmp_path / "dataset")
    frame = _complete_frame()
    feature_columns = tuple(
        column for column in frame.columns if column not in {"pilot_case"}
    )
    splits = SplitFrames(
        train=frame,
        val=frame.iloc[:0],
        test=frame.iloc[:0],
        feature_columns=feature_columns,
        scaler=StandardScaler(),
    )
    manifest_path = export_dataset(
        splits,
        config,
        warnings=[],
        clean_report=CleanReport(),
        source_row_counts={"air_quality": len(frame)},
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "covariate_status" in manifest
    assert manifest["covariate_status"]["traffic_reduction"]["ready"] is True
