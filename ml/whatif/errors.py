"""Exceptions for what-if scenario simulation."""


class WhatIfError(RuntimeError):
    """Base error for scenario pipeline failures."""


class InvalidInterventionError(WhatIfError):
    """Raised when an intervention definition is invalid."""


class ScenarioNotFoundError(WhatIfError):
    """Raised when a scenario run cannot be found."""
