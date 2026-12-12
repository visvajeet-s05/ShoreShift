"""Diagnose which reference scene gives an open-coast (aligned) S3 baseline."""
import importlib.util
import math
import sys

sys.path.insert(0, ".")

from pyproj import Transformer

from pipeline.shoreline import core

spec = importlib.util.spec_from_file_location("aoi15", "pipeline/15_aoi_from_imagery.py")
aoi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aoi)


def bearing(line):
    pts = list(line.coords)
    n = len(pts)
    i0, i1 = int(n * 0.2), int(n * 0.8)
    dx = pts[i1][0] - pts[i0][0]
    dy = pts[i1][1] - pts[i0][1]
    return math.degrees(math.atan2(dx, dy)) % 360


def alignment(line, ref):
    d = abs(bearing(line) - bearing(ref)) % 180.0
    return min(d, 180.0 - d)


sid = "S3"
s = aoi.load_sites()[sid]
lon0, lon1 = s["lon_range"]
lat0, lat1 = s["lat_range"]
bbox = (lon0, lat0, lon1, lat1)

cands = core.search_sentinel2(bbox, "2024-01-01", "2025-12-31", 40.0, limit=200)
scored = [(aoi.coverage_fraction(c, bbox), c) for c in cands]
covering = [c for cov, c in scored if cov >= 0.90]
covering.sort(key=lambda c: (c.cloud_cover if c.cloud_cover is not None else 999))
print(f"{len(covering)} scenes cover >= 90% of the box; testing the clearest 6", flush=True)

zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)
ref = aoi.shp_transform(tr.transform, aoi.ne_substretch(sid))
print("NE bearing", round(bearing(ref), 1), flush=True)

for c in covering[:6]:
    try:
        found = aoi.locate_baseline(c, bbox, 80.0, 20.0, 3000.0, s["roi_km"], coast_ref=ref)
    except Exception as exc:  # noqa: BLE001
        print(f"{c.scene_id} {c.date} cloud={c.cloud_cover:.1f} FAILED {type(exc).__name__}: {exc}",
              flush=True)
        continue
    line, grid = found["line"], found["grid"]
    anchor = found.get("anchor_xy")
    trimmed, _ = aoi.trim_about_centre(line, anchor, s["roi_km"])
    print(f"{c.scene_id} {c.date} cloud={c.cloud_cover:5.1f} stage={found['stage']:6s} "
          f"line={line.length/1000:5.1f} km trimmed={trimmed.length/1000:5.1f} km "
          f"align={alignment(trimmed, ref):5.1f} deg sel={found['selection']} "
          f"anchor={found.get('anchor_source')} grid={grid.width}x{grid.height}", flush=True)
