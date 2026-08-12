from functools import lru_cache

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_CDSE_OPENEO_API_SUFFIX = "/openeo/1.0"
_CDSE_OPENEO_HOSTS = frozenset(
    {
        "https://openeofed.dataspace.copernicus.eu",
        "https://openeo.dataspace.copernicus.eu",
        "http://openeofed.dataspace.copernicus.eu",
        "http://openeo.dataspace.copernicus.eu",
    },
)


class SourceClientSettings(BaseSettings):
    """Base settings shared by external API clients."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    enabled: bool = Field(default=True)
    timeout: float = Field(default=30.0)


class HttpRetrySettings(BaseSettings):
    """Transient HTTP retry policy for external API clients."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    max_attempts: int = Field(default=3, validation_alias="SOURCES_HTTP_MAX_RETRIES")
    base_delay: float = Field(default=1.0, validation_alias="SOURCES_HTTP_RETRY_BASE_DELAY")
    max_delay: float = Field(default=30.0, validation_alias="SOURCES_HTTP_RETRY_MAX_DELAY")


class CamsSettings(SourceClientSettings):
    api_url: str = Field(
        default="https://ads.atmosphere.copernicus.eu/api",
        validation_alias="CAMS_API_URL",
    )
    api_key: str | None = Field(default=None, validation_alias="CAMS_API_KEY")

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.api_key)


class EeaSettings(SourceClientSettings):
    base_url: str = Field(
        default="https://eeadmz1-downloads-api-appservice.azurewebsites.net",
        validation_alias="EEA_BASE_URL",
    )
    default_dataset: int = Field(default=1, validation_alias="EEA_DEFAULT_DATASET")
    # Spatial station metadata (downloads API GetCountryCitySpos has no coordinates).
    stations_query_url: str = Field(
        default=(
            "https://air.discomap.eea.europa.eu/arcgis/rest/services/"
            "AirQuality/AirQualityDownloadServiceEUMonitoringStations/MapServer/0/query"
        ),
        validation_alias="EEA_STATIONS_QUERY_URL",
    )
    max_station_distance_km: float = Field(
        default=80.0,
        validation_alias="EEA_MAX_STATION_DISTANCE_KM",
        description="Max distance from a pilot centroid when assigning reference stations.",
    )
    measurements_lookback_hours: int = Field(
        default=168,
        validation_alias="EEA_MEASUREMENTS_LOOKBACK_HOURS",
        description="Hours of EEA pollutant history to download per ingest run.",
    )
    parquet_download_path: str = Field(
        default="/DownloadParquetFiles",
        validation_alias="EEA_PARQUET_DOWNLOAD_PATH",
    )

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.base_url.strip() and self.stations_query_url.strip())


class EurostatSettings(SourceClientSettings):
    base_url: str = Field(
        default="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0",
        validation_alias="EUROSTAT_BASE_URL",
    )
    sdmx_base_url: str = Field(
        default="https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1",
        validation_alias="EUROSTAT_SDMX_BASE_URL",
    )

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.base_url.strip())


class OsmSettings(SourceClientSettings):
    overpass_url: str = Field(
        default="https://overpass-api.de/api/interpreter",
        validation_alias="OSM_OVERPASS_URL",
    )
    nominatim_url: str = Field(
        default="https://nominatim.openstreetmap.org",
        validation_alias="OSM_NOMINATIM_URL",
    )
    user_agent: str = Field(
        default="GeoTwin-ELBG/0.1 (local-digital-twin; contact@lioncode.gr)",
        validation_alias="OSM_USER_AGENT",
    )

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.overpass_url.strip() and self.user_agent.strip())


class CopernicusSettings(SourceClientSettings):
    stac_url: str = Field(
        default="https://catalogue.dataspace.copernicus.eu/stac",
        validation_alias="CDSE_STAC_URL",
    )
    token_url: str = Field(
        default=(
            "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/"
            "protocol/openid-connect/token"
        ),
        validation_alias="CDSE_TOKEN_URL",
    )
    client_id: str | None = Field(default=None, validation_alias="CDSE_CLIENT_ID")
    client_secret: str | None = Field(default=None, validation_alias="CDSE_CLIENT_SECRET")

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.client_id and self.client_secret)


class OpenEoSettings(SourceClientSettings):
    base_url: str = Field(
        default=f"https://openeo.dataspace.copernicus.eu{_CDSE_OPENEO_API_SUFFIX}",
        validation_alias="OPENEO_BASE_URL",
    )
    token_url: str = Field(
        default=(
            "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/"
            "protocol/openid-connect/token"
        ),
        validation_alias="CDSE_TOKEN_URL",
    )
    client_id: str | None = Field(default=None, validation_alias="CDSE_CLIENT_ID")
    client_secret: str | None = Field(default=None, validation_alias="CDSE_CLIENT_SECRET")
    refresh_token: str | None = Field(default=None, validation_alias="CDSE_REFRESH_TOKEN")
    token_scope: str | None = Field(default=None, validation_alias="CDSE_TOKEN_SCOPE")
    # openEO Bearer tokens must be "oidc/<provider_id>/<access_token>" (openEO API 1.0).
    oidc_provider_id: str = Field(default="CDSE", validation_alias="OPENEO_OIDC_PROVIDER_ID")
    # Optional OIDC client for refresh/device flows (CDSE public openEO client).
    # When unset, refresh tokens reuse CDSE_CLIENT_ID.
    oidc_client_id: str | None = Field(default=None, validation_alias="OPENEO_OIDC_CLIENT_ID")

    @field_validator("base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        base = value.strip().rstrip("/")
        if base.endswith(_CDSE_OPENEO_API_SUFFIX):
            return base
        if base in _CDSE_OPENEO_HOSTS:
            return f"{base}{_CDSE_OPENEO_API_SUFFIX}"
        return base

    @computed_field
    @property
    def oauth_client_id(self) -> str | None:
        """Client id used for openEO token grants (refresh preferred over service account)."""
        if self.refresh_token:
            return self.oidc_client_id or self.client_id
        return self.client_id

    @computed_field
    @property
    def is_configured(self) -> bool:
        has_client = bool(self.client_id and self.client_secret)
        has_refresh = bool((self.oidc_client_id or self.client_id) and self.refresh_token)
        return self.enabled and bool(self.base_url.strip()) and (has_client or has_refresh)

@lru_cache
def get_cams_settings() -> CamsSettings:
    return CamsSettings()


@lru_cache
def get_eea_settings() -> EeaSettings:
    return EeaSettings()


@lru_cache
def get_eurostat_settings() -> EurostatSettings:
    return EurostatSettings()


@lru_cache
def get_osm_settings() -> OsmSettings:
    return OsmSettings()


@lru_cache
def get_copernicus_settings() -> CopernicusSettings:
    return CopernicusSettings()


@lru_cache
def get_openeo_settings() -> OpenEoSettings:
    return OpenEoSettings()


class MunicipalGisSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    nestos_path: str | None = Field(default=None, validation_alias="MUNICIPAL_GIS_NESTOS_PATH")
    sandanski_path: str | None = Field(default=None, validation_alias="MUNICIPAL_GIS_SANDANSKI_PATH")


@lru_cache
def get_municipal_gis_settings() -> MunicipalGisSettings:
    return MunicipalGisSettings()


@lru_cache
def get_http_retry_settings() -> HttpRetrySettings:
    return HttpRetrySettings()
