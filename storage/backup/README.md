# backup

Operational backup and restore helpers for Postgres, Scorpio PostGIS, and Garage volumes.

Located at `storage/backup/` alongside `storage/db/` and `storage/files/`. Policies and DR runbooks: [Backup-Retention-DR.md](../../docs/platform/Backup-Retention-DR.md).

## Layout

| Path | Purpose |
| --- | --- |
| `postgres_dump.sh` | `pg_dump` for app or Scorpio Postgres |
| `postgres_restore.sh` | Restore geotwin or Scorpio DB from a `.dump` file |
| `garage_archive.sh` | Tar Garage Docker volumes |
| `garage_restore.sh` | Restore Garage volumes from a `.tar.gz` archive |
| `service.py` | Inventory, validation, and subprocess wrappers (API/worker) |

Dump archives are written to `.geotwin/backups/` (gitignored).

## Usage

Prefer `make` from the repo root:

```bash
make backup.postgres
make backup.scorpio
make backup.garage
make backup.all
make restore.postgres FILE=.geotwin/backups/geotwin/geotwin-YYYYMMDD-HHMMSS.dump
make restore.scorpio FILE=.geotwin/backups/scorpio/scorpio-YYYYMMDD-HHMMSS.dump
make restore.garage FILE=.geotwin/backups/garage/garage-volumes-YYYYMMDD-HHMMSS.tar.gz
```

Admins can also queue the same operations from the dashboard **Tools → Backup & restore** tab (worker host must have Docker). Disable the REST surface with `GEOTWIN_BACKUP_API=0` when the worker has no Docker.
