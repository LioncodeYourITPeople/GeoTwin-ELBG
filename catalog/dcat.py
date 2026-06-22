"""DCAT-AP 3.0 mapping and CKAN package conversion for GeoTwin datasets."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from cron.schedules import get_job
from sources.pilot_regions import PILOT_BBOX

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
    pipeline_graph: str | None = None
    pipeline_job_id: str | None = None
    themes: list[str] = Field(default_factory=list)
    formats: list[str] = Field(default_factory=list)
    pilot_cases: list[str] = Field(default_factory=list)
    ngsi_entity_type: str | None = None
    storage_prefix: str | None = None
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

    ckan_base_url: str | None = Field(default=None, validation_alias="CKAN_BASE_URL")
    ckan_api_key: str | None = Field(default=None, validation_alias="CKAN_API_KEY")
    ckan_org: str = Field(default="geotwin", validation_alias="CKAN_ORG")
    api_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias="API_PUBLIC_URL",
    )
    scorpio_url: str = Field(default="http://localhost:9090", validation_alias="SCORPIO_URL")
    garage_web_public_endpoint: str = Field(
        default="http://localhost:3902",
        validation_alias="GARAGE_WEB_PUBLIC_ENDPOINT",
    )
    garage_web_host: str = Field(
        default="geotwin-media.web.garage.localhost",
        validation_alias="GARAGE_WEB_HOST",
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


def build_garage_prefix_url(settings: CatalogSettings, storage_prefix: str) -> str:
    endpoint = settings.garage_web_public_endpoint.rstrip("/")
    prefix = storage_prefix.strip("/")
    return f"{endpoint}/{settings.garage_web_host}/{prefix}/"


def resolve_distribution_url(
    distribution: Distribution,
    *,
    settings: CatalogSettings | None = None,
) -> str:
    cfg = settings or get_catalog_settings()
    if distribution.kind == DistributionKind.API:
        path = (distribution.path or "").lstrip("/")
        return f"{cfg.api_public_url.rstrip('/')}/{path}"
    if distribution.kind == DistributionKind.SCORPIO_ENTITIES:
        base = cfg.scorpio_url.rstrip("/")
        if distribution.entity_type:
            return f"{base}/ngsi-ld/v1/entities?type={distribution.entity_type}"
        return f"{base}/ngsi-ld/v1/entities"
    if distribution.kind == DistributionKind.GARAGE_PREFIX:
        prefix = distribution.storage_prefix or ""
        return build_garage_prefix_url(cfg, prefix)
    raise ValueError(f"Unsupported distribution kind: {distribution.kind}")


def to_dcat_dataset(dataset: DatasetManifest) -> dict[str, Any]:
    """Return a DCAT-AP-oriented dataset document (for validation and export)."""
    distributions = [
        {
            "@type": "dcat:Distribution",
            "dct:title": dist.title,
            "dcat:accessURL": resolve_distribution_url(dist),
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
    }
    if dataset.accrual_periodicity:
        payload["dct:accrualPeriodicity"] = dataset.accrual_periodicity
    if dataset.pipeline_graph:
        payload["geotwin:pipelineGraph"] = dataset.pipeline_graph
    return payload


def to_ckan_package_dict(
    dataset: DatasetManifest,
    *,
    owner_org: str,
    settings: CatalogSettings | None = None,
) -> dict[str, Any]:
    cfg = settings or get_catalog_settings()
    notes = dataset.description.strip()
    if dataset.title_el:
        notes = f"{dataset.title_el}\n\n{notes}"

    extras: list[dict[str, str]] = [
        {"key": "dcat_identifier", "value": dataset.id},
        {"key": "upstream_source", "value": dataset.upstream_source},
        {"key": "upstream_url", "value": dataset.upstream_url},
        {"key": "license_uri", "value": dataset.license_uri},
        {"key": "access_level", "value": dataset.access_level.value},
        {"key": "spatial", "value": spatial_coverage_wkt()},
        {"key": "pilot_case", "value": ",".join(dataset.pilot_cases)},
        {"key": "dcat_profile", "value": "DCAT-AP-3.0"},
    ]
    if dataset.pipeline_graph:
        extras.append({"key": "pipeline_graph", "value": dataset.pipeline_graph})
    if dataset.cron_schedule:
        extras.append({"key": "update_frequency", "value": dataset.cron_schedule})
    if dataset.accrual_periodicity:
        extras.append({"key": "accrual_periodicity", "value": dataset.accrual_periodicity})
    if dataset.update_frequency_label:
        extras.append(
            {"key": "update_frequency_label", "value": dataset.update_frequency_label},
        )
    if dataset.ngsi_entity_type:
        extras.append({"key": "ngsi_entity_type", "value": dataset.ngsi_entity_type})
    if dataset.themes:
        extras.append({"key": "dcat_theme", "value": ",".join(dataset.themes)})

    return {
        "name": dataset.name,
        "title": dataset.title,
        "notes": notes,
        "owner_org": owner_org,
        "license_id": dataset.license_id,
        "private": dataset.access_level != AccessLevel.OPEN,
        "tags": [{"name": theme.lower()} for theme in dataset.themes]
        + [{"name": case} for case in dataset.pilot_cases],
        "extras": extras,
    }


def to_ckan_resource_dict(
    dataset: DatasetManifest,
    distribution: Distribution,
    *,
    settings: CatalogSettings | None = None,
) -> dict[str, Any]:
    url = resolve_distribution_url(distribution, settings=settings)
    return {
        "name": distribution.title,
        "description": f"{dataset.upstream_source} — {distribution.format}",
        "url": url,
        "format": distribution.format,
        "mimetype": distribution.media_type,
        "resource_type": "api" if distribution.kind == DistributionKind.API else "file",
        "url_type": "url",
    }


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
