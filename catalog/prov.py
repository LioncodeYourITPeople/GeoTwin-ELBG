"""W3C PROV-O lineage fragments for catalog datasets and ML outputs.

Partial MIM8 support: compact JSON-LD graphs (no triple store). Full LDES
and post-pilot municipality extensions remain out of scope.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from catalog.dcat import CatalogSettings, DatasetManifest, get_catalog_settings
from ml.ops.lineage import git_commit

PROV_NS = "http://www.w3.org/ns/prov#"
GEOTWIN_NS = "https://geotwin.local/vocab/"
PROV_CONTEXT: dict[str, str] = {
    "prov": PROV_NS,
    "dct": "http://purl.org/dc/terms/",
    "foaf": "http://xmlns.com/foaf/0.1/",
    "geotwin": GEOTWIN_NS,
}

AGENT_PLATFORM = "https://geotwin.local/agents/GeoTwin-ELBG"
AGENT_PLATFORM_NAME = "GeoTwin-ELBG"


@dataclass(frozen=True, slots=True)
class InferenceProvenance:
    """Lineage context attached to published inference entities."""

    run_id: str
    model_name: str
    model_version: str
    software_commit: str | None = None

    @classmethod
    def create(
        cls,
        *,
        run_id: str,
        model_name: str,
        model_version: str,
        software_commit: str | None = None,
    ) -> InferenceProvenance:
        return cls(
            run_id=run_id,
            model_name=model_name,
            model_version=model_version,
            software_commit=software_commit if software_commit is not None else git_commit(),
        )


def _dataset_entity_id(dataset_id: str) -> str:
    return f"https://geotwin.local/datasets/{dataset_id}"


def _activity_id(kind: str, local: str) -> str:
    return f"https://geotwin.local/activities/{kind}/{local}"


def _upstream_entity_id(upstream_source: str) -> str:
    slug = upstream_source.strip().lower().replace(" ", "-")
    return f"https://geotwin.local/entities/upstream/{slug}"


def _model_agent_id(model_name: str) -> str:
    return f"https://geotwin.local/agents/models/{model_name}"


def dataset_provenance(dataset: DatasetManifest) -> dict[str, Any]:
    """Build a PROV-O JSON-LD document for a catalog dataset."""
    entity_id = _dataset_entity_id(dataset.id)
    graph: list[dict[str, Any]] = [
        {
            "@id": entity_id,
            "@type": "prov:Entity",
            "dct:identifier": dataset.id,
            "dct:title": dataset.title,
            "prov:wasAttributedTo": {"@id": AGENT_PLATFORM},
        },
        {
            "@id": AGENT_PLATFORM,
            "@type": ["prov:Agent", "prov:Organization"],
            "foaf:name": AGENT_PLATFORM_NAME,
        },
    ]

    entity = graph[0]
    if dataset.upstream_source:
        upstream_id = _upstream_entity_id(dataset.upstream_source)
        entity["prov:wasDerivedFrom"] = {"@id": upstream_id}
        graph.append(
            {
                "@id": upstream_id,
                "@type": "prov:Entity",
                "dct:title": dataset.upstream_source,
                "foaf:homepage": dataset.upstream_url,
            },
        )

    if dataset.pipeline_graph:
        activity_id = _activity_id("pipeline", dataset.pipeline_graph)
        entity["prov:wasGeneratedBy"] = {"@id": activity_id}
        activity: dict[str, Any] = {
            "@id": activity_id,
            "@type": "prov:Activity",
            "dct:title": f"Bonobo pipeline {dataset.pipeline_graph}",
            "geotwin:pipelineGraph": dataset.pipeline_graph,
            "prov:wasAssociatedWith": {"@id": AGENT_PLATFORM},
        }
        if dataset.pipeline_job_id:
            activity["geotwin:pipelineJobId"] = dataset.pipeline_job_id
        if dataset.cron_schedule:
            activity["geotwin:cronSchedule"] = dataset.cron_schedule
        graph.append(activity)

    if dataset.ai_generated and dataset.model_card:
        model_name = str(dataset.model_card.get("model_name") or dataset.id)
        model_agent = _model_agent_id(model_name)
        entity["prov:wasAttributedTo"] = [
            {"@id": AGENT_PLATFORM},
            {"@id": model_agent},
        ]
        graph.append(
            {
                "@id": model_agent,
                "@type": ["prov:Agent", "prov:SoftwareAgent"],
                "foaf:name": model_name,
                "geotwin:modelCard": f"https://geotwin.local/datasets/{dataset.id}",
                "geotwin:shapAvailable": bool(dataset.model_card.get("shap_available")),
            },
        )

    if dataset.owner_pilot:
        pilot_agent = f"https://geotwin.local/agents/pilots/{dataset.owner_pilot}"
        entity["geotwin:ownerPilot"] = dataset.owner_pilot
        graph.append(
            {
                "@id": pilot_agent,
                "@type": ["prov:Agent", "prov:Organization"],
                "foaf:name": dataset.owner_pilot,
                "geotwin:pilotCase": dataset.owner_pilot,
            },
        )
        # Restricted municipal datasets are attributed to the owning pilot as well.
        existing = entity.get("prov:wasAttributedTo")
        if isinstance(existing, list):
            existing.append({"@id": pilot_agent})
        elif isinstance(existing, dict):
            entity["prov:wasAttributedTo"] = [existing, {"@id": pilot_agent}]
        else:
            entity["prov:wasAttributedTo"] = {"@id": pilot_agent}

    return {
        "@context": PROV_CONTEXT,
        "@type": "prov:Bundle",
        "dct:conformsTo": PROV_NS,
        "geotwin:datasetId": dataset.id,
        "prov:hadPrimarySource": {"@id": entity_id},
        "@graph": graph,
    }


def inference_activity_id(run_id: str) -> str:
    return _activity_id("inference", run_id)


def entity_provenance_summary(ctx: InferenceProvenance) -> dict[str, Any]:
    """Compact PROV summary stored as an NGSI-LD Property value."""
    activity = inference_activity_id(ctx.run_id)
    model_agent = _model_agent_id(ctx.model_name)
    payload: dict[str, Any] = {
        "@context": PROV_CONTEXT,
        "@type": "prov:Entity",
        "prov:wasGeneratedBy": {
            "@id": activity,
            "@type": "prov:Activity",
            "geotwin:runId": ctx.run_id,
            "prov:wasAssociatedWith": {
                "@id": model_agent,
                "@type": ["prov:Agent", "prov:SoftwareAgent"],
                "foaf:name": ctx.model_name,
                "geotwin:modelVersion": ctx.model_version,
            },
        },
        "prov:wasAttributedTo": {"@id": AGENT_PLATFORM},
    }
    if ctx.software_commit:
        payload["geotwin:softwareCommit"] = ctx.software_commit
    return payload


def ngsi_provenance_properties(ctx: InferenceProvenance) -> dict[str, Any]:
    """NGSI-LD Properties to merge onto published inference entities."""
    props: dict[str, Any] = {
        "generatedByRun": {"type": "Property", "value": ctx.run_id},
        "modelVersion": {"type": "Property", "value": ctx.model_version},
        "modelName": {"type": "Property", "value": ctx.model_name},
        "provenance": {"type": "Property", "value": entity_provenance_summary(ctx)},
    }
    if ctx.software_commit:
        props["softwareCommit"] = {"type": "Property", "value": ctx.software_commit}
    return props


def attach_entity_provenance(
    entity: dict[str, Any],
    ctx: InferenceProvenance | None,
) -> dict[str, Any]:
    """Mutate and return ``entity`` with PROV-derived Properties when ctx is set."""
    if ctx is None:
        return entity
    entity.update(ngsi_provenance_properties(ctx))
    return entity


def dcat_provenance_links(
    dataset: DatasetManifest,
    *,
    settings: CatalogSettings | None = None,
) -> dict[str, Any]:
    """Compact PROV links embedded in DCAT JSON-LD dataset documents."""
    cfg = settings or get_catalog_settings()
    links: dict[str, Any] = {
        "prov:wasAttributedTo": {"@id": AGENT_PLATFORM},
    }
    if dataset.upstream_source:
        links["prov:wasDerivedFrom"] = {"@id": _upstream_entity_id(dataset.upstream_source)}
    if dataset.pipeline_graph:
        links["prov:wasGeneratedBy"] = {
            "@id": _activity_id("pipeline", dataset.pipeline_graph),
        }
    if dataset.ai_generated and dataset.model_card:
        model_name = str(dataset.model_card.get("model_name") or dataset.id)
        links["prov:wasAttributedTo"] = [
            {"@id": AGENT_PLATFORM},
            {"@id": _model_agent_id(model_name)},
        ]
    links["geotwin:provenance"] = (
        f"{cfg.api_public_url.rstrip('/')}"
        f"/api/catalog/datasets/{dataset.id}/provenance"
    )
    return links
