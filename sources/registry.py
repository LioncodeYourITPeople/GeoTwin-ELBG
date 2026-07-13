"""Catalog of data sources referenced in docs/References.md."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SourceCategory(StrEnum):
    AUTH = "authentication_identity"
    STORAGE = "storage_databases"
    STANDARDS = "data_standards_models"
    INGESTION = "data_broker_ingestion"
    PROCESSING = "data_processing_analytics"
    SHARING = "data_sharing_platforms"
    GEOSPATIAL = "geospatial_environment"
    REGULATION = "legal_regulation"


class SourceKind(StrEnum):
    EXTERNAL_API = "external_api"
    INFRASTRUCTURE = "infrastructure"
    STANDARD = "standard"
    FRONTEND = "frontend"
    REGULATION = "regulation"


@dataclass(frozen=True, slots=True)
class SourceReference:
    id: str
    name: str
    url: str
    category: SourceCategory
    kind: SourceKind
    client_module: str | None = None
    owner_module: str | None = None
    description: str = ""


REFERENCES: tuple[SourceReference, ...] = (
    # Authentication & Identity
    SourceReference(
        id="keycloak",
        name="Keycloak",
        url="https://www.keycloak.org",
        category=SourceCategory.AUTH,
        kind=SourceKind.INFRASTRUCTURE,
        owner_module="auth",
        description="OAuth2/OIDC identity provider (hosted).",
    ),
    # Storage & Databases
    SourceReference(
        id="cratedb",
        name="CrateDB",
        url="https://cratedb.com/",
        category=SourceCategory.STORAGE,
        kind=SourceKind.INFRASTRUCTURE,
        description="Time-series atmospheric data store (hosted).",
    ),
    SourceReference(
        id="minio",
        name="MinIO",
        url="https://www.min.io/",
        category=SourceCategory.STORAGE,
        kind=SourceKind.INFRASTRUCTURE,
        description="S3-compatible object storage for Sentinel imagery (hosted).",
    ),
    SourceReference(
        id="postgis",
        name="PostGIS",
        url="https://postgis.net/",
        category=SourceCategory.STORAGE,
        kind=SourceKind.INFRASTRUCTURE,
        owner_module="db",
        description="Spatial database extension (hosted via storage/db).",
    ),
    SourceReference(
        id="geoserver",
        name="GeoServer",
        url="https://geoserver.org/",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.INFRASTRUCTURE,
        description="Legacy OGC map server; GeoTwin uses native /api/map instead.",
    ),
    SourceReference(
        id="garage",
        name="Garage",
        url="https://garagehq.deuxfleurs.fr",
        category=SourceCategory.STORAGE,
        kind=SourceKind.INFRASTRUCTURE,
        owner_module="files",
        description="S3-compatible object storage for local development.",
    ),
    # Data Standards & Models
    SourceReference(
        id="dcat-ap",
        name="DCAT-AP 3.0",
        url="https://semiceu.github.io/DCAT-AP/releases/3.0.0/#specintro",
        category=SourceCategory.STANDARDS,
        kind=SourceKind.STANDARD,
        description="EU metadata profile for data catalogs.",
    ),
    SourceReference(
        id="fiware-sdm",
        name="Fiware Smart Data Models",
        url="https://www.fiware.org/smart-data-models/",
        category=SourceCategory.STANDARDS,
        kind=SourceKind.STANDARD,
        owner_module="broker",
        description="NGSI-LD entity schemas used by GeoTwin.",
    ),
    SourceReference(
        id="ngsi-ld",
        name="NGSI-LD",
        url="https://ngsild.org/",
        category=SourceCategory.STANDARDS,
        kind=SourceKind.STANDARD,
        owner_module="broker",
        description="Linked-data context information management API.",
    ),
    # Data Broker & Ingestion
    SourceReference(
        id="apache-nifi",
        name="Apache NiFi",
        url="https://nifi.apache.org/",
        category=SourceCategory.INGESTION,
        kind=SourceKind.INFRASTRUCTURE,
        description="Data-flow orchestration for ingestion pipelines.",
    ),
    SourceReference(
        id="bonobo",
        name="Bonobo",
        url="https://www.bonobo-project.org/",
        category=SourceCategory.INGESTION,
        kind=SourceKind.INFRASTRUCTURE,
        description="Lightweight ETL for Python ingestion jobs.",
    ),
    SourceReference(
        id="scorpio",
        name="Scorpio broker",
        url="https://scorpio.readthedocs.io/en/latest/",
        category=SourceCategory.INGESTION,
        kind=SourceKind.INFRASTRUCTURE,
        owner_module="broker",
        description="FIWARE NGSI-LD context broker (hosted).",
    ),
    # Data Processing & Analytics
    SourceReference(
        id="mlflow",
        name="mlflow",
        url="https://mlflow.org/",
        category=SourceCategory.PROCESSING,
        kind=SourceKind.INFRASTRUCTURE,
        description="ML lifecycle tracking for LSTM and RF models.",
    ),
    SourceReference(
        id="salib",
        name="SALib",
        url="https://salib.readthedocs.io/en/latest/index.html#",
        category=SourceCategory.PROCESSING,
        kind=SourceKind.INFRASTRUCTURE,
        description="Sensitivity analysis library for policy scenarios.",
    ),
    SourceReference(
        id="catalog",
        name="GeoTwin Open Data Catalog",
        url="http://localhost:8000/api/catalog/datasets",
        category=SourceCategory.SHARING,
        kind=SourceKind.INFRASTRUCTURE,
        description="Native DCAT-AP 3.0 metadata catalog served by the REST API.",
    ),
    SourceReference(
        id="edc",
        name="Eclipse Dataspace Connector",
        url="https://github.com/eclipse-edc/Connector",
        category=SourceCategory.SHARING,
        kind=SourceKind.INFRASTRUCTURE,
        description="Cross-border dataspace connector (SIMPL federation).",
    ),
    SourceReference(
        id="simpl",
        name="SIMPL",
        url="https://simpl.org/simpl/platform/",
        category=SourceCategory.SHARING,
        kind=SourceKind.INFRASTRUCTURE,
        description="Dataspace platform built on EDC connectors.",
    ),
    # Geospatial & Environment
    SourceReference(
        id="cams",
        name="Copernicus CAMS",
        url="https://atmosphere.copernicus.eu",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.cams",
        description="Atmospheric composition forecasts and analyses (ADS API).",
    ),
    SourceReference(
        id="eea",
        name="EEA",
        url="https://eea.europa.eu",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.eea",
        description="European Environment Agency reference air-quality data.",
    ),
    SourceReference(
        id="eurostat",
        name="Eurostat",
        url="https://ec.europa.eu/eurostat",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.eurostat",
        description="EU statistical open data (JSON-stat API).",
    ),
    SourceReference(
        id="maplibre",
        name="MapLibre",
        url="https://maplibre.org/",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.FRONTEND,
        description="Web map rendering library (dashboard).",
    ),
    SourceReference(
        id="municipal-gis",
        name="Municipal GIS",
        url="",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.STANDARD,
        client_module="sources.municipal_gis",
        description="Nestos and Sandanski vulnerability facility exports (schools, hospitals, care homes).",
    ),
    SourceReference(
        id="osm",
        name="OpenStreetMap",
        url="https://openstreetmap.org",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.osm",
        description="Open geospatial features (Overpass + Nominatim APIs).",
    ),
    SourceReference(
        id="openeo",
        name="openEO",
        url="https://openeo.org/",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.openeo",
        description="Copernicus Data Space batch processing for Sentinel indicators.",
    ),
    SourceReference(
        id="copernicus-dataspace",
        name="Sentinel-2 & Sentinel-5P",
        url="https://dataspace.copernicus.eu",
        category=SourceCategory.GEOSPATIAL,
        kind=SourceKind.EXTERNAL_API,
        client_module="sources.copernicus",
        description="Copernicus Data Space STAC catalog for Sentinel products.",
    ),
    # Legal & Regulation
    SourceReference(
        id="eu-ai-act",
        name="EU AI Act",
        url="https://artificialintelligenceact.eu/the-act/",
        category=SourceCategory.REGULATION,
        kind=SourceKind.REGULATION,
        description="Regulatory framework for GeoTwin AI governance.",
    ),
)

REFERENCES_BY_ID: dict[str, SourceReference] = {ref.id: ref for ref in REFERENCES}


def list_references(*, kind: SourceKind | None = None) -> list[SourceReference]:
    if kind is None:
        return list(REFERENCES)
    return [ref for ref in REFERENCES if ref.kind == kind]


def get_reference(source_id: str) -> SourceReference | None:
    return REFERENCES_BY_ID.get(source_id)


def external_api_sources() -> list[SourceReference]:
    return list_references(kind=SourceKind.EXTERNAL_API)
