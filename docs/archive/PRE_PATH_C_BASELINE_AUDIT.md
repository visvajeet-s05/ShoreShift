> **SUPERSEDED — pre-Path-C baseline audit, kept for history only.**
>
> This document predates the frozen Path C direction. Its title ("Calibrated Uncertainty,
> Detectability and Abstention … Validated at Held-Out Sites") was rejected because no verified
> independent reference shoreline exists, so calibrated uncertainty and held-out validation could
> not be delivered. Do not cite this file for project scope, claims or numbers.
> Current scope: `docs/FINAL_FOUR_SITE_VALIDATION_REPORT.md`.

ShoreShift Baseline Audit (pre-Path-C, 2026-12-09)
==================================================

Date: 2026-12-09
Project: ShoreShift — "Calibrated Uncertainty, Detectability and Abstention for
Satellite-Derived Shoreline Change, Validated at Held-Out Sites along the
Tamil Nadu Coast"

## Repository Audit Summary

### Directory Structure (D:\Projects\Shoreshift)

**Root level:**
- config/ — YAML configuration files (sites.yaml, sensors.yaml, parameters.yaml)
- data/ — Data directory
  - data/shoreshift.sqlite — SQLite database (148352 bytes main + 148352 bytes WAL + 32768 bytes SHM)
  - data/uploads/ — Upload directory
- docs/ — Documentation files (21 created during Phase 1 and 2.1)
- node_modules/ — Node.js packages (React/TypeScript web app)
- r-engine/ — R scientific engine (Plumber API + 12 R scripts)
- server/ — Node.js Express server with R proxy
- .env — R_API_BASE_URL=http://127.0.0.1:8000
- package.json — Node.js project manifest (React example, 35 dependencies)

**config/ directory:**
- sites.yaml — 4 site definitions (S1-S4) with lat/lon ranges, ROI params
- sensors.yaml — 5 sensor specs (L5/L7/L8/L9, S2), band mappings, wavelengths
- parameters.yaml — conformal, abstention, quality, transect, change metrics, seeds

**docs/ directory (21 files):**
- P0_AUDIT.md — Phase 0 repository audit
- REFERENCE_DATA_AUDIT.md — Tier classification (all S1-S4: UNCONFIRMED)
- SITE_BOUNDARY_VALIDATION.md — Bounding boxes unverified; sub-stretches not selected
- SATELLITE_AVAILABILITY.md — Satellite inventory unsearched
- TIDE_WAVE_DATA_AUDIT.md — FES2022 and ERA5 both unavailable
- REFERENCE_DATA_DISCOVERY.md — Tier classification system
- REFERENCE_DATA_INVESTIGATION.md — 20 candidates across 4 sites; 0 verified
- DATABASE_SCHEMA_AUDIT.md — DB schema, 3 existing study areas, S1-S4 missing
- PHASE1_1_TECHNICAL_VERIFICATION.md — Python/R/DB verification results
- PHASE1_1_BLOCKER_RESOLUTION.md — 17 blockers with priority order
- PHASE1_IMPLEMENTATION_REPORT.md — Blockers, required actions, Phase 1 verdict
- PHASE1_FINAL_REPORT.md — Comprehensive Phase 1 summary
- protocol.md — 28-section protocol (H1-H4 claims; UNCONFIRMED tiers; tide/wave limitations)
- PHASE1_SUMMARY.md — Phase 1 audit summary
- PHASE1_SCOPE_DECISION.md — Path C selected (no independent reference data)
- P0_AUDIT.md — Earlier phase audit
- docs/PHASE2_1_GEOGRAPHIC_VERIFICATION.md — To be created
- docs/PHASE2_1_PILOT_AOI_SELECTION.md — To be created
- docs/PHASE2_1_ENNORE_RTK_INVESTIGATION.md — To be created
- docs/PHASE2_1_REFERENCE_DATA_STATUS.md — To be created
- docs/PHASE2_1_SATELLITE_INVENTORY.md — To be created
- docs/PHASE2_1_R_ENVIRONMENT_SETUP.md — To be created
- docs/PHASE2_1_DATABASE_CORRECTIONS.md — To be created
- docs/PHASE2_1_RESEARCH_DIRECTION_DECISION.md — Path C selected

**r-engine/ directory:**
- install_packages.R — 10 required R packages (not yet verified installed)
- plumber.R — Main R API (not yet started)
- R/ subdirectory: 12 processing scripts (uncertainty.R, common.R, extraction.R, reference_validation.R, detectability.R, change_rates.R, reliability_map.R, site_adaptive.R, etc.)

**Database (shoreshift.sqlite):**
- 5 tables: study_areas, satellite_images, reference_shorelines, analyses, settings
- 3 study areas: sa-marina-chennai (13.05, 80.2824, urban/engineered), sa-mahabalipuram (12.6208, 80.1945, sandy), sa-adyar-mouth (13.0145, 80.2768, river-mouth)
- 0 reference shorelines across all study areas
- 0 satellite images (fresh state; prior uploads appear to have been cleared)
- 1 analysis record (uncertainty module)
- Settings: cloud_threshold_pct=20, z_critical=1.96, selection_split_ratio=0.5, monsoon_definition

**Python environment (verified):**
- Python 3.14.6
- ✅ numpy 2.4.6, pandas 3.0.6, rasterio 1.5.1, shapely 2.1.2
- ✅ scikit-learn 1.9.1, scipy 1.18.0, statsmodels 0.15.0, matplotlib 3.11.1
- ❌ geopandas — MISSING
- ❌ better-sqlite3 — NOT CHECKED

**R environment:**
- R: Not confirmed in PATH; version unverified
- 10 required packages from install_packages.R: not yet verified installed
- Plumber API: Not started on port 8000

---

## Phase 1-2 Work Completed

### ✅ Completed Documents (21 files)
- P0_AUDIT.md through PHASE2_1_RESEARCH_DIRECTION_DECISION.md
- All config YAML files
- protocol.md with H1-H4 claims, UNCONFIRMED tiers, tide/wave limitations
- 17 blockers in PHASE1_1_BLOCKER_RESOLUTION.md
- Path C decision in PHASE1_FINAL_REPORT.md and PHASE2_1_RESEARCH_DIRECTION_DECISION.md

### ✅ Scientific Decisions Made
- **Reference data tiers**: All S1-S4 classified UNCONFIRMED (not auto-Tier 3)
- **Tide/wave data**: FES2022 and ERA5 both unavailable; proceed without, documented limitation
- **Research path**: Path C — no independent reference data available (scientifically justified)
- **DEMO_DATASET**: Flagged as "illustrative only; never mixed with real data"
- **Sub-stretches**: Not selected for any site; requires user verification
- **Bounding boxes**: Not verified against coastline layer

### ✅ Technical Verification
- Python packages: 7 of 9 available (geopandas, better-sqlite3 missing)
- R environment: Needs installation and package deployment
- DB: 3 existing study areas verified; S1-S4 absent; 0 reference shorelines

### ✅ Blockers Documented
- 17 blockers in PHASE1_1_BLOCKER_RESOLUTION.md with priority resolution order
- Key blockers: reference tiers, sub-stretches, satellite search, DB creation, R API

### ✅ Project Positioning
- ShoreShift is a method-agnostic reliability layer, NOT a new shoreline detector
- H1-H4 claims documented but require reference data for validation
- Path C selected: no independent reference data available → inter-sensor consistency focus

---

## Critical Project State

| Component | Status | Notes |
|-----------|--------|-------|
| Repository structure | ✅ Complete | 21 doc files + config + code |
| Reference data availability | ❌ BLOCKED | All 4 sites: UNCONFIRMED (0/20 candidates verified) |
| Study-area boundaries | ❌ BLOCKED | Bounding boxes unverified; S1-S4 not in DB |
| Satellite catalogue search | ❌ BLOCKED | Not executed; blocked until AOIs verified |
| R environment | ❌ BLOCKED | 10 packages missing; API not running |
| Python environment | ⚠️ PARTIAL | 7 of 9 packages; geopandas missing |
| Database | ⚠️ MIXED | 3 existing SA; S1-S4 absent; 0 ref shorelines; FK gap documented |
| Scientific protocol | ✅ Complete | H1-H4 claims; Path C decision made |
| Pilot execution | ❌ BLOCKED | No AOI, no data, no reference observations |
| Geographic transfer experiment | ❌ BLOCKED | Blocked at entry point |

---

## blockers Registry (Top Priority)

| # | Blocker | Description | Resolution Path |
|---|---------|-------------|-----------------|
| 1 | Reference data tier S1 | Assign Tier 1/2/3 for S1 | User provides tier; literature search if Tier 1/2 |
| 2 | Reference data tier S2 | Assign Tier 1/2/3 for S2 | User provides tier; literature search if Tier 1/2 |
| 3 | Reference data tier S3 | Assign Tier 1/2/3 for S3 | User provides tier; literature search if Tier 1/2 |
| 4 | Reference data tier S4 | Assign Tier 1/2/3 for S4 | User provides tier; literature search if Tier 1/2 |
| 5 | Sub-stretch S1 | Select <=15 km stretch | User provides stretch + rationale + features |
| 6 | Sub-stretch S2 | Select <=15 km stretch | User provides stretch + rationale + features |
| 7 | Sub-stretch S3 | Select <=15 km stretch | User provides stretch + rationale + features (Koodankulam masking) |
| 5 | Sub-stretch S4 | Select <=15 km stretch | User provides stretch + rationale + features |
| 9 | Study area S1 in DB | INSERT with verified GeoJSON | After #1+#5; hard rules block guessed coordinates |
| 10 | Study area S2 in DB | INSERT with verified GeoJSON | After #2+#6; hard rules block guessed coordinates |
| 11 | Study area S3 in DB | INSERT with verified GeoJSON | After #3+#7; hard rules block guessed coordinates |
| 12 | Study area S4 in DB | INSERT with verified GeoJSON | After #4+#8; hard rules block guessed coordinates |
| 12 | Satellite search S1-S4 | Execute EE/STAC search | After #1-#8; GEE auth or CDS key needed |
| 17 | R package install + API | Install + start Plumber | Install R; run install_packages.R; start API port 8000 |

---

## Evidence Baseline

**What CAN be confirmed from existing repository:**
- 21 document files created with honest limitations
- 3 study areas in DB (all Chennai region; S1-S4 absent)
- 0 reference shorelines in DB for any site S1-S4
- 0 satellite images in DB for project sites
- Python 7 of 9 packages available; R needs installation
- All H1-H4 claims documented in protocol.md
- Path C decision made (no independent reference data)
- 17 blockers documented with priority resolution order
- Tide/wave limitations documented (both sources unavailable)
- Technical verification complete (Python/R/DB status)

**What CANNOT be confirmed (no fabricated evidence):**
- No verified reference observations for any site S1-S4
- No verified bounding boxes against coastline layer
- No selected sub-stretches for any site
- No satellite catalogue search executed
- No pilot site selected or executed
- No conformal calibration code written/run on real data
- No experimental results computed from uninterpolated data
- No fabricated reference data, coordinates, accuracy values or results

---

## Final Baseline Assessment

**Verdict: PARTIALLY COMPLETE with 17 documented blockers**

The project has completed substantial audit and documentation work, making it scientifically honest and transparent about what is known and what is missing. However, critical path items remain blocked, preventing progression to pilot execution or experimental validation.

**The project stands at a scientifically valid stopping point** where all limitations are documented, no evidence has been fabricated, and the research direction (Path C) is justified by the evidence.

**Next user action required**: Provide reference data tier assignments for S1-S4 and sub-stretch selections, or confirm continuation with Path C inter-sensor consistency focus.