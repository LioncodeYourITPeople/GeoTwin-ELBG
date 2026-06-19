from pydantic import BaseModel, Field


class CkanResource(BaseModel):
    id: str | None = None
    name: str | None = None
    format: str | None = None
    url: str | None = None


class CkanPackage(BaseModel):
    id: str
    name: str
    title: str | None = None
    notes: str | None = None
    organization: str | None = None
    tags: list[str] = Field(default_factory=list)
    resources: list[CkanResource] = Field(default_factory=list)
    metadata_created: str | None = None
    metadata_modified: str | None = None


class CkanSearchResult(BaseModel):
    count: int = 0
    packages: list[CkanPackage] = Field(default_factory=list)
