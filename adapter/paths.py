"""Self-contained twin-manager.v2 path map.

Vendored copies must not import ``contract``. Keys that exist in
``contract.paths`` for major ``v1`` must match those templates.
"""

from __future__ import annotations

from typing import Any

API_VERSION = "twin-manager.v2"

# logical_key → /api/tm (or /health) template
PATHS: dict[str, str] = {
    "health": "/health",
    "descriptor": "/api/twin",
    "auth.login": "/api/tm/auth/login",
    "auth.refresh": "/api/tm/auth/refresh",
    "platform.status": "/api/tm/platform/status",
    "platform.overview": "/api/tm/platform/overview",
    "platform.data_health": "/api/tm/platform/data-health",
    "platform.options": "/api/tm/platform/options",
    "platform.analytics": "/api/tm/platform/analytics",
    "platform.reports": "/api/tm/platform/reports",
    "platform.reports_generate": "/api/tm/platform/reports/generate",
    "sources.list": "/api/tm/sources",
    "sources.registry": "/api/tm/sources/registry",
    "sources.health": "/api/tm/sources/{source_id}/health",
    "pipelines.list": "/api/tm/pipelines",
    "pipelines.run": "/api/tm/pipelines/{graph_name}",
    "pipelines.backfill": "/api/tm/pipelines/backfill",
    "pipelines.run_status": "/api/tm/pipelines/runs/{run_id}",
    "ngsi-ld.entities": "/api/tm/ngsi-ld/entities",
    "ngsi-ld.entity": "/api/tm/ngsi-ld/entities/{entity_id}",
    "ngsi-ld.entity_upsert": "/api/tm/ngsi-ld/entities/upsert",
    "ngsi-ld.entity_attrs": "/api/tm/ngsi-ld/entities/{entity_id}/attrs",
    "ngsi-ld.historization": "/api/tm/ngsi-ld/historization",
    "ngsi-ld.observations": "/api/tm/ngsi-ld/observations",
    "ngsi-ld.observations_summary": "/api/tm/ngsi-ld/observations/summary",
    "ngsi-ld.subscriptions": "/api/tm/ngsi-ld/subscriptions",
    "ngsi-ld.subscription": "/api/tm/ngsi-ld/subscriptions/{subscription_id}",
    "ngsi-ld.subscriptions_bootstrap": "/api/tm/ngsi-ld/subscriptions/bootstrap",
    "ngsi-ld.seed": "/api/tm/ngsi-ld/seed",
    "ngsi-ld.flow_test": "/api/tm/ngsi-ld/flow-test",
    "alerts.active": "/api/tm/alerts/active",
    "alerts.get": "/api/tm/alerts/{alert_id}",
    "alerts.acknowledge": "/api/tm/alerts/{alert_id}/acknowledge",
    "alerts.dismiss": "/api/tm/alerts/{alert_id}/dismiss",
    "alerts.proposals": "/api/tm/alerts/{alert_id}/proposals",
    "jobs.list": "/api/tm/jobs",
    "jobs.worker": "/api/tm/jobs/worker",
    "jobs.get": "/api/tm/jobs/{job_id}",
    "jobs.result": "/api/tm/jobs/{job_id}/result",
    "jobs.cancel": "/api/tm/jobs/{job_id}/cancel",
    "jobs.retry": "/api/tm/jobs/{job_id}/retry",
    "ml.jobs": "/api/tm/ml/jobs",
    "ml.jobs_run": "/api/tm/ml/jobs/{job_id}/run",
    "ml.jobs_runs": "/api/tm/ml/jobs/{job_id}/runs",
    "ml.jobs_run_status": "/api/tm/ml/jobs/{job_id}/runs/{run_id}",
    "ml.inference_status": "/api/tm/ml/inference/status",
    "ml.inference_run": "/api/tm/ml/inference/run",
    "ml.ops_versions": "/api/tm/ml/ops/models/{name}/versions",
    "ml.ops_promote": "/api/tm/ml/ops/models/{name}/versions/{version}/promote",
    "proposals.list": "/api/tm/proposals",
    "proposals.create": "/api/tm/proposals",
    "proposals.get": "/api/tm/proposals/{proposal_id}",
    "proposals.decide": "/api/tm/proposals/{proposal_id}/decide",
    "notifications.list": "/api/tm/notifications",
    "sharing.grants": "/api/tm/sharing/grants",
    "sharing.grants_revoke": "/api/tm/sharing/grants/{grant_id}/revoke",
    "sharing.requests": "/api/tm/sharing/requests",
    "sharing.requests_create": "/api/tm/sharing/requests",
    "sharing.requests_decide": "/api/tm/sharing/requests/{request_id}/decide",
    "catalog.datasets": "/api/tm/catalog/datasets",
    "catalog.dataset": "/api/tm/catalog/datasets/{dataset_id}",
    "map.layers": "/api/tm/map/layers",
    "map.layer": "/api/tm/map/layers/{layer_id}",
    "map.stations": "/api/tm/map/stations",
    "map.heatmap": "/api/tm/map/heatmap",
    "map.basemap": "/api/tm/map/basemap",
    "map.vectors": "/api/tm/map/vectors/{layer_id}",
    "layers.list": "/api/tm/layers",
    "map.raster_tile": "/api/tm/map/raster/{layer_id}/tiles/{z}/{x}/{y}.png",
    "files.probe": "/api/tm/files/_probe",
    "files.object": "/api/tm/files/{storage_key}",
    "scenarios.readiness": "/api/tm/scenarios/readiness",
    "scenarios.run": "/api/tm/scenarios/run",
    "scenarios.runs": "/api/tm/scenarios/runs",
    "scenarios.run_get": "/api/tm/scenarios/runs/{run_id}",
    "scenarios.compare": "/api/tm/scenarios/compare",
    "scenarios.export": "/api/tm/scenarios/runs/{run_id}/export",
    "sensitivity.run": "/api/tm/sensitivity/run",
    "sensitivity.runs": "/api/tm/sensitivity/runs",
    "sensitivity.run_get": "/api/tm/sensitivity/runs/{run_id}",
    "sensitivity.export": "/api/tm/sensitivity/runs/{run_id}/export",
    "users.list": "/api/tm/admin/users",
    "users.create": "/api/tm/admin/users",
    "users.get": "/api/tm/admin/users/{username}",
    "users.patch": "/api/tm/admin/users/{username}",
    "users.reset_password": "/api/tm/admin/users/{username}/reset-password",
    "sharing.audit": "/api/tm/sharing/audit",
    "compliance.ai_notice": "/api/tm/compliance/ai-notice",
    "admin.audit_access": "/api/tm/admin/audit/access",
    "privacy.me": "/api/tm/me",
    "privacy.export": "/api/tm/privacy/me/export",
    "privacy.erasure": "/api/tm/privacy/me/erasure-request",
}


def resolve(logical_key: str, **path_params: Any) -> str:
    """Return the v2 path template, optionally interpolated."""
    try:
        template = PATHS[logical_key]
    except KeyError as exc:
        raise KeyError(f"Unknown logical route {logical_key!r}") from exc
    if path_params:
        return template.format(**path_params)
    return template
