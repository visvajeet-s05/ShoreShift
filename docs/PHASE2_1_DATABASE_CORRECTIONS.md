# Phase 2.1 Database Corrections and Proposed Actions

**Database changes made:** None. The SQLite database was inspected read-only; no row or schema was changed.

## Current evidence

The live `data/shoreshift.sqlite` snapshot passes SQLite `integrity_check` (`ok`) and `foreign_key_check` (no rows). It contains three Chennai study areas (Adyar, Mahabalipuram, Marina), zero satellite-image rows, zero reference-shoreline rows, and no S1–S4 records. `study_areas` has a `suitability_confirmed` flag, GeoJSON text but no CRS/SRID column. `analyses.study_area_id` and `analyses.image_id` are not declared foreign keys in the live schema; the empty `foreign_key_check` does not validate those references.

Marina (`sa-marina-chennai`) has `suitability_confirmed=1`, while its note says boundary and field slope confirmation are pending. This is a data consistency conflict; provenance/researcher decision is needed before correction. No correction was applied.

## Proposed non-destructive correction sequence

1. Review Marina’s confirmation provenance and note with the responsible researcher. If the flag was set prematurely, set only that record to `0` in a logged transaction, after saving the old row and with a verification query. If there is evidence supporting confirmation, update the note/provenance instead. Do not silently decide.
2. Do not insert S1–S4 until exact, validated AOI GeoJSON and centroid/representative coordinate are supplied, CRS is explicit, environment values map to the API/database enum, and a duplicate preflight is clean. Current boundaries are not selected pilot AOIs.
3. Do not add `analyses` foreign keys through an ad hoc table rebuild. First inventory all analysis rows and find orphans; then design a backup-backed migration with transaction/recovery steps and decide cascade behavior. This phase did not inspect every analysis payload.
4. Address configuration vocabulary separately: `TIER_1_PENDING` conflicts with canonical `UNCONFIRMED`; S4 mixed/reef lacks a direct environment enum; and the sensor API’s L5/L7 support differs from `config/sensors.yaml`. Do not encode these as reference facts in the database.

## Guarded one-row review template (not executed)

Only if researcher review confirms the Marina flag is premature, first preserve the existing row and run a narrow transaction using the verified DB path and schema. Example update, conditional on the old value:

```sql
BEGIN IMMEDIATE;
UPDATE study_areas
SET suitability_confirmed = 0
WHERE id = 'sa-marina-chennai' AND suitability_confirmed = 1;
-- Require changes() = 1 and inspect the row/note before COMMIT.
-- ROLLBACK if the affected row count or evidence differs.
COMMIT;
```

This SQL is a proposal only; not run. Existing schema audit and guarded AOI-insert template: [DATABASE_SCHEMA_AUDIT.md](DATABASE_SCHEMA_AUDIT.md).
