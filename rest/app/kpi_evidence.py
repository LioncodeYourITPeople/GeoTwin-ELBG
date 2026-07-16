"""Aggregate KPI counters for M9/M18 consortium reporting evidence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from catalog.dcat import AccessLevel, list_datasets
from cron.schedules import INGESTION_JOBS
from db.models.ml_inference import MlInferenceRun
from db.models.ml_scenario import MlScenarioRun
from db.models.proposal import Proposal
from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.sensitivity.runs import list_sensitivity_studies
from pipelines.run import list_graph_names

from app.platform_overview import _artifact_ready, _lstm_ready


class KpiEvidenceItem(BaseModel):
    id: str
    label: str
    value: int | float | str
    period: str | None = None
    target: str | None = None
    detail: str | None = None


class KpiRepositoryAssets(BaseModel):
    open_datasets: int
    pipeline_graphs: int
    ingestion_jobs: int
    ml_artifacts_ready: int
    ml_artifacts_total: int = 3


class KpiEvidenceResponse(BaseModel):
    generated_at: datetime
    kpis: list[KpiEvidenceItem] = Field(default_factory=list)
    repository_assets: KpiRepositoryAssets


async def _count_inference_runs(session: AsyncSession, *, since: datetime) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(MlInferenceRun)
        .where(
            MlInferenceRun.started_at >= since,
            MlInferenceRun.status.in_(("success", "partial")),
        ),
    )
    return int(result.scalar_one())


async def _count_scenario_runs(session: AsyncSession, *, since: datetime | None = None) -> int:
    query = select(func.count()).select_from(MlScenarioRun)
    if since is not None:
        query = query.where(
            MlScenarioRun.started_at >= since,
            MlScenarioRun.status.in_(("success", "partial")),
        )
    else:
        query = query.where(MlScenarioRun.status.in_(("success", "partial")))
    result = await session.execute(query)
    return int(result.scalar_one())


async def _count_alerts(session: AsyncSession, *, since: datetime) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(Proposal)
        .where(
            Proposal.source_type == "inference_alert",
            Proposal.created_at >= since,
        ),
    )
    return int(result.scalar_one())


async def _count_sensitivity_studies(*, since: datetime | None = None) -> int:
    studies = list_sensitivity_studies(limit=500)
    if since is None:
        return len(studies)
    return sum(1 for study in studies if study.started_at >= since)


def _repository_assets() -> KpiRepositoryAssets:
    artifacts = [
        training_dataset_dir() / "dataset_manifest.json",
        lstm_model_dir() / "prediction_manifest.json",
        random_forest_model_dir() / "model.joblib",
    ]
    ready = sum(1 for path in artifacts if _artifact_ready(path))
    if not _lstm_ready() and _artifact_ready(lstm_model_dir() / "best_model.pt"):
        ready = max(ready, 1)
    return KpiRepositoryAssets(
        open_datasets=sum(1 for ds in list_datasets() if ds.access_level == AccessLevel.OPEN),
        pipeline_graphs=len(list_graph_names()),
        ingestion_jobs=len(INGESTION_JOBS),
        ml_artifacts_ready=ready,
    )


async def build_kpi_evidence(session: AsyncSession, _user: User) -> KpiEvidenceResponse:
    now = datetime.now(UTC)
    month_ago = now - timedelta(days=30)
    quarter_ago = now - timedelta(days=90)

    forecasts_month = await _count_inference_runs(session, since=month_ago)
    alerts_quarter = await _count_alerts(session, since=quarter_ago)
    whatif_runs_total = await _count_scenario_runs(session)
    whatif_runs_quarter = await _count_scenario_runs(session, since=quarter_ago)
    sensitivity_total = await _count_sensitivity_studies()
    sensitivity_quarter = await _count_sensitivity_studies(since=quarter_ago)

    kpis = [
        KpiEvidenceItem(
            id="forecasts_per_month",
            label="ML inference runs (forecasts)",
            value=forecasts_month,
            period="last_30_days",
            target="Service 1 — recurring forecast publication",
            detail="Successful or partial ml_inference_runs rows in the last 30 days.",
        ),
        KpiEvidenceItem(
            id="alerts_per_quarter",
            label="Risk alert proposals",
            value=alerts_quarter,
            period="last_90_days",
            target="Service 1 — automated risk notifications",
            detail="Proposals created from inference_alert sources in the last 90 days.",
        ),
        KpiEvidenceItem(
            id="whatif_runs_total",
            label="What-if scenario runs",
            value=whatif_runs_total,
            period="all_time",
            target="Service 2 — policy scenario support",
        ),
        KpiEvidenceItem(
            id="whatif_runs_quarter",
            label="What-if scenario runs",
            value=whatif_runs_quarter,
            period="last_90_days",
            target="Service 2 — policy scenario support",
        ),
        KpiEvidenceItem(
            id="sensitivity_studies_total",
            label="Sensitivity studies",
            value=sensitivity_total,
            period="all_time",
            target="Service 2 — policy lever ranking",
        ),
        KpiEvidenceItem(
            id="sensitivity_studies_quarter",
            label="Sensitivity studies",
            value=sensitivity_quarter,
            period="last_90_days",
            target="Service 2 — policy lever ranking",
        ),
    ]

    return KpiEvidenceResponse(
        generated_at=now,
        kpis=kpis,
        repository_assets=_repository_assets(),
    )
