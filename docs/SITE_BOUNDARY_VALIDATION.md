ShoreShift Site Boundary Validation
===================================

Date: 2026-12-08
Validator: Senior coastal remote-sensing scientist

## Existing Site Definitions Audit

### Site S1: Chennai-Ennore-Kattupalli (harbour/structure-influenced)
- Original bounding box: lat 13.05-13.35, lon 80.25-80.45
- Description: Harbour/structure-influenced: ports, breakwaters, groynes
- Structure masking: Required (mask structure-affected transects)
- S1 Current Status in Project:
  - ❌ NOT in database study_areas
  - ❌ NO sub-stretch selected (<=15 km)
  - ❌ NO satellite inventory
  - ❌ NO reference data

- Geographic verification needed:
  - Does 13.05-13.35, 80.25-80.45 cover the intended coastline?
  - Ennore port region, Kattupalli port, breakwaters along this stretch
  - North Chennai coast has significant industrial/port infrastructure
  - Should verify against actual coastline layer (not shown here; user to confirm)

- If verified, sub-stretch selection criteria:
  - Choose <=15 km stretch with "best data and cleanest geometry"
  - Avoid stretches solely for visual cleanliness
  - Document: estuaries, river mouths, vegetation, ports, seawalls, groynes, islands
  - Record choice and reason for each selected stretch

### Site S2: Cauvery delta/estuarine (Pazhayar-Poompuhar-Nagapattinam)
- Original bounding box: lat 10.75-11.40, lon 79.75-80.00
- Description: Deltaic/estuarine: river mouths, tidal inlets
- S2 Current Status in Project:
  - ❌ NOT in database study_areas (Adyar River Mouth is separate Chennai site, not Cauvery delta)
  - ❌ NO sub-stretch selected
  - ❌ NO satellite inventory for this stretch
  - ❌ NO reference data

- Geographic verification needed:
  - Does 10.75-11.40, 79.75-80.00 cover the Cauvery delta coast?
  - This stretch includes Pazhayar, Poompuhar, Nagapattinam - active deltaic coastline
  - Significant river mouth complex with multiple tidal inlets
  - Muddy/shore type expected; need to document shore type classification
  - Must avoid selecting stretch just because it looks clean on satellite imagery

- If verified, sub-stretch selection criteria:
  - Choose <=15 km Cauvery delta sub-stretch with best data/cleanest geometry
  - Document: river mouths, tidal inlets, distributary channels
  - Identify any engineered structures (levees, embankments, ports)
  - Record shore type (muddy/sandy/mixed) per transect
  - Note: Deltaic environments have high sedimentation; may affect shoreline change signals

### Site S3: Uvari-Tiruchendur (open sandy, southern coast)
- Original bounding box: lat 8.25-8.55, lon 77.85-78.20
- Description: Open sandy: southern coast, note Koodankulam structures; mask affected transects
- S3 Current Status in Project:
  - ❌ NOT in database study_areas
  - ❌ NO sub-stretch selected
  - ❌ NO satellite inventory
  - ❌ NO reference data

- Geographic verification needed:
  - Does 8.25-8.55, 77.85-78.20 cover the intended southern coast stretch?
  - Includes Uvari and Tiruchendur coastal sectors
  - Koodankulam nuclear power plant structures noted within area
  - Koodankulam may have coastal infrastructure (breakwaters, cooling water intake)
  - Must mask any transects affected by Koodankulam structures per site definition
  - Open sandy beach expected; high-energy wave environment possible

- If verified, sub-stretch selection criteria:
  - Choose <=15 km open sandy stretch with best data/cleanest geometry
  - Document: Koodankulam structure locations and distance from coast
  - Mask transects within influence zone of structures
  - Record shore type (sandy), beach slope proxy, vegetation/mangrove adjacency
  - Avoid selecting solely for visual cleanliness - document actual features

### Site S4: Gulf of Mannar (mixed/low-energy, Thoothukudi-Keelakarai)
- Original bounding box: lat 8.75-9.30, lon 78.15-78.85
- Description: Mixed/low-energy: reefs, low waves, some muddy/rocky shore; Palk Bay is an alternative
- S4 Current Status in Project:
  - ❌ NOT in database study_areas
  - ❌ NO sub-stretch selected
  - ❌ NO satellite inventory
  - ❌ NO reference data

- Geographic verification needed:
  - Does 8.75-9.30, 78.15-78.85 cover the Gulf of Mannar coast?
  - Known for reefs, low wave energy, mixed muddy/rocky shore
  - Alternative: Palk Bay (different governance/access considerations)
  - If Palk Bay selected, note different environmental characteristics
  - Reef presence means some transects may have rocky shore types

- If verified, sub-stretch selection criteria:
  - Choose <=15 km Gulf of Mannar sub-stretch with best data/cleanest geometry
  - Document: reef locations, shore type heterogeneity (muddy/rocky/sandy)
  - Note: Low wave energy may limit shoreline change signals
  - Record: mangrove adjacency, any engineered structures (ports, groynes)
  - If Palk Bay: different wave climate, document accordingly

## Database State: Existing vs. Required

### Currently in Database (shoreshift.sqlite)
| Study Area ID | Name | Lat | Lon | Environment Type | Status |
|---------------|------|-----|-----|------------------|--------|
| sa-marina-chennai | Marina Beach, Chennai | 13.0500 | 80.2824 | Urban or engineered coastline | ✅ Seeded |
| sa-mahabalipuram | Mahabalipuram | 12.6208 | 80.1945 | Sandy coastline | ✅ Seeded |
| sa-adyar-mouth | Adyar River Mouth, Chennai | 13.0145 | 80.2768 | River-mouth coastline | ✅ Seeded |

### Required for ShoreShift Phase 1
| Site | Required Study Area | Expected Lat | Expected Lon | Environment Type | Status |
|------|---------------------|------------|------------|------------------|--------|
| S1   | Chennai-Ennore-Kattupalli | ~13.20 (centre) | ~80.35 (centre) | Harbour/structure-influenced | ❌ Not in DB |
| S2   | Cauvery delta/Pazhayar-Poompuhar-Nagapattinam | ~11.08 (centre) | ~79.88 (centre) | Deltaic/estuarine | ❌ Not in DB |
| S3   | Uvari-Tiruchendur | ~8.40 (centre) | ~78.03 (centre) | Open sandy | ❌ Not in DB |
| S4   | Gulf of Mannar/Thoothukudi-Keelakarai | ~9.03 (centre) | ~78.50 (centre) | Mixed/low-energy | ❌ Not in DB |

### S2 Partial Overlap
- Existing sa-adyar-mouth (Adyar River Mouth, Chennai) is within the general Chennai region
- ❌ NOT the Cauvery delta/Pazhayar-Poompuhar-Nagapattinam (S2)
- Different ecosystem: river-mouth vs. deltaic
- ❌ Cannot reuse Adyar data for S2 claims without explicit documentation

## Sub-Stretch Selection - Required Actions

For EACH site, user must provide:

### 1. Selected <=15 km sub-stretch
- Exact latitude/longitude boundaries (or describe how chosen)
- Reason for selection (not "visually clean" - must document actual features)
- Data availability assessment for the stretch

### 2. Documentation of coastal features (MANDATORY)
Per site, document:
- Estuaries or river mouths present/absent
- River mouths/tidal inlets: number, location, type
- Vegetation or mangrove adjacency: presence/absence, extent
- Ports or engineered structures: name, type, distance from coast
- Groynes or seawalls: presence/absence, location
- Islands: presence/absence
- Shore type per transect: sandy, muddy, rocky, mixed (documented source)
- Any nourishment or reclamation areas: date, extent

### 3. Structure mask table (editable)
Per site, provide table marking which transects are:
- Affected by port construction, groynes, nourishment, or reclamation
- Flagged so natural and engineered change are not mixed
- User must be able to manually correct this table

## Verification Status

| Site | Bounding Box Verified | Sub-stretch Selected | Features Documented | Structure Mask | Status |
|------|----------------------|---------------------|--------------------|----------------|--------|
| S1   | ❌                   | ❌                  | ❌                  | ❌              | PENDING |
| S2   | ❌                   | ❌                  | ❌                  | ❌              | PENDING |
| S3   | ❌                   | ❌                  | ❌                  | ❌              | PENDING (Koodankulam) |
| S4   | ❌                   | ❌                  | ❌                  | ❌              | PENDING |

⚠️ **Critical**: No site has verified bounding box, selected sub-stretch, documented features, or structure mask.

## Required User Actions

1. **Verify each bounding box** against a coastline layer (e.g., GSHW, World Vector Shoreline)
   - Adjust lat/lon ranges if needed; freeze after confirmation
   - Record the coastline layer source and date

2. **Select <=15 km sub-stretch per site** with rationale
   - Do NOT select solely because it looks visually clean
   - Document ALL coastal features (estuaries, river mouths, vegetation, structures)
   - Choose based on data availability and representativeness

3. **Provide feature documentation** for each selected sub-stretch
   - List estuaries, river mouths, vegetation, structures, shore types
   - This is not optional - it affects transect generation, structure masking, and error budget

4. **Provide editable structure mask table** per site
   - Mark transects affected by port construction, groynes, nourishment, reclamation
   - User must be able to manually correct it

5. **Create study areas in the database** for S1-S4
   - Use existing DB schema (study_areas table)
   - Include boundary GeoJSON (from sub-stretch selection)
   - Include environment_type per valid types: 'Sandy coastline', 'Urban or engineered coastline', 'River-mouth coastline'

6. **Record coastline layer source** used for bounding box verification
   - Cite source (e.g., GSHW, World Vector Shoreline, official national dataset)
   - Record date of layer consulted

### Without These Actions, Phase 1 Cannot Proceed

Per Phase 1 completion criteria:
- ✅ Four sites have documented geographic boundaries (NOT YET - pending verification)
- ✅ Reference-data availability explicitly classified (NOT YET - all UNCONFIRMED)
- ✅ Satellite acquisition availability verified (PARTIAL - only 3 Chennai sites in DB)
- ✅ Sensor metadata and band mappings checked (PARTIAL - DB has some)
- ✅ Tide and wave data availability documented (NOT YET - no FES2022/CDS access)
- ✅ Pilot pipeline runs reproducibly (NOT YET - no site selected)
- ✅ No fabricated reference data (✅ - correctly reported as unconfirmed)
- ✅ All outputs and limitations documented (IN PROGRESS - these audit documents)

**Next**: User must verify bounding boxes, select sub-stretches, document features, and create study areas in DB. Then reference data tier must be assigned. Only then can Phase 1 satellite acquisition begin.