ShoreShift Reference Data Audit
==============================

Date: 2026-12-08
Auditor: Senior coastal remote-sensing scientist

## Reference Data Tier Classification per Site

### Site S1: Chennai-Ennore-Kattupalli (harbour/structure-influenced)
- lat: 13.05-13.35, lon: 80.25-80.45
- Status: **UNCONFIRMED** - No independent reference shoreline data found in project database
- Available in DB: 0 reference shoreline records for this site
- Tier Assignment:
  - Tier 1 (DGPS/RTK/UAV/lidar with dates+error): ❌ NOT AVAILABLE
  - Tier 2 (NCCR 1:25000 IRS-based with cartographic error): ❌ NOT VERIFIED
    - Note: Cannot assign Tier 2 accuracy using map scale alone (hard rule #7)
    - Would require ~12.5 m cartographic error added to error budget, but source not confirmed
  - Tier 3 (no absolute reference): ⚠️ LIKELY - needs confirmation
    - If Tier 3, research questions must shift to "inter-sensor consistency" only
    - Title/abstract would need revision per hard rule #1 (no fabricating data)
- Required action: User must supply Tier 1 data or confirm Tier 3 status
- If only Tier 3 available: Claims reduced to "inter-sensor consistency"; revised title/abstract required

### Site S2: Cauvery delta/estuarine (Pazhayar-Poompuhar-Nagapattinam)
- lat: 10.75-11.40, lon: 79.75-80.00
- Status: **UNCONFIRMED** - No independent reference shoreline data in project database
- Available in DB: 0 reference shoreline records for this site (Adyar River Mouth is separate Chennai site)
- Tier Assignment:
  - Tier 1: ❌ NOT AVAILABLE
  - Tier 2: ❌ NOT VERIFIED - NCCR 1:25000 coverage for Cauvery delta not confirmed
    - Would require source verification and ~12.5 m error addition to budget
  - Tier 3: ⚠️ LIKELY
- Required action: User must supply Tier 1 data (DGPS/RTK/UAV/lidar surveys) or confirm Tier 3

### Site S3: Uvari-Tiruchendur (open sandy, southern coast)
- lat: 8.25-8.55, lon: 77.85-78.20
- Status: **UNCONFIRMED** - No independent reference shoreline data in project database
- Available in DB: 0 reference shoreline records for this site
- Tier Assignment:
  - Tier 1: ❌ NOT AVAILABLE
  - Tier 2: ❌ NOT VERIFIED - NCCR 1:25000 coverage for southern Tamil Nadu coast not confirmed
  - Tier 3: ⚠️ LIKELY
- Required action: User must supply Tier 1 data or confirm Tier 3
- Note: Koodankulam structures noted within area; structure masking required per site definition

### Site S4: Gulf of Mannar (mixed/low-energy, Thoothukudi-Keelakarai)
- lat: 8.75-9.30, lon: 78.15-78.85
- Status: **UNCONFIRMED** - No independent reference shoreline data in project database
- Available in DB: 0 reference shoreline records for this site
- Tier Assignment:
  - Tier 1: ❌ NOT AVAILABLE
  - Tier 2: ❌ NOT VERIFIED - NCCR 1:25000 coverage for Gulf of Mannar not confirmed
  - Tier 3: ⚠️ LIKELY
- Required action: User must supply Tier 1 data or confirm Tier 3

## Summary: All Four Sites

| Site | Tier 1 | Tier 2 | Tier 3 | Status |
|------|--------|--------|--------|--------|
| S1   | ❌     | ❌     | ⚠️     | UNCONFIRMED |
| S2   | ❌     | ❌     | ⚠️     | UNCONFIRMED |
| S3   | ❌     | ❌     | ⚠️     | UNCONFIRMED |
| S4   | ❌     | ❌     | ⚠️     | UNCONFIRMED |

### Critical Finding: All Sites UNCONFIRMED

**All four study sites lack verified independent reference shoreline data.**

Per hard rules #1 and #3:
- Never fabricate data, citations, coordinates, results or reference datasets
- Report weak/negative results honestly (a failed held-out coverage test is a finding, not an error to hide)

### If All Sites Lack Independent Reference Data

If the user confirms Tier 3 for all sites (no absolute reference), then:

1. **Research question change**: Claims shift from "calibrated uncertainty transfer" to "inter-sensor consistency assessment"
2. **Title revision**: Cannot claim calibrated uncertainty or detectability/abstention without reference validation
3. **Abstract revision**: Must state results limited to cross-sensor residuals with own error budget
4. **Claims H1-H4 become untestable** in current form:
   - H1: Cannot test conformal coverage without reference residuals
   - H2: Cannot test held-out site transfer without references
   - H3: Cannot test classification with uncertainty without reference-validated residuals
   - H4: Cannot test risk-coverage curve without calibrated intervals

5. **Alternative approach**: Use only cross-sensor residuals (near-simultaneous Landsat vs Sentinel-2 pairs, same-day or +/-1 day)
   - Report as "inter-sensor consistency" only
   - Remove detectability and abstention claims (require absolute reference for change measurement)
   - Keep H1 (conformal uncertainty on residuals) and H2 (transfer across sensors) as limited claims
   - Remove H3 and H4 or rephrase for inter-sensor context

### Required User Action

**Must specify reference data tier for each site before any experimentation:**

For each site S1-S4, confirm one of:
- **Tier 1**: Provide DGPS/RTK/UAV/lidar reference shorelines with:
  - Source and access URL
  - Acquisition date
  - Shoreline proxy and datum
  - Spatial resolution or survey method
  - Documented positional accuracy
  - Coordinate reference system
  - Coverage and limitations
  - Whether independent of satellite observations

- **Tier 2**: Provide NCCR or published reference shoreline data with:
  - Source and access URL
  - Verifiable accuracy metadata (NOT map scale alone)
  - All Tier 1 fields above

- **Tier 3**: Confirm no absolute reference available
  - Then research must shift to inter-sensor consistency only

### Without Reference Data, Phase 1 Cannot Proceed

Per the Phase 1 completion criteria:
- ✅ Four sites have documented geographic boundaries (partially - need sub-stretches)
- ✅ Satellite acquisition availability verified (partially - only 3 Chennai sites in DB)
- ❌ Reference-data availability explicitly classified (ALL UNCONFIRMED)
- ❌ Satellite metadata and band mappings checked (partially - DB has some)
- ❌ Tide and wave data availability documented (NOT ACCESSIBLE)

**Next**: User must supply reference data tier assignments for S1-S4. Without this, Phase 1 cannot proceed per completion criteria.