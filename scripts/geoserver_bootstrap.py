#!/usr/bin/env python3
"""Bootstrap GeoServer workspace, PostGIS datastore, layers, styles, and GWC."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
STYLES_DIR = REPO_ROOT / "docker" / "geoserver" / "styles"

WORKSPACE = os.environ.get("GEOSERVER_WORKSPACE", "geotwin")
DATASTORE = "geotwin_postgis"
BASE_URL = os.environ.get("GEOSERVER_URL", "http://127.0.0.1:8081").rstrip("/")
ADMIN_USER = os.environ.get("GEOSERVER_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("GEOSERVER_ADMIN_PASSWORD", "geoserver")
POSTGRES_HOST = os.environ.get("GEOSERVER_POSTGRES_HOST", "postgres")
POSTGRES_PORT = os.environ.get("POSTGRES_PORT", "5432")
POSTGRES_DB = os.environ.get("POSTGRES_DB", "geotwin")
GEOSERVER_DB_USER = os.environ.get("GEOSERVER_DB_USER", "geoserver_ro")
GEOSERVER_DB_PASSWORD = os.environ.get("GEOSERVER_DB_PASSWORD", "geoserver_ro")

VECTOR_LAYERS: list[dict[str, Any]] = [
    {
        "name": "nestos_osm_roads",
        "nativeName": "reference_osm_roads",
        "title": "Nestos OSM roads",
        "style": "osm_roads",
        "cql": "pilot_region='nestos'",
    },
    {
        "name": "sandanski_osm_roads",
        "nativeName": "reference_osm_roads",
        "title": "Sandanski OSM roads",
        "style": "osm_roads",
        "cql": "pilot_region='sandanski'",
    },
    {
        "name": "nestos_landuse",
        "nativeName": "reference_landuse",
        "title": "Nestos land use",
        "style": "landuse_corine",
        "cql": "pilot_region='nestos'",
    },
    {
        "name": "sandanski_landuse",
        "nativeName": "reference_landuse",
        "title": "Sandanski land use",
        "style": "landuse_corine",
        "cql": "pilot_region='sandanski'",
    },
    {
        "name": "nestos_admin_boundaries",
        "nativeName": "reference_admin_boundaries",
        "title": "Nestos administrative boundaries",
        "style": "admin_boundaries",
        "cql": "pilot_region='nestos'",
    },
    {
        "name": "sandanski_admin_boundaries",
        "nativeName": "reference_admin_boundaries",
        "title": "Sandanski administrative boundaries",
        "style": "admin_boundaries",
        "cql": "pilot_region='sandanski'",
    },
    {
        "name": "poi_vulnerability",
        "nativeName": "scorpio_locations",
        "title": "Vulnerability facilities",
        "style": "poi_vulnerability",
        "cql": "entity_type='PointOfInterest'",
    },
    {
        "name": "aq_observations",
        "nativeName": "scorpio_locations",
        "title": "Air quality observations",
        "style": "aq_stations",
        "cql": "entity_type='AirQualityObserved'",
    },
]

RASTER_LAYERS: list[dict[str, str]] = [
    {"name": "sentinel_ndvi_nestos", "style": "sentinel_ndvi", "cql": "indicator='ndvi' AND pilot_region='nestos'"},
    {"name": "sentinel_ndvi_sandanski", "style": "sentinel_ndvi", "cql": "indicator='ndvi' AND pilot_region='sandanski'"},
    {"name": "sentinel_no2_nestos", "style": "sentinel_no2", "cql": "indicator='no2' AND pilot_region='nestos'"},
    {"name": "sentinel_no2_sandanski", "style": "sentinel_no2", "cql": "indicator='no2' AND pilot_region='sandanski'"},
    {"name": "sentinel_aerosol_nestos", "style": "sentinel_aerosol", "cql": "indicator='aerosol' AND pilot_region='nestos'"},
    {"name": "sentinel_aerosol_sandanski", "style": "sentinel_aerosol", "cql": "indicator='aerosol' AND pilot_region='sandanski'"},
    {"name": "sentinel_lst_nestos", "style": "sentinel_lst", "cql": "indicator='lst' AND pilot_region='nestos'"},
    {"name": "sentinel_lst_sandanski", "style": "sentinel_lst", "cql": "indicator='lst' AND pilot_region='sandanski'"},
]

STYLE_FILES = {
    "sentinel_ndvi": "sentinel_ndvi.sld",
    "sentinel_no2": "sentinel_no2.sld",
    "sentinel_aerosol": "sentinel_aerosol.sld",
    "sentinel_lst": "sentinel_lst.sld",
    "landuse_corine": "landuse_corine.sld",
    "admin_boundaries": "admin_boundaries.sld",
    "osm_roads": "osm_roads.sld",
    "poi_vulnerability": "poi_vulnerability.sld",
    "aq_stations": "aq_stations.sld",
}

SLD_CONTENT_TYPE = "application/vnd.ogc.sld+xml"
XML_CONTENT_TYPE = "application/xml"


class GeoServerBootstrap:
    def __init__(self) -> None:
        self.client = httpx.Client(
            base_url=f"{BASE_URL}/geoserver/rest",
            auth=(ADMIN_USER, ADMIN_PASSWORD),
            timeout=60.0,
        )

    def close(self) -> None:
        self.client.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        content: str | None = None,
        expected: set[int] | None = None,
        content_type: str | None = XML_CONTENT_TYPE,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = {}
        if content is not None and content_type:
            headers["Content-Type"] = content_type
        if extra_headers:
            headers.update(extra_headers)
        response = self.client.request(method, path, content=content, headers=headers or None)
        ok = expected or {200, 201}
        if response.status_code not in ok:
            raise RuntimeError(
                f"GeoServer {method} {path} failed ({response.status_code}): {response.text[:500]}",
            )
        return response

    def ensure_workspace(self) -> None:
        response = self.client.get(f"/workspaces/{WORKSPACE}.xml")
        if response.status_code == 200:
            print(f"Workspace {WORKSPACE} exists")
            return
        body = f"<workspace><name>{escape(WORKSPACE)}</name></workspace>"
        self._request("POST", "/workspaces", content=body, expected={201})
        print(f"Created workspace {WORKSPACE}")

    def ensure_datastore(self) -> None:
        path = f"/workspaces/{WORKSPACE}/datastores/{DATASTORE}.xml"
        if self.client.get(path).status_code == 200:
            print(f"Datastore {DATASTORE} exists")
            return
        body = f"""
        <dataStore>
          <name>{escape(DATASTORE)}</name>
          <type>PostGIS</type>
          <enabled>true</enabled>
          <connectionParameters>
            <entry key="dbtype">postgis</entry>
            <entry key="host">{escape(POSTGRES_HOST)}</entry>
            <entry key="port">{escape(POSTGRES_PORT)}</entry>
            <entry key="database">{escape(POSTGRES_DB)}</entry>
            <entry key="schema">public</entry>
            <entry key="user">{escape(GEOSERVER_DB_USER)}</entry>
            <entry key="passwd">{escape(GEOSERVER_DB_PASSWORD)}</entry>
            <entry key="Expose primary keys">true</entry>
            <entry key="validate connections">true</entry>
            <entry key="Connection timeout">20</entry>
            <entry key="preparedStatements">false</entry>
            <entry key="fetch size">1000</entry>
            <entry key="encode functions">true</entry>
            <entry key="Support on the fly geometry simplification">true</entry>
            <entry key="create database">false</entry>
            <entry key="Evictor run periodicity">300</entry>
            <entry key="Max connection idle time">300</entry>
            <entry key="session startup sql">SET postgis.gdal_enabled_drivers TO 'ENABLE_ALL';</entry>
          </connectionParameters>
        </dataStore>
        """
        self._request(
            "POST",
            f"/workspaces/{WORKSPACE}/datastores",
            content=body,
            expected={201},
        )
        print(f"Created datastore {DATASTORE}")

    def ensure_style(self, style_name: str) -> None:
        if self.client.get(f"/styles/{style_name}.json").status_code == 200:
            print(f"Style {style_name} exists")
            return

        sld_path = STYLES_DIR / STYLE_FILES[style_name]
        sld_body = sld_path.read_text(encoding="utf-8")
        self._request(
            "POST",
            f"/styles?name={style_name}",
            content=sld_body,
            content_type=SLD_CONTENT_TYPE,
            expected={201},
        )
        print(f"Uploaded style {style_name}")

    def ensure_feature_type(self, layer: dict[str, Any]) -> None:
        name = layer["name"]
        path = f"/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes/{name}.xml"
        if self.client.get(path).status_code == 200:
            return
        body = f"""
        <featureType>
          <name>{escape(name)}</name>
          <nativeName>{escape(layer['nativeName'])}</nativeName>
          <title>{escape(layer['title'])}</title>
          <enabled>true</enabled>
          <srs>EPSG:4326</srs>
          <cqlFilter>{escape(layer['cql'])}</cqlFilter>
        </featureType>
        """
        self._request(
            "POST",
            f"/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes",
            content=body,
            expected={201},
        )
        self._request(
            "PUT",
            f"/layers/{WORKSPACE}:{name}",
            content=f"<layer><defaultStyle><name>{escape(layer['style'])}</name></defaultStyle></layer>",
            expected={200},
        )
        self._enable_gwc_layer(name)
        print(f"Published feature layer {name}")

    def ensure_raster_coverage(self, layer: dict[str, str]) -> None:
        name = layer["name"]
        store_name = f"{name}_store"
        store_path = f"/workspaces/{WORKSPACE}/coveragestores/{store_name}.xml"
        if self.client.get(store_path).status_code != 200:
            store_body = f"""
            <coverageStore>
              <name>{escape(store_name)}</name>
              <type>PostGIS (Raster)</type>
              <enabled>true</enabled>
              <workspace><name>{escape(WORKSPACE)}</name></workspace>
              <connectionParameters>
                <entry key="dbtype">postgis</entry>
                <entry key="host">{escape(POSTGRES_HOST)}</entry>
                <entry key="port">{escape(POSTGRES_PORT)}</entry>
                <entry key="database">{escape(POSTGRES_DB)}</entry>
                <entry key="schema">public</entry>
                <entry key="user">{escape(GEOSERVER_DB_USER)}</entry>
                <entry key="passwd">{escape(GEOSERVER_DB_PASSWORD)}</entry>
                <entry key="session startup sql">SET postgis.gdal_enabled_drivers TO 'ENABLE_ALL';</entry>
              </connectionParameters>
            </coverageStore>
            """
            self._request(
                "POST",
                f"/workspaces/{WORKSPACE}/coveragestores",
                content=store_body,
                expected={201},
            )

        coverage_path = f"/workspaces/{WORKSPACE}/coveragestores/{store_name}/coverages/{name}.xml"
        if self.client.get(coverage_path).status_code == 200:
            return

        coverage_body = f"""
        <coverage>
          <name>{escape(name)}</name>
          <nativeName>environmental_raster_tiles</nativeName>
          <title>{escape(name)}</title>
          <enabled>true</enabled>
          <srs>EPSG:4326</srs>
          <nativeCoverageName>environmental_raster_tiles</nativeCoverageName>
          <parameters>
            <entry>
              <string>InputCoverageBands</string>
              <string>1</string>
            </entry>
          </parameters>
          <metadata>
            <entry key="cql_filter">{escape(layer['cql'])}</entry>
          </metadata>
        </coverage>
        """
        self._request(
            "POST",
            f"/workspaces/{WORKSPACE}/coveragestores/{store_name}/coverages",
            content=coverage_body,
            expected={201},
        )
        self._request(
            "PUT",
            f"/layers/{WORKSPACE}:{name}",
            content=f"<layer><defaultStyle><name>{escape(layer['style'])}</name></defaultStyle></layer>",
            expected={200},
        )
        self._enable_gwc_layer(name)
        print(f"Published raster coverage {name}")

    def _enable_gwc_layer(self, layer_name: str) -> None:
        gwc_client = httpx.Client(
            base_url=f"{BASE_URL}/geoserver/gwc/rest",
            auth=(ADMIN_USER, ADMIN_PASSWORD),
            timeout=30.0,
            headers={"Content-Type": "application/xml"},
        )
        qualified = f"{WORKSPACE}:{layer_name}"
        if gwc_client.get(f"/layers/{qualified}.xml").status_code == 200:
            gwc_client.close()
            return
        body = f"""
        <GeoServerLayer>
          <name>{escape(qualified)}</name>
          <enabled>true</enabled>
          <mimeFormats>
            <string>image/png</string>
          </mimeFormats>
          <gridSubsets>
            <gridSubset>
              <gridSetName>EPSG:3857</gridSetName>
            </gridSubset>
            <gridSubset>
              <gridSetName>EPSG:4326</gridSetName>
            </gridSubset>
          </gridSubsets>
          <metaWidthHeight>
            <int>4</int>
            <int>4</int>
          </metaWidthHeight>
          <gutter>0</gutter>
        </GeoServerLayer>
        """
        gwc_client.post("/layers", content=body)
        gwc_client.close()


def main() -> int:
    bootstrap = GeoServerBootstrap()
    try:
        bootstrap.ensure_workspace()
        bootstrap.ensure_datastore()
        for style_name in STYLE_FILES:
            bootstrap.ensure_style(style_name)
        for layer in VECTOR_LAYERS:
            bootstrap.ensure_feature_type(layer)
        for layer in RASTER_LAYERS:
            try:
                bootstrap.ensure_raster_coverage(layer)
            except RuntimeError as exc:
                print(f"Skipping raster layer {layer['name']}: {exc}", file=sys.stderr)
        print("GeoServer bootstrap complete.")
        return 0
    finally:
        bootstrap.close()


if __name__ == "__main__":
    raise SystemExit(main())
