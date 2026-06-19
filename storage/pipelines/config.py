from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class PipelineSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    dry_run: bool = Field(default=False, validation_alias="PIPELINES_DRY_RUN")
    cams_use_mock: bool = Field(default=False, validation_alias="PIPELINES_CAMS_USE_MOCK")
    cams_poll_interval: float = Field(default=10.0, validation_alias="PIPELINES_CAMS_POLL_INTERVAL")
    cams_poll_timeout: float = Field(default=600.0, validation_alias="PIPELINES_CAMS_POLL_TIMEOUT")
    cams_sidecar_prefix: str = Field(
        default="pipelines/cams",
        validation_alias="PIPELINES_CAMS_SIDECAR_PREFIX",
    )


@lru_cache
def get_pipeline_settings() -> PipelineSettings:
    return PipelineSettings()
