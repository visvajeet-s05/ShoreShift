"""Coarse vs fine alignment for each site, using the stored fine baseline."""
import importlib.util
import json
import math
import sys

sys.path.insert(0, ".")

from pyproj import Transformer
from shapely.geometry import shape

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


sites = aoi.load_sites()
aoi_gj = json.load(open("data/processed/path_c_imagery_aoi.geojson", encoding="utf-8"))
fine = {f["properties"]["site_id"]: shape(f["geometry"]) for f in aoi_gj["features"]
        if f["properties"].get("kind") == "transect_baseline"}

for sid in ("S1", "S2", "S3", "S4"):
    s = sites[sid]
    lon0, lon1 = s["lon_range"]
    lat0, lat1 = s["lat_range"]
    bbox = (lon0, lat0, lon1, lat1)
    zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
    tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)
    ref = aoi.shp_transform(tr.transform, aoi.ne_substretch(sid))
    fine_line = aoi.shp_transform(tr.transform, fine[sid])

    man = json.load(open(f"data/manifests/scene_manifest_{sid}.json", encoding="utf-8"))
    # choose the reference scene recorded for this site
    import csv
    with open("data/processed/path_c_aoi_metrics.csv", encoding="utf-8") as f:
        rec = [r for r in csv.DictReader(f) if r["site_id"] == sid][0]
    scene_id = rec["reference_scene"]
    rows = man["sentinel2"] + man["landsat"]
    r = [x for x in rows if x["scene_id"] == scene_id][0]
    scene = core.Scene(sensor=r["sensor"], scene_id=r["scene_id"], datetime_utc=r["datetime_utc"],
                       cloud_cover=r.get("cloud_cover_pct"), assets=r["assets"],
                       collection=r["collection"], endpoint=r["endpoint"],
                       extra={"boa_offset_applied": r.get("boa_offset_applied"),
                              "scene_bbox": r.get("scene_bbox")})
    found = aoi.locate_baseline(scene, bbox, 80.0, 80.0, 3000.0, s["roi_km"], coast_ref=ref)
    anchor = found.get("anchor_xy")
    c_trim, _ = aoi.trim_about_centre(found["line"], anchor, s["roi_km"])
    print(f"{sid} scene={scene_id} coarse_align={align(c_trim, ref):5.1f} "
          f"fine_align={align(fine_line, ref):5.1f} coarse_km={c_trim.length/1000:5.1f} "
          f"fine_km={fine_line.length/1000:5.1f} anchor={found.get('anchor_source')}",
          flush=True)
