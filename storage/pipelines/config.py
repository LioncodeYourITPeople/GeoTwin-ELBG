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
    eea_use_mock: bool = Field(default=False, validation_alias="PIPELINES_EEA_USE_MOCK")
    osm_use_mock: bool = Field(default=False, validation_alias="PIPELINES_OSM_USE_MOCK")
    eurostat_use_mock: bool = Field(default=False, validation_alias="PIPELINES_EUROSTAT_USE_MOCK")
    sentinel_use_mock: bool = Field(default=False, validation_alias="PIPELINES_SENTINEL_USE_MOCK")
    cams_poll_interval: float = Field(default=10.0, validation_alias="PIPELINES_CAMS_POLL_INTERVAL")
    cams_poll_timeout: float = Field(default=600.0, validation_alias="PIPELINES_CAMS_POLL_TIMEOUT")
    cams_sidecar_prefix: str = Field(
        default="pipelines/cams",
        validation_alias="PIPELINES_CAMS_SIDECAR_PREFIX",
    )
    eea_sidecar_prefix: str = Field(
        default="pipelines/eea",
        validation_alias="PIPELINES_EEA_SIDECAR_PREFIX",
    )
    osm_sidecar_prefix: str = Field(
        default="pipelines/osm",
        validation_alias="PIPELINES_OSM_SIDECAR_PREFIX",
    )
    eurostat_sidecar_prefix: str = Field(
        default="pipelines/eurostat",
        validation_alias="PIPELINES_EUROSTAT_SIDECAR_PREFIX",
    )
    sentinel_sidecar_prefix: str = Field(
        default="pipelines/sentinel",
        validation_alias="PIPELINES_SENTINEL_SIDECAR_PREFIX",
    )
    eurostat_dataset: str = Field(
        default="demo_r_pjangrp3",
        validation_alias="PIPELINES_EUROSTAT_DATASET",
    )
    sentinel_search_limit: int = Field(
        default=10,
        validation_alias="PIPELINES_SENTINEL_SEARCH_LIMIT",
    )


@lru_cache
def get_pipeline_settings() -> PipelineSettings:
    return PipelineSettings()
