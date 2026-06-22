#!/usr/bin/env python3
"""Initialize CKAN database and sysadmin user on first boot."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import psycopg2

DEFAULT_INI = Path("/srv/app/ckan.ini")
RUNTIME_INI = Path("/var/lib/ckan/ckan.ini")
DEFAULT_PLUGINS = "image_view text_view recline_view dcat dcat_json_interface"


def sqlalchemy_url() -> str:
    return os.environ.get("CKAN_SQLALCHEMY_URL") or os.environ.get(
        "CKAN__SQLALCHEMY__URL",
        "",
    )


def ini_path() -> Path:
    return Path(os.environ.get("CKAN_INI", RUNTIME_INI))


def set_ini_option(content: str, key: str, value: str) -> str:
    line = f"{key} = {value}"
    pattern = rf"^{re.escape(key)} = .*$"
    if re.search(pattern, content, flags=re.MULTILINE):
        return re.sub(pattern, line, content, count=1, flags=re.MULTILINE)
    marker = "## Database settings"
    if marker in content:
        return content.replace(marker, f"{marker}\n{line}", 1)
    return f"{content.rstrip()}\n{line}\n"


def prepare_ckan_ini() -> Path:
    """Copy stock ckan.ini to a writable runtime path and patch connection settings."""
    target = ini_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copy(DEFAULT_INI, target)

    db_url = sqlalchemy_url()
    site_url = os.environ.get("CKAN_SITE_URL") or os.environ.get(
        "CKAN__SITE__URL",
        "http://localhost:5000",
    )
    redis_url = os.environ.get("CKAN_REDIS_URL") or os.environ.get(
        "CKAN__REDIS__URL",
        "",
    )
    storage_path = os.environ.get("CKAN_STORAGE_PATH") or os.environ.get(
        "CKAN__STORAGE__PATH",
        "/var/lib/ckan/storage",
    )
    solr_url = os.environ.get("CKAN_SOLR_URL") or os.environ.get(
        "CKAN__SOLR__URL",
        "http://ckan-solr:8983/solr/ckan",
    )
    plugins = os.environ.get("CKAN_PLUGINS", DEFAULT_PLUGINS)

    if not db_url:
        print("[ckan-prerun] Database URL not set", file=sys.stderr)
        sys.exit(1)

    content = target.read_text(encoding="utf-8")
    content = set_ini_option(content, "sqlalchemy.url", db_url)
    content = set_ini_option(content, "ckan.site_url", site_url)
    content = set_ini_option(content, "ckan.storage_path", storage_path)
    content = set_ini_option(content, "solr_url", solr_url)
    content = set_ini_option(content, "ckan.plugins", plugins)
    content = set_ini_option(content, "beaker.session.secret", "geotwin-ckan-dev-secret")
    content = set_ini_option(content, "app_instance_uuid", "geotwin-ckan-local")
    if redis_url:
        content = set_ini_option(content, "ckan.redis.url", redis_url)

    target.write_text(content, encoding="utf-8")

    match = re.search(r"^sqlalchemy\.url = (.*)$", content, flags=re.MULTILINE)
    printed = match.group(1) if match else "missing"
    print(f"[ckan-prerun] Using sqlalchemy.url = {printed}")
    return target


def wait_for_db(max_attempts: int = 30) -> None:
    url = sqlalchemy_url()
    if not url.startswith("postgresql://"):
        print("[ckan-prerun] CKAN_SQLALCHEMY_URL not set", file=sys.stderr)
        sys.exit(1)

    body = url[len("postgresql://") :]
    creds, rest = body.split("@", 1)
    user, password = creds.split(":", 1)
    host_port, database = rest.split("/", 1)
    host, port = host_port.split(":", 1) if ":" in host_port else (host_port, "5432")

    for attempt in range(1, max_attempts + 1):
        try:
            conn = psycopg2.connect(
                host=host,
                port=int(port),
                user=user,
                password=password,
                dbname=database,
            )
            conn.close()
            print("[ckan-prerun] Database is ready")
            return
        except psycopg2.OperationalError as exc:
            print(f"[ckan-prerun] Waiting for database ({attempt}/{max_attempts}): {exc}")
            time.sleep(2)

    print("[ckan-prerun] Database not ready", file=sys.stderr)
    sys.exit(1)


def run_ckan(*args: str) -> None:
    config = str(ini_path())
    result = subprocess.run(["ckan", "-c", config, *args], check=False)
    if result.returncode != 0:
        raise RuntimeError(f"ckan {' '.join(args)} failed with code {result.returncode}")


def wait_for_solr(max_attempts: int = 60) -> None:
    solr_url = os.environ.get("CKAN_SOLR_URL") or os.environ.get(
        "CKAN__SOLR__URL",
        "http://ckan-solr:8983/solr/ckan",
    )
    ping_url = f"{solr_url.rstrip('/')}/admin/ping"

    for attempt in range(1, max_attempts + 1):
        try:
            with urllib.request.urlopen(ping_url, timeout=3) as response:
                if response.status == 200:
                    print("[ckan-prerun] Solr is ready")
                    return
        except Exception as exc:
            print(f"[ckan-prerun] Waiting for Solr ({attempt}/{max_attempts}): {exc}")
            time.sleep(2)
    print("[ckan-prerun] Solr not ready", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    prepare_ckan_ini()
    wait_for_db()
    wait_for_solr()

    init = subprocess.run(
        ["ckan", "-c", str(ini_path()), "db", "init"],
        check=False,
    )
    if init.returncode == 0:
        print("[ckan-prerun] Database initialized")
    elif init.returncode != 0:
        print("[ckan-prerun] db init returned", init.returncode, "(may already be initialized)")

    admin_user = os.environ.get("CKAN_SYSADMIN_NAME", "ckan_admin")
    admin_email = os.environ.get("CKAN_SYSADMIN_EMAIL", "admin@geotwin.local")
    admin_password = os.environ.get("CKAN_SYSADMIN_PASSWORD", "ckan_admin")

    list_users = subprocess.run(
        ["ckan", "-c", str(ini_path()), "user", "list"],
        capture_output=True,
        text=True,
        check=False,
    )
    if admin_user not in list_users.stdout:
        run_ckan(
            "user",
            "add",
            admin_user,
            f"email={admin_email}",
            f"password={admin_password}",
            "fullname=GeoTwin CKAN Admin",
        )
        run_ckan("sysadmin", "add", admin_user)
        print(f"[ckan-prerun] Created sysadmin user: {admin_user}")


if __name__ == "__main__":
    main()
