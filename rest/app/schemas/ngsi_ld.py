from typing import Any, Literal

from pydantic import BaseModel, Field

from broker.flow import FlowStepResult, FlowTestReport


class NotificationIngestResponse(BaseModel):
    received: int
    stored: int


class SeedEntitiesResponse(BaseModel):
    seeded: int
    entity_ids: list[str]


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
