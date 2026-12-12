"""Plot S3 fine baseline vs coarse line vs NE reference vs site box."""
import importlib.util
import json
import sys

sys.path.insert(0, ".")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer
from shapely.geometry import box, shape

from pipeline.shoreline import core

spec = importlib.util.spec_from_file_location("aoi15", "pipeline/15_aoi_from_imagery.py")
aoi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aoi)

sid = "S3"
s = aoi.load_sites()[sid]
lon0, lon1 = s["lon_range"]
lat0, lat1 = s["lat_range"]
bbox = (lon0, lat0, lon1, lat1)
zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)

gj = json.load(open("data/processed/path_c_imagery_aoi.geojson", encoding="utf-8"))
fine = [shape(f["geometry"]) for f in gj["features"]
        if f["properties"].get("site_id") == sid
        and f["properties"].get("kind") == "transect_baseline"][0]
fine = aoi.shp_transform(tr.transform, fine)
ref = aoi.shp_transform(tr.transform, aoi.ne_substretch(sid))
import csv
with open("data/processed/path_c_aoi_metrics.csv", encoding="utf-8") as f:
    scene_id = [r for r in csv.DictReader(f) if r["site_id"] == sid][0]["reference_scene"]
man = json.load(open(f"data/manifests/scene_manifest_{sid}.json", encoding="utf-8"))
r = [x for x in man["sentinel2"] + man["landsat"] if x["scene_id"] == scene_id][0]
scene = core.Scene(sensor=r["sensor"], scene_id=r["scene_id"], datetime_utc=r["datetime_utc"],
                   cloud_cover=r.get("cloud_cover_pct"), assets=r["assets"],
                   collection=r["collection"], endpoint=r["endpoint"],
                   extra={"boa_offset_applied": r.get("boa_offset_applied"),
                          "scene_bbox": r.get("scene_bbox")})
found = aoi.locate_baseline(scene, bbox, 80.0, 80.0, 3000.0, s["roi_km"], coast_ref=ref)
coarse, _ = aoi.trim_about_centre(found["line"], found.get("anchor_xy"), s["roi_km"])

bx = aoi.shp_transform(tr.transform, box(lon0, lat0, lon1, lat1))
fig, ax = plt.subplots(figsize=(8, 8))
for g, lab, style in ((bx, "site box", "-"), (ref, "NE 1:10M", "--"),
                      (coarse, "coarse 15 km", "-"), (fine, "fine baseline", "-")):
    if g.geom_type == "Polygon":
        xs, ys = g.exterior.xy
    else:
        xs, ys = g.xy
    ax.plot(xs, ys, style, label=lab, lw=2 if "baseline" in lab else 1.2)
ax.scatter([found["anchor_xy"][0]], [found["anchor_xy"][1]], c="k", marker="x", label="anchor")
ax.set_aspect("equal")
ax.legend()
ax.set_title("S3 fine vs coarse baseline")
fig.savefig("data/logs/diag_s3_lines.png", dpi=110, bbox_inches="tight")
print("wrote data/logs/diag_s3_lines.png")
