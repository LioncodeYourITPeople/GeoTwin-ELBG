"""Data volume and ML readiness health checks with remediation actions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from ml.whatif.readiness import ScenarioReadiness, check_scenario_readiness

DataHealthStatus = Literal["ok", "warning", "critical", "unknown"]
ActionKind = Literal["cli", "api", "link"]


@dataclass(frozen=True, slots=True)
class DataHealthAction:
    id: str
    label: str
    description: str
    kind: ActionKind
    command: str | None = None
    href: str | None = None
    api_method: str | None = None
    api_path: str | None = None
    min_role: str | None = None


@dataclass(frozen=True, slots=True)
class PilotDataCoverage:
    pilot_case: str
    historized_aq_observations: int
    live_inference_rows: int
    dataset_rows: int
    lstm_lookback_ready: bool


@dataclass(frozen=True, slots=True)
class DataHealthCheck:
    id: str
    category: Literal["ingestion", "dataset", "models", "inference"]
    label: str
    status: DataHealthStatus
    detail: str | None = None
    current: str | None = None
    required: str | None = None
    actions: tuple[DataHealthAction, ...] = ()


@dataclass(frozen=True, slots=True)
class DataHealthReport:
    overall: Literal["healthy", "degraded", "unhealthy"]
    checked_at: datetime
    pilot_cases: tuple[str, ...]
    lookback_steps: int
    checks: tuple[DataHealthCheck, ...]
    pilots: tuple[PilotDataCoverage, ...]
    scenario_ready: bool
    summary: str
    live_inference_checked: bool


_CAMS_BACKFILL = DataHealthAction(
    id="backfill-cams",
    label="Backfill CAMS air quality",
    description="Historize pollution time series into TimescaleDB (required for LSTM lookback).",
    kind="api",
    api_method="POST",
    api_path="/api/pipelines/backfill",
    command="python3 -m pipelines.backfill --sources cams",
    href="/tools",
    min_role="admin",
)

_BUILD_DATASET = DataHealthAction(
    id="build-dataset",
    label="Build training dataset",
    description="Assemble aligned train/val/test parquet splits from ingested sources.",
    kind="api",
    api_method="POST",
    api_path="/api/ml/datasets/build",
    command="make ml.build-dataset",
    href="/ml",
    min_role="admin",
)

_RUN_OSM = DataHealthAction(
    id="run-osm",
    label="Run OSM road network pipeline",
    description="Ingest OSM road counts used by traffic-reduction sensitivity levers.",
    kind="cli",
    command="make pipelines.osm",
    href="/ml",
    min_role="admin",
)

_RUN_SENTINEL = DataHealthAction(
    id="run-sentinel-openeo",
    label="Run Sentinel openEO composites",
    description="Ingest NDVI, NO₂, and aerosol rasters for greening and industrial levers.",
    kind="cli",
    command="make pipelines.sentinel-openeo",
    href="/ml",
    min_role="admin",
)

_TRAIN_LSTM = DataHealthAction(
    id="train-lstm",
    label="Train LSTM forecaster",
    description="Train and export the multi-horizon pollution forecast model.",
    kind="api",
    api_method="POST",
    api_path="/api/ml/models/lstm/train",
    command="python3 -m ml train-lstm",
    href="/ml",
    min_role="admin",
)

_TRAIN_RF = DataHealthAction(
    id="train-rf",
    label="Train Random Forest classifier",
    description="Train the health risk scoring model used in scenarios.",
    kind="api",
    api_method="POST",
    api_path="/api/ml/models/random-forest/train",
    command="make ml.train",
    href="/ml",
    min_role="admin",
)

_RUN_CAMS_PIPELINE = DataHealthAction(
    id="run-cams",
    label="Run CAMS air-quality ingestion now",
    description="Trigger the scheduled CAMS air-quality pipeline for fresh observations.",
    kind="api",
    api_method="POST",
    api_path="/api/pipelines/cams_air_quality",
    command="make cron.run-now JOB=cams",
    min_role="admin",
)

_BACKFILL_TRAINING = DataHealthAction(
    id="backfill-training",
    label="Backfill CAMS and build dataset",
    description="One-shot historization plus dataset rebuild.",
    kind="cli",
    command="make backfill.training SOURCES=cams,cams-weather",
    href="/ml",
    min_role="admin",
)


def _status_rank(status: DataHealthStatus) -> int:
    return {"ok": 0, "unknown": 1, "warning": 2, "critical": 3}[status]


def _overall_status(checks: tuple[DataHealthCheck, ...]) -> Literal["healthy", "degraded", "unhealthy"]:
    if not checks:
        return "degraded"
    worst = max(_status_rank(check.status) for check in checks)
    if worst >= _status_rank("critical"):
        return "unhealthy"
    if worst >= _status_rank("warning"):
        return "degraded"
    return "healthy"


def _pilot_summary(counts: dict[str, int], pilot_cases: tuple[str, ...]) -> str:
    return ", ".join(f"{pilot}={counts.get(pilot, 0)}" for pilot in pilot_cases)


def _historized_check(
    *,
    pilot_cases: tuple[str, ...],
    aq_counts: dict[str, int],
    lookback_steps: int,
) -> DataHealthCheck:
    min_obs = lookback_steps * 4
    summaries = _pilot_summary(aq_counts, pilot_cases)
    missing = [p for p in pilot_cases if aq_counts.get(p, 0) == 0]
    sparse = [
        p for p in pilot_cases
        if 0 < aq_counts.get(p, 0) < min_obs
    ]

    if missing:
        return DataHealthCheck(
            id="historized_air_quality",
            category="ingestion",
            label="Historized air quality",
            status="critical",
            detail=(
                "No AirQualityObserved records in TimescaleDB for "
                f"{', '.join(missing)}. Static backfill does not create pollution time series."
            ),
            current=summaries,
            required=f"≥{min_obs} observations per pilot (90 days)",
            actions=(_CAMS_BACKFILL, _BACKFILL_TRAINING, _RUN_CAMS_PIPELINE),
        )

    if sparse:
        return DataHealthCheck(
            id="historized_air_quality",
            category="ingestion",
            label="Historized air quality",
            status="warning",
            detail=f"Sparse historized pollution for {', '.join(sparse)}.",
            current=summaries,
            required=f"≥{min_obs} observations per pilot (90 days)",
            actions=(_CAMS_BACKFILL, _RUN_CAMS_PIPELINE),
        )

    return DataHealthCheck(
        id="historized_air_quality",
        category="ingestion",
        label="Historized air quality",
        status="ok",
        detail="Pollution time series present for all pilot regions.",
        current=summaries,
        required=f"≥{min_obs} observations per pilot (90 days)",
        actions=(_RUN_CAMS_PIPELINE,),
    )


def _dataset_check(readiness: ScenarioReadiness) -> DataHealthCheck:
    rows = readiness.dataset_train_rows or 0
    if not readiness.dataset_ready:
        return DataHealthCheck(
            id="training_dataset",
            category="dataset",
            label="Training dataset",
            status="critical",
            detail="No exported training parquet splits found.",
            current=f"{rows} train rows",
            required="Non-empty train.parquet",
            actions=(_BUILD_DATASET, _CAMS_BACKFILL),
        )

    return DataHealthCheck(
        id="training_dataset",
        category="dataset",
        label="Training dataset",
        status="ok",
        detail="Training dataset manifest and splits are available.",
        current=f"{rows:,} train rows",
        required="Non-empty train.parquet",
        actions=(_BUILD_DATASET,),
    )


def _model_check(
    *,
    check_id: str,
    label: str,
    ready: bool,
    model_dir: str,
    train_action: DataHealthAction,
) -> DataHealthCheck:
    if not ready:
        return DataHealthCheck(
            id=check_id,
            category="models",
            label=label,
            status="critical",
            detail=f"Model artifact not found in {model_dir}.",
            current="Missing",
            required="Exported model bundle",
            actions=(train_action, _BUILD_DATASET),
        )

    return DataHealthCheck(
        id=check_id,
        category="models",
        label=label,
        status="ok",
        detail="Model artifact is present and loadable.",
        current="Ready",
        required="Exported model bundle",
        actions=(train_action,),
    )


def _lstm_lookback_check(
    *,
    readiness: ScenarioReadiness,
    pilot_cases: tuple[str, ...],
) -> DataHealthCheck:
    lookback = readiness.lookback_steps
    live = readiness.live_rows_per_pilot
    dataset = readiness.dataset_rows_per_pilot
    live_ok = all(live.get(p, 0) >= lookback for p in pilot_cases)
    dataset_ok = all(dataset.get(p, 0) >= lookback for p in pilot_cases)

    if not readiness.live_inference_checked:
        if dataset_ok:
            return DataHealthCheck(
                id="lstm_lookback",
                category="inference",
                label="LSTM inference lookback",
                status="ok",
                detail=(
                    "Training dataset has enough aligned rows per pilot for LSTM windows. "
                    "Live alignment is verified when running scenarios."
                ),
                current=f"dataset: {_pilot_summary(dataset, pilot_cases)}",
                required=f"{lookback} aligned 6-hourly rows per pilot",
                actions=(_BUILD_DATASET, _RUN_CAMS_PIPELINE),
            )
        return DataHealthCheck(
            id="lstm_lookback",
            category="inference",
            label="LSTM inference lookback",
            status="critical",
            detail="Training dataset does not have enough rows per pilot for LSTM windows.",
            current=f"dataset: {_pilot_summary(dataset, pilot_cases)}",
            required=f"{lookback} aligned 6-hourly rows per pilot",
            actions=(_BACKFILL_TRAINING, _BUILD_DATASET),
        )

    if live_ok:
        return DataHealthCheck(
            id="lstm_lookback",
            category="inference",
            label="LSTM inference lookback",
            status="ok",
            detail="Live aligned feature frame has sufficient history for all pilots.",
            current=f"live: {_pilot_summary(live, pilot_cases)}",
            required=f"{lookback} aligned 6-hourly rows per pilot",
            actions=(_RUN_CAMS_PIPELINE,),
        )

    if dataset_ok:
        return DataHealthCheck(
            id="lstm_lookback",
            category="inference",
            label="LSTM inference lookback",
            status="warning",
            detail=(
                "Live inference lacks LSTM lookback; scenarios will use training dataset history."
            ),
            current=(
                f"live: {_pilot_summary(live, pilot_cases)}; "
                f"dataset: {_pilot_summary(dataset, pilot_cases)}"
            ),
            required=f"{lookback} aligned 6-hourly rows per pilot",
            actions=(_CAMS_BACKFILL, _BUILD_DATASET, _RUN_CAMS_PIPELINE),
        )

    return DataHealthCheck(
        id="lstm_lookback",
        category="inference",
        label="LSTM inference lookback",
        status="critical",
        detail="Neither live inference nor training dataset has enough aligned rows for LSTM windows.",
        current=(
            f"live: {_pilot_summary(live, pilot_cases)}; "
            f"dataset: {_pilot_summary(dataset, pilot_cases)}"
        ),
        required=f"{lookback} aligned 6-hourly rows per pilot",
        actions=(_BACKFILL_TRAINING, _CAMS_BACKFILL, _BUILD_DATASET),
    )


def _sensitivity_covariate_check() -> DataHealthCheck:
    from ml.sensitivity.covariates import check_sensitivity_covariate_readiness

    readiness = check_sensitivity_covariate_readiness()
    missing = [lever.label for lever in readiness.levers if not lever.ready]
    if readiness.all_ready:
        return DataHealthCheck(
            id="sensitivity_covariates",
            category="dataset",
            label="Sensitivity policy covariates",
            status="ok",
            detail="OSM and Sentinel covariates are present for all default policy levers.",
            current="All levers ready",
            required="traffic_reduction, greening, industrial_reduction",
        )

    return DataHealthCheck(
        id="sensitivity_covariates",
        category="dataset",
        label="Sensitivity policy covariates",
        status="warning",
        detail=readiness.message or f"Missing covariates for: {', '.join(missing)}.",
        current=f"{len(readiness.levers) - len(missing)}/{len(readiness.levers)} levers ready",
        required="OSM road counts + Sentinel NDVI/NO₂/aerosol in training dataset",
        actions=(_RUN_OSM, _RUN_SENTINEL, _BUILD_DATASET),
    )


def _scenario_engine_check(readiness: ScenarioReadiness) -> DataHealthCheck:
    if readiness.ready or readiness.random_forest_ready:
        if readiness.ready:
            return DataHealthCheck(
                id="scenario_engine",
                category="inference",
                label="Scenario explorer",
                status="ok",
                detail="Models and data are sufficient for forecast-based what-if scenarios.",
                current="Ready",
                required="LSTM + RF models and LSTM lookback data",
                actions=(
                    DataHealthAction(
                        id="open-scenarios",
                        label="Open scenario explorer",
                        description="Run policy what-if simulations.",
                        kind="link",
                        href="/scenarios",
                    ),
                ),
            )
        return DataHealthCheck(
            id="scenario_engine",
            category="inference",
            label="Scenario explorer",
            status="warning",
            detail=readiness.message or "Scenario prerequisites are partially met (RF ready).",
            current="Partial",
            required="LSTM + RF models and LSTM lookback data",
            actions=(_BACKFILL_TRAINING, _BUILD_DATASET, _TRAIN_LSTM, _TRAIN_RF),
        )

    return DataHealthCheck(
        id="scenario_engine",
        category="inference",
        label="Scenario explorer",
        status="critical",
        detail=readiness.message or "Scenario prerequisites are not met.",
        current="Not ready",
        required="LSTM + RF models and LSTM lookback data",
        actions=(_BACKFILL_TRAINING, _BUILD_DATASET, _TRAIN_LSTM, _TRAIN_RF),
    )


def build_data_health_report(
    *,
    readiness: ScenarioReadiness | None = None,
    aq_counts_by_pilot: dict[str, int] | None = None,
    pilot_cases: tuple[str, ...] | None = None,
) -> DataHealthReport:
    """Assemble a data health report from scenario readiness and historized counts."""
    from ml.inference.config import InferenceConfig

    readiness = readiness or check_scenario_readiness()
    if pilot_cases is None:
        pilot_cases = tuple(InferenceConfig(dataset_dir=readiness.dataset_dir).pilot_cases)

    aq_counts = aq_counts_by_pilot or {pilot: 0 for pilot in pilot_cases}
    lookback = readiness.lookback_steps

    checks: list[DataHealthCheck] = [
        _historized_check(
            pilot_cases=pilot_cases,
            aq_counts=aq_counts,
            lookback_steps=lookback,
        ),
        _dataset_check(readiness),
        _model_check(
            check_id="lstm_model",
            label="LSTM forecaster",
            ready=readiness.lstm_ready,
            model_dir=readiness.lstm_model_dir,
            train_action=_TRAIN_LSTM,
        ),
        _model_check(
            check_id="rf_model",
            label="Random Forest risk model",
            ready=readiness.random_forest_ready,
            model_dir=readiness.rf_model_dir,
            train_action=_TRAIN_RF,
        ),
        _lstm_lookback_check(readiness=readiness, pilot_cases=pilot_cases),
        _sensitivity_covariate_check(),
        _scenario_engine_check(readiness),
    ]

    pilots = tuple(
        PilotDataCoverage(
            pilot_case=pilot,
            historized_aq_observations=aq_counts.get(pilot, 0),
            live_inference_rows=readiness.live_rows_per_pilot.get(pilot, 0),
            dataset_rows=readiness.dataset_rows_per_pilot.get(pilot, 0),
            lstm_lookback_ready=(
                readiness.live_rows_per_pilot.get(pilot, 0) >= lookback
                or readiness.dataset_rows_per_pilot.get(pilot, 0) >= lookback
            ),
        )
        for pilot in pilot_cases
    )

    overall = _overall_status(tuple(checks))
    failing = [check.label for check in checks if check.status in {"warning", "critical"}]
    if not failing:
        summary = "Data and models are sufficient for ML inference and policy scenarios."
    elif overall == "unhealthy":
        summary = f"Critical gaps: {', '.join(failing)}."
    else:
        summary = f"Action recommended: {', '.join(failing)}."

    return DataHealthReport(
        overall=overall,
        checked_at=datetime.now(UTC),
        pilot_cases=pilot_cases,
        lookback_steps=lookback,
        checks=tuple(checks),
        pilots=pilots,
        scenario_ready=readiness.ready,
        summary=summary,
        live_inference_checked=readiness.live_inference_checked,
    )
