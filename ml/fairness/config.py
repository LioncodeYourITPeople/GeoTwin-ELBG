"""Configuration for bias and fairness assessment."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class FairnessConfig:
    """Parameters controlling the fairness assessment run."""

    dataset_dir: Path
    model_dir: Path
    output_dir: Path
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    fixtures: bool = False
    fail_on_flags: bool = False
    min_subgroup_n: int = 30
    f1_gap_threshold: float = 0.10
    cross_pilot_spread_threshold: float = 0.15
    error_ratio_threshold: float = 1.5
    coverage_gap_threshold: float = 0.20
    high_risk_spread_threshold: float = 0.15
    elderly_thresholds: tuple[float, ...] = (0.18, 0.22)
    children_thresholds: tuple[float, ...] = (0.15, 0.18)
    facility_geojson_paths: tuple[Path, ...] = ()
