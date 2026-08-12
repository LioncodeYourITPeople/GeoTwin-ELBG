"""Build LabGeo validation reports (downscaled / CAMS vs EEA reference)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.ops.lineage import git_commit
from ml.prediction.metrics import mae, rmse
from ml.validation.config import ValidationConfig
from ml.validation.pairing import pair_reference_to_predictions


@dataclass
class ValidationReportResult:
    report_path: Path
    pairs_path: Path
    report: dict[str, Any]
    n_pairs: int


def _metric_block(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float | int | None]:
    if len(y_true) == 0:
        return {"n": 0, "rmse": None, "mae": None, "bias": None}
    return {
        "n": int(len(y_true)),
        "rmse": rmse(y_true, y_pred),
        "mae": mae(y_true, y_pred),
        "bias": float(np.mean(y_pred - y_true)),
    }


def summarize_pairs(pairs: pd.DataFrame, *, pollutants: tuple[str, ...]) -> dict[str, Any]:
    report: dict[str, Any] = {
        "overall": {},
        "by_pollutant": {},
        "by_pilot": {},
        "improvement_vs_cams": {},
    }
    if pairs.empty:
        report["overall"] = {"n": 0, "note": "No station–cell pairs within distance threshold"}
        return report

    y_true = pairs["reference_value"].to_numpy(dtype=np.float64)
    y_down = pairs["downscaled_value"].to_numpy(dtype=np.float64)
    y_cams = pairs["cams_baseline"].to_numpy(dtype=np.float64)
    report["overall"] = {
        "downscaled": _metric_block(y_true, y_down),
        "cams_baseline": _metric_block(y_true, y_cams),
    }

    for pollutant in pollutants:
        subset = pairs[pairs["pollutant"] == pollutant]
        if subset.empty:
            continue
        report["by_pollutant"][pollutant] = {
            "downscaled": _metric_block(
                subset["reference_value"].to_numpy(dtype=np.float64),
                subset["downscaled_value"].to_numpy(dtype=np.float64),
            ),
            "cams_baseline": _metric_block(
                subset["reference_value"].to_numpy(dtype=np.float64),
                subset["cams_baseline"].to_numpy(dtype=np.float64),
            ),
        }

    for pilot in sorted(pairs["pilot_case"].unique()):
        subset = pairs[pairs["pilot_case"] == pilot]
        report["by_pilot"][str(pilot)] = {
            "downscaled": _metric_block(
                subset["reference_value"].to_numpy(dtype=np.float64),
                subset["downscaled_value"].to_numpy(dtype=np.float64),
            ),
            "cams_baseline": _metric_block(
                subset["reference_value"].to_numpy(dtype=np.float64),
                subset["cams_baseline"].to_numpy(dtype=np.float64),
            ),
        }

    down_rmse = report["overall"]["downscaled"]["rmse"]
    cams_rmse = report["overall"]["cams_baseline"]["rmse"]
    if down_rmse is not None and cams_rmse is not None and cams_rmse > 0:
        report["improvement_vs_cams"] = {
            "rmse_reduction": float(cams_rmse - down_rmse),
            "rmse_reduction_pct": float((cams_rmse - down_rmse) / cams_rmse * 100.0),
        }
    return report


def write_validation_report(
    pairs: pd.DataFrame,
    *,
    config: ValidationConfig,
    extra_meta: dict[str, Any] | None = None,
) -> ValidationReportResult:
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    pairs_path = output_dir / f"eea_pairs_{stamp}.parquet"
    report_path = output_dir / f"eea_validation_{stamp}.json"
    latest_path = output_dir / "eea_validation_latest.json"

    summary = summarize_pairs(pairs, pollutants=config.pollutants)
    synthetic = bool(getattr(config, "use_synthetic_covariates", False))
    notes = (
        "Offline CI validation using synthetic EEA references and covariate proxies."
        if synthetic
        else (
            "LabGeo validation: time-tolerant nearest-cell pairing of downscaled "
            "neighbourhood predictions against historized EEA AirQualityObserved "
            "(dataSource=EEA) and CAMS baselines."
        )
    )
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "method": (
            "nearest-neighbourhood-cell vs EEA reference stations "
            f"(±{getattr(config, 'time_tolerance_hours', 3.0):g}h time tolerance)"
        ),
        "max_pair_distance_km": config.max_pair_distance_km,
        "n_pairs": int(len(pairs)),
        "metrics": summary,
        "notes": notes,
        **(extra_meta or {}),
    }
    if not pairs.empty:
        pairs.to_parquet(pairs_path, index=False)
    else:
        pd.DataFrame(
            columns=[
                "station_id",
                "pilot_case",
                "pollutant",
                "reference_value",
                "downscaled_value",
                "cams_baseline",
                "error_downscaled",
                "error_cams",
                "distance_km",
                "cell_id",
            ],
        ).to_parquet(pairs_path, index=False)

    text = json.dumps(payload, indent=2)
    report_path.write_text(text, encoding="utf-8")
    latest_path.write_text(text, encoding="utf-8")
    return ValidationReportResult(
        report_path=report_path,
        pairs_path=pairs_path,
        report=payload,
        n_pairs=int(len(pairs)),
    )
