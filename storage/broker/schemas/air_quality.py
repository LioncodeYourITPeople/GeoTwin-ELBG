"""AirQualityObserved Smart Data Model validation."""

from broker.extensions import (
    CountryCode,
    DataSource,
    GEOTWIN_EXTENSION_ATTRS,
    PilotCase,
)
from broker.schemas.common import NgsiEntityBase, NgsiProperty


class AirQualityObservedEntity(NgsiEntityBase):
    type: str = "AirQualityObserved"
    dateObserved: NgsiProperty
    pm25: NgsiProperty
    airQualityIndex: NgsiProperty
    municipality: NgsiProperty
    pilotCase: NgsiProperty
    countryCode: NgsiProperty
    dataSource: NgsiProperty
    isForecast: NgsiProperty
    pm10: NgsiProperty | None = None
    no2: NgsiProperty | None = None
    o3: NgsiProperty | None = None
    so2: NgsiProperty | None = None
    forecastHorizonHours: NgsiProperty | None = None

    @staticmethod
    def extension_warnings(entity: dict) -> list[str]:
        warnings: list[str] = []
        for key in entity:
            if key in {"id", "type", "@context"}:
                continue
            if key not in AirQualityObservedEntity.model_fields and key not in GEOTWIN_EXTENSION_ATTRS:
                warnings.append(f"Unknown attribute: {key}")
        return warnings

    @staticmethod
    def validate_enums(entity: dict) -> list[str]:
        errors: list[str] = []
        pilot = entity.get("pilotCase", {}).get("value")
        if pilot and pilot not in {c.value for c in PilotCase}:
            errors.append(f"Invalid pilotCase: {pilot}")
        country = entity.get("countryCode", {}).get("value")
        if country and country not in {c.value for c in CountryCode}:
            errors.append(f"Invalid countryCode: {country}")
        source = entity.get("dataSource", {}).get("value")
        if source and source not in {c.value for c in DataSource}:
            errors.append(f"Invalid dataSource: {source}")
        return errors
