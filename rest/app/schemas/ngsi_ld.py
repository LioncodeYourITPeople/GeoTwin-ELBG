from typing import Any, Literal

from pydantic import BaseModel, Field

from broker.flow import FlowStepResult, FlowTestReport


class NotificationIngestResponse(BaseModel):
    received: int
    stored: int


class SeedEntitiesResponse(BaseModel):
    seeded: int
    entity_ids: list[str]


class SeedSyntheticRequest(BaseModel):
    reference_names: list[str] | None = Field(
        default=None,
        description="GeoTwin Data Modeller referenceName values; defaults to all three presets.",
    )
    records_per_schema: int = Field(default=2, ge=1, le=20)
    pilot_case: Literal["nestos", "sandanski"] | None = None


class SeedSyntheticResponse(BaseModel):
    seeded: int
    entity_ids: list[str]
    skipped: int
    warnings: list[str]


class SubscriptionSetupResponse(BaseModel):
    registered: int
    callback_url: str


class HistorizationStatusResponse(BaseModel):
    timescale: str
    postgis: str


class ObservationHistoryItem(BaseModel):
    id: int
    entity_id: str
    entity_type: str
    observed_at: str
    source: str
    created_at: str
    payload: dict[str, Any]


class ObservationHistoryResponse(BaseModel):
    items: list[ObservationHistoryItem]


class FlatObservationItem(BaseModel):
    id: int
    entity_id: str
    entity_type: str
    observed_at: str
    source: str
    created_at: str
    pilot_case: str | None = None
    municipality: str | None = None
    data_source: str | None = None
    pm25: float | None = None
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    so2: float | None = None
    air_quality_index: float | None = None
    is_forecast: bool | None = None
    forecast_horizon_hours: int | None = None
    temperature: float | None = None
    relative_humidity: float | None = None
    wind_speed: float | None = None
    name: str | None = None
    category: str | None = None
    facility_type: str | None = None
    vulnerability_score: float | None = None


class ObservationListResponse(BaseModel):
    items: list[FlatObservationItem]
    total: int
    limit: int
    offset: int


class ObservationTypeSummary(BaseModel):
    entity_type: str
    count: int
    latest_observed_at: str | None = None


class ObservationSummaryResponse(BaseModel):
    total: int
    by_type: list[ObservationTypeSummary]
    pilot_cases: list[str]


class FlowTestResponse(BaseModel):
    started_at: str
    finished_at: str
    overall: Literal["passed", "failed", "skipped"]
    steps: list[FlowStepResult]
    historization: dict[str, str]
    entities_seeded: int
    subscriptions_registered: int

    @classmethod
    def from_report(cls, report: FlowTestReport) -> "FlowTestResponse":
        return cls(
            started_at=report.started_at,
            finished_at=report.finished_at,
            overall=report.overall,
            steps=report.steps,
            historization=report.historization,
            entities_seeded=report.entities_seeded,
            subscriptions_registered=report.subscriptions_registered,
        )
