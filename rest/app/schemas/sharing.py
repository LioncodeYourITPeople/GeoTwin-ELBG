"""Pydantic schemas for data sharing API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CreateShareRequestBody(BaseModel):
    dataset_id: str
    consumer_pilot: str
    purpose: str = "cross-border-research"


class DecideShareRequestBody(BaseModel):
    action: str = Field(description="approve or reject")
    rationale: str | None = None


class RevokeGrantBody(BaseModel):
    rationale: str | None = None


class ShareRequestResponse(BaseModel):
    request_id: str
    dataset_id: str
    provider_pilot: str
    consumer_pilot: str
    requested_by: str
    requested_by_name: str
    purpose: str
    status: str
    policy_id: str
    odrl_offer: dict[str, Any] = Field(default_factory=dict)
    decided_by: str | None = None
    decided_by_name: str | None = None
    decided_at: datetime | None = None
    decision_rationale: str | None = None
    created_at: datetime
    updated_at: datetime


class ShareRequestListResponse(BaseModel):
    requests: list[ShareRequestResponse]
    total: int


class ShareGrantResponse(BaseModel):
    grant_id: str
    request_id: str
    dataset_id: str
    provider_pilot: str
    consumer_pilot: str
    granted_to_roles: list[str]
    granted_to_sub: str | None = None
    edc_agreement_id: str | None = None
    edc_asset_id: str | None = None
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime


class ShareGrantListResponse(BaseModel):
    grants: list[ShareGrantResponse]
    total: int


class ShareAuditEventResponse(BaseModel):
    event_id: str
    request_id: str | None = None
    grant_id: str | None = None
    event_type: str
    actor_sub: str | None = None
    actor_name: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ShareAuditListResponse(BaseModel):
    events: list[ShareAuditEventResponse]
    total: int


class DatasetAccessResponse(BaseModel):
    dataset_id: str
    allowed: bool
    reason: str
    grant_id: str | None = None


class GrantTransferCredentialsResponse(BaseModel):
    grant_id: str
    dataset_id: str
    distribution_id: str
    distribution_url: str
    transfer_token: str
    expires_at: datetime
    edc_agreement_id: str | None = None
    edc_asset_id: str | None = None
