"""Configuration for the unified ML training dataset builder."""

from __future__ import annotations

from dataclasses import dataclass, field

from ml.data.schema import TARGET_COLUMNS_DEFAULT
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class QualityGates:
    """Minimum dataset quality thresholds."""

    min_train_rows: int = 1
    min_val_rows: int = 0
    min_weather_coverage: float = 0.0
    require_weather_columns: bool = False
    require_sensitivity_covariates: bool = False

    @classmethod
    def strict(cls) -> QualityGates:
        return cls(
            min_train_rows=50,
            min_val_rows=10,
            min_weather_coverage=0.5,
            require_weather_columns=True,
            require_sensitivity_covariates=True,
        )


@dataclass(frozen=True, slots=True)
class DatasetBuildConfig:
    """Parameters controlling dataset extraction, alignment, and export."""

    start: datetime
    end: datetime
    output_dir: Path
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    freq: str = "6h"
    cache_dir: Path = Path(".cache/ml")
    cams_sidecar_prefix: str = "pipelines/cams"
    cams_weather_sidecar_prefix: str = "pipelines/cams/weather"
    osm_sidecar_prefix: str = "pipelines/osm"
    eurostat_sidecar_prefix: str = "pipelines/eurostat"
    target_columns: tuple[str, ...] = TARGET_COLUMNS_DEFAULT
    lag_steps: tuple[int, ...] = (1, 2, 3)
    rolling_window_hours: int = 24
    min_history_steps: int = 3
    train_ratio: float = 0.70
    val_ratio: float = 0.15
    test_ratio: float = 0.15
    resample_method: str = "mean"
    drop_rows_without_weather: bool = False
    iqr_multiplier: float = 1.5
    garage_list_limit: int | None = 500
    quality_gates: QualityGates = field(default_factory=QualityGates)

    def __post_init__(self) -> None:
        if self.start.tzinfo is None:
            object.__setattr__(self, "start", self.start.replace(tzinfo=UTC))
        if self.end.tzinfo is None:
            object.__setattr__(self, "end", self.end.replace(tzinfo=UTC))
        if self.start >= self.end:
            raise ValueError("start must be before end")
        ratio_sum = self.train_ratio + self.val_ratio + self.test_ratio
        if abs(ratio_sum - 1.0) > 1e-6:
            raise ValueError("train_ratio + val_ratio + test_ratio must equal 1.0")

    @property
    def rolling_window_steps(self) -> int:
        hours = int(str(self.freq).rstrip("h")) if str(self.freq).endswith("h") else 1
        if hours <= 0:
            hours = 1
        return max(1, self.rolling_window_hours // hours)


@dataclass
class BuildResult:
    """Output of a successful dataset build."""

    train_rows: int
    val_rows: int
    test_rows: int
    output_dir: Path
    manifest_path: Path
    warnings: list[str] = field(default_factory=list)


def default_date_range() -> tuple[datetime, datetime]:
    end = datetime.now(UTC)
    start = end.replace(year=end.year - 1)
    return start, end
