"""Tests for Sobol sensitivity analysis with mocked evaluator."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from ml.sensitivity.problem import SensitivityParameter, SensitivityProblem
from ml.sensitivity.sobol import run_sobol


def test_run_sobol_with_linear_mock_evaluator() -> None:
    problem = SensitivityProblem(
        parameters=(
            SensitivityParameter(
                name="traffic_reduction.percent",
                intervention_type="traffic_reduction",
                param_key="percent",
                bounds=(0.0, 100.0),
                label="Traffic",
            ),
            SensitivityParameter(
                name="greening.percent",
                intervention_type="greening",
                param_key="percent",
                bounds=(0.0, 100.0),
                label="Greening",
            ),
        ),
        output_metric="delta_pm25_pct",
    )

    evaluator = MagicMock()

    def batch_evaluate(samples: np.ndarray) -> np.ndarray:
        traffic = samples[:, 0]
        greening = samples[:, 1]
        return -10.0 * traffic - 0.1 * greening

    evaluator.evaluate_batch.side_effect = batch_evaluate

    result = run_sobol(evaluator, problem, n_samples=256)

    assert result.n_samples == 256
    assert result.total_order["traffic_reduction.percent"] > result.total_order["greening.percent"]
    evaluator.evaluate_batch.assert_called_once()
