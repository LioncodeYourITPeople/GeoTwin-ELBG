"""Pydantic schemas for proposal governance API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


ProposalStatus = Literal[
    "pending_review",
    "under_review",
    "approved",
    "adapted",
    "rejected",
]
SourceType = Literal["inference_alert", "scenario_run", "sensitivity_study"]
DecisionAction = Literal["approve", "adapt", "reject"]


class TransparencyResponse(BaseModel):
    ai_system_role: str = "advisory"
    risk_classification: str = "limited_risk"
    regulation_refs: list[str] = Field(default_factory=list)
    model_versions: dict[str, Any] = Field(default_factory=dict)
    confidence: dict[str, Any] = Field(default_factory=dict)
    explainability: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = ""
    disclaimer_el: str = ""


class ProposalCommentResponse(BaseModel):
    comment_id: str
    proposal_id: str
    author_sub: str
    author_name: str
    body: str
    created_at: datetime


class ProposalResponse(BaseModel):
    proposal_id: str
    source_type: str
    source_id: str
    pilot_case: str
    title: str
    summary: str
    status: str
    source_payload: dict[str, Any] = Field(default_factory=dict)
    adapted_payload: dict[str, Any] | None = None
    transparency: dict[str, Any] = Field(default_factory=dict)
    assigned_to: str | None = None
    created_by: str | None = None
    decided_by: str | None = None
    decided_by_name: str | None = None
    decided_at: datetime | None = None
    decision_rationale: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ProposalDetailResponse(ProposalResponse):
    comments: list[ProposalCommentResponse] = Field(default_factory=list)


class ProposalListResponse(BaseModel):
    proposals: list[ProposalResponse]


class CreateProposalRequest(BaseModel):
    source_type: SourceType
    source_id: str
    pilot_case: str
    title: str
    summary: str = ""
    source_payload: dict[str, Any] = Field(default_factory=dict)
    transparency: dict[str, Any] | None = None


class AddCommentRequest(BaseModel):
    body: str = Field(min_length=1)


class AssignProposalRequest(BaseModel):
    assignee_sub: str = Field(min_length=1)


class DecideProposalRequest(BaseModel):
    action: DecisionAction
    rationale: str = Field(min_length=1)
    adapted_payload: dict[str, Any] | None = None


class AuditEventResponse(BaseModel):
    event_id: str
    proposal_id: str
    event_type: str
    actor_sub: str | None = None
    actor_name: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditTrailResponse(BaseModel):
    events: list[AuditEventResponse]


class NotificationResponse(BaseModel):
    notification_id: str
    recipient_sub: str | None = None
    recipient_role: str | None = None
    proposal_id: str | None = None
    notification_type: str
    title: str
    body: str
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    notifications: list[NotificationResponse]


class UnreadCountResponse(BaseModel):
    count: int


class SeedProposalsRequest(BaseModel):
    fresh: bool = Field(
        default=False,
        description="When true, create new demo proposals with unique source IDs",
    )


class SeedProposalsResponse(BaseModel):
    created: list[ProposalResponse] = Field(default_factory=list)
    skipped_source_ids: list[str] = Field(default_factory=list)
