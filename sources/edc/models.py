from pydantic import BaseModel, Field


class EdcAsset(BaseModel):
    id: str
    properties: dict = Field(default_factory=dict)
    data_address: dict = Field(default_factory=dict)


class EdcCatalog(BaseModel):
    assets: list[EdcAsset] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)
