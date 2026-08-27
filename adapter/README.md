# Twin Manager v2 adapter

FastAPI router that mounts **twin-manager.v2** management routes (`/health`, `/api/twin`, `/api/tm/…`). Twins implement handlers; the adapter wires paths, list envelopes, and capability flags.

## Install (vendor into a twin repo)

From the **twin project root**:

```bash
curl -fsSL https://raw.githubusercontent.com/LioncodeYourITPeople/ltd-control-panel/main/scripts/fetch-adapter.sh | sh
```

That writes `./adapter`. Overrides: `TM_ADAPTER_REF` (git ref), `TM_ADAPTER_DIR` (dest), `GH_TOKEN` (private clone).

Depends on FastAPI (and Starlette/Pydantic, which FastAPI pulls in).

## Usage

```python
from fastapi import FastAPI, Depends, HTTPException
from adapter import create_router, TwinError, JsonResult

async def authenticate(authorization: str | None = None):
    # Validate the twin IdP JWT; raise HTTPException(401) if missing.
    return {"username": "admin", "roles": ["admin"]}

class Health:
    async def check(self, ctx):
        return {"status": "ok", "checks": {"api": "ok"}}

class Auth:
    async def login(self, ctx):
        body = ctx.body or {}
        return {
            "access_token": "…",
            "token_type": "bearer",
            "user": {"username": body.get("username"), "roles": ["admin"], "exists": True},
        }
    # optional: async def refresh(self, ctx): ...

# platform, sources, pipelines, ngsi_ld: required. Others optional kwargs.

app = FastAPI()
app.include_router(
    create_router(
        descriptor={"id": "my-twin", "name": "My Twin", "pilots": []},
        authenticate=authenticate,
        health=Health(),
        auth=Auth(),
        platform=platform,
        sources=sources,
        pipelines=pipelines,
        ngsi_ld=ngsi,
        map=map_handlers,  # omit to leave /api/tm/map/* unmounted
    )
)
```

`GET /api/twin` sets `apiVersion` to `twin-manager.v2` and `capabilities` from the handlers you passed (`health`, `platform`, `sources`, `pipelines`, `ngsi-ld`, plus any optional groups).

## Required handlers

| Kwarg | Methods |
|-------|---------|
| `health` | `check` |
| `auth` | `login` (`refresh` optional) |
| `platform` | `status`, `overview`, `options`, `data_health` (`analytics`, `reports`, `generate_report` optional) |
| `sources` | `list`, `registry`, `health` |
| `pipelines` | `list`, `run`, `backfill` (`run_status` optional) |
| `ngsi_ld` | `list_entities`, `get_entity`, `historization`, `observations`, `observations_summary`, `bootstrap_subscriptions`, `seed`, `flow_test` |

## Optional groups

Pass a handler object to mount that capability. Omit it for 404 (and it will not appear in `capabilities`).

| Kwarg | Capability | Core methods |
|-------|------------|----------------|
| `catalog` | `catalog` | `list_datasets`, `get_dataset` |
| `map` | `map` | `list_layers`, `get_layer`, `stations`, `heatmap`, `vectors` (`basemap`, `raster_tile` optional) |
| `files` | `files` | `probe` (`head`, `get`, `put`, `delete` optional) |
| `alerts` | `alerts` | `active`, `get`, `acknowledge`, `dismiss` (`create_proposal` optional) |
| `ml` | `ml` | `list_jobs`, `run_job`, `list_runs`, `get_run`, `inference_status`, `run_inference`, `model_versions`, `promote_version` |
| `jobs` | `jobs` | `list`, `worker_status`, `get`, `result`, `cancel`, `retry` |
| `scenarios` | `scenarios` | `readiness`, `run`, `list_runs`, `get_run`, `compare` (`export` optional) |
| `sensitivity` | `sensitivity` | `run`, `list_runs`, `get_run` (`export` optional) |
| `governance` | `governance` | `list_proposals`, `create_proposal`, `get_proposal`, `decide`, `list_notifications` |
| `sharing` | `sharing` | `list_requests`, `create_request`, `decide_request`, `list_grants`, `revoke_grant`, `audit` |
| `users` | `users` | `list`, `create`, `get`, `patch`, `reset_password` |
| `privacy` | `privacy` | `me`, `export`, `erasure_request`, `ai_notice`, `audit_access` |

Methods receive `adapter.context.TmContext` (`user`, `query`, `body`, `path_params`). Raise `TwinError(status, code, message)` for contract errors. Return a dict, or `JsonResult` (201/202), `BinaryResult` (files/PNG), `FileHead`, `NoContent`.

Do not implement a method you are not ready to serve: optional methods are mounted only when present. Never stub undeclared capabilities with 501.
