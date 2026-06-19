"""PointOfInterest Smart Data Model validation."""

from broker.extensions import (
    CountryCode,
    FacilityType,
    GEOTWIN_EXTENSION_ATTRS,
    PilotCase,
)
from broker.schemas.common import NgsiEntityBase, NgsiProperty


class PointOfInterestEntity(NgsiEntityBase):
    type: str = "PointOfInterest"
    name: NgsiProperty
    category: NgsiProperty
    municipality: NgsiProperty
    pilotCase: NgsiProperty
    countryCode: NgsiProperty
    facilityType: NgsiProperty | None = None
    vulnerabilityScore: NgsiProperty | None = None

    @staticmethod
    def extension_warnings(entity: dict) -> list[str]:
        warnings: list[str] = []
        for key in entity:
            if key in {"id", "type", "@context"}:
                continue
            if key not in PointOfInterestEntity.model_fields and key not in GEOTWIN_EXTENSION_ATTRS:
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
        facility = entity.get("facilityType", {}).get("value")
        if facility and facility not in {c.value for c in FacilityType}:
            errors.append(f"Invalid facilityType: {facility}")
        score = entity.get("vulnerabilityScore", {}).get("value")
        if score is not None and not (0 <= float(score) <= 1):
            errors.append("vulnerabilityScore must be between 0 and 1")
        return errors
