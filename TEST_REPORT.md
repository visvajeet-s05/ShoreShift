# ShoreShift Operational Test & Verification Report

| Field | Value |
|---|---|
| Report date | 2026-12-11 |
| Environment | Windows, Python 3.14, Node.js 22, local SQLite WAL |
| Research status | `IMPLEMENTED_WITH_LIMITATIONS` |
| Operational API | `uvicorn backend.app:app` on `127.0.0.1:8001`, 1 worker process |
| Operational DB | `data/shoreshift.sqlite` (WAL) |
| Evidence logs | `data/logs/operational_smoke.txt`, `data/logs/api_boot*.txt` |

Everything below was executed unless explicitly marked **NOT RUN**.

---

## 1. Summary

| Suite | Command | Result |
|---|---|---|
| API contract / security / config / scheduler | `py -m pytest backend_tests -q` | **28 passed** in 5.22 s |
| Path C pipeline regression | `py -m pytest pipeline/tests -q` | **76 passed** in 4.20 s |
| End-to-end operational smoke | `py scripts/operational_smoke.py` | **86 / 86 pass, 0 fail** |
| API auth coverage | `py scripts/audit_api_auth.py` | 51 paths, 58 operations, **0 non-public without security** |
| TypeScript | `npx tsc --noEmit` | **exit 0** |
| Production build | `npm run build` | **success**, single 505 kB chunk (warning only) |
| Console render sweep | in-app browser, 12 screens | **0 console errors** |
| Container build / compose | `docker compose up` | **NOT RUN** — Docker unavailable |

---

## 2. API contract and security tests

`backend_tests/` runs against a freshly migrated, isolated SQLite database with workers and scheduler disabled. No provider network calls, no fabricated observations.

Verified behaviours:

- `/health` is public and reports `research_status: IMPLEMENTED_WITH_LIMITATIONS` and database dialect.
- All 12 protected route families return `401` without a token: dashboard, study-areas, catalogue/providers, jobs, shorelines, comparisons, reliability, changes, exports, archive/summary, admin/health, `/ogc/collections`.
- Bad password returns `401` with no token, and an `AUTH_LOGIN_FAILED` audit entry is written.
- `/auth/me` returns the authenticated identity and role.
- A malformed bearer token is rejected with `401`.
- **Empty-state honesty**: on a fresh database the dashboard returns `observation_status: NO NEW SUITABLE OBSERVATION AVAILABLE`, `latest_usable_observation: null`, and zero counts. No placeholder observation is invented.
- Study-area lifecycle: create with GeoJSON boundary → list → AOI validation (`valid: true`) → patch.
- Catalogue starts empty (`total: 0`) while providers are registered.
- Unsupported export format returns `400`.
- Export generation returns `201`; download checksum equals stored SHA-256; the same download without a token returns `401`.
- OGC collections are valid metadata with `id` and `links`.
- Unknown artifact download returns `404`.
- **Configuration bootstrap**: every key in `.env.example` is loaded in a subprocess; a blank `DATABASE_URL=` must resolve to SQLite (never `""`), blank provider URLs must fall back to real endpoints, and paths/workers/scheduler must resolve to documented defaults.
- **Scheduler auto-processing** (two tests against an isolated database): enabling `auto_process` enqueues only scenes registered by the current discovery run, never the historical eligible backlog; disabling it registers scenes without queueing.
- **Scheduler overlap guard**: a second discovery run is rejected while one is active (`DiscoveryAlreadyRunning`, surfaced as HTTP `409` on the admin trigger), and a scheduled tick skips instead of stacking.

### Defect found and fixed during verification

Copying `.env.example` to `.env` as documented set `DATABASE_URL=""`, which overrode the SQLite default and would have raised on engine creation. `backend/config.py` now treats blank values as unset (`_env(...)`) for the database URL, data/storage paths and all provider endpoints. The fix is covered by `backend_tests/test_config.py` and verified end to end in §3.1.

---

## 3. End-to-end operational smoke (`scripts/operational_smoke.py`)

86 checks against the live service and database. Coverage:

### Service and security
- `/health` 200, research status, database ok.
- SPA served at `/` (200).
- Dashboard, OGC and exports reject anonymous requests with 401.
- Login 200, `/auth/me` 200.

### Reader endpoints (all 200)
dashboard, study-areas, catalogue providers, scenes, discovery-runs, jobs, shorelines, comparisons, reliability, warnings, insufficient-evidence, changes, exports, archive summary, archive inventory, archive AOIs GeoJSON, admin health, configs, users, roles, audit-logs, `/ogc`, `/ogc/collections`.

### Real pipeline output
- Completed job `job-e305d4feda98`, site **S1**, scene `S2C_44PMV_20261120_0_L2A`, status `COMPLETED_WITH_WARNINGS`.
- **24 / 24** execution stages `COMPLETED`.
- Extracted shoreline `shl-fb34e00603bb` with valid GeoJSON geometry.
- 134 transects, 110 `OK`; **106 direct** crossings and **4 bridged**, every bridged `gap_m > 0`, maximum 30.0 m.
- Reliability assessment present with `REQUIRES_REVIEW`.
- Change analysis returns **201** with `INSUFFICIENT_TEMPORAL_OBSERVATIONS` and `NO DEFENSIBLE CHANGE CONCLUSION`.

### Exports
All eight formats generated (201), downloaded (200), SHA-256 matched, and rejected without a token (401):

| Format | Bytes |
|---|---|
| geojson | generated + verified |
| gpkg | generated + verified |
| transect_csv | generated + verified |
| comparison_csv | generated + verified |
| change_csv | generated + verified |
| processing_json | 10,293 |
| qc_report | 17,209 |
| site_summary | 54,313 |

The three JSON reports are **distinct documents** with different schemas:

- `processing_json` carries the job record, 24 stage executions with durations and metrics, and artifact checksums.
- `qc_report` carries a QC summary (warnings by severity/code, reliability counts, shoreline validity counts), every warning, reliability assessments, shoreline QC, and explicit abstentions.
- `site_summary` carries 7 per-site aggregates: shoreline counts, sensors, direct/bridged totals, latest observation, comparison success, latest reliability and change state.

### OGC
- At least one collection exposed (3 present).
- `study_areas` items 200 and a valid `FeatureCollection`.

### Concurrency regression (SQLite write lock)
A forced discovery run lasting **185.5 s** was executed while 8 concurrent logins were issued. All 8 returned `200` at **0.50–0.55 s**. Before the fix, the same load failed at the 30 s busy timeout. The fix ends the read transaction before provider HTTP and writes in short transactions.

---

### 3.1 Live STAC discovery and auto-processing guard

A real scheduler trigger was executed against all four monitored sites after enabling `auto_process`:

| Site | Scenes found | New | Eligible | Jobs queued |
|---|---|---|---|---|
| S1 | 29 | 0 | 18 | 0 |
| S2 | 26 | 0 | 21 | 0 |
| S3 | 9 | 0 | 4 | 0 |
| S4 | 47 | 0 | 31 | 0 |

`provider_errors` was empty for every site and the total job count stayed at 1. This proves three things simultaneously: discovery contacts the live catalogues, deduplication works, and enabling auto-processing does not bulk-enqueue the 74-scene historical eligible backlog. `last_tick_at` advanced with `last_error: null`.

### 3.2 Clean-database bootstrap (documented quick start)

A second instance was started on port 8002 with only `.env.example` semantics: fresh `DATA_DIR`/`STORAGE_DIR`, `DATABASE_URL=""`, workers and scheduler disabled, seed admin from the example. Result:

| Check | Result |
|---|---|
| Process start + migration + seed | OK |
| `GET /health` | 200, `database.ok: true`, dialect `sqlite`, `IMPLEMENTED_WITH_LIMITATIONS` |
| `POST /api/v1/auth/login` (seed admin) | 200 |
| `GET /api/v1/dashboard` | `NO NEW SUITABLE OBSERVATION AVAILABLE` |
| Counts | all zero (0 sites, 0 scenes, 0 shorelines, 0 jobs) |
| `latest_usable_observation` | `null` |

No placeholder data appears on a blank install. Process and temp database were removed after the check.

---

## 4. Front-end verification

- `npx tsc --noEmit` → exit 0.
- `npm run build` → success; `dist/assets/index-*.js` ≈ 505 kB (gzip 144 kB). Vite emits a
  chunk-size advisory because the app is a single route bundle; it is not a build failure.
- FastAPI serves `dist/` at `/`; deep links fall back to the SPA shell.

In-app Chromium sweep after a real login (`admin`), one pass through all 11 operational
screens plus the login screen:

| Screen | Rendered | Console errors |
|---|---|---|
| Login | split-panel brand + credential form, research-status disclaimer | 0 |
| Dashboard | real counts: 7 sites, 134 scenes (88 eligible), 134 transects, 1 completed job; duplicate recent-change rows collapsed | 0 |
| Coastal Map | site selector + verified baselines/transects layer, coordinate badge | 0 |
| Study Areas | 7 registered sites with validation state and actions | 0 |
| Satellite Catalogue | STAC search form + discovered scene table with rejection reasons | 0 |
| Processing Centre | job queue with stage metadata; selected job detail | 0 |
| Shorelines | direct vs bridged provenance, `gap_m` shown separately | 0 |
| Cross-Sensor | separate attempted / success / failure states | 0 |
| Reliability | assessments table + explanation codes + warning console | 0 |
| Shoreline Change | analysis form + explicit abstention result | 0 |
| Reports & Exports | scope selector + 8 formats + checksum | 0 |
| Administration | runtime health, worker pool, scheduler, configs, users, audit | 0 |

No mock backend, no static screenshot: every screen reads the live API with a bearer token.
Responsive check at a 1000 px viewport: the sidebar collapses to a drawer, the content column
reflows without horizontal overflow (`document.scrollWidth ≤ innerWidth`), and the drawer
opens/closes from explicit labelled controls.

### 4.1 Visual system and copy audit

All 11 screens and the login shell were rebuilt on one token and component layer
(`src/index.css`): semantic status colour, monospace tabular data, consistent card/table/
form/empty-state treatments, and a single brand accent. The redesign also removed
"live measurement" and accuracy language from the console; the UI states event-driven
processing and the 5–16 day revisit explicitly.

Findings, design decisions and known limits are recorded in
[`docs/UIUX_ANALYSIS.md`](docs/UIUX_ANALYSIS.md).

---

## 5. Scientific archive verification (frozen, re-checked)

These are research-archive facts, not operational claims:

- Four-site final audit: **67 PASS / 0 FAIL / 1 WARN**. The single warning is S4 search-box coverage (0.546).
- 0 missing files, 0 hash mismatches, **2,464** manifest entries, no self-referential hashes.
- 32 candidate cross-sensor pairs: **26 successful**, 5 skipped cloudy, 1 too few common transects.
- Pooled median absolute disagreement: S1 5.15 m, S2 6.88 m, S3 8.97 m, S4 8.23 m. Medians of pair medians (5.12 / 5.95 / 7.47 / 9.21 m) are a different statistic and are not interchangeable.
- S1 and S3 retain coarse fallback baselines with recorded rejection reasons.
- `docs/PATH_C_OUTPUTS.md` is hash-verified; the pre-Path-C audit is archived and marked superseded.

No research result was regenerated, modified or reinterpreted for this operational work.

---

## 6. Completion gates

Status vocabulary: **PASS** (executed with evidence), **FAIL** (attempted, did not meet the gate), **BLOCKED** (cannot be satisfied with available inputs), **NOT_IMPLEMENTED** (deliberately out of scope), **NOT VERIFIED** (artifact exists, execution impossible in this environment).

### Architecture and scope

| # | Gate | Status | Evidence |
|---|---|---|---|
| G1 | Existing Path C research preserved and immutable | **PASS** | 2,464 manifest entries, 67/0/1 audit, archive endpoints read-only, no pipeline re-run |
| G2 | Research status never overstated | **PASS** | `IMPLEMENTED_WITH_LIMITATIONS` in `/health`, console, every export payload |
| G3 | Operational system built around, not replacing, the pipeline | **PASS** | `pipeline_runner` imports the frozen stages; `pathc-v1.0` config unchanged |
| G4 | Two environments separated and traceable | **PASS** | `docs/` + `data/manifests/` vs `data/shoreshift.sqlite` + `storage/`; every job stores config version and scene IDs |
| G5 | Functioning code preserved; no unjustified reorganisation | **PASS** | Superseded code moved to `archive/` (Express server, R engine, legacy UI) with `archive/README.md`; backend routers retained; `npm run dev` starts Vite |

### Data acquisition and near-real-time

| # | Gate | Status | Evidence |
|---|---|---|---|
| G6 | Real STAC discovery, no hardcoded scenes | **PASS** | 2 provider records covering 4 live STAC endpoints (CDSE + Earth Search, LandsatLook + Planetary Computer), both `AVAILABLE`; 119 scenes from live catalogues across 13 discovery runs; no scene IDs hard-coded |
| G7 | Event-driven processing of new suitable scenes | **PASS** | Scheduler running, 300 s poll; live trigger found 29/26/9/47 scenes with 0 errors; auto-process queues only current-run scenes |
| G8 | Honest "nothing new" state | **PASS** | Empty DB returns `NO NEW SUITABLE OBSERVATION AVAILABLE`; test coverage |
| G9 | Near-real-time not misrepresented as live measurement | **PASS** | UI and docs state event-driven semantics and 5–16 day revisit limits |

### Scientific honesty

| # | Gate | Status | Evidence |
|---|---|---|---|
| G10 | No fabricated scenes/coordinates/shorelines/comparisons | **PASS** | Fresh DB reports zero; all operational rows anchored to real scene IDs and hashes |
| G11 | `READ_SUCCESS` never converted to `COMPARISON_SUCCESS` | **PASS** | Comparison status enum stored separately; 0 successes on a single-scene site |
| G12 | Bridged transects distinct, positive `gap_m` | **PASS** | 4 bridged, `gap_m ∈ (0, 30.0]`, counted separately in API and exports |
| G13 | Explicit abstention instead of zero-change | **PASS** | `INSUFFICIENT_TEMPORAL_OBSERVATIONS` + `NO DEFENSIBLE CHANGE CONCLUSION` returned with 201 |
| G14 | Reliability not presented as probability | **PASS** | Console and exports label categories as descriptive rule-based screening |
| G15 | Absolute accuracy / bias correction validated | **BLOCKED** | 0 of 20 candidate reference datasets verified; no DGPS/lidar |
| G16 | Tide and wave correction | **BLOCKED** | FES2022 / ERA5 forcing unavailable |
| G17 | Geographic transfer to unvalidated coastlines | **BLOCKED** | No independent reference outside the four fitted sites |

### API and interface

| # | Gate | Status | Evidence |
|---|---|---|---|
| G18 | Real geospatial API, not a mock | **PASS** | FastAPI, 51 paths / 58 operations, `docs/api/openapi.json` |
| G19 | Authentication on every data route | **PASS** | 0 non-public operations without security; 401 tests across 12 families |
| G20 | OGC API–Features with valid geometry | **PASS** | 3 collections, valid `FeatureCollection`, GeoJSON geometry on shorelines |
| G21 | Eight working export formats with integrity | **PASS** | 8/8 generate + download + SHA-256 match + auth enforced; reports distinct |
| G22 | Operational console, live data, no static demo | **PASS** | 12 screens, 0 console errors, live counts, login gate + session expiry |
| G23 | Front end builds and type-checks | **PASS** | `tsc --noEmit` exit 0; `npm run build` success |

### Deployment and operations

| # | Gate | Status | Evidence |
|---|---|---|---|
| G24 | Containerised deployment definition | **NOT VERIFIED** | `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `docker-compose.postgres.yml`, `deploy/nginx.conf` authored; **Docker not installed**, so never built or started |
| G25 | PostgreSQL/PostGIS path | **NOT VERIFIED** | SQLAlchemy/`psycopg` path and overlay authored; not executed |
| G26 | Reproducible dependency manifest | **PASS** | `requirements-api.txt` pins runtime versions; full binary-wheel resolution succeeds on cp314 (`pip install --dry-run`); `package-lock.json` pins the front end |
| G27 | Operational documentation set | **PASS** | `README.md`, `.env.example`, `DEPLOYMENT.md`, `OPERATIONS.md`, `docs/api/openapi.json`, this report |
| G28 | Backend / API test suite | **PASS** | 28 tests, new suite, all passing |
| G29 | Pipeline regression suite | **PASS** | 76 tests passing |
| G30 | End-to-end operational verification | **PASS** | 86/86 smoke checks |
| G31 | Concurrent auth during discovery (write-lock regression) | **PASS** | 185.5 s run, 8/8 logins 200 at 0.50–0.55 s |
| G32 | Audit trail and login resilience | **PASS** | Isolated audit writes, retry on lock, `AUTH_LOGIN_FAILED` recorded, login unaffected |
| G33 | Metrics/monitoring endpoint (Prometheus) | **NOT_IMPLEMENTED** | Health, admin health, stage timings and audit logs provide observability; no metrics exporter was requested or added |
| G34 | Celery/Redis distributed workers | **NOT_IMPLEMENTED** | Deliberate: DB-backed pool is the tested topology; Celery is optional and unused |
| G35 | Design-system consistency and copy honesty | **PASS** | All 12 screens on one token/component layer; semantic status colour; no "live measurement" or accuracy claims; rationale in `docs/UIUX_ANALYSIS.md` |
| G36 | Non-destructive removal of superseded material | **PASS** | 40 files moved to `archive/` with `archive/README.md`; only regenerable payloads and caches deleted; research archive byte-identical |

Gate totals: **29 PASS, 3 BLOCKED, 2 NOT VERIFIED, 2 NOT_IMPLEMENTED, 0 FAIL** across 36 gates.

The three `BLOCKED` gates are scientific-validation limits of the frozen research scope, not operational defects. The two `NOT VERIFIED` gates (G24, G25) are the container/PostGIS path, which could not be executed here because Docker is not installed on this machine.

---

## 7. What is not proven

Stated plainly so no reader over-reads this report:

1. **Container deployment works.** The files are authored and reviewed; they were never built or started. `docker compose up` is unverified.
2. **PostGIS parity with SQLite.** The Postgres driver and overlay exist; no migration or query was run against a live PostGIS instance.
3. **Absolute shoreline accuracy.** No independent reference exists. All accuracy language in this repository refers to inter-sensor consistency.
4. **Tide/wave correction.** Not modelled; water-level effects remain inside the disagreement floor.
5. **Sustained throughput beyond two workers.** The pool is correct and restart-safe; large backlogs were not load-tested.
6. **Multi-scene change detection on the operational DB.** Only one completed operational job exists, so the change path has exercised the abstention branch, not a defensible trend.
7. **Screen-reader accessibility.** Landmarks, labels and focus order were reviewed manually; no automated or assistive-technology audit was run.

---

## 8. Reproduction

```powershell
# API + worker pool + scheduler
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001 --workers 1

# Suites
py -m pytest backend_tests -q
py -m pytest pipeline/tests -q
py scripts/operational_smoke.py
py scripts/audit_api_auth.py
npx tsc --noEmit
npm run build
```

The smoke script asserts against the live database, so its job/scene identifiers refer to the recorded operational run. On a fresh deployment it will report the honest empty state until the first real scene is discovered and processed.
