"""GDPR privacy API schemas."""

from pydantic import BaseModel, Field


class ErasureRequestBody(BaseModel):
    reason: str | None = None


class ErasureRequestResponse(BaseModel):
    request_id: str
    status: str
    message: str


class ProcessingInfoResponse(BaseModel):
    controller: dict = Field(default_factory=dict)
    processing_activities: list[dict] = Field(default_factory=list)
    datasets: list[dict] = Field(default_factory=list)
    rights: dict = Field(default_factory=dict)
    references: dict = Field(default_factory=dict)
