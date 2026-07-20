"""DCAT-AP 3.0 mapping for GeoTwin open data catalog."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from cron.schedules import get_job
from sources.pilot_regions import PILOT_BBOX

DCAT_AP_PROFILE_URI = "https://data.europa.eu/def/dcat-ap/3.0"

MANIFEST_PATH = Path(__file__).resolve().parent / "datasets.yaml"

# DCAT-AP / DCT accrual periodicity vocabulary (ISO 8601 repeating intervals).
CRON_TO_ACCRUAL_PERIODICITY: dict[str, str] = {
    "0 */6 * * *": "PT6H",
    "15 */12 * * *": "PT12H",
    "30 2 * * *": "P1D",
    "0 3 * * 0": "P1W",
    "0 5 * * 1": "P1W",
    "0 4 1 * *": "P1M",
    "0 6 * * *": "P1D",
}

ACCRUAL_PERIODICITY_LABELS: dict[str, str] = {
    "PT6H": "every 6 hours",
    "PT12H": "every 12 hours",
    "P1D": "daily",
    "P1W": "weekly",
    "P1M": "monthly",
}


class AccessLevel(StrEnum):
    OPEN = "open"
    RESTRICTED = "restricted"
    CONFIDENTIAL = "confidential"


class DistributionKind(StrEnum):
    API = "api"
    GARAGE_PREFIX = "garage_prefix"
    SCORPIO_ENTITIES = "scorpio_entities"
    PROTECTED_API = "protected_api"


class Distribution(BaseModel):
    id: str
    title: str
    format: str
    media_type: str
    kind: DistributionKind
    path: str | None = None
    storage_prefix: str | None = None
    entity_type: str | None = None


class Publisher(BaseModel):
    name: str
    uri: str
    contact_email: str


class DatasetManifest(BaseModel):
    id: str
    name: str
    title: str
    title_el: str | None = None
    description: str
    upstream_source: str
    upstream_url: str
    license_id: str
    license_uri: str
    access_level: AccessLevel
    owner_pilot: str | None = None
    policy_id: str | None = None
    pipeline_graph: str | None = None
    pipeline_job_id: str | None = None
    themes: list[str] = Field(default_factory=list)
    formats: list[str] = Field(default_factory=list)
    pilot_cases: list[str] = Field(default_factory=list)
    ngsi_entity_type: str | None = None
    storage_prefix: str | None = None
    # PD1 / GDPR legal metadata (required for compliance validation).
    legal_basis: str = "Art. 6(1)(e) public task"
    contains_pii: bool = False
    retention_days: int | None = None
    cross_border: bool = False
    ai_generated: bool = False
    model_card: dict[str, Any] | None = None
    distributions: list[Distribution] = Field(default_factory=list)

    @property
    def cron_schedule(self) -> str | None:
        if not self.pipeline_job_id:
            return None
        job = get_job(self.pipeline_job_id)
        return job.schedule if job else None

    @property
    def accrual_periodicity(self) -> str | None:
        schedule = self.cron_schedule
        if not schedule:
            return None
        return CRON_TO_ACCRUAL_PERIODICITY.get(schedule)

    @property
    def update_frequency_label(self) -> str | None:
        periodicity = self.accrual_periodicity
        if not periodicity:
            return None
        return ACCRUAL_PERIODICITY_LABELS.get(periodicity, periodicity)


class CatalogManifest(BaseModel):
    publisher: Publisher
    datasets: list[DatasetManifest]


class CatalogSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias="API_PUBLIC_URL",
    )
    scorpio_url: str = Field(default="http://localhost:9090", validation_alias="SCORPIO_URL")
    garage_web_public_endpoint: str = Field(
        default="http://localhost:3902",
        validation_alias="GARAGE_WEB_PUBLIC_ENDPOINT",
    )


@lru_cache
def get_catalog_settings() -> CatalogSettings:
    return CatalogSettings()


def load_manifest(path: Path | None = None) -> CatalogManifest:
    manifest_path = path or MANIFEST_PATH
    raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    return CatalogManifest.model_validate(raw)


def spatial_coverage_wkt() -> str:
    return (
        f"POLYGON(({PILOT_BBOX.west} {PILOT_BBOX.south}, "
        f"{PILOT_BBOX.east} {PILOT_BBOX.south}, "
        f"{PILOT_BBOX.east} {PILOT_BBOX.north}, "
        f"{PILOT_BBOX.west} {PILOT_BBOX.north}, "
        f"{PILOT_BBOX.west} {PILOT_BBOX.south}))"
    )


def _open_api_url(
    cfg: CatalogSettings,
    path: str,
    *,
    dataset: DatasetManifest | None = None,
) -> str:
    """Map catalog API distribution paths to public open-data endpoints."""
    base = cfg.api_public_url.rstrip("/")
    normalized = path.lstrip("/")
    entity_type = dataset.ngsi_entity_type if dataset else None

    if normalized == "api/ngsi-ld/entities":
        url = f"{base}/api/open/ngsi-ld/entities"
        if entity_type:
            return f"{url}?type={entity_type}"
        return url
    if normalized == "api/ngsi-ld/history":
        url = f"{base}/api/open/ngsi-ld/history"
        if entity_type:
            return f"{url}?entity_type={entity_type}"
        return url
    if normalized == "api/layers":
        return f"{base}/api/open/layers"
    if normalized.startswith("open/"):
        return f"{base}/api/{normalized}"

    return f"{base}/{normalized}"


def resolve_distribution_url(
    distribution: Distribution,
    *,
    dataset: DatasetManifest | None = None,
    settings: CatalogSettings | None = None,
) -> str:
    cfg = settings or get_catalog_settings()
    if distribution.kind == DistributionKind.API:
        path = distribution.path or ""
        return _open_api_url(cfg, path, dataset=dataset)
    if distribution.kind == DistributionKind.SCORPIO_ENTITIES:
        base = cfg.scorpio_url.rstrip("/")
        if distribution.entity_type:
            return f"{base}/ngsi-ld/v1/entities?type={distribution.entity_type}"
        return f"{base}/ngsi-ld/v1/entities"
    if distribution.kind == DistributionKind.GARAGE_PREFIX:
        if dataset is None:
            raise ValueError("dataset is required for garage_prefix distributions")
        return (
            f"{cfg.api_public_url.rstrip('/')}"
            f"/api/catalog/datasets/{dataset.id}/sidecars"
        )
    if distribution.kind == DistributionKind.PROTECTED_API:
        if dataset is None:
            raise ValueError("dataset is required for protected_api distributions")
        return (
            f"{cfg.api_public_url.rstrip('/')}"
            f"/api/sharing/datasets/{dataset.id}/distribution/{distribution.id}"
        )
    raise ValueError(f"Unsupported distribution kind: {distribution.kind}")


def to_dcat_dataset(dataset: DatasetManifest) -> dict[str, Any]:
    """Return a DCAT-AP-oriented dataset document (for validation and export)."""
    from catalog.prov import dcat_provenance_links

    distributions = [
        {
            "@type": "dcat:Distribution",
            "dct:title": dist.title,
            "dcat:accessURL": resolve_distribution_url(dist, dataset=dataset),
            "dcat:mediaType": dist.media_type,
            "dct:format": dist.format,
        }
        for dist in dataset.distributions
    ]
    payload: dict[str, Any] = {
        "@context": {
            "dct": "http://purl.org/dc/terms/",
            "dcat": "http://www.w3.org/ns/dcat#",
            "geotwin": "https://geotwin.local/vocab/",
            "odrl": "http://www.w3.org/ns/odrl/2/",
            "prov": "http://www.w3.org/ns/prov#",
        },
        "@type": "dcat:Dataset",
        "dct:identifier": dataset.id,
        "dct:title": dataset.title,
        "dct:description": dataset.description.strip(),
        "dct:license": dataset.license_uri,
        "dct:publisher": {
            "@type": "foaf:Agent",
            "foaf:name": "GeoTwin-ELBG",
        },
        "dcat:theme": dataset.themes,
        "dcat:distribution": distributions,
        "geotwin:accessLevel": dataset.access_level.value,
        "geotwin:upstreamSource": dataset.upstream_source,
        "geotwin:legalBasis": dataset.legal_basis,
        "geotwin:containsPii": dataset.contains_pii,
        "geotwin:crossBorder": dataset.cross_border,
        "geotwin:aiGenerated": dataset.ai_generated,
    }
    if dataset.retention_days is not None:
        payload["geotwin:retentionDays"] = dataset.retention_days
    if dataset.model_card:
        payload["geotwin:modelCard"] = dataset.model_card
    if dataset.accrual_periodicity:
        payload["dct:accrualPeriodicity"] = dataset.accrual_periodicity
    if dataset.pipeline_graph:
        payload["geotwin:pipelineGraph"] = dataset.pipeline_graph
    if dataset.owner_pilot:
        payload["geotwin:ownerPilot"] = dataset.owner_pilot
    if dataset.policy_id:
        payload["odrl:hasPolicy"] = f"https://geotwin.local/policies/{dataset.policy_id}"
    payload.update(dcat_provenance_links(dataset))
    return payload


def to_dcat_catalog(manifest: CatalogManifest | None = None) -> dict[str, Any]:
    """Return a DCAT-AP 3.0 catalog document for all open datasets."""
    data = manifest or load_manifest()
    open_datasets = [ds for ds in data.datasets if ds.access_level == AccessLevel.OPEN]
    return {
        "@context": {
            "dct": "http://purl.org/dc/terms/",
            "dcat": "http://www.w3.org/ns/dcat#",
            "foaf": "http://xmlns.com/foaf/0.1/",
            "geotwin": "https://geotwin.local/vocab/",
            "prov": "http://www.w3.org/ns/prov#",
        },
        "@type": "dcat:Catalog",
        "dct:title": f"{data.publisher.name} Open Data Catalog",
        "dct:description": "Federated metadata for GeoTwin-ELBG ingestion pipelines.",
        "dct:publisher": {
            "@type": "foaf:Agent",
            "foaf:name": data.publisher.name,
            "foaf:homepage": data.publisher.uri,
        },
        "dct:conformsTo": DCAT_AP_PROFILE_URI,
        "dcat:dataset": [to_dcat_dataset(ds) for ds in open_datasets],
    }


def filter_datasets(
    datasets: list[DatasetManifest],
    *,
    q: str | None = None,
    theme: str | None = None,
    format_: str | None = None,
    pilot_case: str | None = None,
    upstream_source: str | None = None,
    access_levels: set[AccessLevel] | None = None,
) -> list[DatasetManifest]:
    """Filter datasets by search query and facet parameters."""
    result = datasets
    if access_levels is not None:
        result = [ds for ds in result if ds.access_level in access_levels]
    if theme:
        result = [ds for ds in result if theme in ds.themes]
    if format_:
        result = [ds for ds in result if format_ in ds.formats]
    if pilot_case:
        result = [ds for ds in result if pilot_case in ds.pilot_cases]
    if upstream_source:
        needle = upstream_source.casefold()
        result = [ds for ds in result if needle in ds.upstream_source.casefold()]
    if q:
        needle = q.casefold()
        result = [
            ds
            for ds in result
            if needle in ds.title.casefold()
            or (ds.title_el and needle in ds.title_el.casefold())
            or needle in ds.description.casefold()
            or needle in ds.upstream_source.casefold()
        ]
    return result


def validate_manifest_schedules(manifest: CatalogManifest) -> list[str]:
    """Return list of schedule mismatches between manifest and cron/schedules.py."""
    errors: list[str] = []
    for dataset in manifest.datasets:
        if not dataset.pipeline_job_id:
            continue
        job = get_job(dataset.pipeline_job_id)
        if job is None:
            errors.append(f"{dataset.id}: unknown pipeline_job_id {dataset.pipeline_job_id}")
            continue
        if job.graph != dataset.pipeline_graph:
            errors.append(
                f"{dataset.id}: pipeline_graph {dataset.pipeline_graph!r} "
                f"!= cron graph {job.graph!r}",
            )
        if dataset.cron_schedule and dataset.cron_schedule not in CRON_TO_ACCRUAL_PERIODICITY:
            errors.append(
                f"{dataset.id}: cron {dataset.cron_schedule!r} has no accrual mapping",
            )
    return errors


def list_datasets(manifest: CatalogManifest | None = None) -> list[DatasetManifest]:
    data = manifest or load_manifest()
    return list(data.datasets)


def get_dataset(dataset_id: str, manifest: CatalogManifest | None = None) -> DatasetManifest | None:
    data = manifest or load_manifest()
    for dataset in data.datasets:
        if dataset.id == dataset_id or dataset.name == dataset_id:
            return dataset
        if dataset.pipeline_job_id == dataset_id or dataset.pipeline_graph == dataset_id:
            return dataset
    return None


def open_ngsi_entity_types(manifest: CatalogManifest | None = None) -> set[str]:
    """NGSI entity types published as open data (safe for /api/open/*)."""
    types: set[str] = set()
    for dataset in list_datasets(manifest):
        if dataset.access_level != AccessLevel.OPEN:
            continue
        if dataset.ngsi_entity_type:
            types.add(dataset.ngsi_entity_type)
    return types


def dataset_for_storage_prefix(storage_key: str) -> DatasetManifest | None:
    """Resolve a Garage storage key to the longest matching catalog dataset."""
    best: DatasetManifest | None = None
    best_len = -1
    for dataset in list_datasets():
        prefix = dataset.storage_prefix
        if not prefix:
            continue
        normalized = prefix.rstrip("/") + "/"
        if storage_key.startswith(normalized) or storage_key == prefix.rstrip("/"):
            if len(prefix) > best_len:
                best = dataset
                best_len = len(prefix)
    if storage_key.startswith("reports/"):
        parts = storage_key.split("/")
        if len(parts) >= 2:
            pilot = parts[1]
            for dataset in list_datasets():
                if dataset.owner_pilot == pilot and dataset.storage_prefix == f"reports/{pilot}":
                    return dataset
    return best
