"""GeoTwin extension terms for FIWARE Smart Data Models."""

from enum import StrEnum

GEOTWIN_NAMESPACE = "https://geotwin-elbg.example/ns#"

GEOTWIN_TERMS: dict[str, str] = {
    "municipality": f"{GEOTWIN_NAMESPACE}municipality",
    "pilotCase": f"{GEOTWIN_NAMESPACE}pilotCase",
    "countryCode": f"{GEOTWIN_NAMESPACE}countryCode",
    "dataSource": f"{GEOTWIN_NAMESPACE}dataSource",
    "isForecast": f"{GEOTWIN_NAMESPACE}isForecast",
    "forecastHorizonHours": f"{GEOTWIN_NAMESPACE}forecastHorizonHours",
    "vulnerabilityScore": f"{GEOTWIN_NAMESPACE}vulnerabilityScore",
    "facilityType": f"{GEOTWIN_NAMESPACE}facilityType",
    "generatedByRun": f"{GEOTWIN_NAMESPACE}generatedByRun",
    "modelVersion": f"{GEOTWIN_NAMESPACE}modelVersion",
    "modelName": f"{GEOTWIN_NAMESPACE}modelName",
    "softwareCommit": f"{GEOTWIN_NAMESPACE}softwareCommit",
    "provenance": f"{GEOTWIN_NAMESPACE}provenance",
}

GEOTWIN_EXTENSION_ATTRS = frozenset(GEOTWIN_TERMS.keys())


class PilotCase(StrEnum):
    NESTOS = "nestos"
    SANDANSKI = "sandanski"


class CountryCode(StrEnum):
    GR = "GR"
    BG = "BG"


class DataSource(StrEnum):
    CAMS = "CAMS"
    EEA = "EEA"
    FORECAST = "forecast"
    MUNICIPAL = "municipal"
    IOT = "iot"


class FacilityType(StrEnum):
    SCHOOL = "school"
    HOSPITAL = "hospital"
    CARE_HOME = "care_home"
    PARK = "park"
    MONITORING_STATION = "monitoring_station"


FACILITY_TYPE_VALUES: tuple[str, ...] = tuple(member.value for member in FacilityType)


def facility_type_allowed_label() -> str:
    return ", ".join(FACILITY_TYPE_VALUES)
