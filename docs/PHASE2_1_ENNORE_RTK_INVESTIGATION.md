# Phase 2.1 Ennore RTK Investigation

**Classification:** Documented independent field-survey lead; raw data not acquired; reference qualification **UNCONFIRMED**.

## What the NCCR report establishes

The [NCCR Ennore coastal study](https://www.nccr.gov.in/sites/default/files/slmennore.pdf) describes field phases in November/December 2004, April/May 2005, December 2005 and August 2006. Its methods table describes Leica SR530 RTK GPS and Leica TPS 1100 total-station beach profiles, 20 km of coastline at 500 m transects, and shoreline mapping along a 20 km reach using ArcPad GS5+ with Leica GPS. The report discusses Ennore–Pulicat profiles, including track identifiers Tn2–Tn25, and shoreline positions based on berm crest measured by RTK GPS for 1999–2006. Some profiles were reduced to chart datum.

The report also documents a rapidly altered setting: Ennore port and its north/south breakwaters, beach fill/nourishment, navigation channel, creek and shoal changes, and erosion/accretion. The reported survey can therefore support site-specific comparisons only after exact survey line, proxy, date, and overlapping engineered change history are mapped.

## What remains unverified

The accessible report does not provide a downloadable original point/profile/shoreline file with an unambiguous CRS, horizontal datum, full vertical datum/control description, or a stated horizontal accuracy/confidence. The PDF includes coordinate-looking numeric tables whose labels/values are insufficient to reconstruct coordinates safely. No table values were transformed or used to create a boundary. A reported instrument model or map scale is not an accuracy estimate.

No raw RTK observations, field logs, control/check-point residuals, timestamped waterline, or native GIS layer was downloaded in this pass. Therefore no error metric, positional-uncertainty claim, independent validation tier, or exact S1 AOI overlap is supportable yet.

## Custodian request checklist

Request from NCCR and, if directed, ICMAM-PD/coastal project custodians:

- Native GNSS/total-station observations and exported profile/shoreline GIS/CAD files, plus checksums and data-use terms.
- Survey-date/time per profile and shoreline pass; feature actually surveyed (berm crest, instantaneous waterline, profile break, or another proxy).
- Horizontal CRS, datum, projection/zone, geoid/vertical datum, local benchmark/control and transformation history.
- RTK mode/base station/correction method, instrument configuration, field procedures, checkpoint residuals, and stated horizontal/vertical accuracy with confidence definition.
- Profile IDs and endpoints, survey coverage map, processing/reduction steps (including chart-datum reduction), QA flags, and any rejected observations.
- Tide, wave/runup and weather conditions and any nourishment/structure construction chronology affecting each line.
- Permission to use the data and confirmation whether any shoreline vectors were derived from satellite imagery.

On receipt, preserve originals read-only, checksum, parse CRS from custodian metadata, compare independently supplied control/checkpoints, overlay on detailed coastline, and document any proxy mismatch. Keep the reference status UNCONFIRMED until this review passes. Do not digitize the report map to stand in for missing raw data.
