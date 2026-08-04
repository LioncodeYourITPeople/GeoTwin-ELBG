"""Keycloak Admin API helpers for local GeoTwin bootstrap."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from auth.keycloak_roles import (
    DEMO_USER_REALM_ROLES,
    GEOTWIN_GROUPS,
    GEOTWIN_REALM_ROLES,
)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _keycloak_base_url() -> str:
    url = _env("KEYCLOAK_URL", f"http://127.0.0.1:{_env('KEYCLOAK_PORT', '8080')}")
    return url.rstrip("/")


def _admin_request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | list[Any] | None = None,
) -> tuple[int, Any]:
    url = f"{_keycloak_base_url()}{path}"
    data = None
    headers = {"Authorization": f"Bearer {token}"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            if not body:
                return response.status, None
            return response.status, json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = body
        return exc.code, parsed


def wait_for_keycloak(timeout_seconds: int = 180) -> None:
    url = f"{_keycloak_base_url()}/realms/master"
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except OSError:
            time.sleep(2)
    raise RuntimeError(f"Keycloak did not become ready at {_keycloak_base_url()}")


def fetch_admin_token() -> str:
    realm = "master"
    token_url = f"{_keycloak_base_url()}/realms/{realm}/protocol/openid-connect/token"
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": _env("KEYCLOAK_ADMIN_USERNAME", "admin"),
            "password": _env("KEYCLOAK_ADMIN_PASSWORD", "admin"),
        },
    ).encode("utf-8")

    deadline = time.time() + 120
    while time.time() < deadline:
        try:
            request = urllib.request.Request(
                token_url,
                data=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
                return str(payload["access_token"])
        except OSError:
            time.sleep(2)

    raise RuntimeError("Failed to obtain Keycloak admin token")


def upsert_realm_role(token: str, realm: str, name: str, description: str) -> None:
    status, existing = _admin_request("GET", f"/admin/realms/{realm}/roles/{name}", token)
    payload = {"name": name, "description": description}
    if status == 200 and isinstance(existing, dict):
        role_id = existing.get("id")
        if role_id:
            _admin_request(
                "PUT",
                f"/admin/realms/{realm}/roles/{name}",
                token,
                payload,
            )
            return
    if status == 404:
        code, detail = _admin_request(
            "POST",
            f"/admin/realms/{realm}/roles",
            token,
            payload,
        )
        if code not in (201, 204, 409):
            raise RuntimeError(f"Failed to create role {name}: {detail}")
        return
    raise RuntimeError(f"Failed to read role {name}: HTTP {status}")


def get_realm_role(token: str, realm: str, name: str) -> dict[str, Any]:
    status, role = _admin_request("GET", f"/admin/realms/{realm}/roles/{name}", token)
    if status != 200 or not isinstance(role, dict):
        raise RuntimeError(f"Role {name} not found (HTTP {status})")
    return role


def find_group_by_name(token: str, realm: str, name: str) -> dict[str, Any] | None:
    status, groups = _admin_request(
        "GET",
        f"/admin/realms/{realm}/groups?search={urllib.parse.quote(name)}",
        token,
    )
    if status != 200 or not isinstance(groups, list):
        return None
    for group in groups:
        if isinstance(group, dict) and group.get("name") == name:
            return group
    return None


def upsert_group(token: str, realm: str, name: str) -> dict[str, Any]:
    existing = find_group_by_name(token, realm, name)
    if existing:
        return existing

    code, detail = _admin_request(
        "POST",
        f"/admin/realms/{realm}/groups",
        token,
        {"name": name},
    )
    if code not in (201, 204):
        raise RuntimeError(f"Failed to create group {name}: {detail}")

    created = find_group_by_name(token, realm, name)
    if not created:
        raise RuntimeError(f"Group {name} was created but could not be loaded")
    return created


def assign_realm_roles_to_group(
    token: str,
    realm: str,
    group_id: str,
    role_names: list[str],
) -> None:
    role_payload = [get_realm_role(token, realm, name) for name in role_names]
    code, detail = _admin_request(
        "POST",
        f"/admin/realms/{realm}/groups/{group_id}/role-mappings/realm",
        token,
        role_payload,
    )
    if code not in (200, 204):
        raise RuntimeError(f"Failed to map roles to group {group_id}: {detail}")


def find_user_by_username(token: str, realm: str, username: str) -> dict[str, Any] | None:
    status, users = _admin_request(
        "GET",
        f"/admin/realms/{realm}/users?username={urllib.parse.quote(username)}&exact=true",
        token,
    )
    if status != 200 or not isinstance(users, list):
        return None
    for user in users:
        if isinstance(user, dict) and user.get("username") == username:
            return user
    return None


def lookup_user_by_username(token: str, realm: str, username: str) -> dict[str, Any] | None:
    """Exact username lookup. Raises RuntimeError if the Admin API is unavailable."""
    status, users = _admin_request(
        "GET",
        f"/admin/realms/{realm}/users?username={urllib.parse.quote(username)}&exact=true",
        token,
    )
    if status != 200 or not isinstance(users, list):
        raise RuntimeError(f"Keycloak Admin user lookup failed (HTTP {status})")
    for user in users:
        if isinstance(user, dict) and user.get("username") == username:
            return user
    return None


def assign_realm_roles_to_user(
    token: str,
    realm: str,
    user_id: str,
    role_names: list[str],
) -> None:
    role_payload = [get_realm_role(token, realm, name) for name in role_names]
    code, detail = _admin_request(
        "POST",
        f"/admin/realms/{realm}/users/{user_id}/role-mappings/realm",
        token,
        role_payload,
    )
    if code not in (200, 204):
        raise RuntimeError(f"Failed to map roles to user {user_id}: {detail}")


def set_user_attributes(
    token: str,
    realm: str,
    user_id: str,
    attributes: dict[str, list[str]],
) -> None:
    status, user = _admin_request("GET", f"/admin/realms/{realm}/users/{user_id}", token)
    if status != 200 or not isinstance(user, dict):
        raise RuntimeError(f"Failed to load user {user_id} (HTTP {status})")
    payload = {key: user.get(key) for key in ("username", "email", "firstName", "lastName", "enabled")}
    payload["attributes"] = attributes
    code, detail = _admin_request(
        "PUT",
        f"/admin/realms/{realm}/users/{user_id}",
        token,
        payload,
    )
    if code not in (200, 204):
        raise RuntimeError(f"Failed to update user {user_id}: {detail}")


def configured_realms() -> list[str]:
    """Pilot Keycloak realms from KEYCLOAK_REALMS or legacy KEYCLOAK_REALM."""
    raw = _env("KEYCLOAK_REALMS", "").strip()
    if raw:
        return [part.strip() for part in raw.split(",") if part.strip()]
    legacy = _env("KEYCLOAK_REALM", "").strip()
    if legacy:
        return [legacy]
    return ["nestos", "sandanski"]


def bootstrap_geotwin_roles_and_groups(
    token: str | None = None,
    realm: str | None = None,
    demo_username: str = "demo",
    pilot_case: str | None = None,
) -> None:
    realm_name = realm or configured_realms()[0]
    home_pilot = pilot_case or realm_name
    admin_token = token or fetch_admin_token()

    for role in GEOTWIN_REALM_ROLES:
        upsert_realm_role(
            admin_token,
            realm_name,
            role["name"],
            role["description"],
        )
        print(f"[keycloak_roles] [{realm_name}] Realm role: {role['name']}")

    for group in GEOTWIN_GROUPS:
        created = upsert_group(admin_token, realm_name, group["name"])
        group_id = created.get("id")
        if not group_id:
            raise RuntimeError(f"Group {group['name']} has no id")
        assign_realm_roles_to_group(
            admin_token,
            realm_name,
            str(group_id),
            group["roles"],
        )
        print(
            f"[keycloak_roles] [{realm_name}] Group: {group['name']} "
            f"(roles: {', '.join(group['roles'])})",
        )

    demo_user = find_user_by_username(admin_token, realm_name, demo_username)
    if demo_user and demo_user.get("id"):
        assign_realm_roles_to_user(
            admin_token,
            realm_name,
            str(demo_user["id"]),
            list(DEMO_USER_REALM_ROLES),
        )
        set_user_attributes(
            admin_token,
            realm_name,
            str(demo_user["id"]),
            {"pilotCase": [home_pilot]},
        )
        print(
            f"[keycloak_roles] [{realm_name}] Demo user '{demo_username}' "
            f"roles: {', '.join(DEMO_USER_REALM_ROLES)}; pilotCase={home_pilot}",
        )


def main() -> int:
    try:
        wait_for_keycloak()
        token = fetch_admin_token()
        for realm_name in configured_realms():
            bootstrap_geotwin_roles_and_groups(
                token=token,
                realm=realm_name,
                pilot_case=realm_name,
            )
        print("[keycloak_roles] Done.")
        return 0
    except Exception as exc:
        print(f"[keycloak_roles] Failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
