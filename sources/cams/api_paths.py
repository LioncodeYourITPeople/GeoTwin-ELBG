"""ADS REST API path helpers (ecmwf-datastores-client compatible)."""

API_VERSION = "v1"


def catalogue_path(path: str) -> str:
    return f"/catalogue/{API_VERSION}{path}"


def retrieve_path(path: str) -> str:
    return f"/retrieve/{API_VERSION}{path}"


def profiles_path(path: str) -> str:
    return f"/profiles/{API_VERSION}{path}"
