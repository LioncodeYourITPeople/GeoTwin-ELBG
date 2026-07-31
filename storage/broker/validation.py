"""NGSI-LD Smart Data Model entity validation."""

from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from broker.context import GEOTWIN_ENTITY_TYPES
from broker.entity_utils import compact_entity, infer_entity_type
from broker.schemas.registry import (
    ENUM_VALIDATORS,
    EXTENSION_WARNING_HANDLERS,
    format_validation_error,
    get_validator,
)


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_entity(entity: dict[str, Any]) -> ValidationResult:
    entity = compact_entity(entity)
    entity_type = infer_entity_type(entity)
    if not entity_type:
        return ValidationResult(valid=False, errors=["Entity is missing type"])

    if entity_type not in GEOTWIN_ENTITY_TYPES:
        return ValidationResult(
            valid=False,
            errors=[f"Unsupported entity type: {entity_type}"],
        )

    validator_cls = get_validator(entity_type)
    if validator_cls is None:
        return ValidationResult(
            valid=False,
            errors=[f"No validator registered for type: {entity_type}"],
        )

    errors: list[str] = []
    warnings: list[str] = []

    try:
        validator_cls.model_validate(entity)
    except ValidationError as exc:
        errors.extend(format_validation_error(exc))

    enum_validator = ENUM_VALIDATORS.get(entity_type)
    if enum_validator:
        errors.extend(enum_validator(entity))

    warning_handler = EXTENSION_WARNING_HANDLERS.get(entity_type)
    if warning_handler:
        warnings.extend(warning_handler(entity))

    return ValidationResult(valid=not errors, errors=errors, warnings=warnings)


def validate_entity_or_raise(entity: dict[str, Any]) -> ValidationResult:
    result = validate_entity(entity)
    if not result.valid:
        raise ValueError("; ".join(result.errors))
    return result
