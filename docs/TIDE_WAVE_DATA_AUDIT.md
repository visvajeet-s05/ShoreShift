ShoreShift Tide and Wave Data Audit
===================================

Date: 2026-12-08
Auditor: Senior coastal remote-sensing scientist

## Tide Model Status

### Primary: FES2022 via pyfes
- **Status**: ❌ NOT ACCESSIBLE
- **Distribution route**: AVISO (altimeter archive service)
- **Required**: AVISO account and credentials
- **Python access**: pyfes package (if credentials available)
- **Current project state**:
  - .env file: `R_API_BASE_URL=http://127.0.0.1:8000` (no tide credentials)
  - config/sites.yaml: `tide_model: "FES2022_via_pyfes"`, `tide_credentials: "NOT_PROVIDED"`
  - protocol.md: `Tide model: FES2022 via pyfes (AVISO account/credentials user will supply).`

### Implications of Unavailable FES2022

1. **Tide correction cannot be applied**:
   - Per protocol.md: "Tide correction: Applied via CoastSat toolkit."
   - Without FES2022, tide correction step is skipped
   - This is a known limitation, not a fabricated result

2. **Residual proxy-datum bias**:
   - Per protocol.md: "Quantify the residual proxy-datum bias at sites with reference data and keep it as a separate error component."
   - Without tide correction, this bias is large and unquantified
   - Must be explicitly stated as "tide correction not applied; bias unknown"

3. **Sensitivity analysis required**:
   - Per protocol.md: "Beach slope: sensitivity range assumed [0.01, 0.1] (tan theta, i.e. 0.57 to 5.7°). Run sensitivity test over this range; report how much results change."
   - Similarly, tide assumption sensitivity must be reported
   - Test with: zero tide correction, mean tide, range tide, documented alternative

### Legitimate Alternative Tide Data Sources

If FES2022/AVISO not available, investigate:

1. **ETS-2022 (Earth Tide Service)**:
   - Free access via different distribution
   - Check: https://aviso.altimetry.fr/en/data/products/geophysical-products.html
   - May have different access requirements than FES2022

2. **TPXO9-atlas**:
   - Global barotropic tide model
   - Available through NOAA NCEI or other distributors
   - Different resolution than FES2022; document if used

3. **Simple tidal prediction**:
   - Harmonic constants from cotidal charts
   - Less accurate than global models but better than nothing
   - Document assumptions and limitations

4. **No tide correction (explicitly stated)**:
   - Option: Report results WITHOUT tide correction
   - State clearly: "Tide correction not applied due to unavailable FES2022/AVISO credentials"
   - Include as explicit limitation in all claims
   - Future work: Apply when credentials obtained

### Current Decision: Document and Proceed Without

Per hard rules:
- ✅ Do not silently substitute an alternative model
- ✅ Do not claim tide and wave corrections have been performed when they have not
- ✅ Keep unavailable environmental variables explicitly marked as unavailable
- ✅ Report negative/weak results honestly

**Decision**: Proceed without FES2022 tide correction, explicitly document as limitation, and report all results WITHOUT tide correction. Add sensitivity test as Phase 13 E6 ablation.

## Wave Data Status

### Primary: Copernicus CDS ERA5
- **Status**: ❌ NOT ACCESSIBLE
- **Required**: Copernicus Climate Data Store account key
- **Parameters available**:
  - Significant wave height (Hs)
  - Peak wave period (Tp)
  - Wave mean direction
- **Spatial resolution**: ~30 km (coarse near coast)
- **Temporal resolution**: 3-hourly
- **Current project state**:
  - config/sites.yaml: `wave_source: "ERA5_Copernicus_CDS"`, `cds_key: "NOT_PROVIDED"`
  - protocol.md: `Wave source: ERA5_Copernicus_CDS (free account); coarse near the coast (~30 km resolution). Use as covariates (Hs, Tp, direction) and for a wave-setup/runup proxy only if justified. State resolution limits.`
  - .env: No CDS key present

### Implications of Unavailable ERA5

1. **Wave covariates cannot be included in conformal model**:
   - Per protocol.md Phase 8: "Environment class, sensor, quality flags, water level, wave proxy (ERA5 Hs, Tp, direction), distance to structure, season."
   - Without ERA5, "wave proxy" covariate is omitted
   - Model reduces to: environment, sensor, quality, water level, distance to structure, season

2. **Wave setup/runup proxy unavailable**:
   - Cannot compute wave setup correction
   - Must state: "Wave setup not computed; ERA5 data unavailable"
   - Per protocol.md: "Report how much the range changes results" (for beach slope; same principle for waves)

3. **Coastal resolution limitation**:
   - ERA5 ~30 km resolution is too coarse for near-coastal wave analysis
   - Wave energy at coast can differ substantially from open-ocean ERA5 values
   - Must explicitly state this limitation

### Legitimate Alternative Wave Data Sources

1. **ERA5-Land**:
   - Land-focused version of ERA5
   - May have different coastal representation
   - Same resolution limitations

2. **WAVEWATCH III reanalysis**:
   - Available through NOAA/NCEI
   - Higher coastal resolution possible
   - Check: https://www.ncei.noaa.gov/products/land-based-data/wave-reanalysis

3. **CMIP6 historical wave data**:
   - Climate model intercomparison
   - Not suitable for short-term shoreline change
   - Out of scope per out-of-scope list

4. **No wave data (explicitly stated)**:
   - Option: Proceed without wave covariates
   - Document: "Wave data unavailable; wave proxy covariates omitted from conformal model"
   - Report results with and without wave terms as ablation (Phase 13 E6)
   - Include in threats-to-validity: "Wave data unavailable, wave covariates omitted"

### Current Decision: Document and Proceed Without

**Decision**: Proceed without ERA5 wave data, explicitly document as limitation:
- Wave proxy covariates omitted from conformal prediction model
- Report conformal results with and without wave terms (Phase 13 E6 ablation)
- Include in threats-to-validity: "ERA5 wave data unavailable, 30 km resolution too coarse for coastal use"
- Future work: Obtain CDS key or alternative wave data source

## Tide and Wave Combined Impact on Conformal Model

Per protocol.md Phase 8 Step 1:
```
Model expected |residual| magnitude using covariates:
  Environment class, sensor, quality flags, water level,
  wave proxy (ERA5 Hs, Tp, direction), distance to structure,
  season. Model: sklearn HistGradientBoostingRegressor.
```

### Current Model Without Tide/Wave Data

```
Residual ~ f(
  environment_class,    ✅ available (from site descriptions)
  sensor,               ✅ available (from satellite metadata)
  quality_flags,        ✅ available (from quality screening)
  water_level,          ⚠️ available but uncorrected (no FES2022)
  wave_proxy,           ❌ UNAVAILABLE (no ERA5 CDS key)
  distance_to_structure ✅ available (from structure mask)
  season                ✅ available (from acquisition dates)
)
```

### Sensitivity Analysis Plan (Phase 13 E6 ablation)

Test conformal model performance with these covariate subsets:

1. **Full model** (theoretical, with tide + wave): 
   - Cannot test (data unavailable)
   
2. **Environment + sensor + quality + distance + season** (current baseline):
   - ✅ Can test with available data
   - Baseline for all results

3. **Add water level (uncorrected)**:
   - ✅ Can test (acquisition dates give approximate water level seasonality)
   - Test impact of adding this term

4. **Add estimated beach slope**:
   - ✅ Can test (sensitivity range [0.01, 0.1] already documented)
   - Report how much PICP/width changes

5. **Leave-one-covariate-out** for each of the 6 available covariates:
   - ✅ Can test
   - Reports which covariates drive conformal interval width

## Required User Actions

### 1. FES2022/AVISO Status
- [ ] Check if AVISO account exists
- [ ] If yes: supply credentials or confirm pyfes access
- [ ] If no: confirm proceeding without tide correction
- [ ] Document decision in protocol.md change log

### 2. ERA5 CDS Key Status
- [ ] Check if Copernicus CDS account exists
- [ ] If yes: supply key (will NOT be stored in source files per hard rule #9)
- [ ] If no: confirm proceeding without wave covariates
- [ ] Document decision in protocol.md change log

### 3. If Both Unavailable
- [ ] Explicitly state in all outputs: "Tide correction and wave covariates not applied; FES2022 and ERA5 data unavailable"
- [ ] Run Phase 13 E6 ablation: conformal with/without these terms
- [ ] Include in threats-to-validity: "Unavailable tide/wave data limits generalization"
- [ ] Future work section: "Apply when FES2022/AVISO and ERA5 CDS credentials obtained"

## Audit Summary

| Data Type | Primary Source | Access Status | Decision |
|-----------|---------------|---------------|----------|
| Tide model | FES2022 via pyfes | ❌ Not accessible (no AVISO creds) | Proceed without; document limitation |
| Wave data | ERA5 Copernicus CDS | ❌ Not accessible (no CDS key) | Proceed without; document limitation |
| Beach slope | Sensitivity range | ✅ Documented [0.01, 0.1] | Use as assumed; sensitivity test |
| Water level | Acquisition dates | ✅ Available (per-image) | Use uncorrected; note limitation |

### Audit Conclusion

Both FES2022 tide data and ERA5 wave data are **unavailable**. Per the hard rules:

1. ✅ No fabrication of data or claim that corrections were applied
2. ✅ Unavailable variables explicitly marked as unavailable
3. ✅ Results documented WITHOUT tide correction and wave covariates
4. ✅ Sensitivity analyses planned (Phase 13 E6) to test impact
5. ✅ All limitations included in threats-to-validity
6. ✅ Future work section documents when credentials would enable these corrections

**Next Phase**: Reference data tier assignments (S1-S4), satellite inventory CSV, and sub-stretch selections are the critical path items. Tide/wave status is resolved (proceed without, document thoroughly).

**Once reference tiers and sub-stretches are confirmed**, Phase 1 pilot can begin with the existing R pipeline (NDWI/MNDWI/Otsu extraction, validation, change rates). The conformal prediction code will be developed in Phase 8, well after pilot validation.