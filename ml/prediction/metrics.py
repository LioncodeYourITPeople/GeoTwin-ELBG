"""Evaluation metrics for multi-horizon pollution forecasts."""

from __future__ import annotations

from typing import Any

import numpy as np


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def horizon_index_to_hours(step_index: int, freq_hours: int = 6) -> int:
    return int((step_index + 1) * freq_hours)


def compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    target_columns: tuple[str, ...],
    eval_horizons: tuple[int, ...],
    freq_hours: int = 6,
) -> dict[str, Any]:
    """Compute RMSE/MAE per target and selected forecast horizons.

    ``eval_horizons`` are 1-based step indices (8 => 48h at 6h resolution).
    """
    if y_true.shape != y_pred.shape:
        raise ValueError(f"Shape mismatch: {y_true.shape} vs {y_pred.shape}")
    if y_true.ndim != 3:
        raise ValueError("Expected arrays with shape (n_samples, forecast_steps, n_targets)")

    report: dict[str, Any] = {
        "overall": {},
        "by_target": {},
        "by_horizon": {},
    }

    report["overall"]["rmse"] = rmse(y_true, y_pred)
    report["overall"]["mae"] = mae(y_true, y_pred)

    for target_idx, target_name in enumerate(target_columns):
        true_t = y_true[:, :, target_idx]
        pred_t = y_pred[:, :, target_idx]
        report["by_target"][target_name] = {
            "rmse": rmse(true_t, pred_t),
            "mae": mae(true_t, pred_t),
        }

    horizon_scores: list[float] = []
    for horizon in eval_horizons:
        step = horizon - 1
        if step < 0 or step >= y_true.shape[1]:
            continue
        true_h = y_true[:, step, :]
        pred_h = y_pred[:, step, :]
        horizon_rmse = rmse(true_h, pred_h)
        horizon_mae = mae(true_h, pred_h)
        horizon_hours = horizon_index_to_hours(step, freq_hours)
        report["by_horizon"][str(horizon_hours)] = {
            "step": horizon,
            "rmse": horizon_rmse,
            "mae": horizon_mae,
            "per_target": {
                target_columns[i]: {
                    "rmse": rmse(true_h[:, i], pred_h[:, i]),
                    "mae": mae(true_h[:, i], pred_h[:, i]),
                }
                for i in range(len(target_columns))
            },
        }
        horizon_scores.append(horizon_rmse)

    if horizon_scores:
        report["overall"]["eval_horizon_rmse_mean"] = float(np.mean(horizon_scores))
    else:
        report["overall"]["eval_horizon_rmse_mean"] = report["overall"]["rmse"]

    return report
