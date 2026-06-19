from pydantic import BaseModel, Field


class EurostatDataset(BaseModel):
    code: str
    label: str | None = None
    updated: str | None = None


class EurostatObservation(BaseModel):
    dataset: str
    dimensions: dict[str, list[str]] = Field(default_factory=dict)
    values: dict[str, float | int | str | None] = Field(default_factory=dict)
    raw: dict = Field(default_factory=dict)
