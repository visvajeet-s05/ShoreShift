ShoreShift Execution Plan
========================

Date: 2026-12-09
Verdict: PARTIALLY COMPLETE — 17 blockers documented; execution plan created

## Execution Strategy Overview

**Primary Strategy**: Resolve blockers in priority order (see Implementation Gap Register) 
before proceeding to pilot execution or experimental work.

**Secondary Strategy**: Complete independently verifiable tasks in parallel where blockers 
do not prevent their completion (technical verification, documentation, environment setup).

**Tertiary Strategy**: Document all limitations and decisions so the project can be 
unblocked and continued at the optimal point.

---

## Execution Phase 1: Immediate Blockers (Weeks 1-2)

### Objective: Resolve the 4 critical path blockers that prevent any progress

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T1: Provide reference data tier for S1 | None (user input) | < 1 day | `S1: Tier 1 / Tier 2 / Tier 3 / UNCONFIRMED` with metadata |
| T2: Provide reference data tier for S2 | None (user input) | < 1 day | `S2: Tier 1 / Tier 2 / Tier 3 / UNCONFIRMED` with metadata |
| T3: Provide reference data tier for S3 | None (user input) | < 1 day | `S3: Tier 1 / Tier 2 / Tier 3 / UNCONFIRMED` with metadata |
| T4: Provide reference data tier for S4 | None (user input) | < 1 day | `S4: Tier 1 / Tier 2 / Tier 3 / UNCONFIRMED` with metadata |

**Success Criteria**: All 4 tiers assigned (any combination of Tier 1/2/3/UNCONFIRMED).
**If User Declines**: Project proceeds with Path C (no independent reference data).

---

## Execution Phase 2: Sub-Stretch Selection (Weeks 2-3)

### Objective: Select <=15 km sub-stretches for all 4 sites

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T5: Select sub-stretch S1 | G1-G4 (tiers assigned) | 1 day (user provides) | Sub-stretch boundaries + rationale + coastal features + structure mask table |
| T6: Select sub-stretch S2 | G1-G4 (tiers assigned) | 1 day (user provides) | Sub-stretch boundaries + rationale + coastal features + structure mask table |
| T7: Select sub-stretch S3 | G1-G4 (tiers assigned) | 1-2 days (user provides) | Sub-stretch boundaries + rationale + coastal features + structure mask table (Koodankulam masking) |
| T8: Select sub-stretch S4 | G1-G4 (tiers assigned) | 1 day (user provides) | Sub-stretch boundaries + rationale + coastal features + structure mask table |

**Success Criteria**: All 4 sub-stretches selected with:
- <=15 km alongshore length
- Documented rationale (NOT "visually clean")
- Coastal features documentation (estuaries, river mouths, vegetation, structures, shore types)
- Editable structure mask table (which transects affected by engineered structures)

**If User Declines**: Project proceeds with Path C only; no pilot execution possible.

---

## Execution Phase 3: Database Creation (Week 3-4)

### Objective: Create S1-S4 study areas in shoreshift.sqlite

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T9: Create study area S1 | G5-G8 (sub-stretches selected) | 0.5 day | SQL INSERT with verified boundary GeoJSON, environment_type, suitability_confirmed=0 |
| T10: Create study area S2 | G5-G8 (tiers assigned) | 0.5 day | SQL INSERT with verified boundary GeoJSON |
| T11: Create study area S3 | G5-G8 (tiers assigned) | 0.5 day | SQL INSERT with verified boundary GeoJSON |
| T12: Create study area S4 | G5-G8 (tiers assigned) | 0.5 day | SQL INSERT with verified boundary GeoJSON |

**Success Criteria**: All 4 study areas in DB with:
- Valid boundary GeoJSON (from verified sub-stretch selections)
- Correct environment_type (per valid types)
- suitability_confirmed=0 (unchanged from current state)
- researcher_notes documenting sub-stretch selection

**If User Declines**: Study areas remain absent; DB stays with 3 existing Chennai areas.

---

## Execution Phase 4: Satellite Catalogue Search (Weeks 4-6)

### Objective: Execute satellite searches for all 4 sites

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T14: Authenticate GEE or prepare STAC query | G9-G12 (DB created) | 1-2 days | GEE authentication or STAC query script |
| T15: Execute satellite search S1 | T14 + satellite ROI | 2-3 days | Site-wise satellite inventory CSV |
| T16: Execute satellite search S2 | T14 + satellite ROI | 2-3 days | Site-wise satellite inventory CSV |
| T17: Execute satellite search S3 | T14 + satellite ROI | 2-3 days | Site-wise satellite inventory CSV |
| T18: Execute satellite search S4 | T14 + satellite ROI | 2-3 days | Site-wise satellite inventory CSV |

**Success Criteria**: 4 CSV files with columns:
```
site,sensor,collection,min_acquisition_date,max_acquisition_date,image_count,mean_cloud_pct,primary_use
```

**If User Declines**: No satellite inventories produced; project stays at observational status.

---

## Execution Phase 5: R Environment Activation (Weeks 4-5)

### Objective: Install R packages and start Plumber API

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T19: Install R on system | None (user action) | 0.5-1 day | R binary confirmed in PATH |
| T20: Run install_packages.R | T19 | 1-2 days | All 10 required packages installed; versions recorded |
| T21: Start R Plumber API | T20 | 0.5 day | API running on port 8000 |
| T22: Verify /health endpoint | T21 | 0.5 day | `curl http://127.0.0.1:8000/api/health` returns valid response |
| T23: Test from Python | T22 | 0.5 day | `requests.get("http://127.0.0.1:8000/api/health")` succeeds |

**Success Criteria**: R API running on port 8000, responding to health checks from both R console and Python.

**If User Declines**: R environment remains unactivated; conformal code cannot use R backend.

---

## Execution Phase 6: Conformal Code Development (Weeks 5-7)

### Objective: Write and verify conformal prediction code

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T24: Write split conformal code | G1-G+G16+G17 (tiers + R API) | 2-3 days | Python script: HistGradientBoostingRegressor + split conformal with normalized score |
| T25: Verify on synthetic data | T24 | 1 day | PICP/width at 80/90/95; report calibration error |
| T26: Document conformal methodology | T24+T25 | 0.5 day | Methodology section for protocol.md |

**Success Criteria**: Conformal code produces valid intervals at nominal coverage (80%, 90%, 95%); 
synthetic verification report with calibration error and interval width metrics.

**If User Declines**: Conformal code not written; H1 hypothesis cannot be tested.

---

## Execution Phase 7: Pilot Site Execution (Weeks 7-10)

### Objective: Execute real pilot site processing

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T27: Load selected satellite observation | T14-T18 (satellite inventory) | 0.5 day | Scene manifest with metadata |
| T28: Quality and cloud screening | T27 | 0.5 day | Screened image list with cloud percentages |
| T29: NDWI and MNDWI calculation | T28 | 0.5 day | NDWI/MNDWI bands saved |
| T30: Otsu threshold baseline | T29 | 0.5 day | Threshold values saved |
| T31: CoastSat integration (where compatible) | T30 | 1 day | CoastSat extraction where compatible (tide correction unavailable) |
| T32: Extract candidate waterline positions | T31 | 0.5 day | Per-image cross-shore positions per transect |
| T33: Generate initial transects | T27 | 0.5 day | Shore-normal transects at 100 m spacing |
| T34: Visualize shoreline candidates | T33 | 1 day | QC figures (waterline plots over imagery) |
| T35: Record extraction failures/quality concerns | T34 | 0.5 day | Failure log with reasons |

**Success Criteria**: Pilot generates:
- Input scene manifest with metadata
- Processed image outputs
- Water masks
- Extracted shoreline geometries
- Transects
- Shoreline position tables
- QC figures
- Failure/quality log

**If User Declines**: Pilot not executed; project remains at documentation/verification stage.

---

## Execution Phase 7: Geographic Transfer Experiment (Weeks 8-12)

### Objective: Leave-one-site-out validation

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T36: Implement LOSO validation framework | T24 (conformal code) | 2-3 days | Fold manifests + per-fold scripts |
| T37: Execute LOSO folds (4 sites) | T36 + satellite data + reference | 3-5 days | Per-fold metrics + aggregated results |
| T38: Measure calibration degradation | T37 | 1 day | Calibration degradation metrics |
| T39: Measure error and interval performance | T37 | 1 day | Bias, MAE, RMSE, empirical coverage, mean interval width |
| T40: Document results with limitations | T38+T39 | 0.5 day | Experiment report with caveats (small n=4) |

**Success Criteria**: 4 LOSO folds executed with metrics reported; conclusions honestly 
discussing small sample size (n=4 sites) and exploratory nature.

**If User Declines**: LOSO experiment not executed; project documentation notes limitation.

---

## Execution Phase 8: Abstention and Reliability (Weeks 8-12)

### Objective: Implement reliability-aware decision mechanism

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T41: Implement abstention thresholds | T24 (conformal) + T37 (LOSO) | 2-3 days | Thresholds set on calibration data only; frozen |
| T42: Evaluate coverage, abstention rate | T41 + T37 metrics | 1 day | Coverage-rate curve; abstention rate vs. error |
| T43: Evaluate classification performance | T41 + T37 | 1 day | Detectable erosion/accretion/no change/inconclusive |
| T44: Document abstention methodology | T41+T42+T43 | 0.5 day | Methodology section for protocol.md |

**Success Criteria**: Abstention system produces:
- Coverage-rate curve
- Error of accepted subset vs. abstention rate
- Classification performance per site/environment
- Documented reasons for abstention

**If User Declines**: Abstention system not implemented; project documents limitation.

---

## Execution Phase 9: Shoreline Change Analysis (Weeks 8-12)

### Objective: Implement established shoreline-change metrics

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T45: Implement NSM, EPR, LRR metrics | T33 (transects) + T33 (shoreline positions) | 2-3 days | Metric calculations with units, observation periods, quality flags |
| T46: Uncertainty-aware interpretation | T45 | 1 day | Rates with units, uncertainty, quality flags; no labeling solely on slope sign |
| T46: Generate change maps | T45 | 1 day | Maps of accepted erosion, accretion, no detectable change, inconclusive regions |

**Success Criteria**: Metric calculations with proper units, observation periods, sample counts, 
quality flags; maps generated from actual data.

**If User Declines**: Change analysis not executed; project documents limitation.

---

## Execution Phase 10: Final Documentation (Weeks 10-12)

### Objective: Generate all required deliverables

| Task | Dependencies | Estimated Time | Deliverable |
|------|-------------|----------------|-------------|
| T47: Final research protocol | T24+T36+T41 | 1 day | `docs/FINAL_RESEARCH_PROTOCOL.md` |
| T48: Final results | T38+T43+T45+T46 | 1 day | `docs/FINAL_RESULTS.md` |
| T49: Final limitations | T38+T39+T43 | 0.5 day | `docs/FINAL_LIMITATIONS.md` |
| T50: Final reproducibility guide | T24+T36+T41+T45 | 0.5 day | `docs/FINAL_REPRODUCIBILITY_GUIDE.md` |

**Success Criteria**: All 5 deliverable files created from actual run outputs.

**If User Declines**: Documentation created from best available data; limitations honestly reported.

---

## Milestone Gating

| Milestone | Required Before | Status |
|-----------|----------------|--------|
| M1: Reference tiers + sub-stretches | User input | ❌ Blocked |
| M2: DB study areas S1-S4 | M1 + T9-T12 | ❌ Blocked |
| M3: Satellite inventories | M2 + T14-T18 | ❌ Blocked |
| M4: R API activated | T19-T23 (independent) | ⚠️ Partial (R install pending) |
| M5: Conformal code + synthetic verification | M4 + T24-T25 | ❌ Blocked |
| M6: Pilot execution | M2 + M5 + satellite data | ❌ Blocked |
| M6: LOSO experiment | M6 + T36-T40 | ❌ Blocked |
| M7: Abstention system | M6 + T41-T44 | ❌ Blocked |
| M8: Change analysis | M6 + T45-T46 | ❌ Blocked |
| M8: Final documentation | M8 + all previous | ❌ Blocked |

---

## Critical Path

**Critical Path Items (must complete in order)**:

```
T1-T4: Reference tiers S1-S4
    ↓
T5-T8: Sub-stretches S1-S4
    ↓
T9-T12: DB study areas S1-S4
    ↓
T14-T18: Satellite catalogue search
    ↓
T19-T23: R API activation
    ↓
T24-T25: Conformal code + synthetic verification
    ↓
T27-T35: Pilot execution
    ↓
T36-T40: LOSO geographic transfer experiment
    ↓
T41-T44: Abstention and reliability
    ↓
T45-T46: Shoreline change analysis
    ↓
T47-T50: Final documentation
```

**No phase may begin before its predecessor is complete.** The entire critical path 
is blocked until T1-T4 (reference tier assignments) are provided by the user.

---

## Parallel Execution Opportunities

**These tasks can run independent of the critical path:**

- **Environment verification** (T19-T23): Can begin immediately; R install is independent of 
  satellite data or AOIs
- **Documentation of existing work** (all Phase 1 files): Already complete
- **Gap register maintenance**: Always open
- **Literature review** for reference data candidates: Can proceed alongside other tasks

These parallel tasks don't depend on the critical path but contribute to overall project progress.

---

## Risk Management

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| User does not provide reference tiers | High | Project stays at documentation stage | Document honestly; Path C ready as fallback |
| User provides tiers but no sub-stretches | Medium | Can't create DB areas | Document; proceed with Path C |
| Satellite search fails (no scenes) | Medium | No inventory CSVs | Document; proceed with available data |
| R package installation fails | Medium | No R API | Document; use Python-only conformal code |
| Conformal code fails synthetic verification | Medium | H1 untested | Document limitation; proceed with other experiments |
| Only 1-2 sites have reference data | Medium | Can't do 4-site LOSO | Do 1-2 site experiments; document limitation |
| All data quality issues (cloud, etc.) | High | Limited usable scenes | Document; adjust cloud thresholds; proceed with available |

---

## Success Criteria Summary

**Project succeeds when**: 

- ✅ Reference tiers assigned for S1-S4 (any combination)
- ✅ Sub-stretches selected with rationale and features for all 4 sites
- ✅ Study areas S1-S4 created in DB with verified boundaries
- ✅ Satellite inventories produced for all 4 sites
- ✅ R API running on port 8000
- ✅ Conformal code written and verified on synthetic data
- ✅ Pilot site executed with QC figures
- ✅ LOSO geographic transfer experiment executed (4 folds)
- ✅ Abstention system implemented and evaluated
- ✅ Shoreline change metrics calculated with proper units/flags
- ✅ Final documentation complete from actual run outputs

**Project is "SCIENTIFICALLY COMPLETE"** when all above are green.

**Project is "PARTIALLY COMPLETE"** when some above are achieved but not all.

**Project is "BLOCKED"** when T1-T4 (reference tiers) not provided.

---

## Execution Plan Conclusion

**The execution plan is structured to maximize progress while honestly documenting 
blockers**. The critical path begins with user-provided reference data tier assignments 
(T1-T4) and proceeds sequentially. Parallel tasks can advance independent of the critical 
path where possible.

**No task should be started that produces results claimed as scientific evidence without 
the preceding blockers being resolved.** This protects scientific integrity while allowing 
meaningful work to continue on independent components.

**Next user action**: Provide reference data tier assignments for S1-S4 to unblock the 
critical path and enable progression through the execution phases.

---

*Execution Plan v1.0 — 2026-12-09*