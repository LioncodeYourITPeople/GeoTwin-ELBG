"""Assemble the vendored twin-manager.v2 router for GeoTwin."""

from __future__ import annotations

from fastapi import APIRouter

from adapter import create_router

from app.tm.alerts import Alerts
from app.tm.auth import Auth
from app.tm.catalog import Catalog
from app.tm.deps import tm_authenticate
from app.tm.files import Files
from app.tm.governance import Governance
from app.tm.health import Health
from app.tm.jobs import Jobs
from app.tm.map import Map
from app.tm.ml import Ml
from app.tm.ngsi_ld import NgsiLd
from app.tm.pipelines import Pipelines
from app.tm.platform import Platform
from app.tm.privacy import Privacy
from app.tm.scenarios import Scenarios
from app.tm.sensitivity import Sensitivity
from app.tm.sharing import Sharing
from app.tm.sources import Sources
from app.tm.users import Users
from app.twin_descriptor import build_twin_descriptor


def build_tm_router() -> APIRouter:
    return create_router(
        descriptor=build_twin_descriptor(),
        authenticate=tm_authenticate,
        health=Health(),
        auth=Auth(),
        platform=Platform(),
        sources=Sources(),
        pipelines=Pipelines(),
        ngsi_ld=NgsiLd(),
        catalog=Catalog(),
        map=Map(),
        files=Files(),
        alerts=Alerts(),
        ml=Ml(),
        jobs=Jobs(),
        scenarios=Scenarios(),
        sensitivity=Sensitivity(),
        governance=Governance(),
        sharing=Sharing(),
        users=Users(),
        privacy=Privacy(),
    )
