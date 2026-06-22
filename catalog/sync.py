"""Synchronize GeoTwin dataset manifest to CKAN."""

from __future__ import annotations

import argparse
import logging
import os
import sys

import httpx

from catalog.ckan_client import CkanClient, CkanError
from catalog.dcat import (
    DatasetManifest,
    get_catalog_settings,
    get_dataset,
    list_datasets,
    load_manifest,
    to_ckan_package_dict,
    to_ckan_resource_dict,
    validate_manifest_schedules,
)

logger = logging.getLogger(__name__)


def sync_dataset(
    client: CkanClient,
    dataset: DatasetManifest,
    *,
    owner_org: str,
    dry_run: bool = False,
) -> None:
    package = to_ckan_package_dict(dataset, owner_org=owner_org)
    resources = [
        to_ckan_resource_dict(dataset, distribution) for distribution in dataset.distributions
    ]

    if dry_run:
        logger.info("[dry-run] Would upsert package %s with %d resources", dataset.name, len(resources))
        return

    client.upsert_package(package)
    for resource in resources:
        client.upsert_resource(dataset.name, resource)
    logger.info("Synced dataset %s (%d resources)", dataset.name, len(resources))


def sync_all(
    *,
    dataset_id: str | None = None,
    dry_run: bool = False,
) -> int:
    manifest = load_manifest()
    schedule_errors = validate_manifest_schedules(manifest)
    if schedule_errors:
        for error in schedule_errors:
            logger.error("Manifest schedule error: %s", error)
        return 1

    settings = get_catalog_settings()
    if dry_run:
        client = None
    else:
        try:
            client = CkanClient.from_settings(settings)
            client.status_show()
        except (CkanError, httpx.HTTPError) as exc:  # type: ignore[name-defined]
            logger.error("CKAN unavailable: %s", exc)
            return 1

    if dataset_id:
        dataset = get_dataset(dataset_id, manifest)
        if dataset is None:
            logger.error("Unknown dataset: %s", dataset_id)
            return 1
        datasets = [dataset]
    else:
        datasets = list_datasets(manifest)

    for dataset in datasets:
        if dry_run:
            sync_dataset(
                client,  # type: ignore[arg-type]
                dataset,
                owner_org=settings.ckan_org,
                dry_run=True,
            )
        else:
            sync_dataset(
                client,  # type: ignore[arg-type]
                dataset,
                owner_org=settings.ckan_org,
                dry_run=False,
            )

    return 0


def maybe_sync_after_pipeline(graph_name: str) -> None:
    """Non-blocking catalog sync hook for ingestion pipelines."""
    if os.environ.get("PIPELINES_CATALOG_SYNC", "").lower() not in {"1", "true", "yes"}:
        return

    settings = get_catalog_settings()
    if not settings.ckan_base_url or not settings.ckan_api_key:
        logger.warning("PIPELINES_CATALOG_SYNC enabled but CKAN is not configured")
        return

    dataset = get_dataset(graph_name)
    if dataset is None:
        logger.debug("No catalog entry for pipeline graph %s", graph_name)
        return

    try:
        client = CkanClient.from_settings(settings)
        sync_dataset(client, dataset, owner_org=settings.ckan_org)
    except Exception as exc:
        logger.warning("Catalog sync failed for %s: %s", graph_name, exc)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sync GeoTwin datasets to CKAN")
    parser.add_argument("--all", action="store_true", help="Sync all datasets from manifest")
    parser.add_argument("--dataset", help="Sync one dataset id, name, or pipeline graph")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without calling CKAN")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.all and not args.dataset:
        parser.error("Specify --all or --dataset")

    return sync_all(dataset_id=args.dataset if not args.all else None, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
