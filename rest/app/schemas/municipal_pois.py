"""Schemas for municipal PointOfInterest CRUD."""

from pydantic import BaseModel, Field


class MunicipalPoiItem(BaseModel):
    entity_id: str
    local_id: str
    name: str
    pilot_case: str | None = None
    municipality: str | None = None
    facility_type: str | None = None
    longitude: float | None = None
    latitude: float | None = None
    vulnerability_score: float | None = None


class MunicipalPoiListResponse(BaseModel):
    items: list[MunicipalPoiItem]
    total: int


class CreateMunicipalPoiBody(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    facility_type: str
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)


class UpdateMunicipalPoiBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    facility_type: str | None = None
    longitude: float | None = Field(default=None, ge=-180, le=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)


class MunicipalPoiMutationResponse(BaseModel):
    entity_id: str
    status: str


class MunicipalPoiImportRowResult(BaseModel):
    line: int
    name: str | None = None
    status: str
    entity_id: str | None = None
    error: str | None = None


class MunicipalPoiImportResponse(BaseModel):
    created: int
    failed: int
    rows: list[MunicipalPoiImportRowResult]