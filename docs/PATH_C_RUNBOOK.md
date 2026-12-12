# ShoreShift Path C — runbook

Reproducible execution of the inter-sensor consistency study. Commands are the
exact ones used on the producing machine (Windows, Python 3.14 via the `py`
launcher; plain `python`/`python3` are unusable Store stubs on that host).

All steps read and write inside the repository. Nothing is downloaded to a
global cache directory, and no step fabricates data: every scene identifier,
asset URL, pixel value and coordinate in an output file comes from the source
named in that file.

## 0. Environment

```powershell
py -m pip install -r pipeline\requirements.txt
py pipeline\verify_environment.py          # writes data/logs/environment_report.json
py -m pytest pipeline\tests -q             # offline unit tests, no network
```

`verify_environment.py` records the interpreter, installed package versions,
R availability, database integrity and endpoint reachability. R is not required
by any step below; the R engine is a separate, optional reporting surface.

### Pixel cache

Every windowed COG read is cached as a `.npy` array plus a `.json` sidecar under
`data/cache/reflective_arrays/`, keyed by the signed asset URL, grid geometry,
resampling and dtype. The sidecar names the source asset, so a cache entry is
always traceable to the pixels it came from. The cache only avoids re-reading
the same window — it never substitutes values — and it can be deleted at any
time or bypassed with `SHORESHIFT_CACHE=0`.

The reads set `CPL_VSIL_CURL_USE_HEAD=NO` deliberately: `/vsicurl/` normally
probes a remote file's size with an HTTP `HEAD`, and at least one of the object
stores used here stalls on `HEAD` while answering range `GET`s normally. With
`HEAD` enabled the read hangs until the GDAL timeout and then fails.

## 1. AOI corridor and transect baseline (real imagery)

```powershell
py pipeline\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31
```

Per configured site box this selects the Sentinel-2 L2A scene that covers the
largest share of the box (with a cloud-cover preference), computes MNDWI,
thresholds with Otsu, cleans the mask, vectorises the water body and keeps
land/water boundary edges that are not on the scene edge and not on
cloud-masked pixels. Fragments separated by less than eight pixels are chained
(they are one coast broken by islets and river mouths); larger breaks are
preserved. Only the shoreline of the largest water body is kept, so salt pans,
ponds and small lagoons cannot become the axis.

The stretch of that waterline used for the corridor is chosen in two steps.
First the pass is anchored at the waterline point nearest the site's Natural
Earth 1:10M coastline stretch, falling back to the box centre only when no
reference exists. This matters where the configured box centre is inland and a
lagoon or backwater lies nearer the centre than the sea — at S4 the box centre
sits ~15 km inland and the centre rule produced a lagoon shoreline. Second, the
line is trimmed to at most `roi_km` (15 km) about that anchor. The axis itself
is always the measured satellite waterline; the 1:10M line only decides *which*
water edge is the open coast, and the achieved distance between baseline and
reference is recorded (`baseline_distance_to_ne_km`).

A coarse pass (80 m, COG overviews) locates the waterline over the whole box,
the trimmed stretch is buffered by `--corridor-m` (3 km), and a fine pass (20 m)
re-extracts the line inside that corridor. Where a 1:10M reference exists it is
also given to the coarse pass, so the component nearest the open-coast reference
is chained and followed rather than whichever fragment happens to be largest or
nearest the box centre. Without that guard a sea edge broken by whitecaps can
lose to a lagoon (observed at S1: a 2 km creek edge, alignment 55 deg, that then
produced 0/118 transect crossings). The coarse result is the honest
fallback if the fine read has too few valid pixels, or if the fine line covers
less than half of the located coarse stretch (ends less than half as far apart),
or if it turns more than 55 degrees off the coast direction while the coarse
line does not. The second rule catches a cove, inlet or pond edge that a 20 m
read can lock onto (observed at S3: a 6.8 km hook around an inlet where the
coarse pass had 15 km of open beach; and at S1: an 82 deg fine line against a
45 deg coarse line). The metrics table then records `stage = coarse` and the log
keeps the rejected fine length and span. Every site
also records `baseline_alignment_deg`, the angle between the chosen baseline and
the 1:10M coast direction, so a baseline that sits far off the reference is
visible rather than implied. Sites
whose trimmed waterline is shorter than 5 km are marked `SHORT_WATERLINE` in the
metrics table and are not used further.

The AOI grid resolution (default 20 m) only affects where the corridor axis is
drawn; per-scene shoreline extraction in step 3 uses its own grid (default
10 m).

Outputs:

| file | content |
| --- | --- |
| `data/processed/path_c_imagery_aoi.geojson` | `aoi` polygon (1 km buffer, clipped to the configured box), `transect_baseline` and `reference_waterline` lines |
| `data/processed/path_c_aoi_metrics.csv` | reference scene, threshold, cloud fraction, waterline length, AOI extent, polygon counts |
| `data/processed/aoi_preview_<site>.png` | index image + water mask + derived waterline |
| `data/logs/aoi_from_imagery_<stamp>.json` | endpoints, thresholds, component lengths |

Sites whose longest clean waterline is shorter than 5 km are marked
`SHORT_WATERLINE` in the metrics table and are not used further.

`pipeline\10_verify_sites.py` remains as supporting evidence only (Natural
Earth 1:10M coastline, OSM structures, rivers, reefs). Its 1:10M vertices are
kilometres apart, which is why the corridor axis is taken from imagery instead.

## 2. Scene inventory

```powershell
py pipeline\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31
```

Queries Earth Search (`sentinel-2-l2a`) and Planetary Computer
(`landsat-c2-l2`) for each AOI bbox, follows STAC `next` links, and writes:

| file | content |
| --- | --- |
| `data/processed/path_c_scene_inventory.csv` | one row per scene: sensor, id, datetime, cloud, collection, endpoint, eligibility |
| `data/processed/path_c_scene_summary.csv` | per site × sensor counts, first/last date, median cloud |
| `data/processed/path_c_temporal_pairs.csv` | Landsat/Sentinel-2 pairs within `--pair-days` (default 3) |
| `data/manifests/scene_manifest_<site>.json` | full asset hrefs for every scene |

Landsat assets are signed per request through
`https://planetarycomputer.microsoft.com/api/sas/v1/sign` before reading.
Most Earth Search items already carry pre-signed HTTPS hrefs; the minority that
still advertise a raw `s3://sentinel-s2-l2a/...` object are rewritten to the
public HTTPS bucket (`https://sentinel-s2-l2a.s3.amazonaws.com/...`) rather than
failing with `Protocol "s3" not supported`.

## 3. Pilot shoreline extraction

```powershell
py pipeline\30_pilot_extract.py --site S3 --max-scenes 8 --index MNDWI
```

Reads the required bands as COGs through `/vsicurl/` (a bare HTTPS URL fails),
reprojects onto a metric UTM grid, converts to surface reflectance (Sentinel-2
baseline-04.00 offset applied for acquisitions on/after 2022-01-25; Landsat
`DN*0.0000275-0.2`), masks clouds/shadows from `scl`/`qa_pixel`, drops
implausible reflectance and degenerate index pixels, thresholds with Otsu, and
samples sub-pixel shoreline positions along transects normal to the baseline.
At a surf beach Sentinel-2 SCL often masks the white water at the waterline, so
the profile is valid land, a masked band, then valid water and no adjacent
valid pair straddles the threshold. When that band is at most 30 m wide the
crossing is interpolated between the last valid land and first valid water
sample and its width is written to `gap_m`; wider gaps remain `NO_CROSSING`.
This keeps the S2 record usable without inventing a shoreline under a cloud
bank, and the gap width stays visible in every positions table.

Outputs under `data/processed/pilot/<site>/`:

| file | content |
| --- | --- |
| `water_mask_<scene>.tif` | cloud-masked water mask on the AOI grid |
| `positions_<scene>.csv` | per transect: position (m from baseline), quality flag, crossing count, gradient, valid fraction, masked-gap width bridged |
| `transects.geojson` | transect lines with seaward normal vectors |
| `shoreline_positions_all.csv` | all scenes stacked, with sensor/date/scene/threshold provenance |
| `preview_<scene>.png` | index image, mask and detected waterline |

## 4. Cross-sensor comparison

```powershell
py pipeline\40_cross_sensor.py --site S3 --max-pairs 8
```

Extracts the same transects from both sensors of each temporal pair and writes
per-pair disagreement statistics plus per-transect differences to
`data/results/cross_sensor_metrics_<site>.csv` and
`data/results/cross_sensor_transects_<site>.csv`.

Agreement between sensors is a *consistency* measurement. It is not ground
truth and cannot be converted into positional accuracy.

## 5. Sensitivity, change and reliability

```powershell
py pipeline\45_method_sensitivity.py --site S3
py pipeline\50_change_analysis.py     --site S3
py pipeline\70_reliability_screening.py --site S3
py pipeline\60_figures.py             --sites S3
```

* `45` re-extracts with NDWI, MNDWI and AWEI and reports how far the shoreline
  position moves between indices on the same scene.
* `50` fits per-transect linear rates, and classifies each transect as
  detectable erosion/accretion, no detectable change, or inconclusive using the
  cross-sensor disagreement as a floor.
* `70` screens comparisons using only pre-outcome indicators (quality flags,
  spectral gradient, unmasked fraction, date separation). Thresholds are
  calibrated on the earlier half of the pairs and evaluated on the later half.
* `60` renders figures from the produced tables only.

## 6. Validation

```powershell
py pipeline\80_validate_outputs.py
py pipeline\85_site_report.py
py pipeline\90_ingest_study_areas.py
py pipeline\95_output_manifest.py
```

Checks internal consistency: AOI presence, 5 km waterline rule, unique scene
ids, ISO dates, cloud ranges, position bounds, threshold plausibility, scene
provenance against the inventory, valid decision labels, and that no demo or
synthetic token appears in any scientific table. It does not certify accuracy.

`85_site_report.py` writes `docs/PATH_C_SITE_VERIFICATION.md` from the produced
tables, so the verification document cannot drift from the data: missing tables
produce an explicit "missing" statement rather than a hand-typed number.

`90_ingest_study_areas.py` registers the four verified AOIs in
`data/shoreshift.sqlite` (`study_areas`) with `suitability_confirmed = 0` and
notes that the reference tiers remain unconfirmed. It is idempotent.

`95_output_manifest.py` writes `docs/PATH_C_OUTPUTS.md`, a table of the five
required deliverables with size, UTC modification time and SHA-256 prefix read
from disk. A missing artefact is printed as MISSING, not described.

## 7. One-shot run

```powershell
py pipeline\run_all.py --site S3 --start 2020-01-01 --end 2025-12-31
```

Each step runs as a separate process; stdout, stderr and exit codes are logged
to `data/logs/run_all_<site>_<stamp>.log`, which is the execution record for the
whole study.

## Known limitations (unchanged by these runs)

* No independent reference shoreline, DGPS survey or lidar exists in this
  project, so absolute accuracy, bias and geographic transfer cannot be
  validated. All reference tiers remain `UNCONFIRMED`.
* Tide (FES2022) and wave (ERA5) forcing are not available; positions are
  therefore not tidally corrected and the inter-sensor comparison includes
  whatever water-level difference exists between acquisition times.
* Sentinel-2 (10-20 m) and Landsat (30 m) have different point-spread functions
  and geolocation budgets; disagreement between them is expected even for a
  perfectly static shoreline.
* Four sites is a small sample. Any site-to-site comparison is exploratory.
