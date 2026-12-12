# Reference Data Discovery — evidence-led update

**Checked:** 2026-12-08. All S1–S4 statuses remain **UNCONFIRMED**. “Candidate located” below means an authoritative public page documents a potentially relevant product or survey; it does not mean a downloadable site-specific reference shoreline with verified date, CRS, independent provenance and positional accuracy is available.

## Candidate sources and present evidence

| Candidate/source | Geographic relevance | What is verified publicly | Access and metadata still needed | Classification now |
|---|---|---|---|---|
| NCCR National Assessment / shoreline products | India east coast, including Tamil Nadu maps | NCCR describes mainland shoreline products for 1990, 2000, 2006 and annual 2010–2018-era shorelines; reports seasonal field survey work at selected east-coast locations. Public map reports exist. | Request original vector shoreline(s), exact site coverage/date, proxy definition, source imagery, extraction method, CRS/datum, positional accuracy/uncertainty, QA, licensing and whether the vector is image-derived. A report/map scale is not an accuracy statement. | Satellite-derived comparison unless independent surveyed input/provenance is evidenced; exact site availability unverified. |
| NCCR Ennore–Pulicat study | Potential S1 lead | Public NCCR report documents RTK beach profiles between Ennore Creek and Pulicat confluence in Jan–Feb 2006. | Obtain raw coordinates/shoreline or profile data, survey dates by transect, control/datum, CRS, instrument, accuracy, site limits, ownership/permission, and determine whether profiles intersect chosen S1 pilot. | Potential independent field survey; not yet obtained or proven to coincide with the target shoreline/site. |
| NCCR shoreline management plans, Mahabalipuram–Pulicat | S1/Chennai north and Mahabalipuram corridor may overlap | NCCR reports a management-plan study at selected locations from Mahabalipuram to Pulicat. | Request site-level survey layers and metadata; confirm exact coverage, date, proxy and independence before considering validation. | Unverified candidate; could be a satellite-derived comparison. |
| NCSCM Shoreline Management / High Resolution Erosion–Accretion maps | National coverage claim, particular studies described by coast/state | NCSCM describes national shoreline products and an Andhra Pradesh high-resolution assessment. It lists source types including satellite, aerial photo, and very high-resolution imagery. | Confirm accessible downloadable vector geometry covers each Tamil Nadu AOI; acquire lineage, exact imagery dates, shoreline proxy, CRS, positional accuracy and reuse terms. A national web map or classification is not automatically a validation shoreline. | Satellite-derived comparison / unverified candidate. |
| ISRO-SAC/VE—DS Shoreline Change Atlas (2014 and 2021 Tamil Nadu/Puducherry Volume IV) | Tamil Nadu | Public PDF atlas volumes are listed and available for download; they are cartographic shoreline-change products. | Inspect site maps and underlying method/source years; establish whether vector data exist, georeferencing and positional accuracy. PDF/map scale alone cannot establish uncertainty. | Satellite-derived comparison, not independent validation as currently documented. |
| DGPS/RTK or handheld GNSS shoreline/waterline campaigns by universities/authorities | Any target site if a dated campaign exists | No site-specific, openly downloadable S1–S4 waterline survey with complete metadata was verified in this pass. NCCR Ennore–Pulicat RTK beach profiles are a concrete lead, not a received dataset. | Contact NCCR, NIOT, Tamil Nadu authorities, local universities and port/coastal project custodians. Request raw observations and metadata below. | Unverified independent-reference candidates. |
| UAV orthomosaics / lidar / aerial survey | Site-specific, potentially high spatial accuracy | No dated S1–S4 shoreline/orthomosaic dataset with independent ground control and stated accuracy was verified. NCSCM describes historical aerial data in national studies, not an acquired validation product for these sites. | Seek original orthomosaic/point cloud and shoreline extraction, GCP/RTK control, horizontal/vertical datum, acquisition date/time/tide, waterline proxy, checkpoints and accuracy report; licensing required. | Unverified candidate. |
| High-resolution commercial or public imagery | Potential coverage if exact acquisition exists | No qualifying reference image with confirmed date, independent positional control and accuracy was verified for S1–S4. | A high-resolution image alone is not a ground-truth shoreline. Obtain scene/product ID, date/time, orthorectification/CE90 metadata, datum, tide/wave state, access licence and independent digitization protocol. | Pseudo-reference unless independently surveyed/controlled; never present as absolute accuracy by itself. |
| Landsat/Sentinel shoreline extraction or cross-sensor match | All sites may have comparable imagery once AOI is fixed | Catalogue search not run, so no scene availability is claimed. Shoreline positions extracted from the same sensors are observations under evaluation. | A predeclared, near-coincident sensor comparison can measure inter-sensor consistency only; avoid same-image digitization and validation leakage. | Satellite-derived comparison; not independent absolute validation. |

## Required metadata before assigning a tier

For every observation request: custodian and collection URL; native files plus checksum; observed feature/proxy (instantaneous waterline, HWL, berm, vegetation, surveyed profile); acquisition date and local/UTC time; site footprint; horizontal CRS and datum; vertical datum if relevant; sensor/instrument and processing; field control/check points; positional accuracy with method/confidence; tide/wave conditions or documented absence; positional uncertainty components; access/licence; and a statement that observations were not derived from the target input image. Preserve selection and validation splits by independent observation/site/time.

## Site status register

| Site | Reference tier | Evidence state | Next verification action |
|---|---|---|---|
| S1 Chennai–Ennore–Kattupalli | **UNCONFIRMED** | NCCR Ennore–Pulicat RTK profile report is a relevant lead; not an acquired shoreline or verified target match. | Request raw RTK profiles/shoreline and metadata; confirm overlap with a researcher-selected S1 stretch. |
| S2 Cauvery delta/estuarine | **UNCONFIRMED** | No site-specific independent survey product verified. | Search/request NCCR/CWC/university delta field campaign records; establish inlet coverage and datum/proxy. |
| S3 Uvari–Tiruchendur | **UNCONFIRMED** | No site-specific independent survey product verified. | Request university/state coastal survey or UAV/RTK records; verify structure masks and exact stretch. |
| S4 Gulf of Mannar mixed/reef | **UNCONFIRMED** | No site-specific independent survey product verified. | Request NCCR/NIOT/university reef/coast field records; establish a suitable shoreline proxy on rocky/reef sections. |

**No site is assigned Tier 3.** Lack of a public result in this discovery pass is not proof that independent data do not exist.

## Tide and wave limitation

Project credentials/configuration still mark FES2022/AVISO and ERA5/CDS unavailable. No alternative tide/wave source was adopted: no verified, site-specific access/coverage/suitability for the chosen shoreline timestamps was established. Without water-level correction, extraction represents an instantaneous image waterline proxy; datum bias is unknown and is not included in a complete uncertainty budget. Do not describe it as mean-sea-level shoreline. Wave setup/runup terms are absent. Revisit only after access, spatial/temporal resolution, vertical datum, shoreline timestamp coverage, and validation against observations are checked.

## Sources checked

- [NCCR Coastal Processes and Shoreline Management](https://www.nccr.gov.in/?q=activities%2Fcoastal-process) documents national multi-year shorelines and selected east-coast seasonal field surveys.
- [NCCR Ennore report](https://www.nccr.gov.in/sites/default/files/slmennore.pdf) documents Jan–Feb 2006 RTK beach profiles over Ennore Creek–Pulicat confluence; raw line observations and accuracy details have not been obtained here.
- [NCSCM Shoreline Management](https://shoreline.ncscm.res.in/) describes national mapping products and source imagery types.
- [NCSCM high-resolution erosion/accretion mapping](https://ncscm.res.in/high-resolution-erosion-accretion-mapping-for-the-coast-of-india/) describes a product/workflow; its surfaced detailed coverage example is Andhra Pradesh, not proof of S1–S4 vector availability.
- [ISRO-SAC VEDAS Shoreline Change Atlas download page](https://vedas.sac.gov.in/en/Shoreline_Change_Atlas.html) lists 2014 and 2021 Andhra Pradesh/Tamil Nadu/Puducherry Volume IV PDFs.

## Decision

Continue non-reference-dependent engineering and boundary/catalogue feasibility. Keep validation, calibrated uncertainty, held-out transfer, detectability and abstention blocked until an independent dataset is received, its provenance/metadata are checked, and an honest split is designed. Never use cross-sensor agreement as absolute accuracy.
