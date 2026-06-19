"""Shared NGSI-LD attribute types for Smart Data Model validation."""

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

URN_PATTERN = re.compile(
    r"^urn:ngsi-ld:[A-Za-z][A-Za-z0-9_-]*:.+$",
)

KNOWN_UNIT_CODES = frozenset({"UGM3", "CEL", "P1", "MTS"})


class NgsiProperty(BaseModel):
    type: str = "Property"
    value: Any
    unitCode: str | None = None

    @field_validator("type")
    @classmethod
    def must_be_property(cls, value: str) -> str:
        if value != "Property":
            raise ValueError("NGSI-LD attribute type must be Property")
        return value

    @field_validator("unitCode")
    @classmethod
    def validate_unit_code(cls, value: str | None) -> str | None:
        if value is not None and value not in KNOWN_UNIT_CODES:
            raise ValueError(f"Unknown unitCode: {value}")
        return value


class NgsiGeoPoint(BaseModel):
    type: str = "Point"
    coordinates: list[float]

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, value: list[float]) -> list[float]:
        if len(value) != 2:
            raise ValueError("GeoProperty coordinates must be [longitude, latitude]")
        lon, lat = value
        if not (-180 <= lon <= 180):
            raise ValueError("Longitude must be between -180 and 180")
        if not (-90 <= lat <= 90):
            raise ValueError("Latitude must be between -90 and 90")
        return value


class NgsiGeoProperty(BaseModel):
    type: str = "GeoProperty"
    value: NgsiGeoPoint

    @field_validator("type")
    @classmethod
    def must_be_geo_property(cls, value: str) -> str:
        if value != "GeoProperty":
            raise ValueError("NGSI-LD attribute type must be GeoProperty")
        return value


def validate_entity_urn(entity_id: str, entity_type: str) -> None:
    if not URN_PATTERN.match(entity_id):
        raise ValueError(f"Invalid NGSI-LD URN: {entity_id}")
    if f":{entity_type}:" not in entity_id:
        raise ValueError(f"URN does not match entity type {entity_type}")


class NgsiEntityBase(BaseModel):
    """Base fields shared by all GeoTwin Smart Data Model entities."""

    model_config = {"extra": "allow"}

    id: str
    type: str
    location: NgsiGeoProperty

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str, info: Any) -> str:
        entity_type = info.data.get("type")
        if isinstance(entity_type, str):
            validate_entity_urn(value, entity_type)
        return value
