"""Compare S3 coarse waterline selection with and without the NE reference."""
import importlib.util
import json
import sys

sys.path.insert(0, ".")

import numpy as np
from pyproj import Transformer

from pipeline.shoreline import core

spec = importlib.util.spec_from_file_location("aoi15", "pipeline/15_aoi_from_imagery.py")
aoi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aoi)

sid = "S3"
s = aoi.load_sites()[sid]
lon0, lon1 = s["lon_range"]
lat0, lat1 = s["lat_range"]
bbox = (lon0, lat0, lon1, lat1)
scene_id = "S2C_43PHK_20250711_0_L2A"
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

coarse = core.make_grid(bbox, res_m=80.0)
c_xy = aoi.centre_xy(bbox, coarse.crs)
idx, valid, _ = core.load_index_scene(scene, coarse, "MNDWI")
thr = core.otsu_threshold(idx[valid])
water = aoi.clean_water(idx > thr, valid)

for label, reference in (("box centre", None), ("NE reference", ref)):
    try:
        line, info = aoi.waterline_from_mask(water, valid, coarse, c_xy, reference=reference)
    except ValueError as exc:
        print(label, "FAILED", exc)
        continue
    anchor, src = aoi.coast_anchor(line, ref, c_xy)
    roi_line, d0 = aoi.trim_about_centre(line, anchor, s["roi_km"])
    ds = np.array([ref.distance(aoi.Point(*p)) for p in list(roi_line.coords)[::4]])
    print(f"{label:14s} line={line.length/1000:6.2f} km roi={roi_line.length/1000:5.2f} km "
          f"sel={info['selection']} anchor={src} "
          f"align={aoi.alignment_deg(roi_line, ref):5.1f} deg "
          f"dist_to_NE median={np.median(ds):7.1f} m")
    print("   roi ends", [round(v) for v in roi_line.coords[0]],
          [round(v) for v in roi_line.coords[-1]])
