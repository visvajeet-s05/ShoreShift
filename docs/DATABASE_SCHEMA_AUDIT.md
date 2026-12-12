# ShoreShift Database Schema Audit

**Snapshot:** 2026-12-08, read-only inspection of `data/shoreshift.sqlite` using installed `better-sqlite3`. The current database snapshot supersedes older row-count summaries in this document's history.

## Integrity and schema

SQLite `integrity_check` returned `ok`; `foreign_key_check` returned no rows. Five application tables exist: `study_areas`, `satellite_images`, `reference_shorelines`, `analyses`, `settings`.

| Table | Required fields / constraints | Geometry/CRS |
|---|---|---|
| `study_areas` | `id` TEXT PK; `name`, `latitude`, `longitude`, `environment_type`, `created_at` NOT NULL; `suitability_confirmed` INTEGER NOT NULL default 0; remaining fields nullable | `boundary_geojson` TEXT; no CRS column |
| `satellite_images` | `id` TEXT PK; `study_area_id`, `image_name`, `satellite_source`, `acquisition_date`, `file_path`, `file_format`, `file_size_bytes`, green/NIR/SWIR band indices, `preprocessing_status`, `created_at` NOT NULL; FK to study area with cascade | raster metadata columns include CRS/resolution, but no enforced CRS constraint |
| `reference_shorelines` | `id` TEXT PK; `study_area_id`, `name`, `reference_date`, `file_path`, `created_at` NOT NULL; split role default validation; FK cascade | optional `geojson_text`; reference uncertainty nullable |
| `analyses` | `id` TEXT PK; `module`, `title`, `status`, `input_json`, `created_at` NOT NULL; study/image IDs nullable | JSON text output/provenance, no geometry constraint |
| `settings` | `key` TEXT PK; `value`, `updated_at` NOT NULL | none |

GeoJSON boundaries are stored as strings. RFC 7946 longitude/latitude order (WGS 84 / CRS84) is the project convention, but SQLite has no SRID/CRS column and cannot enforce it. Never infer a CRS from coordinates alone. Existing boundary strings are Feature objects containing Polygon geometry; validate topology, coordinate range, closure and coastline relation before use.

## Current rows and findings

| ID | Name | Lat, lon | Environment | Boundary | suitability_confirmed |
|---|---|---|---|---|---:|
| `sa-adyar-mouth` | Adyar River Mouth, Chennai | 13.0145, 80.2768 | River-mouth coastline | GeoJSON Feature/Polygon present | 0 |
| `sa-mahabalipuram` | Mahabalipuram | 12.6208, 80.1945 | Sandy coastline | GeoJSON Feature/Polygon present | 0 |
| `sa-marina-chennai` | Marina Beach, Chennai | 13.0500, 80.2824 | Urban or engineered coastline | GeoJSON Feature/Polygon present | 1 |

No duplicate normalized names were found. S1–S4 each have zero configured study-area rows. `satellite_images` has zero rows; `reference_shorelines` has zero rows. Existing 3 areas have candidate boundaries, but their notes say researcher confirmation is pending. Marina's confirmation flag is 1 despite its note saying boundary and slope confirmation await; researcher review is needed. No mutation was made.

The live DDL defines foreign keys for `satellite_images.study_area_id` and `reference_shorelines.study_area_id`; it does **not** declare the optional `analyses.study_area_id` or `analyses.image_id` foreign keys, despite earlier schema summaries claiming otherwise. Thus an empty `foreign_key_check` does not prove analysis references are valid.

The three records are separate candidate locations; they do not substitute for S1–S4. Their coordinates are pre-existing data, not newly verified boundaries.

## Configuration/schema mismatches

- `config/sites.yaml` defines S4 as mixed/low-energy/reef, but `server.ts` accepts only `Sandy coastline`, `Urban or engineered coastline`, or `River-mouth coastline` when creating areas. Choose a controlled schema change or an evidence-backed mapping before insertion.
- `TIER_1_PENDING` is not the required canonical state `UNCONFIRMED`; update config only through a logged amendment.
- API sensor whitelist excludes Landsat 5 and 7 even though sensor config lists them.

## Guarded SQL template (not executed)

The following is a parameterized template, not an executable site definition. It deliberately has no invented coordinates or boundary. Populate every `:...` parameter only after researcher supplies and verifies the geography and environment. Run in a transaction only after preflight queries. `boundary_geojson` must be an independently validated Polygon/MultiPolygon feature in the agreed coordinate convention; `:latitude`/`:longitude` must derive from that supplied AOI.

```sql
-- Preflight: do not continue if id or normalized name already exists.
SELECT id, name FROM study_areas
WHERE id = :id OR lower(trim(name)) = lower(trim(:name));

-- Required supplied inputs: id, name, latitude, longitude, environment_type,
-- boundary_geojson, researcher_notes, created_at. Keep slope unknown as NULL.
INSERT INTO study_areas (
  id, name, latitude, longitude, environment_type, boundary_geojson,
  beach_slope_deg, slope_uncertainty_deg, suitability_confirmed,
  researcher_notes, created_at
) SELECT
  :id, :name, :latitude, :longitude, :environment_type, :boundary_geojson,
  NULL, NULL, 0, :researcher_notes, :created_at
WHERE NOT EXISTS (SELECT 1 FROM study_areas WHERE id = :id)
  AND NOT EXISTS (
    SELECT 1 FROM study_areas WHERE lower(trim(name)) = lower(trim(:name))
  );

-- Postflight: require exactly one matching inserted row, inspect coordinates,
-- canonical environment and boundary JSON; never mark suitability confirmed here.
SELECT * FROM study_areas WHERE id = :id;
```

The template is guarded against duplicate ID/name, but SQL alone cannot validate GeoJSON topology, CRS correctness or coastal coverage. Do not execute it until those checks and required user inputs are complete. No study area was inserted during this audit.

## Repeatable read-only validation

```powershell
@'
const Database = require('better-sqlite3');
const db = new Database('data/shoreshift.sqlite', { readonly: true, fileMustExist: true });
console.log(db.pragma('integrity_check'));
console.log(db.pragma('foreign_key_check'));
console.log(db.prepare('SELECT id,name,latitude,longitude,environment_type,suitability_confirmed FROM study_areas').all());
db.close();
'@ | node -
```

## Decision

Maintain S1–S4 as UNCONFIRMED. Do not create their rows until verified site polygons, center coordinates, canonical environment mapping and a duplicate preflight are supplied. Do not treat an existing DB geometry or a satellite-derived line as independent ground truth.
