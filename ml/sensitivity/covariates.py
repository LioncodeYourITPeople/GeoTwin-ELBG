"""Policy-lever covariate completeness for sensitivity analysis."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from ml.sensitivity.problem import SensitivityProblem

OSM_PIPELINE = "make pipelines.osm"
SENTINEL_PIPELINE = "make pipelines.sentinel-openeo"
BUILD_DATASET = "make ml.build-dataset"


@dataclass(frozen=True, slots=True)
class LeverCovariateStatus:
    """Readiness of one policy lever's perturbation covariates."""

    lever_id: str
    label: str
    ready: bool
    columns_present: tuple[str, ...]
    columns_missing: tuple[str, ...]
    remediation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SensitivityCovariateReadiness:
    """Aggregate covariate readiness for sensitivity studies."""

    levers: tuple[LeverCovariateStatus, ...]
    all_ready: bool
    message: str | None
    dataset_dir: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "levers": [lever.to_dict() for lever in self.levers],
            "all_ready": self.all_ready,
            "message": self.message,
            "dataset_dir": self.dataset_dir,
            "source": self.source,
        }


_LEVER_SPECS: tuple[dict[str, Any], ...] = (
    {
        "lever_id": "traffic_reduction",
        "label": "Traffic reduction",
        "match": lambda col: col == "osm_road_count" or col.startswith("osm_hwy_"),
        "required_any": ("osm_road_count",),
        "remediation": f"Run `{OSM_PIPELINE}`, then `{BUILD_DATASET}`.",
    },
    {
        "lever_id": "greening",
        "label": "Greening / tree planting",
        "match": lambda col: col in {"sat_ndvi_mean", "sat_ndvi_std"},
        "required_any": ("sat_ndvi_mean",),
        "remediation": f"Run `{SENTINEL_PIPELINE}` (NDVI composites), then `{BUILD_DATASET}`.",
    },
    {
        "lever_id": "industrial_reduction",
        "label": "Industrial activity reduction",
        "match": lambda col: col in {"sat_no2_mean", "sat_aerosol_mean"},
        "required_any": ("sat_no2_mean", "sat_aerosol_mean"),
        "remediation": (
            f"Run `{SENTINEL_PIPELINE}` (NO₂ and aerosol composites), then `{BUILD_DATASET}`."
        ),
    },
)


def _column_has_values(frame: pd.DataFrame, column: str) -> bool:
    if column not in frame.columns:
        return False
    series = pd.to_numeric(frame[column], errors="coerce")
    return bool(series.notna().any())


def _matching_columns(columns: Iterable[str], match) -> list[str]:
    return [column for column in columns if match(column)]


def assess_lever_covariates(columns: Iterable[str]) -> list[LeverCovariateStatus]:
    """Assess lever readiness from column names only."""
    column_list = list(columns)
    statuses: list[LeverCovariateStatus] = []
    for spec in _LEVER_SPECS:
        present = _matching_columns(column_list, spec["match"])
        required_any = spec["required_any"]
        ready = any(column in present for column in required_any)
        missing = tuple(
            column for column in required_any if column not in present
        )
        statuses.append(
            LeverCovariateStatus(
                lever_id=spec["lever_id"],
                label=spec["label"],
                ready=ready,
                columns_present=tuple(present),
                columns_missing=missing,
                remediation=spec["remediation"],
            ),
        )
    return statuses


def assess_frame_covariates(frame: pd.DataFrame) -> list[LeverCovariateStatus]:
    """Assess lever readiness from a feature frame with value checks."""
    if frame.empty:
        return assess_lever_covariates(())

    statuses: list[LeverCovariateStatus] = []
    for spec in _LEVER_SPECS:
        present = [
            column
            for column in _matching_columns(frame.columns, spec["match"])
            if _column_has_values(frame, column)
        ]
        required_any = spec["required_any"]
        ready = any(column in present for column in required_any)
        missing = tuple(
            column
            for column in required_any
            if column not in present or not _column_has_values(frame, column)
        )
        statuses.append(
            LeverCovariateStatus(
                lever_id=spec["lever_id"],
                label=spec["label"],
                ready=ready,
                columns_present=tuple(present),
                columns_missing=missing,
                remediation=spec["remediation"],
            ),
        )
    return statuses


def covariate_status_dict(statuses: Iterable[LeverCovariateStatus]) -> dict[str, Any]:
    """Serialize lever statuses for dataset manifests."""
    return {
        status.lever_id: {
            "ready": status.ready,
            "label": status.label,
            "columns_present": list(status.columns_present),
            "columns_missing": list(status.columns_missing),
            "remediation": status.remediation,
        }
        for status in statuses
    }


def covariate_warnings(statuses: Iterable[LeverCovariateStatus]) -> list[str]:
    """Human-readable warnings for missing sensitivity covariates."""
    missing = [status for status in statuses if not status.ready]
    if not missing:
        return []
    parts = [
        f"{status.label} ({', '.join(status.columns_missing) or 'no columns'})"
        for status in missing
    ]
    return [
        "Sensitivity covariates missing for: "
        + "; ".join(parts)
        + f". Re-run OSM / Sentinel pipelines and `{BUILD_DATASET}`."
    ]


def filter_sensitivity_problem(
    problem: SensitivityProblem,
    frame: pd.DataFrame,
) -> tuple[SensitivityProblem, list[str]]:
    """Drop policy parameters whose covariates are absent from the frame."""
    statuses = assess_frame_covariates(frame)
    ready_levers = {status.lever_id for status in statuses if status.ready}
    kept = tuple(
        param for param in problem.parameters if param.intervention_type in ready_levers
    )
    warnings: list[str] = []
    warnings.extend(covariate_warnings(statuses))

    excluded = [
        param.name
        for param in problem.parameters
        if param.intervention_type not in ready_levers
    ]
    if excluded and kept:
        warnings.append(
            "Excluded sensitivity parameters with missing covariates: "
            + ", ".join(excluded),
        )
    if problem.parameters and not kept:
        warnings.append(
            "No policy levers have required covariates in the scenario frame.",
        )

    if kept == problem.parameters:
        return problem, warnings

    return (
        SensitivityProblem(
            parameters=kept,
            output_metric=problem.output_metric,
            reference_value=problem.reference_value,
        ),
        warnings,
    )


def _load_manifest_covariate_status(dataset_dir: Path) -> dict[str, Any] | None:
    manifest_path = dataset_dir / "dataset_manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    status = manifest.get("covariate_status")
    return status if isinstance(status, dict) else None


def _statuses_from_manifest(status: dict[str, Any]) -> list[LeverCovariateStatus]:
    statuses: list[LeverCovariateStatus] = []
    for spec in _LEVER_SPECS:
        lever_id = spec["lever_id"]
        entry = status.get(lever_id, {})
        if not isinstance(entry, dict):
            entry = {}
        statuses.append(
            LeverCovariateStatus(
                lever_id=lever_id,
                label=str(entry.get("label", spec["label"])),
                ready=bool(entry.get("ready", False)),
                columns_present=tuple(entry.get("columns_present", ())),
                columns_missing=tuple(entry.get("columns_missing", spec["required_any"])),
                remediation=str(entry.get("remediation", spec["remediation"])),
            ),
        )
    return statuses


def _statuses_from_train_parquet(dataset_dir: Path) -> list[LeverCovariateStatus]:
    train_path = dataset_dir / "train.parquet"
    if not train_path.is_file():
        return assess_lever_covariates(())
    try:
        frame = pd.read_parquet(train_path)
    except Exception:
        return assess_lever_covariates(())
    return assess_frame_covariates(frame)


def check_sensitivity_covariate_readiness(
    *,
    dataset_dir: Path | None = None,
) -> SensitivityCovariateReadiness:
    """Check whether default sensitivity policy levers can be evaluated."""
    from geotwin_paths import training_dataset_dir

    ds_path = dataset_dir or training_dataset_dir()
    manifest_status = _load_manifest_covariate_status(ds_path)
    if manifest_status:
        statuses = _statuses_from_manifest(manifest_status)
        source = "manifest"
    else:
        statuses = _statuses_from_train_parquet(ds_path)
        source = "train_parquet"

    all_ready = all(status.ready for status in statuses)
    message: str | None = None
    if not all_ready:
        missing_labels = [status.label for status in statuses if not status.ready]
        message = (
            "Sensitivity covariates incomplete for: "
            + ", ".join(missing_labels)
            + ". "
            + statuses[0].remediation
            if statuses
            else f"Run `{BUILD_DATASET}` after ingesting OSM and Sentinel layers."
        )

    return SensitivityCovariateReadiness(
        levers=tuple(statuses),
        all_ready=all_ready,
        message=message,
        dataset_dir=str(ds_path),
        source=source,
    )


__all__ = [
    "LeverCovariateStatus",
    "SensitivityCovariateReadiness",
    "assess_frame_covariates",
    "assess_lever_covariates",
    "check_sensitivity_covariate_readiness",
    "covariate_status_dict",
    "covariate_warnings",
    "filter_sensitivity_problem",
]
