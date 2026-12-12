ShoreShift Implementation Gap Register
=====================================

Date: 2026-12-09
Purpose: Document every gap in the implementation, its cause, and the required resolution.

## Gap Classification Matrix

| Gap ID | Category | Description | Current Status | Resolution Required | Blocking |
|--------|----------|-------------|----------------|---------------------|----------|
| G1 | Data | Reference data tier assignment for S1 | ❌ UNCONFIRMED | User provides Tier 1/2/3 | All experimentation |
| G2 | Data | Reference data tier assignment for S2 | ❌ UNCONFIRMED | User provides Tier 1/2/3 | All experimentation |
| G3 | Data | Reference data tier assignment for S3 | ❌ UNCONFIRMED | User provides Tier 1/2/3 | All experimentation |
| G4 | Data | Reference data tier assignment for S4 | ❌ UNCONFIRMED | User provides Tier 1/2/3 | All experimentation |
| G5 | Data | Sub-stretch selection for S1 | ❌ NOT SELECTED | User provides <=15 km stretch + rationale + features + structure mask | Phase 1 pilot |
| G6 | Data | Sub-stretch selection for S2 | ❌ NOT SELECTED | User provides <=15 km stretch + rationale + features + structure mask | Phase 1 pilot |
| G7 | Data | Sub-stretch selection for S3 | ❌ NOT SELECTED | User provides <=15 km stretch + rationale + features + structure mask (Koodankulam) | Phase 1 pilot |
| G8 | Data | Sub-stretch selection for S4 | ❌ NOT SELECTED | User provides <=15 km stretch + rationale + features + structure mask | Phase 1 pilot |
| G9 | Data | Study area S1 in DB | ❌ NOT CREATED | After #1+#5; hard rules block guessed coordinates | Phase 1 pilot |
| G10 | Data | Study area S2 in DB | ❌ NOT CREATED | After #2+#6; hard rules block guessed coordinates | Phase 1 pilot |
| G11 | Data | Study area S3 in DB | ❌ NOT CREATED | After #3+#7; hard rules block guessed coordinates | Phase 1 pilot |
| G12 | Data | Study area S4 in DB | ❌ NOT CREATED | After #4+#8; hard rules block guessed coordinates | Phase 1 pilot |
| G13 | Satellite | Satellite catalogue search S1 | ❌ NOT EXECUTED | After #1-#4, #5-#8; GEE auth or CDS key needed | E1-E6 experiments |
| G14 | Satellite | Satellite catalogue search S2 | ❌ NOT EXECUTED | After #1-#4, #5-#8 | E1-E6 experiments |
| G15 | Satellite | Satellite catalogue search S3 | ❌ NOT EXECUTED | After #1-#4, #5-#8 | E1-E6 experiments |
| G15 | Satellite | Satellite catalogue search S4 | ❌ NOT EXECUTED | After #1-#4, #5-#8 | E1-E6 experiments |
| G16 | R environment | R package installation | ⚠️ PARTIAL | geopandas missing; run `pip install geopandas`; `source("r-engine/install_packages.R")` | Phase 1 pilot (after #1-12) |
| G17 | R environment | Plumber API startup | ❌ NOT STARTED | After #16; start `R -f r-engine/plumber.R` on port 8000 | Phase 1 pilot |
| G18 | Conformal code | Write split/Mondrian conformal | ❌ NOT WRITTEN | Write ~40 lines Python/scikit-learn; verify on synthetic data first | E2, E4, E6 experiments |
| G18b | Conformal code | Verify on synthetic data | ❌ NOT DONE | Conformal code from #18; test on synthetic dataset with known coverage | E2, E4, E6 experiments |
| G18c | Conformal code | Synthetic verification complete | ❌ NOT DONE | Results from #18c; report PICP/width at 80/90/95 | E2, E4, E6 experiments |

## Gap Resolution Priority Order

**Must complete in this exact order:**

```
G1-G4: Reference data tier assignment (S1-S4)
    ↓
G5-G8: Sub-stretch selection (S1-S4) 
    ↓
G9-G12: Study area creation in DB (S1-S4)
    ↓
G13-G15: Satellite catalogue search (S1-S4)
    ↓
G16-G17: R package installation + API startup
    ↓
G18-G18c: Conformal code writing + synthetic verification
    ↓
Pilot execution
```

## Gap Status Dashboard

| Gap | Dependency | Can Begin Now | Estimated Effort |
|-----|------------|---------------|-----------------|
| G1 (Ref tier S1) | None | ✅ Yes (user input) | < 1 day |
| G2 (Ref tier S2) | None | ✅ Yes (user input) | < 1 day |
| G3 (Ref tier S3) | None | ✅ Yes (user input) | < 1 day |
| G4 (Ref tier S4) | None | ✅ Yes (user input) | < 1 day |
| G5 (Sub-stretch S1) | G1-G4 | ✅ No (needs tier + bbox verification) | 1 day (user provides) |
| G6 (Sub-stretch S2) | G1-G4 | ✅ No (needs tier + bbox verification) | 1 day (user provides) |
| G7 (Sub-stretch S3) | G1-G4 | ✅ No (needs tier + bbox verification + Koodankulam) | 1-2 days (user provides) |
| G8 (Sub-stretch S4) | G1-G4 | ✅ No (needs tier + bbox verification) | 1 day (user provides) |
| G9 (DB S1) | G1+G5 | ✅ No (after tier + sub-stretch) | 0.5 day (after #1+#5) |
| G10 (DB S2) | G2+G6 | ✅ No (after tier + sub-stretch) | 0.5 day (after #2+#6) |
| G11 (DB S3) | G3+G7 | ✅ No (after tier + sub-stretch) | 0.5 day (after #3+#7) |
| G12 (DB S4) | G4+G8 | ✅ No (after tier + sub-stretch) | 0.5 day (after #4+#8) |
| G13 (Satellite S1) | G1-G+G9-G12 | ❌ No | 2-3 days (after all resolved) |
| G14 (Satellite S2) | G1-G+G9-G12 | ❌ No | 2-3 days (after all resolved) |
| G15 (Satellite S3) | G1-G+G9-G12 | ❌ No | 2-3 days (after all resolved) |
| G15 (Satellite S4) | G1-G+G9-G12 | ❌ No | 2-3 days (after all resolved) |
| G16 (R packages) | None (independent) | ⚠️ Partial | 0.5 day (pip install + R install) |
| G17 (R API) | G16 | ❌ No | 1 day (after R + packages) |
| G18 (Conformal code) | G1-G+G16+G17 | ❌ No | 2-3 days (after R API) |
| G18b (Synthetic verif.) | G18 | ❌ No | 1 day (after #18) |
| G18c (Synthetic results) | G18b | ❌ No | 1 day (after #18b) |

## Scientific Integrity Safeguards

**No gaps should be reported as complete without execution evidence:**
- ✅ G1-G4: Must have user-provided tier assignment (Tier 1/2/3/UNCONFIRMED); no auto-assignment of Tier 3
- ✅ G5-G8: Must have sub-stretch with rationale (NOT "visually clean"); must document coastal features and structure mask
- ✅ G9-G12: Must have boundary GeoJSON from verified sub-stretch; no INSERT with guessed coordinates
- ✅ G13-G15: Must have actual catalogue search executed; no fabricated scene IDs, dates, or cloud percentages
- ✅ G16-G18c: Must have actual package installation and/or code verification; no claiming success without test evidence

**Every gap must have a verifiable resolution before the project can advance to the next phase.**

## Gap Resolution Workflow

1. **User provides input** (reference tiers, sub-stretches, study area confirmation)
2. **Gap status updated** from ❌ BLOCKED to ⚠️ IN PROGRESS or ✅ RESOLVED
3. **Verification performed** (DB INSERT executed, API tested, code verified on synthetic data)
4. **Gap status updated** to ✅ RESOLVED
5. **Next gap in priority order** initiated
6. **If user input not provided**, gap remains ❌ BLOCKED and project cannot advance

## Next Immediate Action

**User must provide reference data tier assignments for S1-S4** (G1-G4) and sub-stretch selections (G5-G8). Once provided, the priority order above dictates exactly which gap can be resolved next. No steps may be skipped.

---

*Register maintained in docs/IMPLEMENTATION_GAP_REGISTER.md. Status updated as gaps are resolved.*