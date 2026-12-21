"""Tests for W3C PROV-O catalog and inference lineage."""

from __future__ import annotations

from datetime import UTC, datetime

from catalog.dcat import get_dataset, to_dcat_dataset
from catalog.prov import (
    InferenceProvenance,
    attach_entity_provenance,
    dataset_provenance,
)
from fastapi.testclient import TestClient
from ml.inference.lstm import ForecastPoint
from ml.inference.publish import forecast_entity
from ml.ops.models import MODEL_LSTM_FORECAST

from app.main import app


def test_dataset_provenance_pipeline_and_upstream():
    dataset = get_dataset("geotwin-cams-air-quality")
    assert dataset is not None
    bundle = dataset_provenance(dataset)
    assert bundle["@type"] == "prov:Bundle"
    assert bundle["geotwin:datasetId"] == "geotwin-cams-air-quality"
    type_labels: list[str] = []
    for node in bundle["@graph"]:
        node_type = node.get("@type")
        if isinstance(node_type, list):
            type_labels.extend(node_type)
        elif isinstance(node_type, str):
            type_labels.append(node_type)
    assert "prov:Entity" in type_labels
    assert "prov:Activity" in type_labels
    assert "prov:Agent" in type_labels
    activity = next(
        node for node in bundle["@graph"] if node.get("@type") == "prov:Activity"
    )
    assert activity["geotwin:pipelineGraph"] == dataset.pipeline_graph


def test_dataset_provenance_model_card_agent():
    dataset = get_dataset("geotwin-model-card-lstm")
    assert dataset is not None
    bundle = dataset_provenance(dataset)
    agents = [
        node
        for node in bundle["@graph"]
        if isinstance(node.get("@type"), list) and "prov:SoftwareAgent" in node["@type"]
    ]
    assert agents
    assert agents[0]["foaf:name"] == "lstm-forecast"


def test_dcat_dataset_includes_prov_links():
    dataset = get_dataset("geotwin-cams-air-quality")
    assert dataset is not None
    doc = to_dcat_dataset(dataset)
    assert "prov" in doc["@context"]
    assert "prov:wasDerivedFrom" in doc
    assert "prov:wasGeneratedBy" in doc
    assert doc["geotwin:provenance"].endswith(
        "/api/catalog/datasets/geotwin-cams-air-quality/provenance",
    )


def test_catalog_provenance_api():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-cams-air-quality/provenance")
    assert response.status_code == 200
    payload = response.json()
    assert payload["@type"] == "prov:Bundle"
    assert payload["geotwin:datasetId"] == "geotwin-cams-air-quality"


def test_forecast_entity_includes_provenance_properties():
    point = ForecastPoint(
        pilot_case="nestos",
        horizon_hours=48,
        pm25=42.0,
        no2=30.0,
        pm10=None,
        o3=None,
        origin_at=datetime(2025, 6, 1, tzinfo=UTC),
        forecast_at=datetime(2025, 6, 3, tzinfo=UTC),
        longitude=24.692,
        latitude=41.129,
        municipality="Nestos",
        country_code="GR",
    )
    prov = InferenceProvenance.create(
        run_id="run-test-1",
        model_name=MODEL_LSTM_FORECAST,
        model_version="v1",
        software_commit="abc123",
    )
    entity = forecast_entity(point, provenance=prov)
    assert entity["generatedByRun"]["value"] == "run-test-1"
    assert entity["modelVersion"]["value"] == "v1"
    assert entity["modelName"]["value"] == MODEL_LSTM_FORECAST
    assert entity["softwareCommit"]["value"] == "abc123"
    assert entity["provenance"]["value"]["prov:wasGeneratedBy"]["geotwin:runId"] == "run-test-1"


def test_attach_entity_provenance_noop_without_context():
    entity = {"id": "urn:test"}
    assert attach_entity_provenance(entity, None) is entity
    assert "generatedByRun" not in entity
