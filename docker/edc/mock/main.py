"""Minimal EDC Management API v3 stub for local GeoTwin bridge development.

Production pilots should use Eclipse Minimum Viable Dataspace connectors; this stub
implements the endpoints GeoTwin's sharing.edc.client calls.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="GeoTwin EDC Management Stub", version="0.1.0")

_ASSETS: dict[str, dict[str, Any]] = {}
_CONTRACT_DEFS: dict[str, dict[str, Any]] = {}
_NEGOTIATIONS: dict[str, dict[str, Any]] = {}
_AGREEMENTS: dict[str, dict[str, Any]] = {}


@app.get("/check/health")
async def check_health() -> dict[str, str]:
    return {"status": "UP"}


@app.get("/management/v3/dataplanes")
async def list_dataplanes() -> list[dict[str, Any]]:
    return [{"@id": "default-dataplane", "@type": "DataPlane", "state": "AVAILABLE"}]


@app.post("/management/v3/assets")
async def create_or_update_asset(request: Request) -> dict[str, Any]:
    body = await request.json()
    asset_id = str(body.get("@id") or body.get("properties", {}).get("id") or uuid.uuid4())
    body["@id"] = asset_id
    _ASSETS[asset_id] = body
    return {"@id": asset_id, "createdAt": 0, "asset": body}


@app.post("/management/v3/contractdefinitions")
async def create_contract_definition(request: Request) -> dict[str, Any]:
    body = await request.json()
    def_id = str(body.get("@id") or uuid.uuid4())
    body["@id"] = def_id
    _CONTRACT_DEFS[def_id] = body
    return {"@id": def_id, "createdAt": 0, "contractDefinition": body}


@app.post("/management/v3/contractnegotiations")
async def create_negotiation(request: Request) -> dict[str, Any]:
    body = await request.json()
    neg_id = str(uuid.uuid4())
    state = "FINALIZED"
    agreement_id = f"agreement-{uuid.uuid4()}"
    _NEGOTIATIONS[neg_id] = {**body, "@id": neg_id, "state": state, "contractAgreementId": agreement_id}
    _AGREEMENTS[agreement_id] = {
        "@id": agreement_id,
        "@type": "ContractAgreement",
        "assetId": body.get("counterPartyAddress") or body.get("assetId"),
        "policy": body.get("policy", {}),
    }
    return {"@id": neg_id, "createdAt": 0, "contractNegotiation": _NEGOTIATIONS[neg_id]}


@app.get("/management/v3/contractnegotiations/{negotiation_id}")
async def get_negotiation(negotiation_id: str) -> dict[str, Any]:
    record = _NEGOTIATIONS.get(negotiation_id)
    if record is None:
        raise HTTPException(status_code=404, detail="negotiation not found")
    return record


@app.get("/management/v3/contractagreements")
async def list_agreements() -> list[dict[str, Any]]:
    return list(_AGREEMENTS.values())


@app.delete("/management/v3/contractagreements/{agreement_id}")
async def terminate_agreement(agreement_id: str) -> JSONResponse:
    _AGREEMENTS.pop(agreement_id, None)
    return JSONResponse(status_code=204, content=None)


@app.get("/debug/assets")
async def debug_assets() -> dict[str, Any]:
    return {"assets": _ASSETS, "contractDefinitions": _CONTRACT_DEFS}