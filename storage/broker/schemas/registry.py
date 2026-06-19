"""Entity type → validator registry."""

from typing import Any

from pydantic import BaseModel, ValidationError

from broker.context import (
    ENTITY_TYPE_AIR_QUALITY,
    ENTITY_TYPE_POINT_OF_INTEREST,
    ENTITY_TYPE_WEATHER,
)
from broker.schemas.air_quality import AirQualityObservedEntity
from broker.schemas.point_of_interest import PointOfInterestEntity
from broker.schemas.weather import WeatherObservedEntity

ENTITY_VALIDATORS: dict[str, type[BaseModel]] = {
    ENTITY_TYPE_AIR_QUALITY: AirQualityObservedEntity,
    ENTITY_TYPE_WEATHER: WeatherObservedEntity,
    ENTITY_TYPE_POINT_OF_INTEREST: PointOfInterestEntity,
}

ENUM_VALIDATORS: dict[str, Any] = {
    ENTITY_TYPE_AIR_QUALITY: AirQualityObservedEntity.validate_enums,
    ENTITY_TYPE_WEATHER: WeatherObservedEntity.validate_enums,
    ENTITY_TYPE_POINT_OF_INTEREST: PointOfInterestEntity.validate_enums,
}

EXTENSION_WARNING_HANDLERS: dict[str, Any] = {
    ENTITY_TYPE_AIR_QUALITY: AirQualityObservedEntity.extension_warnings,
    ENTITY_TYPE_WEATHER: WeatherObservedEntity.extension_warnings,
    ENTITY_TYPE_POINT_OF_INTEREST: PointOfInterestEntity.extension_warnings,
}


def get_validator(entity_type: str) -> type[BaseModel] | None:
    return ENTITY_VALIDATORS.get(entity_type)


def format_validation_error(exc: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
        for error in exc.errors()
    ]
