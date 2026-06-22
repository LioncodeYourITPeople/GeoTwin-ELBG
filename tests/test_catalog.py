from __future__ import annotations

from catalog.dcat import (
    get_dataset,
    load_manifest,
    to_ckan_package_dict,
    to_dcat_dataset,
    validate_manifest_schedules,
)


def test_manifest_loads_six_datasets():
    manifest = load_manifest()
    assert len(manifest.datasets) == 6
    assert manifest.publisher.name == "GeoTwin-ELBG"


def test_manifest_schedules_match_cron():
    manifest = load_manifest()
    errors = validate_manifest_schedules(manifest)
    assert errors == []


def test_cams_dataset_has_accrual_periodicity():
    dataset = get_dataset("geotwin-cams-air-quality")
    assert dataset is not None
    assert dataset.cron_schedule == "0 */6 * * *"
    assert dataset.accrual_periodicity == "PT6H"
    assert dataset.update_frequency_label == "every 6 hours"


def test_to_ckan_package_includes_required_extras():
    dataset = get_dataset("cams_demo")
    assert dataset is not None
    package = to_ckan_package_dict(dataset, owner_org="geotwin")
    assert package["name"] == "geotwin-cams-air-quality"
    assert package["license_id"] == "cc-by-4.0"
    extras = {item["key"]: item["value"] for item in package["extras"]}
    assert extras["upstream_source"] == "Copernicus CAMS"
    assert extras["update_frequency"] == "0 */6 * * *"
    assert extras["accrual_periodicity"] == "PT6H"
    assert extras["dcat_profile"] == "DCAT-AP-3.0"
    assert "spatial" in extras


def test_to_dcat_dataset_has_distributions():
    dataset = get_dataset("geotwin-osm-roads")
    assert dataset is not None
    dcat = to_dcat_dataset(dataset)
    assert dcat["dct:identifier"] == "geotwin-osm-roads"
    assert dcat["dct:accrualPeriodicity"] == "P1W"
    assert len(dcat["dcat:distribution"]) == 1


def test_get_dataset_by_pipeline_graph():
    dataset = get_dataset("sentinel_openeo")
    assert dataset is not None
    assert dataset.id == "geotwin-sentinel-indicators"
