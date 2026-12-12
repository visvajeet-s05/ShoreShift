# Phase 1.1 Blocker and Dependency Register

**Updated:** 2026-12-08, based on fresh technical checks. Independent blockers removed where possible; no site/reference status was inferred.

## Work that can proceed now

1. Check/update application sensor support (Landsat 5/7) and environment schema (S4 mixed/reef) in code/config; add compatibility tests after the changes are specified.
2. Inspect the existing Marina `suitability_confirmed=1` versus pending-confirmation note with the researcher; leave unchanged pending evidence.
3. Verify all four broad boxes against a named coastline dataset, document its source/version/date, then choose an ecologically defensible <=15 km pilot sub-stretch.
4. Contact/request candidate data from NCCR, NCSCM, ISRO-SAC/VE-DAS, NIOT, universities and field-survey custodians. S1 has an NCCR Ennore–Pulicat RTK-profile report lead; no data acquired.
5. Install/verify R requirements in a controlled environment; capture package versions/build failures and repeat Plumber startup and health request.
6. Reconcile protocol/config vocabulary and document the current waterline, forcing, and uncertainty limits.

## Blocker register

| ID | Blocker / current evidence | Depends on | Resolving action | State |
|---|---|---|---|---|
| ENV-1 | R 4.6.2 present; none of 10 required packages installed; Plumber startup fails at missing plumber | R library/network/build toolchain | Install packages in controlled library; run version inventory; launch API and call `/health` | BLOCKED |
| ENV-2 | Python present; geopandas, pystac-client, earthengine-api absent | Choose catalogue route; package/network availability | Install only if needed in chosen env; verify auth/endpoint | PARTIAL |
| DB-1 | DB integrity OK; three existing Chennai locations; zero images/references; no S1–S4 | Verified AOIs and correct environment enum | Obtain supplied center/boundary and verify; handle duplicate check; then insert reviewed records | BLOCKED |
| DB-2 | Marina suitability flag 1 conflicts with pending boundary/slope note | Researcher confirmation | Inspect provenance and correct only with evidence | OPEN |
| GEO-1 | All S1–S4 rectangles numerically valid but coastline coverage unverified; no <=15 km sub-stretch | Authoritative coastline layer / researcher decision | Spatial overlay, source record, feature/mask review, approve candidate ROI | BLOCKED |
| CAT-1 | No scene queries; all four per-site CSVs are blocked records | GEO-1 plus catalogue route/access | Query verified AOIs metadata-only across five sensors; report actual item metadata | BLOCKED |
| CFG-1 | Config includes L5/L7; upload API does not; S4 env lacks DB enum; CoastSat string has whitespace | Implementation decision | Align vocabulary, mappings, input validation and UI/engine support | OPEN |
| REF-S1 | UNCONFIRMED; NCCR Ennore–Pulicat RTK profile report is a lead only | Custodian data, exact overlap and full metadata | Request observations and validate provenance/date/CRS/accuracy/independence | BLOCKED |
| REF-S2 | UNCONFIRMED; no independent dataset verified | Custodian data and metadata | Investigate/request site survey | BLOCKED |
| REF-S3 | UNCONFIRMED; no independent dataset verified | Custodian data and metadata | Investigate/request site survey | BLOCKED |
| REF-S4 | UNCONFIRMED; no independent dataset verified | Suitable feature proxy and custodian data | Investigate/request site survey | BLOCKED |
| FORC-1 | FES2022/AVISO unavailable | Credentials/data and site/time coverage | Verify access/coverage and vertical datum before any correction | BLOCKED |
| FORC-2 | ERA5/CDS unavailable | Credentials/data and suitability at site scale | Verify access/coverage/resolution and variables before model inclusion | BLOCKED |
| SCI-1 | Conformal calibration/held-out transfer require independent residuals; no qualifying reference | REF-S1..S4 + resolved extraction/data pipeline | Implement and validate calibration only after observations/split design | BLOCKED |
| SCI-2 | Detectability/abstention/change reliability uncalibrated; protocol parameters include null thresholds | SCI-1 and sufficient observations | Define estimands and preregister metrics; evaluate after calibration | BLOCKED |

## Dependency lanes

- **No reference needed:** dependency repair, R environment setup, schema/config reconciliation, coastline-source review, AOI selection, catalogue metadata feasibility.
- **Verified boundaries required:** create S1–S4 DB rows and query site scene metadata. Reference tier does not technically determine whether imagery exists.
- **Independent reference required:** validation metrics, calibration, held-out-site accuracy, absolute error claims, detectability and calibrated abstention.
- **Forcing data required:** tide-normalized shoreline or wave-driven waterline uncertainty components. If unavailable, results stay waterline proxy with an explicit missing-bias limitation.

## SQL and catalogue safety

`DATABASE_SCHEMA_AUDIT.md` contains a parameterized duplicate-guarded SQL template. It is not executed. Site-wise CSVs in `data/catalogue/` are NOT_RUN status records, not empty search results. No coordinates were invented, no rows were added, no data were downloaded and no reference tier was assigned.

## Final status

**PARTIALLY COMPLETE.** Fresh Node checks and read-only DB validation passed. R dependencies and API are blocked. Candidate site boxes and all reference tiers remain unconfirmed. Further progress on technical setup and AOI verification can happen independently; scientific validation remains blocked until independent observations are obtained.
