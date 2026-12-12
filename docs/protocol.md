ShoreShift Protocol
==================
[frozen before experiments; any change logged with reason]

> **Status clarification (2026-12-08 amendment):** This header records the historical protocol freeze, not evidence that all assumptions below have been verified. See the append-only Phase 1.1 amendment at the end. Candidate site boxes, reference tiers, forcing availability and method support remain subject to verification. H1–H4 remain hypotheses, not results.

[PROJECT] ShoreShift: "Calibrated Uncertainty, Detectability and Abstention for
Satellite-Derived Shoreline Change, Validated at Held-Out Sites along the Tamil
Nadu Coast"

[POSITIONING] Method-agnostic reliability layer on top of existing shoreline
extraction methods. NOT a new shoreline detector.

[CLAIMS - HYPOTHESES]
H1: Environment-conditioned conformal uncertainty achieves better interval coverage
    than a single fixed error value.
H2: Calibration transfers to held-out sites with coverage close to nominal, or the
    framework detects when it does not.
H3: Propagating calibrated uncertainty into change classification reduces false
    erosion/accretion calls versus ignoring uncertainty.
H4: Abstention improves the accuracy of the answered subset (risk-coverage curve).

[STUDY SITES - FOUR TAMIL NADU COASTS]
S1: Chennai-Ennore-Kattupalli (harbour/structure-influenced)
    lat: 13.05-13.35, lon: 80.25-80.45
    Features: ports, breakwaters, groynes
    Action: mask structure-affected transects; record which transects masked and why.
    Reference data tier: UNCONFIRMED (not auto-classified as Tier 3; verification required)
    Sub-stretch selected: NOT YET SELECTED (<=15 km with rationale required)

S2: Cauvery delta/estuarine (Pazhayar-Poompuhar-Nagapattinam)
    lat: 10.75-11.40, lon: 79.75-80.00
    Features: river mouths, tidal inlets
    Reference data tier: UNCONFIRMED (not auto-classified as Tier 3; verification required)
    Sub-stretch selected: NOT YET SELECTED (<=15 km with rationale required)

S3: Uvari-Tiruchendur (open sandy, southern coast)
    lat: 8.25-8.55, lon: 77.85-78.20
    Features: open sandy beach; note Koodankulam structures; mask affected transects
    Reference data tier: UNCONFIRMED (not auto-classified as Tier 3; verification required)
    Sub-stretch selected: NOT YET SELECTED (<=15 km with rationale required)

S4: Gulf of Mannar (mixed/low-energy, Thoothukudi-Keelakarai)
    lat: 8.75-9.30, lon: 78.15-78.85
    Features: reefs, low waves, some muddy/rocky shore
    Reference data tier: UNCONFIRMED (not auto-classified as Tier 3; verification required)
    Sub-stretch selected: NOT YET SELECTED (<=15 km with rationale required)

[TIDAL AND WATER-LEVEL REFERENCE]
- Shoreline definition: Instantaneous waterline at mean sea level.
- Tide model: FES2022 via pyfes (NOT currently accessible; AVISO credentials unavailable).
  Decision: proceed WITHOUT tide correction; explicitly document as limitation.
  Future work: apply when FES2022/AVISO credentials obtained.
- Tide correction NOT applied to any data; results reported without tide adjustment.
- Residual proxy-datum bias: cannot be quantified without tide correction;
  stated as "unknown due to unavailable tide model" in all outputs.
- Do NOT claim the result is a fixed-elevation shoreline unless the correction
  is validated at each site with FES2022 (currently unavailable).
- Beach slope: sensitivity range assumed [0.01, 0.1] (tan theta, i.e. 0.57 to 5.7°).
  Run sensitivity test over this range; report how much results change.
  This sensitivity test runs WITHOUT tide correction applied.
- Wave setup/runup: ERA5 wave parameters (Hs, Tp, direction) NOT currently accessible
  (Copernicus CDS key unavailable).
  Decision: proceed WITHOUT wave covariates; explicitly document as limitation.
  Future work: apply when ERA5 CDS key obtained.
- Wave proxy covariates omitted from conformal prediction model; reported as
  "wave data unavailable, covariates excluded" in all model descriptions.
- Implications for uncertainty: all reported uncertainties lack tide and wave
  components; sensitivity analyses (Phase 13 E6) test impact of adding these
  terms if data becomes available later.

[REFERENCE DATA TIERS - DO NOT INVENT]
Tier 1: Surveyed shorelines (DGPS/RTK/UAV/lidar/handheld GNSS waterline walks)
    with dates and stated positional error. Use as primary reference.
Tier 2: NCCR national shoreline atlas (1:25000, IRS-based, 1990-2018).
    Treat as coarse published reference; add cartographic error estimate ~12.5 m
    to error budget; state this as assumption.
Tier 3: No absolute reference.
    Then use only cross-sensor residuals (near-simultaneous Landsat vs Sentinel-2,
    same-day or +/-1 day); tell user claims reduced to "inter-sensor consistency"
    with revised title/abstract.
NEVER use manually digitised Sentinel-2/Landsat from same imagery as independent
reference (circular). Google Earth historical/commercial imagery may serve as
pseudo-reference with its own georegistration error added to budget.

[SENSORS AND DATA ACQUISITION]
Sensors (all Collection 2 surface reflectance, or equivalent):
  - Landsat 5 (LT05), Landsat 7 (LE07), Landsat 8 (LC08), Landsat 9 (LC09)
  - Sentinel-2 (SR product)
Per-image metadata recorded: satellite, acquisition time (UTC), cloud cover,
scene ID, processing level.
Known issues handled:
  - Landsat 7 SLC-off gaps; QA_PIXEL used for cloud/shadow masking
  - Sensor-to-sensor differences documented; not corrected beyond quality flags
  - Sentinel-2 processing baseline changes; use latest baseline
  - Landsat 5 older sensor; included only if reference data exist for those years
CoastSat toolkit v3+ used for image retrieval, cloud masking, sub-pixel extraction,
transect intersection, and tide correction. NO custom extractor; reuse.

[DATE WINDOW]
Default: Full available record for each sensor per site.
Landsat 5/7 added only if reference data exist for those years.
Log image counts per sensor per site.
Maximum time gap between satellite overpass and reference shoreline: 30 days
(default); test sensitivity to 14, 30, 60 days.

[QUALITY SCREENING (Phase 2)]
Per-image flags: cloud, cloud shadow, haze, sun glint, missing pixels, and cloud
cover specifically over coastal transect buffer (not just whole scene).
Flags kept as covariates for uncertainty model; do NOT silently discard images.
Log how many images rejected and why (per reason).
Thresholds: whole-scene cloud >20%; coastal buffer cloud fraction >30% triggers
rejection flag (kept as covariate, not removed silently).

[COASTAL ENVIRONMENT DESCRIPTORS (Phase 3)]
Per transect covariates (documented sources only; record source and date of every layer):
  - Shore type: sandy, muddy, rocky, mixed (documented source; mark estimated)
  - Exposure/orientation: cardinal direction of transect shore-normal
  - Nearby river mouth or tidal inlet: within 3 km flag + type
  - Distance to engineered structure (port, groyne, seawall): km; mask if within 2 km
  - Beach slope proxy: documented or sensitivity range [0.01, 0.1]
  - Vegetation/mangrove adjacency: binary or continuous; documented source
Structure mask: transects or time periods affected by port construction,
groynes, nourishment, or reclamation flagged so natural and engineered change
not mixed. Editable table provided for user manual correction.

[TRANSECTS (Phase 4)]
- Shore-normal transects at fixed spacing (100 m) from stable baseline.
- Handle curved coasts, spits, and river mouths explicitly (flag transects with
  geometry problems).
- <=150 transects per site; spacing 100 m; total length ~15 km alongshore.
- ROI: <=15 km alongshore per site.
- Transect table: each row = one transect; columns: transect_id, latitude,
  longitude at baseline, orientation (degrees), shore_type, structure_mask_flag,
  river_inlet_flag.

[WATERLINE EXTRACTION (Phase 5)]
Measurement sources (identical inputs for every method; differences due to method
not preprocessing):
  1. CoastSat (primary) - sub-pixel waterline extraction
  2. NDWI threshold + Otsu segmentation (baseline pixel-level method)
- U-Net: optional only if labeled training data and time exist; NOT default.
Per-image waterline intersected with each transect to get cross-shore position
per image per transect.
Raw per-image waterline vectors saved.
Per-transect position table saved (image_id, date, satellite, waterline position
cross-shore, quality flags).

[SHORELINE PROXY AND DATUM (Phase 6)]
- Definition written: instantaneous waterline at mean sea level, tide-corrected.
- Tide correction: FES2022 via CoastSat; applied at each image acquisition time.
- Wave setup/runup: proxy via ERA5 only; state limitations.
- Residual proxy-datum bias: quantified where reference data exist; separate
  error component.
- Do NOT claim fixed-elevation shoreline unless correction validated.

[REFERENCE VALIDATION AND RESIDUALS (Phase 7)]
- Match each satellite waterline to nearest-in-time reference shoreline.
- Maximum allowed time gap: 30 days (default); test sensitivity to 14, 30, 60 days.
- Signed residual = satellite position minus reference position per transect per image.
- Error terms added:
  * Georegistration: test co-registration (e.g., AROSICS-style); report improvement
  * Pixel resolution: per-sensor (Landsat 30 m, Sentinel-2 10-20 m)
  * Reference stated error: from Tier 1 metadata or Tier 2 cartographic error estimate
- Report MAE, RMSE, bias per site, per method, per sensor, per environment class.

[CONDITIONED CONFORMAL UNCERTAINTY (Phase 8 - HEADLINE)]
Target: absolute residual, or signed residual for asymmetric intervals.

Step 1: Model expected |residual| magnitude using covariates:
  Environment class, sensor, quality flags, water level, wave proxy (ERA5 Hs,
  Tp, direction), distance to structure, season.
  Model: sklearn HistGradientBoostingRegressor.
  Baselines: (a) one fixed error value for all observations (~10 m or one-pixel),
  (b) per-site Gaussian interval from RMSE.

Step 2: Split conformal prediction with normalized nonconformity score.
  Intervals at nominal coverage: 80%, 90%, 95% (report all three).
  Also report 90% as primary for headline claims.

Step 3: Mondrian/group-conditional calibration by environment class.
  Coverage holds within groups, not just on average.

Step 4: Site-aware/weighted variant to handle distribution shift between sites.
  Compare against plain version.
  Report how results change.

Dependence structure: Blocked splits by site and by time blocks.
  Report how results change with blocking vs. random splits.

VERIFY conformal code on synthetic dataset with known coverage BEFORE using
on real data.

Metrics: PICP (empirical coverage), mean interval width, interval score,
calibration error, per-site coverage, per-environment coverage.

[TRANSECT CHANGE METRICS (Phase 9)]
- NSM (Net Shoreline Movement), EPR (End-Point Rate), LRR (Linear Regression Rate)
  per transect.
- LRR: inverse-variance weighted regression, weighting by inverse calibrated
  variance.
  Derive equivalent standard deviation from interval half-width; state the
  assumption explicitly.
- Monte Carlo/bootstrap cross-check to propagate observation uncertainty;
  report differences from weighted regression version.
- Fixed-error DSAS-style version as baseline.

[MINIMUM DETECTABLE CHANGE AND CLASSIFICATION (Phase 10)]
- MDC from combined endpoint uncertainty: sqrt(sigma1^2 + sigma2^2) * z_{1-alpha/2}
  where alpha = 1 - confidence_level (default 0.05 for 95%).
- LRR slope confidence interval from weighted regression.
- Four labels per transect (between two dates):
  1. Detectable erosion: lower bound of erosion CI < -MDC
  2. Detectable accretion: upper bound of accretion CI > +MDC
  3. No detectable change: CI contains 0 AND width < MDC
  4. Inconclusive: otherwise (CI wide or spans zero beyond MDC)
- Exact decision rules written in protocol.
- Report how label counts change when uncertainty is ignored (vs. fixed 10 m error).

[ABSTENTION (Phase 11)]
- Abstain when calibrated interval exceeds threshold relative to observed change:
  interval_width / |observed_change| > abstain_threshold.
- Abstain when observation is out-of-distribution relative to calibration covariates:
  covariate-space distance > quantile threshold from calibration data.
- Abstain when data are too sparse (few observations per transect).
- Thresholds chosen on calibration data ONLY, then frozen.
- Plot risk-coverage curve (y-axis: error of answered subset; x-axis: abstention rate).
- Report error of answered subset vs abstention rate.

[LEAVE-ONE-SITE-OUT VALIDATION (Phase 12)]
- For each site: calibrate using ALL OTHER sites; test on held-out site.
- NEVER tune anything using the held-out site.
- Report per-site: coverage, interval width, calibration error, false-change rate,
  abstention rate.
- Report pooled results (all 4 sites combined).
- Interpret honestly: with only 4 sites, generalization claims are limited.
- State limitation clearly in final report.

[EXPERIMENTS AND ABLATION (Phase 13)]
E1: Fixed single-method extraction vs. method selected per environment (supporting).
E2: Calibrated uncertainty vs. fixed generic error (HEADLINE - H1).
E3: Familiar vs. held-out sites (H2).
E4: Change classification with vs. without uncertainty (HEADLINE - H3).
E5: Abstention on vs. off (H4).
E6: Ablation - removing one component at a time:
    - Conformal calibration
    - Group (Mondrian) conditioning
    - Detectability
    - Abstention
    - Registration term

Metrics (all with block-bootstrap CIs over along-coast blocks):
  - PICP, mean interval width, interval score, calibration error
  - False erosion/accretion rate, missed-change rate, abstention rate
  - Area under risk-coverage curve
Sensitivity analyses: nominal coverage level, max time gap to reference,
  tide/slope assumptions, transect spacing, exclusion of structure-influenced
  transects.

[RELIABILITY MAPS AND DASHBOARD (Phase 14)]
- Maps of four reliability classes per site with transect-level uncertainty.
- Time-series plots with intervals per site.
- Simple interactive dashboard (Streamlit) secondary to research results;
  static maps and plots primary.

[PAPER ASSETS (Phase 15)]
- Figures and tables generated from saved results only (never retyped numbers).
- Methods section drafted from docs/protocol.md.
- Threats-to-validity list (see below).
- Literature gap table filled only from papers actually read.

[THREATS TO VALIDITY]
- Reference error (Tier 1/2/3 limitations; always stated)
- 30 m resolution limits (Landsat) / 10 m (Sentinel-2) pixelation
- Monsoon cloud cover gaps (quality screening impact)
- Few sites (n=4) limits generalisation claims explicitly
- Waterline vs. datum shoreline definition uncertainty
- Engineered structures mixing natural/engineered change
- Exchangeability violations (sites not truly exchangeable)

[LITERATURE GAP TABLE]
Fill only from papers actually read by user.
Columns: per-observation uncertainty, coverage guarantee,
held-out-site uncertainty test, detectability, abstention.

[VERIFIED STARTING LITERATURE]
- Vos et al. 2023 (Commun. Earth Environ.)
- Graffin & Ruggiero 2023
- O'Neill et al. 2025 (USGS OFR 2025-1054)
- Vitousek et al. 2023
- Konstantinou et al. 2023
- Castelle et al. 2021
- Mao et al. 2025
- Hung & Tsai 2026 (NatShore)

[CHANGE LOG]
- YYYY-MM-DD: Phase 0 initiated; repository structure created.
  Protocol.md drafted with site descriptions, reference tiers TBD,
  FES2022/AVISO pending, CDS key pending, sub-stretches to be chosen.
  User input needed: reference data tier per site, FES2022/AVISO files,
  CDS key for ERA5, confirmed sub-stretches per site.

[PHASE 1.1 AMENDMENT — 2026-12-08]

This amendment preserves the original protocol text/history. It does not silently change the planned scientific questions; it separates readiness by evidence dependency.

STATUS REGISTER
- Reference-data tier for S1, S2, S3 and S4: UNCONFIRMED. `TIER_1_PENDING` in config/sites.yaml is legacy config vocabulary, not an assignment. No site is auto-classified Tier 3.
- Existing database locations are candidate Chennai areas, not confirmation of protocol S1-S4. Database rows are not independent reference observations.
- Configured S1-S4 rectangles are numeric candidate bounds only; coastline coverage and <=15 km sub-stretches are unverified.
- FES2022/AVISO and ERA5/CDS are unavailable. No tide or wave correction is claimed. Outputs without these sources represent image-time waterline proxies with unknown datum bias and omitted wave terms.
- config/sensors.yaml lists Landsat 5/7, but the upload API accepts only Landsat 8/9 and Sentinel-2. CoastSat is not confirmed available and the configured method string has a leading space. Resolve pipeline support before treating all listed methods as operational.

DEPENDENCY LANES
1. Proceed without reference observations: repository/build checks, R environment preparation, schema/config compatibility repair, reference-custodian investigation, coastline-overlay and AOI feasibility, metadata-only satellite catalogue search after AOIs are verified.
2. Requires verified geographic boundaries: select an evidenced coastal sub-stretch, create S1-S4 study-area records, and issue catalogue queries. The current bounding boxes alone are not accepted as verified study boundaries.
3. Requires independent reference observations: shoreline validation, error calibration, held-out-site transfer, absolute accuracy claims, calibrated detectability and abstention. Satellite-to-satellite agreement is inter-sensor consistency only.
4. Requires environmental forcing data: tide/datum correction and wave setup/runup terms. Until verified sources with suitable coverage and datum are acquired, retain these as limitations and do not claim correction.

CHANGE RECORD
- 2026-12-08: Appended explicit UNCONFIRMED site tiers and dependency lanes; kept all original protocol text. Evidence: no received independent reference datasets, unverified site boxes, unavailable tide/wave data.
- 2026-12-08: Clarified “frozen” as historical status rather than implying all assumptions are verified. Current code supports a narrower sensor/method set than some protocol/config statements, and tide correction is not operationally verified.

This amendment corrects status; thresholds, hypotheses and site assumptions are not validated or silently tuned. Record any future method/threshold change with evidence and reason before evaluation.
