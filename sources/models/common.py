"""Shared models for external data source clients."""

from __future__ import annotations

from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator


class GeoBBox(BaseModel):
    """Bounding box in WGS84 (west, south, east, north)."""

    west: float
    south: float
    east: float
    north: float

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        if self.west > self.east:
            raise ValueError("west must be <= east")
        if self.south > self.north:
            raise ValueError("south must be <= north")
        return self

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.west, self.south, self.east, self.north)

    def to_stac_bbox(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]

    def to_overpass_bbox(self) -> str:
        return f"{self.south},{self.west},{self.north},{self.east}"


class TimeRange(BaseModel):
    start: datetime
    end: datetime

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.start > self.end:
            raise ValueError("start must be <= end")
        return self

    def to_iso_interval(self) -> str:
        start = self.start.isoformat().replace("+00:00", "Z")
        end = self.end.isoformat().replace("+00:00", "Z")
        return f"{start}/{end}"


class Pagination(BaseModel):
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class SourceHealth(BaseModel):
    source_id: str
    configured: bool
    reachable: bool | None = None
    detail: str | None = None
