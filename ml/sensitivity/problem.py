"""Sensitivity problem definition: parameter bounds and output metrics."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from ml.whatif.interventions import INTERVENTION_TYPES, Intervention

OutputMetric = Literal[
    "delta_pm25",
    "delta_no2",
    "delta_pm10",
    "delta_o3",
    "delta_pm25_pct",
    "delta_no2_pct",
    "delta_pm10_pct",
    "delta_o3_pct",
]

OUTPUT_METRICS: frozenset[str] = frozenset(
    {
        "delta_pm25",
        "delta_no2",
        "delta_pm10",
        "delta_o3",
        "delta_pm25_pct",
        "delta_no2_pct",
        "delta_pm10_pct",
        "delta_o3_pct",
    },
)

# Twin-manager / clients often send pollutant ids instead of delta field names.
_OUTPUT_METRIC_ALIASES: dict[str, OutputMetric] = {
    "pm25": "delta_pm25_pct",
    "no2": "delta_no2_pct",
    "pm10": "delta_pm10_pct",
    "o3": "delta_o3_pct",
    "pm25_pct": "delta_pm25_pct",
    "no2_pct": "delta_no2_pct",
    "pm10_pct": "delta_pm10_pct",
    "o3_pct": "delta_o3_pct",
    "delta_pm25": "delta_pm25",
    "delta_no2": "delta_no2",
    "delta_pm10": "delta_pm10",
    "delta_o3": "delta_o3",
    "delta_pm25_pct": "delta_pm25_pct",
    "delta_no2_pct": "delta_no2_pct",
    "delta_pm10_pct": "delta_pm10_pct",
    "delta_o3_pct": "delta_o3_pct",
}

NUMERIC_PARAM_TYPES = frozenset({"float", "int"})


def normalize_output_metric(metric: str) -> OutputMetric:
    """Map client aliases to SensitivityOutput field names."""
    key = (metric or "").strip()
    resolved = _OUTPUT_METRIC_ALIASES.get(key)
    if resolved is not None:
        return resolved
    if key in OUTPUT_METRICS:
        return key  # type: ignore[return-value]
    raise ValueError(
        f"Unsupported output_metric {metric!r}; expected one of "
        f"{sorted(OUTPUT_METRICS)} (aliases: pm25, no2, pm10, o3)",
    )


DEFAULT_NUMERIC_LEVERS: tuple[tuple[str, str], ...] = (
    ("traffic_reduction", "percent"),
    ("greening", "percent"),
    ("industrial_reduction", "percent"),
)

SENSITIVITY_SUPPORTED_LEVERS: frozenset[tuple[str, str]] = frozenset(
    {
        *DEFAULT_NUMERIC_LEVERS,
        ("greening", "ndvi_delta"),
    },
)


@dataclass(frozen=True, slots=True)
class SensitivityParameter:
    """A single policy lever parameter for sensitivity analysis."""

    name: str
    intervention_type: str
    param_key: str
    bounds: tuple[float, float]
    label: str
    unit: str = "%"
    baseline_value: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SensitivityProblem:
    """Parameter space and target metric for a sensitivity study."""

    parameters: tuple[SensitivityParameter, ...]
    output_metric: OutputMetric = "delta_pm25_pct"
    reference_value: float = 20.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "parameters": [param.to_dict() for param in self.parameters],
            "output_metric": self.output_metric,
            "reference_value": self.reference_value,
        }

    @property
    def names(self) -> list[str]:
        return [param.name for param in self.parameters]

    @property
    def bounds(self) -> list[list[float]]:
        return [list(param.bounds) for param in self.parameters]


def _parameter_name(intervention_type: str, param_key: str) -> str:
    return f"{intervention_type}.{param_key}"


def _param_bounds(
    intervention_type: str,
    param_key: str,
    schema: dict[str, Any],
) -> tuple[float, float]:
    low = float(schema.get("min", 0.0))
    high = schema.get("max")
    if high is not None:
        return low, float(high)
    if intervention_type == "greening" and param_key == "ndvi_delta":
        return -0.5, 0.5
    if param_key == "factor":
        return 0.0, 2.0
    return low, 100.0


def parameter_from_intervention(
    intervention_type: str,
    param_key: str,
    *,
    bounds: tuple[float, float] | None = None,
) -> SensitivityParameter | None:
    """Build a sensitivity parameter from intervention registry metadata."""
    if (intervention_type, param_key) not in SENSITIVITY_SUPPORTED_LEVERS:
        return None
    meta = INTERVENTION_TYPES.get(intervention_type)
    if meta is None:
        return None
    schema = meta["params"].get(param_key)
    if schema is None:
        return None
    param_type = schema.get("type", "float")
    if param_type not in NUMERIC_PARAM_TYPES:
        return None
    resolved_bounds = bounds or _param_bounds(intervention_type, param_key, schema)
    label = f"{meta['label']} ({param_key})"
    unit = "%" if param_key in {"percent"} else ""
    return SensitivityParameter(
        name=_parameter_name(intervention_type, param_key),
        intervention_type=intervention_type,
        param_key=param_key,
        bounds=resolved_bounds,
        label=label,
        unit=unit,
    )


def default_sensitivity_problem(
    *,
    output_metric: OutputMetric | str = "delta_pm25_pct",
    reference_value: float = 20.0,
) -> SensitivityProblem:
    """Default problem with the three main percent-based policy levers."""
    parameters: list[SensitivityParameter] = []
    for intervention_type, param_key in DEFAULT_NUMERIC_LEVERS:
        param = parameter_from_intervention(intervention_type, param_key)
        if param is not None:
            parameters.append(param)
    return SensitivityProblem(
        parameters=tuple(parameters),
        output_metric=normalize_output_metric(str(output_metric)),
        reference_value=reference_value,
    )


def problem_from_specs(
    specs: list[dict[str, Any]],
    *,
    output_metric: OutputMetric | str = "delta_pm25_pct",
    reference_value: float = 20.0,
) -> SensitivityProblem:
    """Build a problem from API/CLI parameter specifications."""
    resolved_metric = normalize_output_metric(str(output_metric))
    if not specs:
        return default_sensitivity_problem(
            output_metric=resolved_metric,
            reference_value=reference_value,
        )

    parameters: list[SensitivityParameter] = []
    for spec in specs:
        intervention_type = str(spec["intervention_type"])
        param_key = str(spec["param_key"])
        bounds = spec.get("bounds")
        resolved_bounds = (
            (float(bounds[0]), float(bounds[1])) if bounds is not None else None
        )
        param = parameter_from_intervention(
            intervention_type,
            param_key,
            bounds=resolved_bounds,
        )
        if param is None:
            raise ValueError(
                f"Unsupported sensitivity parameter: {intervention_type}.{param_key}",
            )
        parameters.append(param)

    return SensitivityProblem(
        parameters=tuple(parameters),
        output_metric=resolved_metric,
        reference_value=reference_value,
    )


def interventions_from_values(
    problem: SensitivityProblem,
    values: dict[str, float],
) -> tuple[Intervention, ...]:
    """Map parameter values to what-if interventions."""
    params_by_type: dict[str, dict[str, float]] = {}
    for param in problem.parameters:
        value = float(values.get(param.name, param.baseline_value))
        if value == param.baseline_value:
            continue
        params_by_type.setdefault(param.intervention_type, {})[param.param_key] = value

    return tuple(
        Intervention(type=intervention_type, params=params)
        for intervention_type, params in params_by_type.items()
    )
