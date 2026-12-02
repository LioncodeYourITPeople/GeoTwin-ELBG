# GitHub Container Registry (GHCR)

## CI workflow

`.github/workflows/docker-publish.yml` builds and pushes on every push to `main`, on version tags `v*`, and on **workflow_dispatch**.

| Image | Dockerfile | Used by |
| --- | --- | --- |
| `ghcr.io/<owner>/geotwin-elbg/app` | `docker/app/Dockerfile` | api, worker, cron, bootstrap |
| `ghcr.io/<owner>/geotwin-elbg/dashboard` | `docker/dashboard/Dockerfile` | dashboard |
| `ghcr.io/<owner>/geotwin-elbg/postgres` | `docker/postgres/Dockerfile` | postgres |

GHCR normalizes the repository name to lowercase in URLs (`GeoTwin-ELBG` → `geotwin-elbg`).

### Repository variables

| Variable | Example |
| --- | --- |
| `NEXT_PUBLIC_KEYCLOAK_URL` | `https://auth.example.com` |
| `NEXT_PUBLIC_KEYCLOAK_REALMS` | `nestos,sandanski` |
| `NEXT_PUBLIC_KEYCLOAK_CLIENT_ID` | `geotwin-dashboard` |
| `DASHBOARD_PUBLIC_URL` | `https://geotwin.example.com` |

## Minimal deploy archive

```bash
make bundle-deploy-pack
# produces dist/geotwin-elbg-deploy-<date>-<sha>.tar.gz
```

## Plesk / server deploy

```bash
GHCR_OWNER=LioncodeYourITPeople
GHCR_REPO=GeoTwin-ELBG
GHCR_IMAGE_TAG=latest
```

```bash
docker login ghcr.io -u <github-user> -p <token>
docker compose -f docker-compose.yml -f docker-compose.registry.yml pull
docker compose -f docker-compose.yml -f docker-compose.registry.yml up -d --no-build
```

See `docker-compose.registry.yml` for the full overlay.