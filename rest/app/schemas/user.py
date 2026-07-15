from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    sub: str
    username: str | None = None
    email: str | None = None
    name: str | None = None
    roles: list[str] = Field(default_factory=list)


class DataExportResponse(BaseModel):
    user_sub: str
    exported_at: str
    proposals_created: list[dict] = Field(default_factory=list)
    proposals_decided: list[dict] = Field(default_factory=list)
    proposals_assigned: list[dict] = Field(default_factory=list)
    comments: list[dict] = Field(default_factory=list)
    audit_events: list[dict] = Field(default_factory=list)
    data_share_requests: list[dict] = Field(default_factory=list)
    data_share_grants: list[dict] = Field(default_factory=list)
    data_share_audit_events: list[dict] = Field(default_factory=list)


class DataDeletionResponse(BaseModel):
    message: str
    anonymized_pseudonym: str
    affected_records: dict[str, int]
