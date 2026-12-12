# Archive: superseded code

This directory holds code that was **part of the project's history but is not part of the
operational system**. It exists so the repository can be clean without destroying the record
of how the project got here. Nothing in `archive/` is imported, built, type-checked, tested,
containerised or deployed.

The active system is `backend/` + `pipeline/` + `src/` + `config/`. Everything below was
moved aside because it either calls a removed API, duplicates a replaced implementation, or
serves the discontinued R-engine architecture.

## What is here and why

### `legacy-express/`

The original TypeScript/Express demo server: `server.ts`, `server/db.ts`,
`server/demoData.ts`, `server/fileValidator.ts`, `server/rProxy.ts`.

- `demoData.ts` generated hard-coded placeholder records. It is the exact opposite of the
  honesty rule the operational system enforces, so it cannot stay on the runtime path.
- `rProxy.ts` forwarded requests to the R Plumber service, which no longer exists.
- The Express server as a whole was replaced by the FastAPI service in `backend/`.

### `legacy-r-engine/`

The R analysis backend (`R/*.R`, `plumber.R`, `install_packages.R`, `start_api.R`,
`verify_site_boxes.R`, `search_satellite_catalogues.py`, schema and run artifacts).

- The R engine was the exploratory research implementation. Its scientific results are already
  frozen and preserved elsewhere (`docs/`, `outputs/`, `data/manifests/`).
- The operational pipeline is now the Python package in `pipeline/`, invoked by
  `backend/services/pipeline_runner.py`.
- Two heavy regenerable payloads were **deleted rather than archived** because they are
  reproducible from public package repositories and would have added roughly a gigabyte of
  noise: `r-engine/library/` (installed R packages) and `r-engine/tmp/` (scratch output).
  No source file was deleted; only the installed-package tree and the scratch directory were.

### `legacy-ui/`

`src/legacy/` — the 15 React pages written against the R-engine API
(`OverviewPage`, `ExtractionPage`, `MethodComparisonPage`, `UncertaintyPage`,
`StatisticalReliabilityPage`, `SiteAdaptivePage`, `ShorelineChangePage`,
`PreprocessingPage`, `SatelliteDataPage`, `CoastalGisMapPage`, `StudyAreasPage`,
`ReportsPage`, `SettingsPage`, `REngineBanner`, plus their `README.md`).

- These pages read endpoints that no longer exist and shipped an "R engine unavailable" banner.
- They are visually and structurally superseded by the 11 operational pages in `src/pages/`,
  which were rewritten against the FastAPI contract and the `ss-*` design system.
- `tsconfig.json` excludes `archive/`, so this code is not type-checked.

## What was deleted (not archived)

| Item | Reason |
|---|---|
| `r-engine/library/` | Installed R packages; reproducible via `install_packages.R` |
| `r-engine/tmp/` | Scratch output; reproducible |
| `bun.lock` | Project runs on npm; two lockfiles invite divergence |
| `metadata.json` | Stale scaffold metadata, unused |
| `.pytest_cache/`, all `__pycache__/` | Byte-code caches |
| `data/cache/reflective_arrays/*` (1.3 GB) | Windowed COG pixel cache; documented as disposable and not evidence — the next run re-reads from the provider |
| empty `r-engine/` directory after the move | Nothing left in it |
| npm dependencies `jspdf`, `jspdf-autotable`, `recharts` | Used only by archived legacy pages |

## What was deliberately *not* touched

The Path C research archive remains exactly as validated:

- `docs/` research reports and figures (including the hash-verified `PATH_C_OUTPUTS.md`)
- `data/manifests/`, `data/catalogue/`, `data/gis/`, `data/processed/`, `data/results/`
- `outputs/`
- `config/` frozen parameters, sensors and sites
- `pipeline/` and its 76-test regression suite

If anything here is ever needed again, it is a `git`/copy restore away — no research
evidence, result table or figure was removed by the cleanup.

## Restoring a file

Copy it back to the path it came from:

```powershell
Copy-Item archive\legacy-ui\legacy\OverviewPage.tsx src\pages\OverviewPage.tsx
```

Then re-add it to the router **and** remove `archive` from the `exclude` list in
`tsconfig.json` only if you intend to maintain it. Restoring a page without reworking it
against the FastAPI contract will produce a page that calls dead endpoints.
