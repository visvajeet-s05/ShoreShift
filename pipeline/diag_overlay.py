"""S3 fine-grid image with coarse roi line, final fine line and NE reference."""
import importlib.util
import json
import sys

sys.path.insert(0, ".")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pyproj import Transformer

from pipeline.shoreline import core

spec = importlib.util.spec_from_file_location("aoi15", "pipeline/15_aoi_from_imagery.py")
aoi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aoi)

sid = sys.argv[1] if len(sys.argv) > 1 else "S3"
s = aoi.load_sites()[sid]
lon0, lon1 = s["lon_range"]
lat0, lat1 = s["lat_range"]
bbox = (lon0, lat0, lon1, lat1)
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

zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)
ref = aoi.shp_transform(tr.transform, aoi.ne_substretch(sid))

found = aoi.locate_baseline(scene, bbox, 80.0, 20.0, 3000.0, s["roi_km"], coast_ref=ref)
grid = found["grid"]
filename = f"data/logs/diag_overlay_{found['stage']}.png"
# locate_baseline returns the fine grid when accepted; recompute the coarse line for overlay
coarse = core.make_grid(bbox, res_m=80.0)
c_xy = aoi.centre_xy(bbox, coarse.crs)
idx, valid, _ = core.load_index_scene(scene, coarse, "MNDWI")
thr = core.otsu_threshold(idx[valid])
water = aoi.clean_water(idx > thr, valid)
cline, _ = aoi.waterline_from_mask(water, valid, coarse, c_xy)
anchor, _ = aoi.coast_anchor(cline, ref, c_xy)
roi_line, _ = aoi.trim_about_centre(cline, anchor, s["roi_km"])

fig, ax = plt.subplots(figsize=(9, 7))
ax.imshow(found["index"], cmap="RdBu", vmin=-0.7, vmax=0.7)
ax.imshow(np.ma.masked_where(~found["water"], found["water"]), cmap="Blues", alpha=0.35)

inv = ~grid.transform


def plot_line(line, style, label, lw=1.5):
    xs, ys = line.xy
    cols = inv.a * np.array(xs) + inv.b * np.array(ys) + inv.c
    rows = inv.d * np.array(xs) + inv.e * np.array(ys) + inv.f
    ax.plot(cols, rows, style, lw=lw, label=label)


plot_line(roi_line, "y-", "coarse roi 15 km", 2.0)
plot_line(ref, "c--", "NE 1:10M", 1.2)
plot_line(found["line"], "k-", "final line", 1.6)
ax.legend()
ax.set_title(f"S3 {found['stage']} pass; fine_status={found.get('fine_status')}")
fig.savefig(filename, dpi=110, bbox_inches="tight")
print("wrote", filename)
