# ShoreShift Operational Coastal Monitoring

**ShoreShift: An Inter-Sensor Consistency and Reliability-Aware Framework for Satellite-Derived Shoreline Change Assessment along the Tamil Nadu Coast**

This repository contains two deliberately separated environments:

| Environment | Location | Mutability | Purpose |
|---|---|---|---|
| **Path C research archive** | `docs/`, `docs/figures/`, `data/manifests/`, `data/processed/`, `data/results/`, `data/catalogue/`, `data/gis/` | Immutable | Frozen scientific results and validation evidence |
| **Operational monitoring** | `backend/`, `src/`, `data/shoreshift.sqlite`, `storage/` | Writes continuously | Event-driven near-real-time monitoring built *around* the archive |

The operational system consumes the validated Path C pipeline. It does **not** restart, re-fit or extend the research.

---

## 1. What this system does

1. **Discovers** newly published Sentinel-2 L2A and Landsat Collection 2 L2 scenes over registered Tamil Nadu coastal AOIs using real STAC catalogues (Copernicus CDSE, Earth Search, USGS LandsatLook, Microsoft Planetary Computer).
2. **Queues** eligible scenes as persistent processing jobs, deduplicated per AOI/scene.
3. **Processes** each job through the 24-stage Path C pipeline (COG read → metric grid → MNDWI → Otsu → transect intersections → quality gates → reliability → change assessment), recording every stage.
4. **Assesses reliability** with the frozen rule-based screening and explicitly **abstains** when evidence is insufficient.
5. **Serves** the results through an authenticated FastAPI service and an operational React console, with eight export formats and OGC API–Features endpoints.
6. **Repeats** discovery on a schedule so that new satellite observations enter the queue without human action.

### What it explicitly does not do

- It does **not** claim absolute positional accuracy. No independent reference shoreline, DGPS survey or lidar exists (20 candidates investigated, 0 verified).
- It does **not** correct for tide or wave forcing. FES2022 and ERA5 forcing are unavailable, so water-level differences remain inside the cross-sensor disagreement.
- It does **not** transfer spatially or temporally to unvalidated coastlines.
- It does **not** convert a readable scene into a successful comparison, and never turns insufficient evidence into a zero-change result.
- It does **not** treat continuous live measurement as available. Near-real-time here means **event-driven processing when a new suitable scene is published**, and the API reports `NO NEW SUITABLE OBSERVATION AVAILABLE` when there is none.

Research status is `IMPLEMENTED_WITH_LIMITATIONS` and is reported by `/health`, the console header, and every export payload.

---

## 2. Architecture

```
                    ┌──────────────────────────────────────────┐
  STAC providers    │  Discovery scheduler (event-driven)      │
  CDSE / EarthSearch│  per-AOI sessions, no DB lock held       │
  USGS / Planetary  │  during provider HTTP                    │
        │           └───────────────┬──────────────────────────┘
        │                           │ discovered scenes
        ▼                           ▼
  ┌───────────────┐        ┌──────────────────┐        ┌─────────────────────┐
  │ catalogue.py  │───────▶│ processing_jobs  │───────▶│ embedded worker pool│
  │ STAC search   │        │ (SQLite WAL /    │        │ 24-stage Path C     │
  └───────────────┘        │  PostgreSQL)     │        │ pipeline_runner     │
                           └──────────────────┘        └──────────┬──────────┘
                                                                  │
                    ┌─────────────────────────────────────────────┼──────────────────┐
                    ▼                        ▼                    ▼                  ▼
             extracted_shorelines   transect_observations   reliability_    shoreline_change_
             (direct + bridged)     (gap_m > 0 = bridged)   assessments      results (abstention)
                    │                        │                    │                  │
                    └────────────────────────┴────────────────────┴──────────────────┘
                                              │
                                   ┌──────────▼───────────┐
                                   │ FastAPI operational  │
                                   │ API + SPA + OGC      │
                                   │ FeatureCollections   │
                                   └──────────┬───────────┘
                                              │
                                   ┌──────────▼───────────┐
                                   │ React operational    │
                                   │ console (11 screens) │
                                   └──────────────────────┘
```

- **Database**: SQLite WAL with a 30 s busy timeout locally; PostgreSQL/PostGIS when `DATABASE_URL` is set. Schema is created and migrated idempotently on startup.
- **Workers**: an embedded DB-backed worker pool (`WORKER_CONCURRENCY`, default 2) with heartbeat and restart recovery. No Celery or Redis is required. An optional Celery entrypoint exists but is unused.
- **Scheduler**: one in-process loop (`ENABLE_SCHEDULER`) that polls due AOIs every `SCHEDULER_POLL_SECONDS` (default 300).
- **Auth**: every data router requires a JWT bearer token at router level. Only `/health` and `/api/v1/auth/login` are public.
- **Storage**: `DATA_DIR` (database, logs, manifests) and `STORAGE_DIR` (immutable raw/derived artifacts) are bind-mounted in containers.

---

## 3. Quick start (Windows, local)

For an isolated development database, install and run the app using the
[Windows sandbox guide](docs/LOCAL_DEVELOPMENT.md). This is the appropriate
starting point when the original Path C files or database are unavailable.

```powershell
# 1. Environment
Copy-Item .env.example .env
#    Edit .env: set JWT_SECRET and both seed passwords.

# 2. Install API runtime (Python 3.14; use py, never python)
py -m pip install -r requirements-api.txt

# 3. Build the operational console
npm ci
npm run build

# 4. Run the API + worker pool + scheduler
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001
```

The console is served at <http://127.0.0.1:8001>. Sign in with the seed admin account from `.env`, then **change its password immediately** via `POST /api/v1/auth/change-password`.

Seed accounts are created only when the users table is empty. Changing `SHORESHIFT_ADMIN_PASSWORD` later does not alter an existing account.

### Front-end development

```powershell
# Terminal 1
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001

# Terminal 2
npx vite
```

`vite.config.ts` proxies `/api`, `/ogc` and `/health` to `127.0.0.1:8001`.

---

## 4. Container deployment

```powershell
Copy-Item .env.example .env
# set JWT_SECRET, seed passwords, and any provider credentials
docker compose up -d --build
# console: http://localhost:8080
```

`docker compose` brings up the API (which also serves the built console, the worker pool and the scheduler) behind an nginx reverse proxy. A PostgreSQL/PostGIS overlay is provided for multi-host or high-write deployments.

> **Verification status:** the container definitions in this repository are authored and statically reviewed but **were not executed in the development environment, because Docker is not installed there**. See `TEST_REPORT.md` for the exact gate status.

Full instructions, environment reference, TLS, backup and upgrade procedures: [`DEPLOYMENT.md`](DEPLOYMENT.md).
Day-to-day runbook, failure modes and honest-state handling: [`OPERATIONS.md`](OPERATIONS.md).

---

## 5. API

- Base URL: `http://<host>:8001`
- Interactive schema: `/docs`, `/redoc`
- Machine schema: `docs/api/openapi.json` (51 paths, 58 operations, HTTPBearer security)
- Export formats: `geojson`, `gpkg`, `transect_csv`, `comparison_csv`, `change_csv`, `processing_json`, `qc_report`, `site_summary`
- OGC API–Features: `/ogc/collections`, `/ogc/collections/{id}/items`

```powershell
$tok = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/api/v1/auth/login `
  -ContentType application/json `
  -Body '{"username":"admin","password":"<password>"}').access_token
$H = @{ Authorization = "Bearer $tok" }

Invoke-RestMethod http://127.0.0.1:8001/api/v1/dashboard -Headers $H
Invoke-RestMethod http://127.0.0.1:8001/api/v1/archive/summary -Headers $H
```

Refresh the generated API documentation after a route change:

```powershell
py -u scripts\export_openapi.py --base http://127.0.0.1:8001
py -u scripts\audit_api_auth.py
```

The audit exits non-zero if any non-public operation lacks a security requirement.

---

## 6. Honest data semantics

These rules are enforced in code and in exports. Do not "fix" them.

| Concept | Rule |
|---|---|
| Scene read | `READ_SUCCESS` means the asset was read into the metric grid. It is **not** a comparison outcome. |
| Comparison | `COMPARISON_SUCCESS` requires enough common transects and passing quality gates. Failed or thin pairs stay in their own states. |
| Bridged crossing | A transect position interpolated across a masked surf band carries **`gap_m > 0`** (maximum 30.0 m) and is counted separately from direct crossings. |
| Abstention | Insufficient temporal observations produce `INSUFFICIENT_TEMPORAL_OBSERVATIONS` and `NO DEFENSIBLE CHANGE CONCLUSION`. Never a zero. |
| Reliability | Descriptive rule-based categories from pre-outcome indicators, not calibrated probabilities. |
| Baseline fallback | S1 and S3 use coarse fallback baselines; the fine-line rejection reason is stored per site. |
| Availability | `NO NEW SUITABLE OBSERVATION AVAILABLE` is a valid, expected operational state. |
| Auto-processing | Enabled sites queue only scenes registered by the current discovery run; the historical backlog is never bulk-enqueued. |

---

## 7. Repository layout

```
backend/                 Operational FastAPI service
  api/routes/            auth, dashboard, study_areas, catalogue, jobs, shorelines,
                         comparisons, reliability, changes, exports, archive, admin, ogc
  db/                    models, session (SQLite WAL / PostGIS), migrations
  services/              catalogue providers, pipeline_runner (24 stages), exports, archive
  workers/               persistent DB worker pool, discovery scheduler
backend_tests/           28 API contract / security / config-bootstrap / scheduler tests
pipeline/                Frozen Path C scientific pipeline + its 76 tests
config/                  parameters.yaml, sensors.yaml, sites.yaml (frozen)
scripts/                 export_openapi.py, audit_api_auth.py, operational_smoke.py
deploy/nginx.conf        Reverse proxy configuration
src/                     React operational console (11 screens + login)
src/index.css            Design-system tokens and ss-* components (single styling source)
data/                    Operational SQLite DB, logs, manifests
data/cache/              Regenerable COG pixel cache (safe to delete; not evidence)
storage/                 Immutable operational artifacts
docs/                    Research evidence, UI/UX analysis, generated API docs
archive/                 Superseded Express server, R engine and legacy UI pages
```

`archive/` holds code that is **not** built, tested, type-checked or deployed: the Express
demo server, the R Plumber engine, and the 15 R-engine UI pages. It is retained as a record
of the project's history, not as a runtime path. [`archive/README.md`](archive/README.md)
documents every moved file, every deletion, and why no research evidence was touched.

The operational console is built on a single design system (`src/index.css`): tokenised
colours, typography, radii and shadows, plus `.ss-*` component classes. Pages compose those
classes with layout utilities, so status colour, table density and focus behaviour are
consistent across all 11 screens. The heuristic findings and redesign rationale are recorded
in [`docs/UIUX_ANALYSIS.md`](docs/UIUX_ANALYSIS.md).

For a reusable, end-to-end build specification of this system — including the honesty rules
that must not be relaxed — see [`PROMPT.md`](PROMPT.md).

---

## 8. Tests and evidence

| Suite | Result |
|---|---|
| `py -m pytest backend_tests -q` | 28 passed |
| `py -m pytest pipeline/tests -q` | 76 passed |
| `py scripts/operational_smoke.py` | 86 / 86 checks pass |
| `npx tsc --noEmit` | exit 0 |
| `npm run build` | build succeeds (single 500 kB chunk; warning only) |
| `py scripts/audit_api_auth.py` | 58 operations, 0 non-public without security |
| Browser console sweep | 12 screens, 0 console errors |

Full evidence, including what could not be executed: [`TEST_REPORT.md`](TEST_REPORT.md).

---

## 9. Scientific provenance

The frozen research archive records 4 sites, 32 candidate cross-sensor pairs, 26 successful comparisons, 2,464 manifest entries, and a final audit of 67 PASS / 0 FAIL / 1 WARN. Pooled median absolute disagreement is 5.15 m (S1), 6.88 m (S2), 8.97 m (S3) and 8.23 m (S4); medians of pair medians are reported separately and must not be conflated with pooled values. These figures describe inter-sensor consistency, not absolute accuracy.

Archive entry points: `docs/PATH_C_OUTPUTS.md`, `docs/FINAL_FOUR_SITE_VALIDATION_REPORT.md`, `docs/FINAL_DATABASE_AND_FILE_INTEGRITY_AUDIT.md`.
