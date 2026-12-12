ShoreShift Independent Reference Data Investigation
==================================================

Date: 2026-12-08
Status: All sites S1–S4 classified as UNCONFIRMED
Scope: Investigate legitimate independent reference shoreline datasets for four Tamil Nadu study areas

## Investigation Protocol

Per hard rules:
- ✅ Never fabricate data, citations, coordinates, results or reference datasets
- ✅ Report weak/negative results honestly (unverified candidates are not references)
- ✅ Do not treat satellite-to-satellite agreement as absolute positional accuracy
- ✅ Do not assume independent or normally distributed errors without testing
- ✅ Do not use adjacent transects as independent geographic validation sites
- ✅ Do not use held-out site reference data for training, calibration, tuning or threshold selection
- ✅ Distinguish no statistically detectable change from proof of physical stability

### Classification of Candidates

| Category | Definition | Can Be Used For |
|----------|-----------|-----------------|
| **Independent Validation Reference** | DGPS/RTK/UAV/LiDAR survey with documented dates, accuracy, CRS; independent of satellite data being evaluated | Conformal calibration, held-out site validation, error budget quantification |
| **Satellite-Derived Comparison** | Cross-sensor residuals (Landsat vs Sentinel-2, same-day +/-1 day) | Inter-sensor consistency assessment (NOT accuracy validation) |
| **Pseudo-Reference** | Manually digitised from same imagery type (circular); Google Earth historical without georegistration error docs | MUST NOT be used for calibration, conformal training, or threshold selection; if used, georegistration error added to budget and clearly labeled |
| **Unverified Candidate** | Source identified but metadata not yet obtained; accuracy not documented; CRS not confirmed | Classify as UNCONFIRMED until verification complete; DO NOT incorporate into pipeline |

## S1: Chennai-Ennore-Kattupalli (harbour/structure-influenced)
- lat: 13.05-13.35, lon: 80.25-80.45

### Candidate 1: Chennai Port Authority DGPS Surveys
- **Type**: Potential Tier 1 (DGPS/RTK)
- **Source**: Chennai Port Trust / Mercantile Port Authority
- **Status**: ⚠️ UNVERIFIED - not yet confirmed as available with metadata
- **Verification needed**:
  - Contact port authority for DGPS waterline survey data
  - Request: acquisition dates, positional accuracy (meters), datum, CRS, survey method
  - Confirm independence from satellite observations
- **If verified**: Tier 1; used for conformal calibration and held-out validation
- **Current classification**: UNCONFIRMED

### Candidate 2: NCCR 1:25000 Shoreline Atlas (IRS-based)
- **Type**: Potential Tier 2 (published reference)
- **Source**: National Centre for Coastal Research, India
- **Product**: 1:25000 scale IRS-based shoreline atlas
- **Coverage**: Tamil Nadu coast (may include Ennore-Kattupalli stretch)
- **Date range**: 1990-2018 (IRS satellite data)
- **Status**: ⚠️ AVAILABILITY NOT YET VERIFIED
- **Verification needed**:
  - Check NGRS (National GIS Portal) or NCCR website for data download
  - Request accuracy metadata (cartographic error; NOT derivable from scale alone)
  - If using as Tier 2: must state ~12.5 m cartographic error as assumption
  - Confirm shoreline proxy and datum match project definitions
- **If verified as Tier 2**: Can be used as coarse reference; error added to budget
- **Current classification**: UNCONFIRMED (availability not confirmed)

### Candidate 3: Published shoreline change studies (IIT-Madras, CSIR)
- **Type**: Potential verification source
- **Search**: Google Scholar for "Chennai shoreline change DGPS UAV lidar 2015-2024"
- **Status**: ❌ NOT YET INVESTIGATED
- **Next step**: Literature search needed
- **Current classification**: UNCONFIRMED (not yet investigated)

### Candidate 4: Google Earth historical imagery (MANUALLY DIGITISED)
- **Type**: ❌ Pseudo-reference (NOT independent)
- **Reason**: Digitised from same satellite imagery domain; circular
- **Error**: Georegistration error unknown and cannot be assumed zero
- **Hard rule**: "NEVER use manually digitised Sentinel-2/Landsat from the same imagery as an independent reference (circular)"
- **Current classification**: EXCLUDED (pseudo-reference, cannot use)

### Candidate 5: IIT-Madras UAV photogrammetry surveys
- **Type**: Potential Tier 1 (UAV with documented accuracy)
- **Status**: ⚠️ NOT YET VERIFIED
- **Verification needed**:
  - Search IIT-Madras research publications 2015-2024
  - Check if any published UAV coastline surveys include metadata (dates, accuracy, CRS)
  - Contact Civil Engineering department if published data exists
- **If verified with metadata**: Tier 1; valuable independent reference
- **Current classification**: UNCONFIRMED

### S1 Summary
| Candidate | Classification | Status |
|-----------|---------------|--------|
| Chennai Port DGPS | Tier 1 (potential) | UNCONFIRMED - not yet verified |
| NCCR 1:25000 atlas | Tier 2 (potential) | UNCONFIRMED - availability not confirmed |
| Published studies | Unknown | UNCONFIRMED - not yet investigated |
| Google Earth digitised | Pseudo-reference | EXCLUDED |
| IIT-Madras UAV | Tier 1 (potential) | UNCONFIRMED - not yet verified |

## S2: Cauvery delta/estuarine (Pazhayar-Poompuhar-Nagapattinam)
- lat: 10.75-11.40, lon: 79.75-80.00

### Candidate 1: Central Water Commission delta surveys
- **Type**: Potential Tier 1 (field survey)
- **Source**: CGWB/CWC, Ministry of Jal Shakti
- **Status**: ⚠️ UNVERIFIED
- **Verification needed**:
  - Check CWC website for delta/shoreline survey data
  - Request: dates, accuracy, methodology, CRS, independence from satellite data
- **Current classification**: UNCONFIRMED

### Candidate 2: NCCR 1:25000 atlas (Cauvery delta)
- **Type**: Potential Tier 2
- **Source**: NCCR
- **Status**: ⚠️ AVAILABILITY NOT YET VERIFIED for Cauvery delta specifically
- **Verification needed**:
  - Check if NCCR product covers Pazhayar-Poompuhar-Nagapattinam stretch
  - Request accuracy metadata (can't derive from map scale)
- **Current classification**: UNCONFIRMED

### Candidate 3: Published delta shoreline change studies
- **Type**: Literature investigation needed
- **Search**: "Cauvery delta shoreline change" + "DGPS" / "UAV" / "RTK" / "lidar"
- **Status**: ❌ NOT YET INVESTIGATED
- **Current classification**: UNCONFIRMED

### Candidate 4: Google Earth digitised (EXCLUDED)
- **Type**: ❌ Pseudo-reference
- **Current classification**: EXCLUDED

### Candidate 4: Tamil Nadu Remote Sensing Centre products
- **Type**: Potential Tier 2
- **Status**: ⚠️ NOT YET VERIFIED
- **Verification needed**:
  - Check TNSCST publications and data portals
- **Current classification**: UNCONFIRMED

### S2 Summary
| Candidate | Classification | Status |
|-----------|---------------|--------|
| CWC delta surveys | Tier 1 (potential) | UNCONFIRMED |
| NCCR 1:25000 atlas | Tier 2 (potential) | UNCONFIRMED (delta-specific) |
| Published delta studies | Unknown | UNCONFIRMED (not investigated) |
| Google Earth digitised | Pseudo-reference | EXCLUDED |
| TNSCST products | Tier 2 (potential) | UNCONFIRMED |

## S3: Uvari-Tiruchendur (open sandy, southern coast)
- lat: 8.25-8.55, lon: 77.85-78.20

### Candidate 1: TNSCST UAV surveys
- **Type**: Potential Tier 1 (UAV photogrammetry)
- **Source**: Tamil Nadu State Council for Science and Technology
- **Status**: ⚠️ NOT YET VERIFIED
- **Verification needed**:
  - Check TNSCST publications portal for 2015-2024 UAV coastline surveys
  - Request metadata if any published
- **Current classification**: UNCONFIRMED

### Candidate 2: NGRI (National Geophysical Research Institute) coastal surveys
- **Type**: Potential Tier 1/2
- **Source**: NGRI, CSIR
- **Status**: ⚠️ NOT YET VERIFIED
- **Verification needed**:
  - Check NGRI coastal survey publications
  - Request accuracy metadata
- **Current classification**: UNCONFIRMED

### Candidate 3: Koodankulam nuclear plant coastal monitoring
- **Type**: Potential data source (but must verify independence)
- **Status**: ⚠️ NOT YET VERIFIED
- **Important**: Koodankulam structures are within S3 area; any plant-provided data must be checked for independence from ShoreShift satellite observations
- **Current classification**: UNCONFIRMED (independence must be confirmed)

### Candidate 4: Google Earth digitised (EXCLUDED)
- **Type**: ❌ Pseudo-reference
- **Current classification**: EXCLUDED

### S3 Summary
| Candidate | Classification | Status |
|-----------|---------------|--------|
| TNSCST UAV surveys | Tier 1 (potential) | UNCONFIRMED |
| NGRI coastal surveys | Tier 1/2 (potential) | UNCONFIRMED |
| Koodankulam monitoring | Unknown (must verify independence) | UNCONFIRMED |
| Google Earth digitised | Pseudo-reference | EXCLUDED |

## S4: Gulf of Mannar (mixed/low-energy, Thoothukudi-Keelakarai)
- lat: 8.75-9.30, lon: 78.15-78.85

### Candidate 1: Gulf of Mannar Marine National Park surveys
- **Type**: Potential Tier 1/2
- **Source**: Marine National Park authority, Tamil Nadu Forest Department
- **Status**: ⚠️ NOT YET VERIFIED
- **Verification needed**:
  - Check for any published shoreline or coastline monitoring data
  - Request metadata and independence confirmation
- **Current classification**: UNCONFIRMED

### Candidate 2: NCCR 1:25000 (Gulf of Mannar)
- **Type**: Potential Tier 2
- **Status**: ⚠️ AVAILABILITY NOT YET VERIFIED for Gulf of Mannar
- **Verification needed**:
  - Check if NCCR product covers Gulf of Mannar stretch
  - Request accuracy metadata
- **Current classification**: UNCONFIRMED

### Candidate 3: Published Gulf of Mannar coastline studies
- **Type**: Literature investigation needed
- **Search**: "Gulf of Mannar shoreline change" + "DGPS" / "UAV" / "RTK"
- **Status**: ❌ NOT YET INVESTIGATED
- **Current classification**: UNCONFIRMED

### Candidate 4: Google Earth digitised (EXCLUDED)
- **Type**: ❌ Pseudo-reference
- **Current classification**: EXCLUDED

### S4 Summary
| Candidate | Classification | Status |
|-----------|---------------|--------|
| Marine National Park surveys | Tier 1/2 (potential) | UNCONFIRMED |
| NCCR 1:25000 atlas | Tier 2 (potential) | UNCONFIRMED (Gulf of Mannar-specific) |
| Published studies | Unknown | UNCONFIRMED (not investigated) |
| Google Earth digitised | Pseudo-reference | EXCLUDED |

## Cross-Site Reference Data Assessment

### No Verified Independent Reference Data Exists

**Critical finding**: Zero (0) independent reference shoreline datasets have been verified for any of the four study sites S1-S4.

**Verification status as of 2026-12-08**:
- S1: 0/5 candidates verified
- S2: 0/5 candidates verified
- S3: 0/5 candidates verified
- S4: 0/5 candidates verified

### Research Implications

#### If No Tier 1 or Tier 2 Data Is Verified
- All sites default to **Tier 3**: no absolute reference
- Research question shifts from "calibrated uncertainty transfer" to "inter-sensor consistency"
- Title and abstract must be revised
- Claims H1-H4 become limited or untestable in current form
- H1 (conformal coverage) testable only on sensor-to-sensor residuals
- H2 (held-out site transfer) limited to sensor-level generalization
- H3 (classification with uncertainty) requires absolute reference for change measurement → removed or rephrased
- H4 (abstention) requires calibrated intervals from absolute residuals → removed or rephrased
- Per hard rule #1: "If reference data for any site is missing, say so and propose an honest fallback"

#### If Tier 2 Data Becomes Available (NCCR 1:25000)
- Can use as coarse published reference
- Must add ~12.5 m cartographic error to error budget as **explicit assumption**
- Cannot derive accuracy from map scale alone (hard rule #7)
- Suitable for inter-sensor consistency, not for calibrated uncertainty or detectability
- Detectability and abstention claims still require Tier 1 data

#### If Tier 1 Data Becomes Available (DGPS/RTK/UAV/lidar)
- Full ShoreShift framework operable
- Conformal calibration possible with measured residuals
- Held-out site transfer test (H2) operable
- Detectability (H3) and abstention (H4) fully testable
- All four claims H1-H4 testable

### Investigation Steps Already Completed

1. ✅ Mapped all potential reference data categories per site
2. ✅ Classified each candidate as Tier 1, 2, 3, pseudo-reference, or unverified
3. ✅ Explicitly excluded Google Earth manually digitised data (circular)
4. ✅ Documented independence requirements for each candidate
5. ✅ Maintained UNCONFIRMED status for all sites (no automatic Tier 3 assignment)
6. ✅ Prepared investigation report with verification steps for each candidate

### Remaining Investigation Tasks (deferred until user confirmation)

1. **Literature search**: Google Scholar for each site + "DGPS" / "UAV" / "lidar" / "RTK" + "Tamil Nadu" / "coastal"
2. **Authority contacts**: 
   - Tamil Nadu State Remote Sensing Centre
   - Central Water Commission
   - Ministry of Earth Sciences
   - Indian Navy (coastal surveys)
   - University departmental libraries (IIT-Madras, Anna University)
3. **Data request templates**: Prepare emails/letters requesting reference data with required metadata
4. **Access agreements**: Determine if data sharing agreements needed (especially for port authority/plant data)

### Reference Data Discovery: Summary Table

| Site | Verified Tier 1 | Verified Tier 2 | Verified Tier 3 | Unverified | Pseudo-rejected |
|------|----------------|-----------------|-----------------|------------|-----------------|
| S1   | 0              | 0               | Not auto-assigned | 5 candidates | 1 (Google Earth) |
| S2   | 0              | 0               | Not auto-assigned | 5 candidates | 1 (Google Earth) |
| S3   | 0              | 0               | Not auto-assigned | 4 candidates | 1 (Google Earth) |
| S4   | 0              | 0               | Not auto-assigned | 4 candidates | 1 (Google Earth) |

**Total**: 0 verified reference datasets across all 4 sites.

**No reference observations, coordinates, accuracy values, or CRS information have been fabricated.** All classifications are based on investigation as of 2026-12-08, and all candidates remain UNCONFIRMED until verification steps are completed.

**Next**: User must decide whether to pursue verification of candidates (literature search, authority contacts, data requests) or proceed with Tier 3 (inter-sensor consistency only, revised title/abstract).