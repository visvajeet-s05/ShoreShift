# Satellite Catalogue Feasibility and Results

**Checked:** 2026-12-08. **Scene search status: NOT RUN.** No scene records, dates, cloud percentages or product IDs are asserted in this report.

## Site footprint gate

The four configured rectangles are syntactically ordered and within WGS84 longitude/latitude limits. This is only numeric validation; it does not establish that each rectangle covers the intended coast, includes/omits the desired features, or is a valid <=15 km study AOI. No coastline vector was present in the workspace and no authoritative GIS overlay or researcher verification was available in this pass. Each rectangle therefore remains **geographically UNVERIFIED** and is not sufficient to query a study inventory.

| Site | Configured bounds (lon min/max; lat min/max) | Numeric check | Coastline/site check | Specific unresolved issue |
|---|---|---|---|---|
| S1 | 80.25/80.45; 13.05/13.35 | Ordered, geographic ranges plausible | UNVERIFIED | Broad Chennai–Ennore–Kattupalli extent; no chosen <=15 km stretch or documented structure masks. |
| S2 | 79.75/80.00; 10.75/11.40 | Ordered, geographic ranges plausible | UNVERIFIED | Broad delta box; no selected inlet/coast stretch or evidence of exact coastline coverage. |
| S3 | 77.85/78.20; 8.25/8.55 | Ordered, geographic ranges plausible | UNVERIFIED | Uvari–Tiruchendur label and Koodankulam mask not geospatially confirmed; no sub-stretch. |
| S4 | 78.15/78.85; 8.75/9.30 | Ordered, geographic ranges plausible | UNVERIFIED | Very broad mixed/reef Gulf extent; no shoreline proxy/masks or sub-stretch. |

No candidate rectangle can be called invalid solely from available evidence; equally, none has passed geographic verification. **No query** was issued against these rectangles.

## Catalogue access feasibility

- Landsat 5/7/8/9 discovery: USGS describes STAC metadata for Landsat cloud holdings. No local STAC client was installed and no AOI query was run.
- Sentinel-2 discovery: Copernicus Data Space documents STAC collection `sentinel-2-l2a`. No AOI query was run.
- Python 3.14.6 is available by full path, but `pystac-client`, `geopandas`, and `earthengine-api` are absent. No Earth Engine credentials were verified.
- Official discovery API documentation establishes a query route, not scene counts for these sites. Authentication, catalogue access, AOI verification, full coverage and cloud attribute semantics must be checked during a future actual query.
- No large imagery was downloaded.

## Inventory deliverables

`data/catalogue/S1_satellite_inventory.csv` through `S4_satellite_inventory.csv` each have five sensor rows. These are explicitly **blocked feasibility inventories**, one per configured sensor/site, not search results. `acquisition_date`, scene ID, cloud cover, product ID, spatial coverage, processing level are blank because they were not queried. `query_status=NOT_RUN_UNVERIFIED_AOI` records the actual state. Do not use the files as evidence of data absence or availability.

Once a researcher verifies a named coastline source, corrects/approves bounds, selects a <=15 km AOI and confirms discovery access, query Landsat 5/7/8/9 and Sentinel-2 independently. Preserve exact STAC collection/product IDs, item ID, acquisition datetime, processing level, cloud metadata field/value, geometry coverage intersection, query timestamp, API endpoint and access status. Catalogue search is metadata-only; do not download until a pilot's feasibility and product requirements are reviewed.

## Official discovery references

- [USGS Landsat STAC](https://www.usgs.gov/landsat-missions/spatiotemporal-asset-catalog-stac) documents STAC metadata availability for Landsat data.
- [Copernicus Data Space STAC documentation](https://documentation.dataspace.copernicus.eu/APIs/STAC.html) documents the current STAC catalogue and Sentinel-2 L2A collection.
- [Copernicus catalogue APIs](https://dataspace.copernicus.eu/analyse/apis/catalogue-apis) documents the available catalogue interfaces.

## Verdict

Site-wise scene inventories with genuine records remain **BLOCKED** on AOI verification. The four CSVs record the block without fabricating scene results. The next independent technical action is to run an authoritative coastline overlay and resolve candidate AOIs; reference-tier assignment is not a precondition to catalog feasibility once boundaries are verified.
