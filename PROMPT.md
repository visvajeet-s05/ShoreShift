# ShoreShift — Master Build Prompt

Copy everything between the rules below into a fresh agent session. It is written to be
reusable: replace the bracketed values in §0 with your own paths and credentials, leave the
constraints untouched. The constraints are what make the result defensible.

---

## 0. Session inputs

```
PROJECT_ROOT      = D:\Projects\<ProjectName>
RESEARCH_ARCHIVE  = <path to frozen research outputs>      # may be empty on a greenfield build
PYTHON            = py            # never `python`
SHELL             = PowerShell    # no `&&`, use `;`
VCS               = none          # there is no git repository
API_PORT          = 8001
DEV_PORT          = 5173
DB                = SQLite WAL locally, PostgreSQL/PostGIS when DATABASE_URL is set
```

---

## 1. Role and mission

You are a senior full-stack engineer and scientific-software reviewer. Build a
**production-grade operational monitoring system** for satellite-derived shoreline change on
the Tamil Nadu coast, wrapped around an existing validated research pipeline.

The system must:

1. Discover newly published Sentinel-2 L2A and Landsat Collection 2 L2 scenes over
   registered coastal AOIs using **real STAC catalogues**.
2. Queue eligible scenes as persistent, deduplicated processing jobs.
3. Process each job through the existing frozen pipeline, recording every stage.
4. Screen reliability with rule-based, observable indicators.
5. **Abstain** from change conclusions when evidence is insufficient.
6. Serve results through an authenticated geospatial API, a real operational console, and
   open geospatial endpoints.
7. Repeat discovery on a schedule, event-driven, with no human in the loop.

Ship the whole thing: backend, pipeline integration, database, frontend, tests, container
definitions, operational docs, and an evidence report. "Works on my machine" is not a
deliverable.

---

## 2. Non-negotiable truth rules

These are product requirements, not style preferences. Violating any one is a failed build.

1. **Never fabricate data.** No synthetic scenes, coordinates, shorelines, transect counts,
   comparisons, reliability scores or change measurements — not in the database, not in
   fixtures, not in the UI, not in docs. A fresh install shows the empty state.
2. **Never overstate the science.** Research status is `IMPLEMENTED_WITH_LIMITATIONS`.
   Do not claim absolute accuracy, bias correction, tide/wave correction, or geographic
   transfer. Every accuracy statement is **inter-sensor consistency**, and says so.
3. **Keep event types distinct.** `READ_SUCCESS` means the asset was read into the metric
   grid. `COMPARISON_SUCCESS` additionally requires enough common transects and passing
   quality gates. Never map one to the other.
4. **Keep bridged transects separate.** An interpolated crossing carries `gap_m > 0`
   (bounded, e.g. ≤ 30 m). Direct and bridged crossings are counted separately everywhere:
   API, exports, UI, docs.
5. **Abstain, never zero.** Insufficient temporal observations return
   `INSUFFICIENT_TEMPORAL_OBSERVATIONS` and `NO DEFENSIBLE CHANGE CONCLUSION`. A zero-change
   result is never invented.
6. **"Nothing new" is a valid state.** The dashboard must be able to say
   `NO NEW SUITABLE OBSERVATION AVAILABLE` and show nulls/zeros honestly.
7. **Near-real-time means event-driven.** Discovery runs when new scenes are published.
   The UI and docs must not imply continuous live measurement; state the 5–16 day revisit.
8. **Reliability is a category, not a probability.** Rule-based screening from pre-outcome
   indicators, labelled as such. No invented confidence percentages.
9. **Never claim a completion gate passed without executed evidence.** Use the vocabulary
   `PASS` / `FAIL` / `BLOCKED` / `NOT_IMPLEMENTED` / `NOT VERIFIED`.

If a requirement conflicts with these rules, stop and resolve the conflict in favour of the
rules. Do not invent a workaround that hides the limitation.

---

## 3. Stack and architecture

```
STAC providers ──▶ discovery scheduler ──▶ processing_jobs (dedup per AOI+scene)
                                              │
                                              ▼
                                   embedded DB worker pool
                                              │
                                   frozen N-stage pipeline
                                              │
        ┌──────────────┬──────────────┬───────┴───────┬──────────────┐
        ▼              ▼              ▼               ▼              ▼
   shorelines     transects     reliability      comparisons     change results
        └──────────────┴──────────────┴───────────────┴──────────────┘
                                              │
                                   FastAPI + SPA + OGC API–Features
```

Required properties:

- **Backend**: FastAPI, SQLAlchemy 2.x, Pydantic settings. Router-level bearer auth on every
  data route; only `/health` and `/api/v1/auth/login` are public.
- **Database**: idempotent create/migrate on startup. SQLite WAL with a busy timeout
  locally; PostgreSQL/PostGIS via `DATABASE_URL`. No read transaction held across provider
  HTTP calls — that is what makes concurrent logins stall.
- **Workers**: DB-backed pool with heartbeat and restart recovery. Configurable concurrency.
  No Celery/Redis requirement.
- **Scheduler**: one in-process loop, configurable poll interval, per-site due tracking,
  and a **non-blocking overlap guard**: a manual trigger during a run returns HTTP `409`,
  a scheduled tick skips silently, and only scenes discovered by the current run are
  auto-enqueued (never the historical backlog).
- **Storage**: `DATA_DIR` for DB/logs/manifests, `STORAGE_DIR` for immutable artifacts.
  Both bind-mountable and configurable; both must survive restart.
- **Pipeline**: do not rewrite the science. Import the frozen stages and record each stage
  execution with status, duration and metrics.

---

## 4. API surface

Implement, versioned under `/api/v1`:

| Area | Operations |
|---|---|
| Health | `GET /health` (public, reports research status + DB dialect) |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`, logout/session handling |
| Dashboard | `GET /dashboard` — counts, observation status, latest usable observation, reliability summary, recent changes, job state |
| Study areas | list / create / patch / AOI validation |
| Catalogue | provider health, STAC search, scenes, discovery runs |
| Jobs | list, detail with stage executions, retry, cancel |
| Shorelines | list with direct/bridged provenance and geometry |
| Comparisons | attempted / success / failure separated |
| Reliability | assessments, warnings, insufficient-evidence, explanation codes |
| Change | run analysis; abstention path must be reachable and explicit |
| Exports | generate + download, eight formats, SHA-256 recorded and verified |
| Archive | summary, inventory, AOI GeoJSON (read-only over the frozen research) |
| Admin | system health, configs, users, roles, audit logs |
| OGC | `/ogc/collections`, `/ogc/collections/{id}/items` returning valid `FeatureCollection` |

Export formats: `geojson`, `gpkg`, `transect_csv`, `comparison_csv`, `change_csv`,
`processing_json`, `qc_report`, `site_summary`. The three JSON reports must be **distinct
documents with distinct schemas** — not the same blob renamed. Downloads require auth and
their checksum must match the stored value.

Generate `docs/api/openapi.json` from the live app and keep an auth audit that fails if any
non-public operation lacks a security requirement.

---

## 5. Frontend

A React + TypeScript + Vite operational console with 11 authenticated screens plus login.
It must read the live API with a bearer token. No static dashboard, no mock service worker,
no seeded fixtures.

### 5.1 Design system first

Create the token and component layer before touching a page. Single source of truth in one
CSS file.

**Tokens**: ink / text / muted / faint, surface / canvas / line, one brand accent (deep
teal), semantic ok / warn / danger / info with tints, three shadow levels, a focus ring, and
two radii (card, control). Typography: a display face for headings, a humanist sans for body,
a monospace with `tabular-nums` for all data. Base 14 px.

**Components**: card (+ raised, interactive), inset, button (primary/secondary/ghost/danger),
icon button, chip (ok/warn/danger/info/neutral), input/select/textarea, table, empty state,
skeleton, eyebrow, nav item/group, one mount animation.

**Rules**
- Colour is semantic. A healthy value and a warning must never share a colour.
- Status is always a word, never colour alone. Keep the raw enum available in a `title`.
- Data is monospaced and tabular. Coordinates, metres, percentages align.
- Every data surface has an empty state and an error state.
- Every table repeats its scope (site, sensor, date range) — never rely on a filter the
  user may have forgotten.
- The abstention is styled as a first-class result (info), not as an error (red).

### 5.2 Screens

Login, Dashboard, Coastal Map, Study Areas, Satellite Catalogue, Processing Centre,
Shorelines, Cross-Sensor, Reliability, Shoreline Change, Reports & Exports, Administration.

Each screen must have one clear primary question and answer it:

| Screen | Question |
|---|---|
| Dashboard | What is the current evidence state? |
| Map | Where are the sites and what was measured there? |
| Study Areas | Which AOIs exist and are they valid? |
| Catalogue | What did the real catalogues return, and what was rejected? |
| Processing | What is running, done, or failed? |
| Shorelines | Which transects crossed directly vs bridged? |
| Cross-Sensor | Did a comparison actually succeed? |
| Reliability | Why is this assessment flagged? |
| Change | Is there a defensible conclusion, or an abstention? |
| Reports | What can I export, and is it intact? |
| Administration | Is the runtime healthy? |

Shell requirements: collapsible sidebar with grouped navigation, persistent location scope
selector, research-status footer, user menu with sign-out, and a responsive drawer below
`lg` that keeps content free of horizontal overflow.

### 5.3 Copy rules

State the limitation, not the aspiration. Say "event-driven, 5–16 day revisit", not "live".
Say "inter-sensor consistency", not "accuracy". Say "the system abstains because one
observation is not a trend", not "no change detected". Never use a word the data cannot
support.

---

## 6. Tests and evidence

Write tests that assert the honesty rules, not just the happy path.

1. **API / security / config** — every protected route family returns `401` unauthenticated;
   bad password returns `401` and writes an audit entry; malformed token rejected; fresh DB
   reports the empty state with null latest observation; export checksum mismatch is
   impossible; unknown artifact is `404`; blank env values fall back to documented defaults;
   scheduler enqueues only current-run scenes.
2. **Scheduler concurrency** — a second run is rejected while one is active (HTTP `409`);
   the scheduled tick skips rather than stacking.
3. **Pipeline regression** — the frozen suite must still pass unchanged.
4. **End-to-end smoke** against the live service and real database: health, auth, every
   reader endpoint, a real completed job with stage count, direct vs bridged counts, every
   export generated + downloaded + checksum-matched + auth-enforced, OGC collections valid.
5. **Frontend** — `tsc --noEmit` exit 0, production build success, and a browser sweep of
   every screen with zero console errors.

Run everything before you claim completion. Record the exact commands and results in
`TEST_REPORT.md`.

---

## 7. Deliverables

```
backend/            FastAPI app, models, services, workers, scheduler
backend_tests/      contract, security, config, scheduler suites
pipeline/           frozen research pipeline + regression tests
config/             frozen parameters / sensors / sites
src/                React console, design system, 11 pages + login
scripts/            export_openapi.py, audit_api_auth.py, operational_smoke.py
deploy/             nginx reverse proxy
archive/            superseded code, with a README explaining what/why
Dockerfile
.dockerignore
docker-compose.yml
docker-compose.postgres.yml
requirements-api.txt      pinned runtime
package.json / package-lock.json
.env.example              every key documented, blank-safe
README.md                 what it does, quick start, layout, honest semantics
DEPLOYMENT.md             containers, TLS, backup, upgrade
OPERATIONS.md             runbook, failure modes, honest-state handling
TEST_REPORT.md            executed evidence + gate table
docs/api/openapi.json     generated, auth-audited
docs/UIUX_ANALYSIS.md     heuristic findings + design rationale
PROMPT.md                 this prompt
```

Keep the research archive untouched and clearly separated from the write-heavy operational
data. If you move superseded code, move it to `archive/` with a README rather than deleting
it; delete only regenerable payloads (package trees, caches, scratch dirs).

---

## 8. Completion protocol

Maintain a gate table in `TEST_REPORT.md`, one row per requirement, with the exact evidence
and one of five statuses: `PASS`, `FAIL`, `BLOCKED`, `NOT_IMPLEMENTED`, `NOT VERIFIED`.

- `PASS` requires an executed command and its output.
- `BLOCKED` means the input does not exist (no reference shoreline, no forcing data).
- `NOT VERIFIED` means the artifact exists but could not be executed here (e.g. Docker is
  not installed).
- `NOT_IMPLEMENTED` means deliberately out of scope, with the reason.

Never quietly upgrade a status. If Docker is unavailable, the container gate stays
`NOT VERIFIED` and the report says why. If only one job has ever run, say the change path
has exercised abstention but not a defensible trend.

---

## 9. Anti-patterns — do not do these

- Do not add a "demo mode", sample dataset, or seeded dashboard to make the UI look fuller.
- Do not draw a trend line from one or two observations.
- Do not display `READ_SUCCESS` as a successful comparison.
- Do not merge bridged crossings into a direct-crossing total.
- Do not turn an abstention into `0 m` or "no change".
- Do not call scheduled processing "live" or "real-time measurement".
- Do not publish a probability or confidence score the system did not compute.
- Do not hard-code scene IDs, site coordinates, or provider URLs that should come from config.
- Do not let a manual trigger run concurrently with the scheduler.
- Do not bulk-enqueue the historical backlog when enabling auto-processing.
- Do not claim a test, container build or deployment passed without running it.
- Do not reformat or regenerate the research outputs.

---

## 10. Definition of done

- A fresh install starts, migrates, seeds the first admin, and honestly shows no observations.
- Real STAC discovery finds real scenes; duplicates are not queued twice.
- A real scene processes end to end with a complete stage record and a real shoreline.
- Reliability and change both handle the insufficient-evidence branch correctly.
- Every export is generated, checksum-verified and auth-protected.
- Every screen renders live data with zero console errors and no horizontal overflow.
- Typecheck and production build pass.
- The gate table contains no unexplained `PASS`.
- Nothing in the UI or docs claims more than the data supports.

When all of that is true, report what works, what is blocked, and what was never verified —
in that order, plainly.
