"""Distance between the stored fine baseline and the coarse trimmed line."""
import importlib.util
import json
import math
import sys

sys.path.insert(0, ".")

import numpy as np
from pyproj import Transformer
from shapely.geometry import shape

from pipeline.shoreline import core

spec = importlib.util.spec_from_file_location("aoi15", "pipeline/15_aoi_from_imagery.py")
aoi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aoi)

sites = aoi.load_sites()
gj = json.load(open("data/processed/path_c_imagery_aoi.geojson", encoding="utf-8"))
fine = {f["properties"]["site_id"]: shape(f["geometry"]) for f in gj["features"]
        if f["properties"].get("kind") == "transect_baseline"}
import csv
with open("data/processed/path_c_aoi_metrics.csv", encoding="utf-8") as f:
    metrics = {r["site_id"]: r for r in csv.DictReader(f)}

for sid in ("S1", "S2", "S3", "S4"):
    s = sites[sid]
    lon0, lon1 = s["lon_range"]
    lat0, lat1 = s["lat_range"]
    bbox = (lon0, lat0, lon1, lat1)
    zone = core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2)
    tr = Transformer.from_crs(core.WGS84, zone, always_xy=True)
    ref = aoi.shp_transform(tr.transform, aoi.ne_substretch(sid))
    fine_line = aoi.shp_transform(tr.transform, fine[sid])
    scene_id = metrics[sid]["reference_scene"]
    man = json.load(open(f"data/manifests/scene_manifest_{sid}.json", encoding="utf-8"))
    r = [x for x in man["sentinel2"] + man["landsat"] if x["scene_id"] == scene_id][0]
    scene = core.Scene(sensor=r["sensor"], scene_id=r["scene_id"], datetime_utc=r["datetime_utc"],
                       cloud_cover=r.get("cloud_cover_pct"), assets=r["assets"],
                       collection=r["collection"], endpoint=r["endpoint"],
                       extra={"boa_offset_applied": r.get("boa_offset_applied"),
                              "scene_bbox": r.get("scene_bbox")})
    found = aoi.locate_baseline(scene, bbox, 80.0, 80.0, 3000.0, s["roi_km"], coast_ref=ref)
    coarse, _ = aoi.trim_about_centre(found["line"], found.get("anchor_xy"), s["roi_km"])

    n = max(2, int(fine_line.length // 100.0))
    ds = np.array([coarse.distance(fine_line.interpolate(i / (n - 1), normalized=True))
                   for i in range(n)])
    print(f"{sid} fine-vs-coarse median={np.median(ds):7.1f} m p90={np.percentile(ds, 90):7.1f} m "
          f"max={ds.max():7.1f} m  (fine {fine_line.length/1000:.1f} km, coarse {coarse.length/1000:.1f} km)")
