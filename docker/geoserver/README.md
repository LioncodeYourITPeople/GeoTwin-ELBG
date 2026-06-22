# GeoServer (local Docker)

GeoServer publishes PostGIS layers as OGC WMS/WFS/WCS for the GeoTwin dashboard and third-party clients.

- **Web UI:** http://127.0.0.1:8081/geoserver/web/ (default `admin` / `geoserver`)
- **WMS:** `/geoserver/geotwin/wms`
- **WFS:** `/geoserver/geotwin/wfs`

Version-controlled SLD styles live in [`styles/`](styles/). Bootstrap layers via:

```bash
make geoserver.up
make geoserver.wait
make migrate
make pipelines.reference-geodata
make pipelines.scorpio-sync
make geoserver.setup
```
