"""Coarse-only S3 baseline (cached read) to test whether the 80 m line is aligned."""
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
    return math.degrees(math.atan2(pts[i1][0] - pts[i0][0],
                                   pts[i1][1] - pts[i0][1])) % 360


def align(a, b):
    d = abs(bearing(a) - bearing(b)) % 180.0
    return min(d, 180.0 - d)


s = aoi.load_sites()["S3"]
lon0, lon1 = s["lon_range"]
lat0, lat1 = s["lat_range"]
bbox = (lon0, lat0, lon1, lat1)

import json

for scene_id in ("S2C_43PHK_20250711_0_L2A",):
    for path in __import__("pathlib").Path("data/manifests").glob("scene_manifest_S3.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        rec = [r for r in data["sentinel2"] if r["scene_id"] == scene_id][0]
        scene = core.Scene(sensor=rec["sensor"], scene_id=rec["scene_id"],
                           datetime_utc=rec["datetime_utc"], cloud_cover=rec.get("cloud_cover_pct"),
                           assets=rec["assets"], collection=rec["collection"],
                           endpoint=rec["endpoint"],
                           extra={"boa_offset_applied": rec.get("boa_offset_applied"),
                                  "scene_bbox": rec.get("scene_bbox")})
    zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
    tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)
    ref = aoi.shp_transform(tr.transform, aoi.ne_substretch("S3"))
    found = aoi.locate_baseline(scene, bbox, 80.0, 80.0, 3000.0, s["roi_km"], coast_ref=ref)
    line = found["line"]
    anchor = found.get("anchor_xy")
    trimmed, d0 = aoi.trim_about_centre(line, anchor, s["roi_km"])
    print("coarse line", round(line.length / 1000, 2), "km anchor", anchor,
          "trimmed", round(trimmed.length / 1000, 2), "km d0", round(d0 / 1000, 1))
    print("coarse align", round(align(trimmed, ref), 1), "deg; NE align", round(bearing(ref), 1))
    print("selection", found["selection"], "n_components", found["n_line_components"],
          "other_components", found["other_components_km"])
    print("trimmed start/end",
          [round(v) for v in trimmed.coords[0]], [round(v) for v in trimmed.coords[-1]])
