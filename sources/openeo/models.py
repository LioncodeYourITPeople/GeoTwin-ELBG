from pydantic import BaseModel, Field


TERMINAL_JOB_STATUSES = frozenset({"finished", "error", "canceled", "cancelled"})


class OpenEoCollection(BaseModel):
    id: str
    title: str | None = None
    description: str | None = None
    extent: dict = Field(default_factory=dict)
    bands: list[dict] = Field(default_factory=list)


class OpenEoProcessGraph(BaseModel):
    graph: dict = Field(default_factory=dict)

    def to_payload(self) -> dict:
        if "process_graph" in self.graph:
            return self.graph
        return {"process_graph": self.graph}


class OpenEoJobAsset(BaseModel):
    href: str
    title: str | None = None
    media_type: str | None = None
    roles: list[str] = Field(default_factory=list)


class OpenEoJobResult(BaseModel):
    job_id: str
    assets: list[OpenEoJobAsset] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)


class OpenEoJob(BaseModel):
    job_id: str
    status: str
    created: str | None = None
    raw: dict = Field(default_factory=dict)

    @property
    def is_terminal(self) -> bool:
        return self.status.lower() in TERMINAL_JOB_STATUSES

    @property
    def is_success(self) -> bool:
        return self.status.lower() == "finished"
