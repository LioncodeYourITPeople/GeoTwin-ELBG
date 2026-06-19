from pydantic import BaseModel, Field


class EeaAirQualityStation(BaseModel):
    station_id: str
    name: str | None = None
    pollutant: str | None = None
    value: float | None = None
    unit: str | None = None
    observation_time: str | None = None
    longitude: float | None = None
    latitude: float | None = None
    attributes: dict = Field(default_factory=dict)


class EeaQueryResult(BaseModel):
    stations: list[EeaAirQualityStation] = Field(default_factory=list)
    exceeded_transfer_limit: bool = False
