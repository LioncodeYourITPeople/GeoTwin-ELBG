"""Configuration for neighbourhood-scale statistical downscaling."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from geotwin_paths import downscaling_dir

from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS


@dataclass(frozen=True, slots=True)
class DownscaleConfig:
    """Grid and model settings for CAMS → neighbourhood AQ downscaling."""

    output_dir: Path = field(default_factory=downscaling_dir)
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    # ~1 km cells near 41°N (Description Service 1 neighbourhood scale).
    grid_deg: float = 0.01
    pollutants: tuple[str, ...] = PRIMARY_POLLUTANT_COLUMNS
    # Opt-in only: live path requires real DEM / land-use / satellite covariates.
    use_synthetic_covariates: bool = False
    random_seed: int = 42
    min_training_rows: int = 20
