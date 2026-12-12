# Phase 2.1 Pilot Site and AOI Selection

**Status:** S1 selected as the leading pilot *site candidate*. Exact pilot AOI remains pending and no AOI GeoJSON was created.

## Decision

Advance S1 (Chennai–Ennore–Kattupalli) to focused field-data and detailed-map acquisition. The public NCCR Ennore report provides the strongest site-specific independent field-survey lead located in this pass: RTK GPS beach profiles and berm-crest shoreline positions across the Ennore–Pulicat coast. This is a lead, not a received/qualified reference dataset. The coast also contains substantial port and nourishment changes, making it a useful but deliberately structure-confounded test site.

Do not enter S1 as “pilot AOI selected” yet. Its configured rectangle contains 40.72 km of generalized coastline, exceeding the configured 15 km cap. Neither the rough site-center coordinates nor this broad rectangle identifies exact transect endpoints.

## Candidate comparison

| Site | Evidence affecting selection | Main limitation | Decision |
|---|---|---|---|
| S1 Ennore–Pulicat | NCCR RTK profiles, berm-crest shoreline history, direct coastal-engineering relevance | Raw coordinates, CRS/datum, accuracy, exact overlap and permitted access not verified; strong port/breakwater/nourishment confounding | **Preferred site candidate; exact AOI pending** |
| S2 Cauvery delta | NCSCM documents RTK-assisted delta elevation fieldwork in 2019; generalized map confirms coast and Cauvery river | Elevation observations do not establish a surveyed waterline/shoreline reference; exact field points and metadata unavailable | Alternate if an independent shoreline proxy is recovered |
| S3 Uvari–Tiruchendur | Published beach-profile study and 2021 bathymetry report are leads | No raw independent waterline observations with accuracy/access verified; coastal structures and offshore features need local screening | Reserve candidate |
| S4 Gulf of Mannar | Mixed shore/reef setting has scientific interest | A suitable shoreline proxy and mainland field reference are unclear; generalized layer does not resolve reef or rocky shoreline detail | Not selected for first pilot |

## S1 feature and exclusion register

The NCCR report describes port/breakwater works, beach nourishment/fill, creek/estuary setting, channel and shoal changes, and beach-profile/berm observations. These features must be located on a detailed current base layer before spatial exclusion buffers can be drawn. At present, no georeferenced feature mask, transect alignment, or endpoint is available. Do not invent a structure buffer or treat the broad 15 km parameter as a coordinate definition.

Required delineation: obtain field-file coverage and metadata from the NCCR custodian; identify a continuous sandy coast with a clear observed proxy and known survey overlap; map port/breakwater/groyne/seawall, nourishment, creek-mouth and channel effects; choose the exact continuous segment and exclusion mask with the researcher; validate polygon CRS/topology/coast coverage; only then create the GeoJSON and rerun five-sensor catalogue inventories.

The NCCR study documents approximately 20 km of RTK/total-station profiling at 500 m transects and a berm-crest shoreline time series. Its report does not supply a downloadable raw georeferenced shoreline/profile dataset with sufficiently clear CRS/datum and stated horizontal accuracy in the version reviewed. Reported table headings and numbers are not adequate grounds for coordinate reconstruction.

Sources: [NCCR Ennore coastal study report](https://www.nccr.gov.in/sites/default/files/slmennore.pdf); [NCSCM Research Activities 2011–2020](https://ncscm.res.in/wp-content/uploads/2023/03/Research-Activities_2011-2020.pdf#page=247).
