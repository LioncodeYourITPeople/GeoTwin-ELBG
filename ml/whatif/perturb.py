"""Apply scenario interventions to model input feature frames."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from ml.whatif.errors import InvalidInterventionError
from ml.whatif.interventions import Intervention

logger = logging.getLogger(__name__)

NDVI_MIN = -1.0
NDVI_MAX = 1.0


def _pilot_mask(frame: pd.DataFrame, pilot_cases: tuple[str, ...] | None) -> pd.Series:
    if pilot_cases is None:
        return pd.Series(True, index=frame.index)
    return frame["pilot_case"].isin(pilot_cases)


def _osm_columns(frame: pd.DataFrame) -> list[str]:
    return [col for col in frame.columns if col == "osm_road_count" or col.startswith("osm_hwy_")]


def _clamp_ndvi(values: pd.Series) -> pd.Series:
    return values.clip(lower=NDVI_MIN, upper=NDVI_MAX)


def _clamp_non_negative(values: pd.Series) -> pd.Series:
    return values.clip(lower=0.0)


def _scale_columns(
    frame: pd.DataFrame,
    columns: list[str],
    mask: pd.Series,
    factor: float,
) -> pd.DataFrame:
    result = frame.copy()
    for column in columns:
        if column not in result.columns:
            logger.warning("Column %s not found; skipping perturbation", column)
            continue
        values = result.loc[mask, column].astype(float)
        result.loc[mask, column] = _clamp_non_negative(values * factor)
    return result


def _apply_traffic_reduction(
    frame: pd.DataFrame,
    mask: pd.Series,
    params: dict[str, Any],
) -> pd.DataFrame:
    percent = float(params.get("percent", 0.0))
    if percent < 0 or percent > 100:
        raise InvalidInterventionError("traffic_reduction percent must be between 0 and 100")
    factor = 1.0 - (percent / 100.0)
    return _scale_columns(frame, _osm_columns(frame), mask, factor)


def _apply_road_closure(
    frame: pd.DataFrame,
    mask: pd.Series,
    params: dict[str, Any],
) -> pd.DataFrame:
    highway_types = params.get("highway_types")
    if not highway_types:
        raise InvalidInterventionError("road_closure requires highway_types")
    result = frame.copy()
    for highway in highway_types:
        safe_name = str(highway).replace(" ", "_").lower()
        column = f"osm_hwy_{safe_name}"
        if column not in result.columns:
            logger.warning("Highway column %s not found; skipping", column)
            continue
        result.loc[mask, column] = 0.0
    return result


def _apply_greening(
    frame: pd.DataFrame,
    mask: pd.Series,
    params: dict[str, Any],
) -> pd.DataFrame:
    result = frame.copy()
    if "sat_ndvi_mean" not in result.columns:
        logger.warning("sat_ndvi_mean not found; skipping greening")
        return result

    ndvi_delta = params.get("ndvi_delta")
    percent = params.get("percent")
    if ndvi_delta is None and percent is None:
        raise InvalidInterventionError("greening requires ndvi_delta or percent")

    values = result.loc[mask, "sat_ndvi_mean"].astype(float)
    if ndvi_delta is not None:
        updated = values + float(ndvi_delta)
    else:
        updated = values * (1.0 + float(percent) / 100.0)
    result.loc[mask, "sat_ndvi_mean"] = _clamp_ndvi(updated)

    if "sat_ndvi_std" in result.columns and percent is not None:
        std_values = result.loc[mask, "sat_ndvi_std"].astype(float)
        result.loc[mask, "sat_ndvi_std"] = _clamp_non_negative(
            std_values * (1.0 + float(percent) / 100.0),
        )
    return result


def _apply_industrial_reduction(
    frame: pd.DataFrame,
    mask: pd.Series,
    params: dict[str, Any],
) -> pd.DataFrame:
    percent = float(params.get("percent", 0.0))
    if percent < 0 or percent > 100:
        raise InvalidInterventionError("industrial_reduction percent must be between 0 and 100")
    factor = 1.0 - (percent / 100.0)
    columns = [col for col in ("sat_no2_mean", "sat_aerosol_mean") if col in frame.columns]
    return _scale_columns(frame, columns, mask, factor)


def _apply_column_scale(
    frame: pd.DataFrame,
    mask: pd.Series,
    params: dict[str, Any],
) -> pd.DataFrame:
    column = params.get("column")
    factor = params.get("factor")
    if not column or factor is None:
        raise InvalidInterventionError("column_scale requires column and factor")
    column = str(column)
    if column not in frame.columns:
        raise InvalidInterventionError(f"column_scale column not found: {column}")
    result = frame.copy()
    values = result.loc[mask, column].astype(float) * float(factor)
    if column == "sat_ndvi_mean":
        values = _clamp_ndvi(values)
    elif column.startswith("osm_") or column.startswith("sat_"):
        values = _clamp_non_negative(values)
    result.loc[mask, column] = values
    return result


_APPLIERS = {
    "traffic_reduction": _apply_traffic_reduction,
    "road_closure": _apply_road_closure,
    "greening": _apply_greening,
    "industrial_reduction": _apply_industrial_reduction,
    "column_scale": _apply_column_scale,
}


def apply_intervention(frame: pd.DataFrame, intervention: Intervention) -> pd.DataFrame:
    """Apply a single intervention to a featured frame."""
    if "pilot_case" not in frame.columns:
        raise InvalidInterventionError("frame must contain pilot_case column")
    mask = _pilot_mask(frame, intervention.pilot_cases)
    if not mask.any():
        logger.warning(
            "No rows matched pilot_cases=%s for intervention %s",
            intervention.pilot_cases,
            intervention.type,
        )
        return frame.copy()

    applier = _APPLIERS.get(intervention.type)
    if applier is None:
        raise InvalidInterventionError(f"No applier for intervention type: {intervention.type}")
    return applier(frame, mask, intervention.params)


def apply_interventions(
    frame: pd.DataFrame,
    interventions: tuple[Intervention, ...],
) -> pd.DataFrame:
    """Apply interventions sequentially to produce a counterfactual feature frame."""
    result = frame.copy()
    for intervention in interventions:
        result = apply_intervention(result, intervention)
    return result


def perturbation_summary(
    baseline: pd.DataFrame,
    scenario: pd.DataFrame,
    interventions: tuple[Intervention, ...],
) -> dict[str, Any]:
    """Summarize column-level changes between baseline and scenario frames."""
    if baseline.empty or scenario.empty:
        return {"columns_changed": []}

    columns: set[str] = set()
    for intervention in interventions:
        if intervention.type == "traffic_reduction":
            columns.update(_osm_columns(baseline))
        elif intervention.type == "road_closure":
            for highway in intervention.params.get("highway_types", []):
                safe_name = str(highway).replace(" ", "_").lower()
                columns.add(f"osm_hwy_{safe_name}")
        elif intervention.type == "greening":
            columns.update(col for col in ("sat_ndvi_mean", "sat_ndvi_std") if col in baseline.columns)
        elif intervention.type == "industrial_reduction":
            columns.update(
                col for col in ("sat_no2_mean", "sat_aerosol_mean") if col in baseline.columns
            )
        elif intervention.type == "column_scale":
            column = intervention.params.get("column")
            if column:
                columns.add(str(column))

    changes: list[dict[str, Any]] = []
    for column in sorted(columns):
        if column not in baseline.columns or column not in scenario.columns:
            continue
        base_vals = baseline[column].astype(float)
        scen_vals = scenario[column].astype(float)
        delta = float((scen_vals - base_vals).mean())
        if np.isfinite(delta) and abs(delta) > 1e-9:
            changes.append({"column": column, "mean_delta": delta})
    return {"columns_changed": changes}
