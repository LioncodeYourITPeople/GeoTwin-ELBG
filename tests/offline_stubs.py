"""Stubs for API tests when Postgres is not running (GEOTWIN_INTEGRATION unset)."""

from __future__ import annotations

import os
import socket
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock

from auth.models import User
from auth.pilot_scope import (
    DashboardProfile,
    allowed_pilot_cases,
    dashboard_profile,
    extract_pilot_case,
    show_platform_operations,
)
from broker.context import GEOTWIN_ENTITY_TYPES


def integration_enabled() -> bool:
    return os.getenv("GEOTWIN_INTEGRATION") == "1"


def postgres_reachable(
    host: str = "127.0.0.1",
    port: int = 5432,
    *,
    timeout_s: float = 0.2,
) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return True
    except OSError:
        return False


def offline_mode() -> bool:
    return not integration_enabled()


class OfflineAsyncSession:
    """Minimal async session for routes that only add rows and commit."""

    def add(self, _obj: object) -> None:
        return None

    async def execute(self, *_args: Any, **_kwargs: Any) -> MagicMock:
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        result.scalar_one.return_value = None
        result.scalar_one_or_none.return_value = None
        result.all.return_value = []
        return result

    async def commit(self) -> None:
        return None

    async def flush(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def close(self) -> None:
        return None


async def offline_get_async_session() -> AsyncGenerator[OfflineAsyncSession, None]:
    yield OfflineAsyncSession()


async def stub_ping_database() -> None:
    return None


async def stub_list_active_grants(*_args: Any, **_kwargs: Any) -> list:
    return []


async def stub_fetch_job_timings(_session: Any, job_ids: list[int]) -> dict:
    return {}


async def stub_run_retention(*, dry_run: bool = False) -> dict[str, object]:
    from catalog.dcat import load_manifest
    from db.gdpr import get_retention_months

    months = get_retention_months()
    manifest = load_manifest()
    catalog_policies = [
        {
            "id": ds.id,
            "retention_days": ds.retention_days,
            "contains_pii": ds.contains_pii,
        }
        for ds in manifest.datasets
        if ds.retention_days is not None
    ]
    return {
        "dry_run": dry_run,
        "retention_months": months,
        "catalog_retention_policies": catalog_policies,
        "actions": {},
    }


async def stub_export_user_data(_session, user_sub: str) -> dict:
    exported_at = datetime.now(UTC).isoformat()
    empty: list[dict] = []
    return {
        "user_sub": user_sub,
        "exported_at": exported_at,
        "proposals_created": empty,
        "proposals_decided": empty,
        "proposals_assigned": empty,
        "comments": empty,
        "audit_events": empty,
        "data_share_requests": empty,
        "data_share_grants": empty,
        "data_share_audit_events": empty,
    }


async def stub_anonymize_user(_session, _user_sub: str) -> dict[str, int]:
    return {}


async def stub_build_kpi_evidence(_session, _user: User):
    from app.kpi_evidence import KpiEvidenceItem, KpiEvidenceResponse, _repository_assets

    now = datetime.now(UTC)
    kpis = [
        KpiEvidenceItem(
            id="forecasts_per_month",
            label="ML inference runs (forecasts)",
            value=0,
            period="last_30_days",
        ),
        KpiEvidenceItem(
            id="alerts_per_quarter",
            label="Risk alert proposals",
            value=0,
            period="last_90_days",
        ),
        KpiEvidenceItem(
            id="whatif_runs_total",
            label="What-if scenario runs",
            value=0,
            period="all_time",
        ),
        KpiEvidenceItem(
            id="whatif_runs_quarter",
            label="What-if scenario runs",
            value=0,
            period="last_90_days",
        ),
        KpiEvidenceItem(
            id="sensitivity_studies_total",
            label="Sensitivity studies",
            value=0,
            period="all_time",
        ),
        KpiEvidenceItem(
            id="sensitivity_studies_quarter",
            label="Sensitivity studies",
            value=0,
            period="last_90_days",
        ),
    ]
    return KpiEvidenceResponse(
        generated_at=now,
        kpis=kpis,
        repository_assets=_repository_assets(),
    )


async def stub_build_platform_analytics(
    _session,
    user: User,
    *,
    days: int = 30,
):
    from app.platform_analytics import (
        AnalyticsSummary,
        ChartDataPoint,
        PlatformAnalyticsResponse,
        _observations_timeline,
        resolve_analytics_window_days,
    )
    from cron.schedules import INGESTION_JOBS
    from pipelines.run import list_graph_names

    window_days = resolve_analytics_window_days(days)
    profile = dashboard_profile(user)
    pilot_cases = allowed_pilot_cases(user)
    primary_pilot = extract_pilot_case(user) if profile == DashboardProfile.MUNICIPAL else None
    include_platform = show_platform_operations(user)

    return PlatformAnalyticsResponse(
        profile=profile.value,
        allowed_pilot_cases=list(pilot_cases),
        primary_pilot_case=primary_pilot,
        window_days=window_days,
        summary=AnalyticsSummary(
            total_layers=0,
            total_historized_observations=0,
            open_datasets=0,
            live_entities=0,
            ingestion_jobs=len(INGESTION_JOBS) if include_platform else 0,
            pipeline_graphs=max(len(list_graph_names()) - 1, 0) if include_platform else 0,
            ml_artifacts_ready=0,
            ml_artifacts_total=0,
        ),
        layers_by_indicator=[],
        historized_by_entity_type=[
            ChartDataPoint(name=entity_type, value=0) for entity_type in GEOTWIN_ENTITY_TYPES
        ],
        live_by_entity_type=[
            ChartDataPoint(name=entity_type, value=0) for entity_type in GEOTWIN_ENTITY_TYPES
        ],
        observations_by_day=_observations_timeline({}, days=window_days),
        ml_artifacts=[],
        data_models=[],
        ingestion_schedules=[],
        regional_observation_trends=[],
        regional_comparison=[],
        layers_by_pilot_region=[],
        pollutant_kpis=[],
        show_platform_operations=include_platform,
    )


def apply_offline_patches(monkeypatch: Any) -> None:
    """Monkeypatch DB-backed imports used by HTTP tests."""
    if not offline_mode():
        return

    patch_targets: list[tuple[str, object]] = [
        ("db.session.ping_database", stub_ping_database),
        ("db.gdpr.export_user_data", stub_export_user_data),
        ("db.gdpr.anonymize_user", stub_anonymize_user),
        ("app.routers.me.export_user_data", stub_export_user_data),
        ("app.routers.me.anonymize_user", stub_anonymize_user),
        ("app.routers.privacy.export_user_data", stub_export_user_data),
        ("app.tm.health.ping_database", stub_ping_database),
        ("app.kpi_evidence.build_kpi_evidence", stub_build_kpi_evidence),
        ("app.routers.platform.build_kpi_evidence", stub_build_kpi_evidence),
        ("app.platform_analytics.build_platform_analytics", stub_build_platform_analytics),
        ("app.routers.platform.build_platform_analytics", stub_build_platform_analytics),
        ("app.job_timing.fetch_job_timings", stub_fetch_job_timings),
        ("sharing.workflow.list_active_grants", stub_list_active_grants),
        ("app.jobs.retention.run_retention", stub_run_retention),
        ("db.session.get_async_session", offline_get_async_session),
        ("db.fastapi.get_async_session", offline_get_async_session),
    ]
    for target, stub in patch_targets:
        monkeypatch.setattr(target, stub)