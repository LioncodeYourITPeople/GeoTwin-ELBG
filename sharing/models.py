"""Pydantic types for data sharing workflow and access decisions."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class ShareRequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVOKED = "revoked"


class ShareDecisionAction(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class AccessDecision(BaseModel):
    allowed: bool
    reason: str
    dataset_id: str | None = None
    grant_id: str | None = None


class OdrlConstraint(BaseModel):
    left_operand: str
    operator: str
    right_operand: str


class OdrlPolicySummary(BaseModel):
    policy_id: str
    duration_days: int = 90
    purpose: str | None = None
    allowed_roles: list[str] = Field(default_factory=list)
    constraints: list[OdrlConstraint] = Field(default_factory=list)
