# Phase 2.1 Geographic Verification

**Checked:** 2026-12-08 (Asia/Kolkata)  
**Result:** Candidate boxes are coastal at generalized-map scale; none is an approved AOI.

## Method

The configured S1–S4 longitude/latitude rectangles were checked in R with `sf` and `s2` against Natural Earth 1:10m coastline, river-centerline, and reef layers. Natural Earth is a generalized global screening dataset. The source coastline ZIP is preserved as `data/gis/ne_10m_coastline.zip` (SHA-256 `BFA04CDBCBEF07EF90DFCA1DABB48062ECA29900A113DF0F389303E255484017`); river and reef ZIPs are also preserved under `data/gis/`. The workflow is `r-engine/verify_site_boxes.R`.

The check transforms source features to WGS84 longitude/latitude, clips the coast to each configured rectangle, uses geodesic length, and reports intersecting generalized river/reef features. The rectangles are a screening footprint only. No exact shoreline endpoints or final <=15 km polygon were inferred from this layer.

## Results

| Site | Configured WGS84 bbox (west, south, east, north) | Coast intersects | Generalized coast length in box | Rivers | Reefs |
|---|---|---:|---:|---:|---:|
| S1 Chennai–Ennore–Kattupalli | 80.25, 13.05, 80.45, 13.35 | Yes | 40.72 km | 0 | 0 |
| S2 Cauvery delta / Pazhayar–Poompuhar–Nagapattinam | 79.75, 10.75, 80.00, 11.40 | Yes | 87.14 km | 1 (named Cauvery) | 0 |
| S3 Uvari–Tiruchendur | 77.85, 8.25, 78.20, 8.55 | Yes | 49.15 km | 0 | 0 |
| S4 Gulf of Mannar / Thoothukudi–Keelakarai | 78.15, 8.75, 78.85, 9.30 | Yes | 114.76 km | 0 | 0 |

Reproducible measurements: `data/gis/site_bbox_overlay_metrics.csv`. Visual screen: `data/gis/site_bbox_coastline_overlay.png`.

![Configured candidate boxes and Natural Earth coastline](/D:/Projects/Shoreshift/data/gis/site_bbox_coastline_overlay.png)

## Interpretation and limits

All rectangles pass the basic “generalized coastline crosses the box” check. Every box covers more coastline than the configured 15 km maximum, so none can directly serve as the pilot geometry. Natural Earth’s generalized river/reef inventory is not detailed enough to assert local absence of estuaries, reefs, ports, groynes or seawalls. A failed OpenStreetMap Overpass query yielded no local structure inventory, so OSM has not independently verified these features either.

S1 is the leading *site candidate* because NCCR documents RTK beach profiles and berm-crest positions in the Ennore–Pulicat region. This overlay alone does not establish the survey’s exact overlap with S1, nor justify an exact pilot sub-stretch. S2 has a potentially relevant NCSCM RTK elevation survey, but the source describes elevation/coastal features, not a waterline record. Raw point files, exact coverage, datum, accuracy, shoreline proxy, and researcher selection remain required.

No S1–S4 boundary or study-area database row was created. Site/reference statuses remain **UNCONFIRMED**. Next: obtain detailed authoritative shoreline/base maps and candidate field files, agree on a <=15 km coastal segment and exclusions with the researcher, then build and validate its GeoJSON and repeat catalogue searches against that exact footprint.

Source description: [Natural Earth 1:10m physical vectors](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) and [Natural Earth data scale overview](https://www.naturalearthdata.com/about/10m-50m-110m-data/).
