"""External data source clients for GeoTwin-ELBG.

Implements API access, authentication, and models for external sources
catalogued in docs/References.md. Hosted infrastructure (Keycloak, Scorpio,
Garage, PostGIS) lives in sibling modules — see sources.registry.
"""

from sources import cams, ckan, copernicus, edc, eea, eurostat, openeo, osm
from sources.config import (
    CamsSettings,
    CkanSettings,
    CopernicusSettings,
    EdcSettings,
    EeaSettings,
    EurostatSettings,
    OpenEoSettings,
    OsmSettings,
    get_cams_settings,
    get_ckan_settings,
    get_copernicus_settings,
    get_edc_settings,
    get_eea_settings,
    get_eurostat_settings,
    get_openeo_settings,
    get_osm_settings,
)
from sources.exceptions import (
    SourceAuthError,
    SourceError,
    SourceNotConfiguredError,
    SourceNotFoundError,
    SourceOperationError,
)
from sources.health import (
    check_all_sources,
    check_all_sources_report,
    check_source,
    clear_settings_cache,
    configured_sources,
)
from sources.models import GeoBBox, Pagination, SourceHealth, TimeRange
from sources.registry import (
    REFERENCES,
    SourceCategory,
    SourceKind,
    SourceReference,
    external_api_sources,
    get_reference,
    list_references,
)

__all__ = [
    "CamsSettings",
    "CkanSettings",
    "CopernicusSettings",
    "EdcSettings",
    "EeaSettings",
    "EurostatSettings",
    "GeoBBox",
    "OpenEoSettings",
    "OsmSettings",
    "Pagination",
    "REFERENCES",
    "SourceAuthError",
    "SourceCategory",
    "SourceError",
    "SourceHealth",
    "SourceKind",
    "SourceNotConfiguredError",
    "SourceNotFoundError",
    "SourceOperationError",
    "SourceReference",
    "TimeRange",
    "cams",
    "check_all_sources",
    "check_all_sources_report",
    "check_source",
    "ckan",
    "clear_settings_cache",
    "configured_sources",
    "copernicus",
    "edc",
    "eea",
    "eurostat",
    "external_api_sources",
    "get_cams_settings",
    "get_ckan_settings",
    "get_copernicus_settings",
    "get_edc_settings",
    "get_eea_settings",
    "get_eurostat_settings",
    "get_openeo_settings",
    "get_osm_settings",
    "get_reference",
    "list_references",
    "openeo",
    "osm",
]
