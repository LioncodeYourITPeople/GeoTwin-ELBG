from pydantic import BaseModel, Field


class OsmElement(BaseModel):
    element_type: str
    element_id: int
    tags: dict[str, str] = Field(default_factory=dict)
    latitude: float | None = None
    longitude: float | None = None
    nodes: list[int] = Field(default_factory=list)
    members: list[dict] = Field(default_factory=list)
    # Lon/lat pairs from Overpass `out geom` (preferred for LineString construction).
    geometry: list[tuple[float, float]] = Field(default_factory=list)


class OsmQueryResult(BaseModel):
    elements: list[OsmElement] = Field(default_factory=list)
    remark: str | None = None


class OsmGeocodeResult(BaseModel):
    display_name: str
    latitude: float
    longitude: float
    place_id: int | None = None
    osm_type: str | None = None
    osm_id: int | None = None
    boundingbox: list[str] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)
