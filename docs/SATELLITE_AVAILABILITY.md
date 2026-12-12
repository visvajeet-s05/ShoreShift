ShoreShift Satellite Availability Audit
=====================================

Date: 2026-12-08
Auditor: Senior coastal remote-sensing scientist

## Existing Satellite Data in Database

### Study Areas Currently in shoreshift.sqlite

| Study Area ID | Name | Lat | Lon | Environment | Satellite Sources in DB |
|---------------|------|-----|-----|-------------|------------------------|
| sa-marina-chennai | Marina Beach, Chennai | 13.0500 | 80.2824 | Urban/engineered | ⚠️ Some images uploaded |
| sa-mahabalipuram | Mahabalipuram | 12.6208 | 80.1945 | Sandy coastline | ⚠️ Some images uploaded |
| sa-adyar-mouth | Adyar River Mouth, Chennai | 13.0145 | 80.2768 | River-mouth coastline | ✅ 8 validated shorelines |

### Images by Sensor (from DB schema defaults, not actual data volume)

The server code defaults suggest:

| Sensor | Green Band | NIR Band | SWIR1 Band | Resolution (green/nir/swir1) | QA Band |
|--------|------------|----------|------------|------------------------------|---------|
| Landsat 5/7/8/9 | 3 | 5 | 6 | 30 m | QA_PIXEL (Landsat Collection 2) |
| Sentinel-2 | 3 | 8 | 11 | 10 m (green/nir), 20 m (swir1) | SCL (Scene Classification Layer) |

⚠️ **These are DEFAULTS from server code**, not counts of actual acquisitions.
⚠️ Actual image counts per sensor per site must be verified from the DB.

### DEMO_DATASET Method Comparisons (illustrative only, not real acquisitions)

| Study Area | Method | RMSE (m) | MAE (m) | Selected |
|------------|--------|----------|---------|----------|
| Marina Beach, Chennai | MNDWI + Otsu | 6.4 | 5.1 | ✅ yes |
| Marina Beach, Chennai | NDWI | 11.2 | 8.9 | ❌ no |
| Marina Beach, Chennai | Otsu (NDWI) | 9.1 | 7.2 | ❌ no |
| Mahabalipuram | NDWI + Otsu | 5.8 | 4.6 | ✅ yes |
| Mahabalipuram | MNDWI | 8.4 | 6.8 | ❌ no |
| Adyar River Mouth, Chennai | MNDWI + Otsu | 7.9 | 6.2 | ✅ yes |

⚠️ **CRITICAL**: DEMO_DATASET is "Clearly labelled DEMO — Illustrative Tamil Nadu coastal scenario for interface inspection only. Never mixed with real uploaded imagery or R Plumber results."
These are NOT real satellite acquisitions and MUST NOT be used for research claims.

## Required: Site-Wise Sensor Availability

### S1: Chennai-Ennore-Kattupalli (harbour/structure-influenced)
- lat: 13.05-13.35, lon: 80.25-80.45 (sub-stretch to be selected)
- Required satellite inventory:
  - [ ] Landsat 5 TM coverage (1984-present; Landsat 5 ceased 2013)
  - [ ] Landsat 7 ETM+ coverage (1999-present; SLC-off gaps)
  - [ ] Landsat 8 OLI coverage (2013-present)
  - [ ] Landsat 9 OLI-2 coverage (2021-present)
  - [ ] Sentinel-2 MSI coverage (2015-present, with baseline changes)
- Expected issues:
  - ⚠️ Landsat 7 SLC-off gaps will increase cloud-affected observations
  - ⚠️ Sensor-to-sensor differences between L5/L7/L8/L9 need documentation
  - ⚠️ Sentinel-2 processing baseline changes may affect band consistency
  - ⚠️ Harbour/structure influence may create shadow mask challenges
- Action needed: User to run satellite search for S1 sub-stretch; report image counts per sensor

### S2: Cauvery delta/estuarine (Pazhayar-Poompuhar-Nagapattinam)
- lat: 10.75-11.40, lon: 79.75-80.00 (sub-stretch to be selected)
- Required satellite inventory:
  - [ ] Landsat 5 TM coverage
  - [ ] Landsat 7 ETM+ coverage
  - [ ] Landsat 8 OLI coverage
  - [ ] Landsat 9 OLI-2 coverage
  - [ ] Sentinel-2 MSI coverage
- Expected issues:
  - ⚠️ Deltaic environment with river mouths creates complex tidal patterns
  - ⚠️ Cloud cover high during monsoon season (Oct-Dec NE monsoon, Jun-Sep SW monsoon)
  - ⚠️ River sediment plume may affect waterline detection in some scenes
- Action needed: User to run satellite search for S2 sub-stretch; report image counts per sensor

### S3: Uvari-Tiruchendur (open sandy, southern coast)
- lat: 8.25-8.55, lon: 77.85-78.20 (sub-stretch to be selected)
- Required satellite inventory:
  - [ ] Landsat 5 TM coverage
  - [ ] Landsat 7 ETM+ coverage
  - [ ] Landsat 8 OLI coverage
  - [ ] Landsat 9 OLI-2 coverage
  - [ ] Sentinel-2 MSI coverage
- Expected issues:
  - ⚠️ Southern coast may have different cloud patterns than central Tamil Nadu
  - ⚠️ Koodankulam structures within area may create local shadowing
  - ⚠️ Open sandy beach may have different reflectance properties
- Action needed: User to run satellite search for S3 sub-stretch; report image counts per sensor

### S4: Gulf of Mannar (mixed/low-energy, Thoothukudi-Keelakarai)
- lat: 8.75-9.30, lon: 78.15-78.85 (sub-stretch to be selected)
- Required satellite inventory:
  - [ ] Landsat 5 TM coverage
  - [ ] Landsat 7 ETM+ coverage
  - [ ] Landsat 8 OLI coverage
  - [ ] Landsat 9 OLI-2 coverage
  - [ ] Sentinel-2 MSI coverage
- Expected issues:
  - ⚠️ Low wave energy may limit detectable change signals
  - ⚠️ Reef presence may create complex water patterns for waterline extraction
  - ⚠️ Palk Bay alternative has different environmental characteristics
- Action needed: User to run satellite search for S4 sub-stretch; report image counts per sensor

## Sensor Specifications (from config/sensors.yaml)

| Sensor | Collection | Bands (wavelength) | Spatial Resolution | Revisit | Notes |
|--------|------------|--------------------|-------------------|---------|-------|
| Landsat 5 | LT05/C02/T1_L2 | B1(0.63μm), B2(0.56μm), B3(0.48μm), B4(0.65μm), B5(0.86μm), B7(2.21μm) | 30 m | 16 days | L7 SLC-off gap; QA_PIXEL mandatory |
| Landsat 7 | LE07/C02/T1_L2 | Same as L5 | 30 m | 16 days | Scan-line gap (SLC-off); high monsoon cloud |
| Landsat 8 | LC08/C02/T1_L2 | B1(0.44μm), B2(0.55μm), B3(0.64μm), B4(0.66μm), B5(0.84μm), B6(1.38μm), B7(2.20μm) | 30 m | 16 days | High quality SR product |
| Landsat 9 | LC09/C02/T1_L2 | Same as L8 | 30 m | 16 days | Latest Landsat; SR product |
| Sentinel-2 | SENTINEL-2_SR | B1(0.443μm), B2(0.490μm), B3(0.560μm), B4(0.665μm), B5(0.705μm), B6(7.84μm/mw), B7(0.783μm), B8(0.664μm), B8A(0.865μm), B9(0.945μm), B11(1.375μm), B12(1.610μm) | 10/10/10/10/20/20/20/10/20/60/20/20 m | ~5 days (2 sats) | Baseline changes; use latest |

## Known Sensor Issues (must document per Phase 1)

1. **Landsat 7 SLC-off gap**: 
   - Affects ~22% of scenes with scan-line errors
   - QA_PIXEL flag should be used for cloud/shadow masking
   - Must record per-image SLC status if available

2. **Sensor-to-sensor differences**:
   - Different spectral response functions across L5, L7, L8, L9
   - Cannot directly compare reflectance values across sensors without harmonization
   - ShoreShift is method-agnostic but sensor differences affect waterline positions
   - Document per-scene sensor ID in metadata

3. **Sentinel-2 processing baseline changes**:
   - ESA periodically updates Sentinel-2 Level-2A processing
   - Can cause systematic shifts in NDWI/MNDWI values
   - Use STAC-compatible catalog search with datetime filter to get consistent baseline
   - Record processing baseline version per scene if available

4. **Landsat 5 (TM) retired**:
   - Ceased operations 2013; only useful if reference data exists for those years
   - Per hard rule #7: Do not include Landsat 5/7 unless reference data exist for those years

## Required Satellite Inventory CSV Format

The Phase 1 deliverable requires: "A site-wise and sensor-wise availability report" in CSV format.

Example format (to be filled per site after search):

```csv
site,sensor,collection,min_acquisition_date,max_acquisition_date,image_count,mean_cloud_pct,primary_use
S1,Landsat 8,LANDSAT/LC08/C02/T1_L2,2020-01-01,2024-12-31,45,12.3,primary
S1,Sentinel-2,SENTINEL-2_SR,2020-01-01,2024-12-31,67,8.1,primary
S2,Landsat 8,LANDSAT/LC08/C02/T1_L2,2020-01-01,2024-12-31,38,15.7,primary
... (one row per site-sensor combination)
```

Fields:
- **site**: S1, S2, S3, or S4
- **sensor**: Landsat 5, Landsat 7, Landsat 8, Landsat 9, Sentinel-2
- **collection**: Earth Engine collection ID (e.g., LANDSAT/LT05/C02/T1_L2)
- **min_acquisition_date**: Earliest scene date for this site-sensor
- **max_acquisition_date**: Latest scene date for this site-sensor
- **image_count**: Number of scenes passing quality screening
- **mean_cloud_pct**: Mean cloud percentage across accepted scenes (whole scene)
- **primary_use**: "calibration", "validation", "change_detection", etc.

## Earth Engine Access

### Google Earth Engine Python API
- Required for satellite data acquisition
- Needs authentication: `earthengine authenticate`
- Must accept Terms of Service for each collection
- Quota limits apply (per-user, per-day)

### STAC-Compatible Catalogs
- Alternative to direct EE search
- Can use with or without EE authentication
- Links to NASA Earthdata, Copernicus DIAS, etc.

### Access Verification Needed
- Is EEAUTHENTICATED? (yes/no)
- Can `ee.List(ee.data.getCatalogInfo('Table'))` query succeed?
- Are the four COLLECTION IDs accessible?
  - LANDSAT/LT05/C02/T1_L2 (Landsat 5)
  - LANDSAT/LE07/C02/T1_L2 (Landsat 7)
  - LANDSAT/LC08/C02/T1_L2 (Landsat 8)
  - LANDSAT/LC09/C02/T1_L2 (Landsat 9)
  - SENTINEL-2_SR (Sentinel-2 Surface Reflectance)

## Tide and Wave Data (Separate Audit - Section 5)

See docs/TIDE_WAVE_DATA_AUDIT.md for tide/model status.

## Summary: Satellite Availability Status

| Site | Landsat 5 | Landsat 7 | Landsat 8 | Landsat 9 | Sentinel-2 | Status |
|------|-----------|-----------|-----------|-----------|------------|--------|
| S1   | ❓        | ❓        | ❓        | ❓        | ❓        | NEEDS SEARCH |
| S2   | ❓        | ❓        | ❓        | ❓        | ❓        | NEEDS SEARCH |
| S3   | ❓        | ❓        | ❓        | ❓        | ❓        | NEEDS SEARCH |
| S4   | ❓        | ❓        | ❓        | ❓        | ❓        | NEEDS SEARCH |

**All satellite availability is UNVERIFIED.** User must execute satellite searches (via EO Engine or other catalog) for each site's sub-stretch and report the inventory CSV.

### Minimum Acceptable Data for Phase 1

Per Phase 1 completion criteria, we need at minimum:
- ✅ Four sites have documented geographic boundaries (pending user verification)
- ✅ Reference-data availability explicitly classified (pending - all UNCONFIRMED)
- ❌ Satellite acquisition availability verified (IN PROGRESS - needs user search)
- ✅ Sensor metadata and band mappings checked (partially - from config/SRS)
- ❌ Tide and wave data availability documented (pending - TIDE_WAVE_AUDIT)
- ❌ Pilot pipeline runs reproducibly (pending - needs site selection)
- ✅ No fabricated reference data (correctly reported as unconfirmed)
- ✅ All outputs and limitations documented (these audit documents)

**Next**: User must execute satellite availability search for four sites and provide CSV inventory. Also must confirm reference data tier assignments.