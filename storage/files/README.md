# files (under storage/)

Garage S3-compatible object storage for GeoTwin media and file assets.

Located at `storage/files/`; import as `files` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
|------|---------|
| `config.py` | `GARAGE_*` settings and public URL builder |
| `client.py` | boto3 S3 client factory |
| `service.py` | Upload, download, delete, existence checks, `ping_garage()` |
| `schemas/` | `StoredObjectMetadata`, `StoredObjectRef` |
| `fastapi.py` | Map storage errors to HTTP responses |
| `exceptions.py` | Library-level errors (no FastAPI in core service) |

## Usage

```python
from files import upload_object, build_public_object_url, garage_is_configured

if garage_is_configured():
    meta = await upload_object("reports/2026/summary.pdf", body, "application/pdf")
    print(meta.public_url)
```

In FastAPI routes:

```python
from files import upload_object, FileStorageError, file_storage_http_exception

try:
    await upload_object(key, data, content_type)
except FileStorageError as exc:
    raise file_storage_http_exception(exc)
```

Or use `rest/app/dependencies/files.py` re-exports.

## Commands

```bash
make garage.up
make garage.setup    # public read via website endpoint
make garage.check    # verify bucket access
```

Environment variables: see `GARAGE_*` in `.env.example`.
