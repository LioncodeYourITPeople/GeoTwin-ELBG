"""Keycloak admin user management."""

from __future__ import annotations

from typing import Any

from adapter import JsonResult, TmContext, TwinError

from app.tm.deps import body_dict, query_str, require_admin


def _resolve_admin_realm(pilot_case: str | None) -> str:
    from auth.keycloak_admin import configured_realms

    realms = configured_realms()
    if pilot_case and pilot_case.strip():
        return pilot_case.strip()
    return realms[0]


def _keycloak_error(exc: Exception) -> TwinError:
    if isinstance(exc, LookupError):
        return TwinError(404, "not_found", str(exc))
    if isinstance(exc, ValueError):
        return TwinError(422, "invalid_body", str(exc))
    message = str(exc)
    if "already exists" in message.lower():
        return TwinError(409, "conflict", message)
    return TwinError(502, "keycloak_admin_error", message)


class Users:
    async def list(self, ctx: TmContext) -> dict[str, Any]:
        require_admin(ctx)
        from auth import keycloak_admin as kc

        try:
            token = kc.fetch_admin_token()
            pilot_case = query_str(ctx, "pilotCase")
            if pilot_case:
                realm = _resolve_admin_realm(pilot_case)
                items = kc.list_managed_users(token, realm)
                items = [
                    u
                    for u in items
                    if not u.get("pilotCases") or pilot_case in (u.get("pilotCases") or [])
                ]
            else:
                items = []
                for realm in kc.configured_realms():
                    items.extend(kc.list_managed_users(token, realm))
            return {"items": items, "total": len(items)}
        except Exception as exc:
            raise _keycloak_error(exc) from exc

    async def create(self, ctx: TmContext) -> JsonResult:
        require_admin(ctx)
        from auth import keycloak_admin as kc

        body = body_dict(ctx)
        username = body.get("username")
        pilot_cases = body.get("pilotCases") or body.get("pilot_cases") or []
        pilot = pilot_cases[0] if pilot_cases else None
        realm = _resolve_admin_realm(pilot)
        try:
            token = kc.fetch_admin_token()
            created = kc.create_managed_user(
                token,
                realm,
                username=str(username or ""),
                email=body.get("email"),
                password=body.get("temporaryPassword")
                or body.get("temporary_password")
                or body.get("password"),
                roles=body.get("roles"),
                pilot_case=pilot or realm,
                enabled=bool(body.get("enabled", True)),
                first_name=body.get("firstName") or body.get("first_name"),
                last_name=body.get("lastName") or body.get("last_name"),
            )
            return JsonResult(created, status_code=201)
        except Exception as exc:
            raise _keycloak_error(exc) from exc

    async def get(self, ctx: TmContext, username: str) -> dict[str, Any]:
        require_admin(ctx)
        from auth import keycloak_admin as kc

        try:
            token = kc.fetch_admin_token()
            pilot_case = query_str(ctx, "pilotCase")
            realms = (
                [_resolve_admin_realm(pilot_case)] if pilot_case else kc.configured_realms()
            )
            last_error: Exception | None = None
            for realm in realms:
                try:
                    return kc.get_managed_user_by_username(token, realm, username)
                except LookupError as exc:
                    last_error = exc
                    continue
            raise last_error or LookupError(f"User not found: {username}")
        except Exception as exc:
            raise _keycloak_error(exc) from exc

    async def patch(self, ctx: TmContext, username: str) -> dict[str, Any]:
        require_admin(ctx)
        from auth import keycloak_admin as kc

        body = body_dict(ctx)
        try:
            token = kc.fetch_admin_token()
            pilot_case = query_str(ctx, "pilotCase")
            realms = (
                [_resolve_admin_realm(pilot_case)] if pilot_case else kc.configured_realms()
            )
            found_realm: str | None = None
            user_id: str | None = None
            for realm in realms:
                existing = kc.find_user_by_username(token, realm, username)
                if existing and existing.get("id"):
                    found_realm = realm
                    user_id = str(existing["id"])
                    break
            if not found_realm or not user_id:
                raise LookupError(f"User not found: {username}")

            pilot_cases = body.get("pilotCases")
            if pilot_cases is None:
                pilot_cases = body.get("pilot_cases")

            return kc.update_managed_user(
                token,
                found_realm,
                user_id,
                email=body.get("email"),
                enabled=body.get("enabled"),
                roles=body.get("roles"),
                pilot_cases=pilot_cases,
                first_name=body.get("firstName") or body.get("first_name"),
                last_name=body.get("lastName") or body.get("last_name"),
            )
        except Exception as exc:
            raise _keycloak_error(exc) from exc

    async def reset_password(self, ctx: TmContext, username: str) -> dict[str, Any]:
        import secrets as _secrets

        require_admin(ctx)
        from auth import keycloak_admin as kc

        body = body_dict(ctx)
        try:
            token = kc.fetch_admin_token()
            pilot_case = query_str(ctx, "pilotCase")
            realms = (
                [_resolve_admin_realm(pilot_case)] if pilot_case else kc.configured_realms()
            )
            found_realm: str | None = None
            user_id: str | None = None
            for realm in realms:
                existing = kc.find_user_by_username(token, realm, username)
                if existing and existing.get("id"):
                    found_realm = realm
                    user_id = str(existing["id"])
                    break
            if not found_realm or not user_id:
                raise LookupError(f"User not found: {username}")

            password = (
                body.get("temporaryPassword")
                or body.get("temporary_password")
                or body.get("password")
                or _secrets.token_urlsafe(12)
            )
            temporary = body.get("temporary")
            if temporary is None:
                temporary = True
            kc.reset_user_password(
                token,
                found_realm,
                user_id,
                str(password),
                temporary=bool(temporary),
            )
            return {"accepted": True}
        except Exception as exc:
            raise _keycloak_error(exc) from exc
