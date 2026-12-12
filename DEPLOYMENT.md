# ShoreShift Deployment Guide

Two supported topologies:

1. **Single host, SQLite WAL** — default; one container (or one local process) owning the API, worker pool and scheduler.
2. **Single host, PostgreSQL/PostGIS** — overlay compose file for larger write volumes or external database management.

Run exactly **one scheduler and one worker pool**. Both are in-process in the API container. Scaling the API horizontally requires disabling the embedded worker and scheduler on every replica except one, or moving them to a dedicated process.

---

## 1. Prerequisites

| Component | Version used |
|---|---|
| Python | 3.14 (use `py`, never `python`) |
| Node.js | 22 (build only) |
| Docker Engine + Compose v2 | not installed in the development environment — see §8 |
| PostgreSQL/PostGIS image | `postgis/postgis:16-3.4` (overlay only) |

The runtime wheel set is pinned in `requirements-api.txt`. Geospatial wheels (`rasterio`, `shapely`, `pyproj`, `numpy`, `scipy`) are the same ones used by the Path C pipeline.

---

## 2. Configuration

Copy `.env.example` to `.env`. Every variable is read by `backend/config.py`; nothing is hardcoded.

### Required in any shared environment

| Variable | Purpose |
|---|---|
| `JWT_SECRET` | Token signing key. Generate with `py -c "import secrets; print(secrets.token_urlsafe(48))"`. Rotating it invalidates all sessions. |
| `SHORESHIFT_ADMIN_PASSWORD` | Seed admin password, applied **only** when the users table is empty. |
| `SHORESHIFT_ANALYST_PASSWORD` | Seed analyst password, same rule. |
| `CORS_ORIGINS` | Comma-separated browser origins allowed to call the API. |

### Paths and database

| Variable | Default | Notes |
|---|---|---|
| `DATA_DIR` | `./data` | SQLite database, logs, manifests. Container: `/app/data`. |
| `STORAGE_DIR` | `./storage` | Raw and derived artifacts. Container: `/app/storage`. |
| `DATABASE_URL` | SQLite at `$DATA_DIR/shoreshift.sqlite` | Set to `postgresql+psycopg://user:pass@host:5432/shoreshift` for PostGIS. |

SQLite is opened with WAL, `synchronous=NORMAL`, `foreign_keys=ON` and a 30 s busy timeout. The discovery path never holds a read transaction across provider HTTP calls; do not reintroduce that pattern.

### Catalogue providers

| Variable | Purpose |
|---|---|
| `CDSE_STAC_URL`, `CDSE_TOKEN_URL` | Copernicus Data Space STAC + OIDC token endpoint. |
| `CDSE_CLIENT_ID`, `CDSE_CLIENT_SECRET` | Client-credentials flow (preferred for service deployments). |
| `CDSE_USERNAME`, `CDSE_PASSWORD` | Password flow fallback. |
| `EARTH_SEARCH_URL` | AWS Element 84 Earth Search STAC (Sentinel-2 L2A, no credentials). |
| `USGS_STAC_URL` | USGS LandsatLook STAC. |
| `USGS_M2M_URL`, `USGS_USERNAME`, `USGS_TOKEN` | USGS M2M download credentials. |
| `PLANETARY_COMPUTER_URL`, `PLANETARY_COMPUTER_SAS_URL` | Microsoft Planetary Computer STAC + SAS signing. |

Providers are probed by the diagnostics action; status and last error are exposed at `GET /api/v1/catalogue/providers` and `GET /api/v1/admin/health`. A provider may be `AVAILABLE` while a specific scene is unusable — these are separate facts.

### Workers and scheduling

| Variable | Default | Notes |
|---|---|---|
| `ENABLE_EMBEDDED_WORKER` | `true` | Keep true on the single API instance. |
| `ENABLE_SCHEDULER` | `true` | Keep true on exactly one instance. |
| `WORKER_CONCURRENCY` | `2` | Each job is raster/CPU heavy; do not oversubscribe. |
| `SCHEDULER_POLL_SECONDS` | `300` | Discovery tick interval. |
| `JOB_TIMEOUT_SECONDS` | `900` | Per-job timeout. |
| `MAX_JOB_RETRIES` | `3` | Transient failure retries. |
| `REDIS_URL` | empty | Optional Celery path; not used by the default pool. |

### Scientific parameters

`DEFAULT_MAX_CLOUD_PCT=30.0`, `DEFAULT_MIN_AOI_COVERAGE=0.95`, `DEFAULT_MIN_CROSSINGS_FRAC=0.50`, `DEFAULT_MAX_BRIDGE_M=30.0`, `DEFAULT_PAIR_MAX_DAYS=3`, `DEFAULT_RES_M=10.0`, `DEFAULT_SPACING_M=100.0`.

These mirror the frozen `pathc-v1.0` configuration. Changing any of them requires a **new processing configuration version** through `POST /api/v1/admin/configs`; editing `.env` alone does not rewrite existing jobs. Never tune them to improve apparent agreement.

---

## 3. Local deployment (Windows)

```powershell
Copy-Item .env.example .env
# edit .env
py -m pip install -r requirements-api.txt
npm ci
npm run build
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001 --workers 1
```

Notes:

- `--workers 1` is required: multiple uvicorn workers would each start a scheduler and a worker pool.
- The API serves the built console from `dist/`. Rebuild after front-end changes.
- Schema migration and seeding run on startup and are idempotent.
- Logs additionally stream to `data/logs/` for the scheduler and worker components.

### Optional process separation

```powershell
# API only
$env:ENABLE_EMBEDDED_WORKER="false"; $env:ENABLE_SCHEDULER="false"
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001 --workers 1
```

A separate worker/scheduler process is only justified for horizontal scale-out; the default single process is the tested topology.

---

## 4. Container deployment (SQLite)

```powershell
Copy-Item .env.example .env
# set JWT_SECRET and seed passwords
docker compose up -d --build
docker compose ps
Invoke-RestMethod http://localhost:8080/health
```

What the compose file does:

- Builds the console in a Node stage and copies `dist/` into the Python runtime image.
- Runs as the non-root `shoreshift` user.
- Bind-mounts `./data` and `./storage` so operational state survives container replacement.
- Sets `ENABLE_EMBEDDED_WORKER=true` and `ENABLE_SCHEDULER=true` on the single API service.
- Runs nginx on host port `8080`, forwarding `/api`, `/ogc`, `/health` and the SPA.
- Declares a `/health` healthcheck and starts the proxy only after the API is healthy.

Image contents are defined by `Dockerfile`; build exclusions by `.dockerignore`. The research archive (`outputs/`, `docs/figures/`) is not baked into the operational image. If the console must display archive figures, mount them read-only and serve them through the reverse proxy.

---

## 5. Container deployment (PostgreSQL/PostGIS)

```powershell
$env:POSTGRES_PASSWORD = "a-strong-password"     # PowerShell
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d --build
```

- The overlay adds `db` (`postgis/postgis:16-3.4`) with a named volume and a `pg_isready` healthcheck.
- The API waits for the database, then applies the same idempotent schema migration. `CREATE EXTENSION IF NOT EXISTS postgis` runs when the role permits it.
- `DATABASE_URL` is constructed from `POSTGRES_PASSWORD`.
- To move an existing SQLite deployment, export the operational tables and load them into PostgreSQL; do not copy the SQLite file.

**This overlay has not been executed in the development environment.** Validate it on the target host before production use.

---

## 6. TLS and network exposure

The bundled nginx terminates plain HTTP only. Put TLS in front of it — cloud load balancer, ingress controller, or a certificate-managed nginx instance.

Minimum production requirements:

1. HTTPS everywhere; redirect HTTP to HTTPS at the edge.
2. `JWT_SECRET` unique per environment, stored in a secret manager, never in the image.
3. `CORS_ORIGINS` restricted to the real console origin.
4. Provider credentials injected at runtime.
5. Firewall the database port; it is not published by the compose files.
6. `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` are already set by `deploy/nginx.conf`.

The API applies a per-minute request limit (`RATE_LIMIT_PER_MINUTE`, default 240) in addition to proxy limits.

---

## 7. Backup, restore and upgrade

### Backup

```powershell
# Stop writers so the WAL is quiesced, then copy the database and artifacts.
docker compose stop api
Copy-Item data\shoreshift.sqlite* backup\
Copy-Item storage backup\storage -Recurse
docker compose start api
```

For PostgreSQL use `pg_dump -Fc` and archive `storage/` separately. Back up **both** the database and `STORAGE_DIR`: export checksums reference stored files.

### Restore

Restore the database first, then `storage/` to the same paths, then start the API. Startup migration is additive and idempotent. Verify with `/health` and `GET /api/v1/admin/health`.

### Upgrade

```powershell
docker compose build --pull
docker compose up -d
Invoke-RestMethod http://localhost:8080/health
```

Rebuild the front end whenever `src/` changes; the image copies `dist/`, not sources. Re-run `py scripts/export_openapi.py` when routes change.

---

## 8. Verification status

Docker is **not installed** in the development environment. Therefore:

- `Dockerfile`, `docker-compose.yml`, `docker-compose.postgres.yml` and `deploy/nginx.conf` are authored and statically reviewed but **not executed**.
- Container builds, compose startup, the PostGIS migration path and the nginx proxy have **not** been verified end to end.
- The local Windows topology (`uvicorn` + built console + SQLite) **has** been verified: 86/86 operational smoke checks, 23 API tests, 76 pipeline tests, 11 screens with zero console errors.

Treat the container path as a deployment artifact requiring host verification, not as a tested configuration. Details and per-gate status are in `TEST_REPORT.md`.
