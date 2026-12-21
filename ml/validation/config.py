"""LabGeo / EEA validation reporting configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from geotwin_paths import downscaling_dir, validation_reports_dir

from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS


@dataclass(frozen=True, slots=True)
class ValidationConfig:
    downscaling_dir: Path = field(default_factory=downscaling_dir)
    output_dir: Path = field(default_factory=validation_reports_dir)
    pollutants: tuple[str, ...] = PRIMARY_POLLUTANT_COLUMNS
    max_pair_distance_km: float = 15.0
    time_tolerance_hours: float = 3.0
    use_synthetic_covariates: bool = False
