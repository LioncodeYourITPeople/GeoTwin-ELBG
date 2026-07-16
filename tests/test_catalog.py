from __future__ import annotations

from catalog.dcat import (
    DistributionKind,
    get_dataset,
    load_manifest,
    resolve_distribution_url,
    to_dcat_catalog,
    to_dcat_dataset,
    validate_manifest_schedules,
)


def test_manifest_loads_eleven_datasets():
    manifest = load_manifest()
    assert len(manifest.datasets) == 11
    assert manifest.publisher.name == "GeoTwin-ELBG"


def test_manifest_schedules_match_cron():
    manifest = load_manifest()
    errors = validate_manifest_schedules(manifest)
    assert errors == []


def test_legal_metadata_present_on_all_datasets():
    from catalog.validate_legal_metadata import validate_legal_metadata

    assert validate_legal_metadata() == []


def test_model_cards_catalogued():
    lstm = get_dataset("geotwin-model-card-lstm")
    rf = get_dataset("geotwin-model-card-rf-risk")
    assert lstm is not None and lstm.ai_generated and lstm.model_card
    assert rf is not None and rf.ai_generated and rf.model_card
    assert lstm.model_card.get("shap_available") is False
    assert rf.model_card.get("shap_available") is False


def test_cams_dataset_has_accrual_periodicity():
    dataset = get_dataset("geotwin-cams-air-quality")
    assert dataset is not None
    assert dataset.cron_schedule == "0 */6 * * *"
    assert dataset.accrual_periodicity == "PT6H"
    assert dataset.update_frequency_label == "every 6 hours"


def test_to_dcat_catalog_has_open_datasets():
    manifest = load_manifest()
    catalog = to_dcat_catalog(manifest)
    assert catalog["@type"] == "dcat:Catalog"
    assert catalog["dct:conformsTo"]
    assert len(catalog["dcat:dataset"]) == 9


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


def test_resolve_distribution_urls_use_public_endpoints():
    dataset = get_dataset("geotwin-cams-air-quality")
    assert dataset is not None
    garage = next(d for d in dataset.distributions if d.kind == DistributionKind.GARAGE_PREFIX)
    api = next(d for d in dataset.distributions if d.kind == DistributionKind.API)
    assert resolve_distribution_url(garage, dataset=dataset).endswith(
        "/api/catalog/datasets/geotwin-cams-air-quality/sidecars",
    )
    assert resolve_distribution_url(api, dataset=dataset) == (
        "http://localhost:8000/api/open/ngsi-ld/history?entity_type=AirQualityObserved"
    )
