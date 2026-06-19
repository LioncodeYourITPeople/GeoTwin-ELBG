from pydantic import BaseModel, Field


class OpenEoCollection(BaseModel):
    id: str
    title: str | None = None
    description: str | None = None
    extent: dict = Field(default_factory=dict)
    bands: list[dict] = Field(default_factory=list)


class OpenEoProcessGraph(BaseModel):
    graph: dict = Field(default_factory=dict)

    def to_payload(self) -> dict:
        return self.graph


class OpenEoJob(BaseModel):
    job_id: str
    status: str
    created: str | None = None
    raw: dict = Field(default_factory=dict)
