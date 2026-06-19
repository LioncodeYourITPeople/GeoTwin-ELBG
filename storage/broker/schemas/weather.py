"""WeatherObserved Smart Data Model validation."""

from broker.extensions import (
    CountryCode,
    DataSource,
    GEOTWIN_EXTENSION_ATTRS,
    PilotCase,
)
from broker.schemas.common import NgsiEntityBase, NgsiProperty


class WeatherObservedEntity(NgsiEntityBase):
    type: str = "WeatherObserved"
    dateObserved: NgsiProperty
    temperature: NgsiProperty
    relativeHumidity: NgsiProperty
    windSpeed: NgsiProperty
    municipality: NgsiProperty
    pilotCase: NgsiProperty
    countryCode: NgsiProperty
    dataSource: NgsiProperty

    @staticmethod
    def extension_warnings(entity: dict) -> list[str]:
        warnings: list[str] = []
        for key in entity:
            if key in {"id", "type", "@context"}:
                continue
            if key not in WeatherObservedEntity.model_fields and key not in GEOTWIN_EXTENSION_ATTRS:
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
