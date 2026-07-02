"""HTML landing page with links to local infrastructure dashboards."""

from __future__ import annotations

import html
import os
from dataclasses import dataclass

from auth.config import get_auth_settings
from broker.config import get_broker_settings
from broker.context import ENTITY_TYPE_AIR_QUALITY
from catalog.ogc import get_ogc_settings
from files.config import build_garage_web_base_url, get_garage_settings

from app.core.config import get_settings


@dataclass(frozen=True, slots=True)
class InfraLink:
    label: str
    description: str
    href: str
    external: bool = True


@dataclass(frozen=True, slots=True)
class InfraLinkGroup:
    title: str
    links: tuple[InfraLink, ...]


def _dashboard_url() -> str:
    explicit = os.environ.get("DASHBOARD_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    for origin in get_settings().cors_origins.split(","):
        cleaned = origin.strip()
        if cleaned:
            return cleaned.rstrip("/")
    return "http://localhost:3000"


def _garage_admin_url() -> str:
    port = os.environ.get("GARAGE_ADMIN_PORT", "3903").strip() or "3903"
    garage = get_garage_settings()
    if garage.garage_s3_public_endpoint:
        parsed = garage.garage_s3_public_endpoint.rstrip("/")
        if parsed.startswith("http://") or parsed.startswith("https://"):
            host = parsed.rsplit(":", maxsplit=1)[0]
            return f"{host}:{port}"
    return f"http://localhost:{port}"


def _scorpio_probe_url(scorpio_base: str) -> str:
    return (
        f"{scorpio_base}/ngsi-ld/v1/entities"
        f"?type={ENTITY_TYPE_AIR_QUALITY}&limit=1"
    )


def build_infra_link_groups() -> tuple[InfraLinkGroup, ...]:
    auth = get_auth_settings()
    keycloak_base = (auth.keycloak_url or "http://127.0.0.1:8080").rstrip("/")
    geoserver_base = get_ogc_settings().geoserver_url.rstrip("/")
    garage = get_garage_settings()
    broker = get_broker_settings()

    data_links: list[InfraLink] = [
        InfraLink(
            label="GeoServer web console",
            description="Map layer admin UI (slow first start — run `make geoserver.wait`)",
            href=f"{geoserver_base}/geoserver/web/",
        ),
        InfraLink(
            label="GeoServer WMS capabilities",
            description="XML service descriptor when GeoServer is up",
            href=(
                f"{geoserver_base}/geoserver/wms"
                "?service=WMS&request=GetCapabilities"
            ),
        ),
        InfraLink(
            label="OGC layer registry",
            description="Published WMS/WFS layers via the GeoTwin API",
            href="/api/ogc/layers",
            external=False,
        ),
        InfraLink(
            label="DCAT catalog",
            description="Open data catalog export (JSON-LD)",
            href="/catalog.jsonld",
            external=False,
        ),
    ]
    if broker.is_configured and broker.scorpio_url:
        scorpio_base = broker.scorpio_url.rstrip("/")
        data_links.insert(
            0,
            InfraLink(
                label="Scorpio NGSI-LD",
                description="FIWARE context broker — sample entity query",
                href=_scorpio_probe_url(scorpio_base),
            ),
        )

    return (
        InfraLinkGroup(
            title="Application",
            links=(
                InfraLink(
                    label="GeoTwin dashboard",
                    description="Next.js UI for maps, analytics, ML, and governance",
                    href=_dashboard_url(),
                ),
                InfraLink(
                    label="OpenAPI docs",
                    description="Interactive REST API reference",
                    href="/docs",
                    external=False,
                ),
                InfraLink(
                    label="ReDoc",
                    description="Alternative API documentation",
                    href="/redoc",
                    external=False,
                ),
                InfraLink(
                    label="API health",
                    description="JSON status for Postgres, Scorpio, Garage, and sources",
                    href="/health",
                    external=False,
                ),
            ),
        ),
        InfraLinkGroup(
            title="Identity",
            links=(
                InfraLink(
                    label="Keycloak admin",
                    description="OAuth2 / OIDC realm and user management",
                    href=f"{keycloak_base}/admin",
                ),
                InfraLink(
                    label=f"Keycloak realm ({auth.keycloak_realm})",
                    description="Account console for the GeoTwin realm",
                    href=f"{keycloak_base}/realms/{auth.keycloak_realm}/account",
                ),
            ),
        ),
        InfraLinkGroup(
            title="Data & geospatial",
            links=tuple(data_links),
        ),
        InfraLinkGroup(
            title="Object storage",
            links=(
                InfraLink(
                    label="Garage media bucket (web)",
                    description=(
                        f"Virtual-host website for `{garage.garage_bucket}` "
                        "(404 until objects exist; run `make garage.setup`)"
                    ),
                    href=build_garage_web_base_url(garage),
                ),
                InfraLink(
                    label="Garage S3 API",
                    description="S3-compatible object storage endpoint",
                    href=(garage.garage_s3_public_endpoint or f"http://localhost:{garage.garage_port}").rstrip("/"),
                ),
                InfraLink(
                    label="Garage admin API",
                    description="Cluster status API (Bearer token required)",
                    href=_garage_admin_url(),
                ),
            ),
        ),
    )


def render_infra_portal_html() -> str:
    groups = build_infra_link_groups()
    sections: list[str] = []
    for group in groups:
        cards = []
        for link in group.links:
            target = ' target="_blank" rel="noopener noreferrer"' if link.external else ""
            cards.append(
                f"""
                <a class="card" href="{html.escape(link.href, quote=True)}"{target}>
                  <h3>{html.escape(link.label)}</h3>
                  <p>{html.escape(link.description)}</p>
                  <span class="url">{html.escape(link.href)}</span>
                </a>
                """.strip(),
            )
        sections.append(
            f"""
            <section>
              <h2>{html.escape(group.title)}</h2>
              <div class="grid">{''.join(cards)}</div>
            </section>
            """.strip(),
        )

    body = "\n".join(sections)
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>GeoTwin — Infrastructure</title>
    <style>
      :root {{
        color-scheme: light dark;
        --bg: #f6f7f9;
        --card: #ffffff;
        --text: #1a2332;
        --muted: #5b6777;
        --accent: #d94f30;
        --border: #d8dee6;
      }}
      @media (prefers-color-scheme: dark) {{
        :root {{
          --bg: #11161d;
          --card: #1a222c;
          --text: #edf2f7;
          --muted: #9aa8b8;
          --border: #2a3441;
        }}
      }}
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        font-family: "Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif;
        background: var(--bg);
        color: var(--text);
        line-height: 1.5;
      }}
      main {{
        max-width: 960px;
        margin: 0 auto;
        padding: 2.5rem 1.25rem 3rem;
      }}
      header {{
        margin-bottom: 2rem;
      }}
      h1 {{
        margin: 0 0 0.5rem;
        font-size: 1.875rem;
        letter-spacing: -0.02em;
      }}
      .lede {{
        margin: 0;
        color: var(--muted);
        max-width: 42rem;
      }}
      h2 {{
        margin: 0 0 1rem;
        font-size: 0.85rem;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--muted);
      }}
      section + section {{ margin-top: 2rem; }}
      .grid {{
        display: grid;
        gap: 0.875rem;
      }}
      @media (min-width: 640px) {{
        .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      }}
      .card {{
        display: block;
        padding: 1rem 1.1rem;
        border: 1px solid var(--border);
        border-radius: 0.75rem;
        background: var(--card);
        color: inherit;
        text-decoration: none;
        transition: border-color 120ms ease, transform 120ms ease;
      }}
      .card:hover {{
        border-color: var(--accent);
        transform: translateY(-1px);
      }}
      .card h3 {{
        margin: 0 0 0.35rem;
        font-size: 1rem;
      }}
      .card p {{
        margin: 0 0 0.65rem;
        font-size: 0.9rem;
        color: var(--muted);
      }}
      .url {{
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-size: 0.78rem;
        color: var(--accent);
        word-break: break-all;
      }}
    </style>
  </head>
  <body>
    <main>
      <header>
        <h1>GeoTwin infrastructure</h1>
        <p class="lede">
          Local digital twin stack — quick links to dashboards, APIs, and admin consoles.
        </p>
      </header>
      {body}
    </main>
  </body>
</html>
"""
