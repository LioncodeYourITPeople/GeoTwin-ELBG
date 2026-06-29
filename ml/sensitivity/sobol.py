"""Global sensitivity analysis via Sobol indices (SALib)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.sensitivity.problem import SensitivityProblem
from ml.sensitivity.types import BatchEvaluator, SobolResult


def _import_salib():
    try:
        from SALib.analyze import sobol as sobol_analyze
        from SALib.sample import sobol as sobol_sample
    except ImportError as exc:
        raise ImportError(
            "SALib is required for global sensitivity analysis. "
            "Install it with: pip install 'SALib>=1.5'",
        ) from exc
    return sobol_analyze, sobol_sample


def _salib_problem(problem: SensitivityProblem) -> dict[str, Any]:
    return {
        "num_vars": len(problem.parameters),
        "names": problem.names,
        "bounds": problem.bounds,
    }


def run_sobol(
    evaluator: BatchEvaluator,
    problem: SensitivityProblem,
    *,
    n_samples: int = 128,
    calc_second_order: bool = False,
) -> SobolResult:
    """Run Saltelli sampling and Sobol variance decomposition."""
    if not problem.parameters:
        raise ValueError("Sobol analysis requires at least one parameter")
    if n_samples < 64:
        raise ValueError("n_samples must be at least 64 for stable Sobol estimates")

    sobol_analyze, sobol_sample = _import_salib()
    salib_problem = _salib_problem(problem)
    param_values = sobol_sample.sample(
        salib_problem,
        n_samples,
        calc_second_order=calc_second_order,
    )
    outputs = evaluator.evaluate_batch(param_values)
    analysis = sobol_analyze.analyze(
        salib_problem,
        outputs,
        calc_second_order=calc_second_order,
        print_to_console=False,
    )

    first_order: dict[str, float] = {}
    total_order: dict[str, float] = {}
    first_order_conf: dict[str, float] = {}
    total_order_conf: dict[str, float] = {}

    for index, name in enumerate(problem.names):
        first_order[name] = float(analysis["S1"][index])
        total_order[name] = float(analysis["ST"][index])
        first_order_conf[name] = float(analysis["S1_conf"][index])
        total_order_conf[name] = float(analysis["ST_conf"][index])

    return SobolResult(
        parameters=tuple(problem.names),
        labels=tuple(param.label for param in problem.parameters),
        first_order=first_order,
        total_order=total_order,
        first_order_conf=first_order_conf,
        total_order_conf=total_order_conf,
        n_samples=n_samples,
    )
