from pydantic import BaseModel, Field


class CamsDataset(BaseModel):
    id: str
    title: str | None = None


class CamsRetrieveRequest(BaseModel):
    dataset: str
    product_type: str | None = None
    variable: list[str] = Field(default_factory=list)
    date: list[str] = Field(default_factory=list)
    time: list[str] = Field(default_factory=list)
    area: list[float] | None = None
    format: str = "netcdf"

    def to_ads_request(self) -> dict:
        payload: dict = {"format": self.format}
        if self.product_type:
            payload["product_type"] = self.product_type
        if self.variable:
            payload["variable"] = self.variable
        if self.date:
            payload["date"] = self.date
        if self.time:
            payload["time"] = self.time
        if self.area:
            payload["area"] = self.area
        return payload


class CamsTask(BaseModel):
    task_id: str
    status: str
    dataset: str | None = None
    result: dict | None = None
