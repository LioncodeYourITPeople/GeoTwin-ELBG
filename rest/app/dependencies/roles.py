"""Role-based FastAPI dependencies for GeoTwin API routes."""

from auth.keycloak_roles import (
    ROLE_ADMIN,
    ROLE_MUNICIPAL_EMPLOYEE,
    ROLE_RESEARCHER,
)
from auth.models import User

from app.dependencies.auth import require_user_roles

RequireAuthenticated = require_user_roles(
    ROLE_ADMIN,
    ROLE_MUNICIPAL_EMPLOYEE,
    ROLE_RESEARCHER,
)
RequireOperator = require_user_roles(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE)
RequireAdmin = require_user_roles(ROLE_ADMIN)

__all__ = [
    "RequireAdmin",
    "RequireAuthenticated",
    "RequireOperator",
    "ROLE_ADMIN",
    "ROLE_MUNICIPAL_EMPLOYEE",
    "ROLE_RESEARCHER",
    "User",
]
