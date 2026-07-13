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
    cams_weather_sidecar_prefix: str = Field(
        default="pipelines/cams/weather",
        validation_alias="PIPELINES_CAMS_WEATHER_SIDECAR_PREFIX",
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
    sentinel_openeo_use_mock: bool = Field(
        default=False,
        validation_alias="PIPELINES_SENTINEL_OPENEO_USE_MOCK",
    )
    openeo_poll_interval: float = Field(
        default=30.0,
        validation_alias="PIPELINES_OPENEO_POLL_INTERVAL",
    )
    openeo_poll_timeout: float = Field(
        default=3600.0,
        validation_alias="PIPELINES_OPENEO_POLL_TIMEOUT",
    )
    sentinel_composite_days: int = Field(
        default=30,
        validation_alias="PIPELINES_SENTINEL_COMPOSITE_DAYS",
    )
    sentinel_max_cloud_cover: float = Field(
        default=20.0,
        validation_alias="PIPELINES_SENTINEL_MAX_CLOUD_COVER",
    )
    sentinel_raster_prefix: str = Field(
        default="pipelines/sentinel/cog",
        validation_alias="PIPELINES_SENTINEL_RASTER_PREFIX",
    )
    sentinel_max_nodata_ratio: float = Field(
        default=0.85,
        validation_alias="PIPELINES_SENTINEL_MAX_NODATA_RATIO",
    )
    reference_use_mock: bool = Field(
        default=False,
        validation_alias="PIPELINES_REFERENCE_USE_MOCK",
    )
    municipal_gis_use_mock: bool = Field(
        default=False,
        validation_alias="PIPELINES_MUNICIPAL_GIS_USE_MOCK",
    )
    municipal_gis_sidecar_prefix: str = Field(
        default="pipelines/municipal",
        validation_alias="PIPELINES_MUNICIPAL_GIS_SIDECAR_PREFIX",
    )

@lru_cache
def get_pipeline_settings() -> PipelineSettings:
    return PipelineSettings()
