from typing import Any, Literal

from pydantic import BaseModel, Field

PresetDriftStatus = Literal["in_sync", "missing", "drift", "unreachable"]


class DataModellerCatalogItem(BaseModel):
    reference_name: str
    name: str
    schema_id: str | None = None
    is_approved: bool | None = None
    evaluation_score: float | None = None
    sync_status: PresetDriftStatus
    sync_detail: str | None = None


class DataModellerCatalogResponse(BaseModel):
    configured: bool
    reachable: bool
    items: list[DataModellerCatalogItem]


class DataModellerPreviewResponse(BaseModel):
    reference_name: str
    record_count: int
    synthetic_data: dict[str, Any]


class DataModellerApproveRequest(BaseModel):
    evaluation_score: int = Field(default=100, ge=80, le=100)


class DataModellerApproveResponse(BaseModel):
    reference_name: str
    schema_id: str
    is_approved: bool
    evaluation_score: float | None = None