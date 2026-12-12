ShoreShift P0 Repository Audit
==============================

Date: 2026-12-08
Auditor: Senior coastal remote-sensing scientist + geospatial ML engineer

## Repository Structure Audit

### Root Directory (D:\Projects\Shoreshift)
- config/           ✅ Created (sites.yaml, sensors.yaml, parameters.yaml)
- data/             ⚠️ Pre-existing structure
  - data/raw/       Not yet populated
  - data/interim/   Not yet populated
  - data/processed/ Not yet populated
  - shoreshift.sqlite  ⚓ Pre-existing SQLite database
- docs/             ✅ Created (protocol.md) + new audit documents
- src/              ⚠️ Contains React/TypeScript web app, not Python pipeline
  - src/api/        Next.js API routes
  - src/components/ React components
  - src/pages/      Next.js pages
  - src/types/      TypeScript type definitions
- notebooks/        Empty (as planned)
- results/          Empty
- figures/          Empty
- .env              ⚓ R_API_BASE_URL=http://127.0.0.1:8000
- .env.example      ⚓ R API configuration
- package.json      ⚓ Next.js + Express + R integration project
- server.ts         ⚓ Main Express server with R proxy
- bun.lock          ⚓ Node package lock

### config/ Directory
- sites.yaml        ✅ Created - 4 site definitions with bounding boxes
- sensors.yaml      ✅ Created - 5 sensor specs (L5/L7/L8/L9, S2)
- parameters.yaml   ✅ Created - conformal, abstention, quality, transect params

### docs/ Directory
- protocol.md       ✅ Created - 28-section protocol (frozen before experiments)
- P0_AUDIT.md       ✅ This file (in progress)
- REFERENCE_DATA_AUDIT.md ⬜ To be created
- SITE_BOUNDARY_VALIDATION.md ⬜ To be created
- SATELLITE_AVAILABILITY.md ⬜ To be created
- TIDE_WAVE_DATA_AUDIT.md ⬜ To be created
- PHASE1_IMPLEMENTATION_REPORT.md ⬜ To be created

### R Scientific Engine (r-engine/)
- install_packages.R  ✅ Creates R package dependency list
- plumber.R           ⚓ Main R API (not yet verified installed)
- R/ subdirectory:
  - uncertainty.R     ✅ Positional uncertainty computation
  - common.R          ✅ Utilities, band mapping, season assignment
  - extraction.R      ⚓ Shoreline extraction routines
  - reference_validation.R ⚓ Validation against references
  - detectability.R   ⚓ Detectability analysis
  - change_rates.R    ⚓ NSM/EPR/LRR computation
  - reliability_map.R ⚓ Reliability map generation
  - site_adaptive.R   ⚓ Site-adaptive method selection

### Database Schema (shoreshift.sqlite)
✅ Tables: study_areas, satellite_images, reference_shorelines, analyses, settings
✅ 3 study areas seeded (all Chennai region):
  1. sa-marina-chennai: Marina Beach, Chennai (13.0500, 80.2824)
     - Environment: Urban or engineered coastline
     - 6 images uploaded, preprocessing in progress
  2. sa-mahabalipuram: Mahabalipuram (12.6208, 80.1945)
     - Environment: Sandy coastline
     - Images uploaded, status unknown
  3. sa-adyar-mouth: Adyar River Mouth, Chennai (13.0145, 80.2768)
     - Environment: River-mouth coastline
     - Images uploaded, validation performed (8 validated shorelines)

⚠️ S1 (harbour/structure-influenced: Chennai-Ennore-Kattupalli) NOT in database
⚠️ S2 (deltaic: Cauvery delta/Pazhayar-Poompuhar-Nagapattinam) NOT in database
⚠️ S3 (open sandy: Uvari-Tiruchendur) NOT in database
⚠️ S4 (Gulf of Mannar: Thoothukudi-Keelakarai) NOT in database

### Existing Satellite Data (from DEMO_DATASET)
⚠️ DEMO_DATASET only - 18 illustrative images, not real acquisitions
⚠️ Method comparison RMSE values reported (range: 5.8 to 11.2 m)
⚠️ Uncertainty breakdown: u_tide=7.45, u_slope=1.62, u_registration=4.5, u_extraction=6.4 m
⚠️ combined_uncertainty_m: 10.4-12.4 m across sites/transects
⚠️ Transect data with NSM, EPR, LRR, classifications per site

### R Package Status
⚠️ install_packages.R lists required packages but NOT verified as installed:
  Required: plumber, jsonlite, terra, sf, dplyr, ggplot2, exactextractr, trend, lwgeom, geojsonsf
⚠️ R API proxy (forwardToR in server.ts) requires R engine running on port 8000
⚠️ .env specifies R_API_BASE_URL=http://127.0.0.1:8000

### Configuration Cross-Reference

| ShoreShift Requirement | Project State | Notes |
|------------------------|--------------|-------|
| 4 study sites S1-S4    | ❌ Only 3 Chennai sites | S1, S3, S4 missing; S2 partially = Adyar River Mouth |
| Reference data tiers   | ❌ Not assigned | Tier 1/2/3 not determined per site |
| FES2022 tide model     | ❌ Not accessible | No AVISO credentials documented |
| ERA5 wave data (CDS)   | ❌ Not accessible | No CDS key documented |
| Sub-stretches <=15 km  | ❌ Not selected | Need to choose <=15 km stretches per site |
| CoastSat integration   | ⚠️ R pipeline has extraction | Not verified for Tamil Nadu sites |
| Conformal prediction   | ❌ Not implemented | No split/Mondrian conformal code |
| Seeds/config frozen    | ✅ protocol.md drafted | Pending user input before experiments |

### Scientifically Unsupported or Missing

1. ❌ No independent reference shoreline data verified per site
   - Tier 1 (DGPS/RTK/UAV/lidar): Not present for any site
   - Tier 2 (NCCR 1:25000): Not verified
   - Tier 3 (no absolute reference): Status unknown

2. ❌ No satellite acquisition inventory per site
   - Only 3 Chennai-area images in DB (likely not full record)
   - No Landsat 5/7 coverage documented
   - No Sentinel-2 coverage across all sites

3. ❌ No tide/wave data access verified
   - FES2022: No AVISO credentials
   - ERA5/CDS: No key documented
   - Beach slope: Sensitivity range assumed [0.01, 0.1] but not validated

4. ❌ No sub-stretch selection for S1-S4
   - Original site boxes defined but <=15 km sub-stretches not chosen
   - No rationale documented for stretch selection

5. ❌ Conformal prediction code not present
   - No split/Mondrian conformal implementation
   - No HistGradientBoostingRegressor model for residual modeling
   - No block-bootstrapped metric CIs

6. ❌ No Phase 1 pilot run
   - No satellite acquisition pipeline verified
   - No one-site pilot conducted
   - No quality-control figures generated

### What Must Be Resolved Before Phase 1 Experiments

1. **Reference data tier per site** (S1-S4): Tier 1/2/3/unconfirmed - CRITICAL
2. **Sub-stretch selection**: <=15 km each with rationale for S1-S4
3. **FES2022/AVISO status**: Credentials or documented fallback
4. **CDS key for ERA5**: Key or documented alternative
5. **S1 site definition**: Chennai-Ennore-Kattupalli - needs bounding box confirmation
6. **S3 site definition**: Uvari-Tiruchendur - needs confirmation (Koodankulam structures)
7. **S4 site definition**: Gulf of Mannar - needs confirmation (reefs, low waves)
8. **Satellite data availability**: Verify actual acquisitions per site/sensor
9. **R package installation**: Verify required packages are installed
10. **R engine running**: Ensure R Plumber API on port 8000 is accessible

### Recommendations

1. Freeze protocol.md after user provides: reference tiers, sub-stretches, FES2022/CDS status
2. Add S1, S3, S4 study areas to database (S2 partially exists as Adyar River Mouth)
3. Run R install_packages.R to verify/ install required packages
4. Test R API connectivity (port 8000)
5. Execute Phase 1 satellite acquisition pilot on one confirmed site
6. Generate all audit documents listed in Deliverables section