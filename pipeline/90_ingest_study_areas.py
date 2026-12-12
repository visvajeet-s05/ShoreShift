"""Path C step 90 - register the verified AOIs as study areas in the app database.

The study area row stores the imagery-derived AOI polygon and the centroid used
by the app for map centring. `suitability_confirmed` stays 0 and the notes state
that the S1-S4 reference tiers are unconfirmed: this step records verified
*geometry*, never a scientific validation of the site.

Idempotent: existing rows are updated in place (created_at is preserved).

Usage:
    py pipeline/90_ingest_study_areas.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from shapely.geometry import mapping, shape

from pipeline.shoreline import core

ROOT = core.ROOT
AOI_GEOJSON = ROOT / "data" / "processed" / "path_c_imagery_aoi.geojson"
DB = ROOT / "data" / "shoreshift.sqlite"

ENVIRONMENT = {
    "S1": "harbour/structure-influenced",
    "S2": "deltaic/estuarine",
    "S3": "open sandy",
    "S4": "mixed/low-energy",
}
NAMES = {
    "S1": "Chennai-Ennore-Kattupalli",
    "S2": "Cauvery delta",
    "S3": "Uvari-Tiruchendur",
    "S4": "Gulf of Mannar (Valinokkam)",
}


def load_aois() -> dict[str, dict]:
    data = json.loads(AOI_GEOJSON.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for f in data.get("features", []):
        p = f.get("properties", {})
        if p.get("kind") != "aoi":
            continue
        g = shape(f["geometry"])
        out[p["site_id"]] = {
            "geometry": g,
            "scene": p.get("reference_scene"),
            "date": p.get("reference_date"),
            "waterline_km": p.get("waterline_length_km"),
        }
    return out


def main() -> None:
    aois = load_aois()
    if not aois:
        raise SystemExit(f"no AOI features in {AOI_GEOJSON}; run 15_aoi_from_imagery.py")
    if not DB.exists():
        raise SystemExit(f"missing {DB}")

    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        for sid in sorted(aois):
            a = aois[sid]
            c = a["geometry"].centroid
            notes = (
                f"Path C AOI measured from {a['scene']} ({a['date']}) MNDWI. "
                "Axis is the satellite-derived waterline; Natural Earth 1:10M is a "
                "cross-check only. Reference tiers S1-S4 UNCONFIRMED; tide (FES2022) "
                "and wave (ERA5) corrections unavailable."
            )
            conn.execute(
                """
                INSERT INTO study_areas
                  (id, name, latitude, longitude, environment_type, boundary_geojson,
                   beach_slope_deg, slope_uncertainty_deg, suitability_confirmed,
                   researcher_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, 0, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  name=excluded.name,
                  latitude=excluded.latitude,
                  longitude=excluded.longitude,
                  environment_type=excluded.environment_type,
                  boundary_geojson=excluded.boundary_geojson,
                  suitability_confirmed=excluded.suitability_confirmed,
                  researcher_notes=excluded.researcher_notes
                """,
                (sid, NAMES.get(sid, sid), c.y, c.x,
                 ENVIRONMENT.get(sid, "coastal"), json.dumps(mapping(a["geometry"])),
                 notes, now),
            )
            print(f"{sid}: {NAMES.get(sid, sid)} centroid=({c.y:.4f}, {c.x:.4f}) "
                  f"scene={a['scene']}")
        conn.commit()
        n = conn.execute("select count(*) from study_areas").fetchone()[0]
        print(f"study_areas now holds {n} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
