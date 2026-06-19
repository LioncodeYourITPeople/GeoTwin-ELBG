from pydantic import BaseModel, Field


class StacLink(BaseModel):
    rel: str
    href: str
    type: str | None = None


class StacAsset(BaseModel):
    href: str
    title: str | None = None
    media_type: str | None = None


class StacItem(BaseModel):
    id: str
    collection: str | None = None
    datetime: str | None = None
    bbox: list[float] = Field(default_factory=list)
    assets: dict[str, StacAsset] = Field(default_factory=dict)
    properties: dict = Field(default_factory=dict)
    links: list[StacLink] = Field(default_factory=list)


class StacSearchResult(BaseModel):
    items: list[StacItem] = Field(default_factory=list)
    matched: int | None = None
    returned: int | None = None
