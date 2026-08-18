"""FastAPI route helpers. Handler implementations stay FastAPI-free."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from adapter.context import TmContext, has_method
from adapter.envelopes import BinaryResult, ExtraModel, FileHead, JsonResult, NoContent
from adapter.errors import TwinError
from adapter.paths import resolve


def _to_jsonable(result: Any) -> Any:
    if isinstance(result, ExtraModel):
        return result.model_dump(exclude_none=False)
    if isinstance(result, dict):
        return result
    if hasattr(result, "model_dump"):
        return result.model_dump()
    return result


def render(result: Any) -> Any:
    if isinstance(result, Response):
        return result
    if isinstance(result, NoContent):
        return Response(status_code=result.status_code)
    if isinstance(result, FileHead):
        headers = dict(result.headers)
        if result.content_length is not None:
            headers["content-length"] = str(result.content_length)
        headers["content-type"] = result.content_type
        return Response(status_code=result.status_code, headers=headers)
    if isinstance(result, BinaryResult):
        headers = dict(result.headers)
        if result.filename:
            headers.setdefault(
                "content-disposition",
                f'attachment; filename="{result.filename}"',
            )
        return Response(
            content=result.content,
            media_type=result.media_type,
            status_code=result.status_code,
            headers=headers,
        )
    if isinstance(result, JsonResult):
        return JSONResponse(
            content=_to_jsonable(result.data),
            status_code=result.status_code,
        )
    return _to_jsonable(result)


async def dispatch(fn: Callable[..., Any], ctx: TmContext) -> Any:
    sig = inspect.signature(fn)
    kwargs: dict[str, Any] = {}
    for name, param in sig.parameters.items():
        if name in {"self", "cls"}:
            continue
        if name in {"ctx", "context"}:
            kwargs[name] = ctx
        elif name in ctx.path_params:
            kwargs[name] = ctx.path_params[name]
        elif name == "query":
            kwargs[name] = ctx.query
        elif name == "body":
            kwargs[name] = ctx.body
        elif param.default is inspect.Parameter.empty:
            # First required positional after self is ctx if not named.
            if "ctx" not in kwargs and "context" not in kwargs:
                kwargs[name] = ctx
            elif name in ctx.path_params:
                kwargs[name] = ctx.path_params[name]
    result = fn(**kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


async def invoke(fn: Callable[..., Any], ctx: TmContext) -> Any:
    try:
        return render(await dispatch(fn, ctx))
    except TwinError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.as_detail()) from exc


def _anonymous() -> None:
    return None


def add_route(
    router: APIRouter,
    http_method: str,
    path_key: str,
    handler: Any,
    method_name: str,
    *,
    authenticate: Callable[..., Any] | None,
    public: bool = False,
    optional: bool = False,
    json_body: bool = False,
    raw_body: bool = False,
) -> None:
    if optional and not has_method(handler, method_name):
        return
    fn = getattr(handler, method_name)
    path = resolve(path_key)
    auth_dep = authenticate if authenticate is not None and not public else _anonymous

    async def endpoint(
        request: Request,
        user: Any = Depends(auth_dep),
    ) -> Any:
        body: Any = None
        raw: bytes | None = None
        if raw_body:
            raw = await request.body()
        elif json_body and request.method not in {"GET", "HEAD", "DELETE"}:
            try:
                body = await request.json()
            except Exception:
                body = None
        ctx = TmContext(
            user=user,
            query=dict(request.query_params),
            body=body,
            raw_body=raw,
            path_params=dict(request.path_params),
        )
        return await invoke(fn, ctx)

    endpoint.__name__ = f"tm_{method_name}_{http_method.lower()}"
    router.add_api_route(
        path,
        endpoint,
        methods=[http_method],
        name=f"tm_{path_key}_{http_method.lower()}",
    )


def bind(
    router: APIRouter,
    authenticate: Callable[..., Any] | None,
) -> Callable[..., None]:
    def _add(
        http_method: str,
        path_key: str,
        handler: Any,
        method_name: str,
        *,
        public: bool = False,
        optional: bool = False,
        json_body: bool = False,
        raw_body: bool = False,
    ) -> None:
        add_route(
            router,
            http_method,
            path_key,
            handler,
            method_name,
            authenticate=authenticate,
            public=public,
            optional=optional,
            json_body=json_body,
            raw_body=raw_body,
        )

    return _add
