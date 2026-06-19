"""Pydantic models for NGSI-LD broker operations (not HTTP response shapes)."""

from typing import Any

from pydantic import BaseModel, Field


class EntityQuery(BaseModel):
    type: str | None = None
    id: str | None = None
    attrs: str | None = None
    q: str | None = None
    limit: int | None = Field(default=None, ge=1)
    offset: int | None = Field(default=None, ge=0)
    geometry: str | None = None
    georel: str | None = None
    coordinates: str | None = None
    geoproperty: str | None = None
    timerel: str | None = None
    timeAt: str | None = None
    endTimeAt: str | None = None

    def to_params(self) -> dict[str, Any]:
        return {key: value for key, value in self.model_dump().items() if value is not None}


class SubscriptionQuery(BaseModel):
    limit: int | None = Field(default=None, ge=1)
    offset: int | None = Field(default=None, ge=0)

    def to_params(self) -> dict[str, Any]:
        return {key: value for key, value in self.model_dump().items() if value is not None}


class NgsiEntity(BaseModel):
    """Minimal NGSI-LD entity wrapper; extra fields are allowed."""

    model_config = {"extra": "allow"}

    id: str
    type: str
