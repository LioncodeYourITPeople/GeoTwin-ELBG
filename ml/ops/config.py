"""MLOps settings loaded from environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from geotwin_paths import ml_dir


class MlOpsSettings(BaseSettings):
    """Configuration for the native GeoTwin model registry."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    registry_root: Path | None = Field(default=None, validation_alias="ML_OPS_REGISTRY_ROOT")
    lstm_max_val_rmse: float | None = Field(
        default=None,
        validation_alias="ML_OPS_LSTM_MAX_VAL_RMSE",
    )
    rf_min_val_accuracy: float | None = Field(
        default=0.5,
        validation_alias="ML_OPS_RF_MIN_VAL_ACCURACY",
    )
    enabled: bool = Field(default=True, validation_alias="ML_OPS_ENABLED")

    def resolve_registry_root(self) -> Path:
        return self.registry_root or ml_dir()


@lru_cache
def get_mlops_settings() -> MlOpsSettings:
    return MlOpsSettings()
