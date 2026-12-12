# ShoreShift Phase 1.1 Technical Verification

**Verification date:** 2026-12-08 (client date, Asia/Kolkata)  
**Verdict:** PARTIALLY COMPLETE; environmental and data blockers remain.

This report records fresh checks run in the current workspace. Earlier reports are historical; where their claims conflict with these read-only checks, current observations below take precedence. No R packages were installed and no study-area rows were changed.

## A. Environment verification

### R and Plumber

- R is installed at `C:\Program Files\R\R-4.6.2`; direct `Rscript --version` reported R 4.6.2 (2026-10-29).
- All ten packages listed by `r-engine/install_packages.R` are **NOT INSTALLED**: `plumber`, `jsonlite`, `terra`, `sf`, `dplyr`, `ggplot2`, `exactextractr`, `trend`, `lwgeom`, `geojsonsf`.
- Package versions are therefore unavailable. Startup probe `library(plumber); plumber::plumb("r-engine/plumber.R")` failed immediately: `there is no package called 'plumber'`.
- Plumber startup and endpoint connectivity on port 8000 are **not verified**; API did not start. A TCP probe to `127.0.0.1:8000` failed (no listener at probe time). No successful request to `/health` was made.
- R printed four locale initialization warnings (`LC_COLLATE`, `LC_CTYPE`, `LC_MONETARY`, `LC_TIME` could not be set to C.UTF-8). This did not prevent querying the R version/packages.
- No package installation was attempted: installing ten packages can modify the host R library and needs network/build dependencies; this verification objective only required status/version/failure evidence.

### Python

Python 3.14.6 is available via `C:\Users\gokul\AppData\Local\Python\pythoncore-3.14-64\python.exe` (the Windows Store `python` alias did not launch). Direct `importlib.metadata` query:

| Distribution | Version/status |
|---|---|
| numpy | 2.4.6 |
| pandas | 3.0.6 |
| geopandas | NOT INSTALLED |
| rasterio | 1.5.1 |
| shapely | 2.1.2 |
| scikit-learn | 1.9.1 |
| scipy | 1.18.0 |
| statsmodels | 0.15.0 |
| matplotlib | 3.11.1 |
| earthengine-api | NOT INSTALLED |
| pystac-client | NOT INSTALLED |

Python is not required for the current native R pipeline, but these absent packages preclude the documented Python geospatial/catalogue route without setup. No Python package was installed.

## B. Node project verification

- `npm run lint` (TypeScript `tsc --noEmit`): **PASS** (exit 0).
- `npm run build` (Vite 8.4.1): **PASS** (exit 0; 2,480 modules transformed).
- Build emitted existing advisories: `__dirname` is unsupported by Vite native config loader; output JS chunk exceeds 500 kB. These are warnings, not build failures.
- The project's `npm start` entry points to `node server.ts`; this was not used as an API test because no server/API startup was required to inspect SQLite and startup would initiate app behavior. Node API health is not verified.

## C. Database and API data state

Read-only `better-sqlite3` inspection of `data/shoreshift.sqlite`:

- SQLite `integrity_check`: **ok**; `foreign_key_check`: no rows.
- Tables present: `study_areas`, `satellite_images`, `reference_shorelines`, `analyses`, `settings`.
- Study areas: 3, all Chennai region: Marina Beach (`sa-marina-chennai`), Mahabalipuram (`sa-mahabalipuram`), Adyar River Mouth (`sa-adyar-mouth`). All have WGS84-like decimal degree coordinates and GeoJSON Feature/Polygon text in `boundary_geojson`.
- Suitability flags: Marina **1**; Mahabalipuram **0**; Adyar **0**. This conflicts with Marina's researcher note (“awaiting researcher boundary and field slope confirmation”) and older audits which report all flags as zero. It is a data-quality inconsistency to resolve with the researcher; no flag was changed.
- Duplicate normalized study-area names: none. Duplicate geography/overlap was not tested; coordinates are distinct but Marina/Adyar are in the same broad Chennai coast region.
- `satellite_images`: **0 rows**; `reference_shorelines`: **0 rows**. No satellite sensor counts or reference validation observations exist in this DB snapshot.
- Configured S1–S4 study-area records: **0**. No records were inserted because verified site boundaries and user-approved sub-stretches are absent.
- `analyses` count was not used to infer validated science; analysis history may contain disconnected/prior demonstrations and requires provenance review before reuse.

Schema requirements and guarded SQL template are in `DATABASE_SCHEMA_AUDIT.md`. Geometry has no CRS column; RFC 7946 GeoJSON coordinates are expected in longitude/latitude (WGS 84 / CRS84), and no projection metadata is persisted for study-area geometry. Existing boundaries are not evidence that the four project-site boxes are verified.

## D. Configuration compatibility observations

- `config/sites.yaml` declares S1–S4, shared transect spacing/max/length and pending reference tiers. `config/parameters.yaml` duplicates transect settings; current values match (100 m, 150, 3 km).
- Site environments include harbour/structures, delta/estuary, sandy open coast, and mixed/reef coast. The application's DB/API enum only supports sandy, urban/engineered, and river-mouth; mixed/reef S4 has no direct enum value. Delta and mixed environments need an explicit modeling/DB decision before records are created.
- `config/sensors.yaml` lists Landsat 5/7/8/9 and Sentinel-2, but `server.ts` accepts only Landsat 8/9 and Sentinel-2. `common.R` treats every non-Sentinel source as Landsat 8/9 band mapping, so Landsat 5/7 may use similar indices but sensor identity/support is not explicit end-to-end. Do not ingest L5/L7 until support is made explicit and tested.
- Sentinel-2 YAML band mapping (B3/B8/B11) matches `common.R` layer indices (3/8/11) only for a raster stack with the expected band ordering; product naming/order and 10/20 m alignment still require ingest validation. Sensor YAML repeats `QA60` and lists deprecated/legacy QA names without mapping rules; engine currently defaults to SCL.
- `config/sites.yaml` uses `TIER_1_PENDING`, while the required project status is **UNCONFIRMED**. No tier was inferred from this config string; record this as config drift.
- `config/sensors.yaml` has CoastSat method string `" CoastSat"` with a leading space; engine recognizes exact `"CoastSat"`. CoastSat is also unavailable unless `COASTSAT_REPO_PATH` exists. Neither CoastSat nor tide correction is verified as active.
- `config/parameters.yaml` contains uncalibrated/null abstention cutoffs and an assumed beach-slope range. They remain design settings, not measured/calibrated evidence. `n_bootsrap_blocks` is misspelled relative to conventional “bootstrap”; inspect consumers before renaming.
- The protocol says CoastSat is used while the current app exposes native NDWI/MNDWI/Otsu and optional unavailable external methods. No executable Python conformal module appears in this repository inventory; H1–H4 are research hypotheses, not implemented/verified claims.

## E. Catalogue and reference feasibility

Official catalogue documentation confirms discovery endpoints exist: USGS Landsat STAC and Copernicus Data Space STAC (Sentinel-2 L2A). That does not validate the configured bounding boxes or provide scene results. All four boxes are broad candidate extents with no coastline-overlay verification, no documented <=15 km AOI, and no local GIS/catalogue client credentials/runtime. Accordingly **no catalogue query was run and no acquisition dates, IDs, cloud values, product IDs, processing levels, coverage or access success are claimed**. CSVs in `data/catalogue/` are per-site/per-sensor *blocked feasibility records*, not scene inventories.

Reference discovery found documented public products and potential field-data leads; availability of site-specific vector data, observation dates, CRS, access terms and positional accuracy has not been established. All S1–S4 remain **UNCONFIRMED**; no Tier 3 assignment was made. See `REFERENCE_DATA_DISCOVERY.md`.

## F. Tide and wave

FES2022/AVISO and ERA5/CDS remain unavailable per project configuration and audit. No alternative was adopted and no correction was applied. Results, if later generated without these sources, must be described as an instantaneous/proxy waterline with unquantified datum bias and incomplete forcing uncertainty, not a mean-sea-level shoreline.

## G. Exact next tasks and blockers

Can proceed now: resolve config enum/sensor mismatches; verify S1–S4 rectangles against a named authoritative coastline layer; establish a bounded <=15 km pilot AOI; independently request metadata/data from NCCR/NCSCM and custodians; set up R package installation in a controlled library; establish exact CRS/sensor product ingest rules; fix the Marina confirmation inconsistency after researcher review.

Requires verified geographic boundaries: create S1–S4 DB records, run catalog queries, and create scene inventory CSVs with scene metadata.

Requires independent reference observations: reference validation, error calibration, held-out-site transfer, calibrated conformal coverage, detectability and abstention claims.

Requires environmental forcing: tide-level correction and wave setup/runup covariates/sensitivity supported by suitable data.

**Final verdict: PARTIALLY COMPLETE.** Technical checks that can run in this workspace are recorded; R dependencies/API are blocked, all sites lack verified boundaries/reference observations, and no catalogue inventory could honestly be generated.
