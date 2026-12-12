"""Inspect S3 fine-pass waterline components and their distance to the coarse line."""
import importlib.util
import json
import sys

sys.path.insert(0, ".")

import numpy as np
from pyproj import Transformer
from shapely.ops import unary_union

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

# replicate the coarse pass to get roi_line and corridor
coarse = core.make_grid(bbox, res_m=80.0)
c_xy = aoi.centre_xy(bbox, coarse.crs)
idx, valid, _ = core.load_index_scene(scene, coarse, "MNDWI")
thr = core.otsu_threshold(idx[valid])
water = aoi.clean_water(idx > thr, valid)
cline, info = aoi.waterline_from_mask(water, valid, coarse, c_xy)
anchor, src = aoi.coast_anchor(cline, ref, c_xy)
roi_line, d0 = aoi.trim_about_centre(cline, anchor, s["roi_km"])
print("coarse line", round(cline.length / 1000, 2), "km; roi", round(roi_line.length / 1000, 2),
      "km; anchor", [round(v) for v in anchor])

corridor = roi_line.buffer(3000.0, cap_style=2, join_style=2)
fine = core.grid_from_bounds(corridor.bounds, coarse.crs, 20.0)
f_xy = aoi.centre_xy(bbox, fine.crs)
idx2, valid2, cf2 = core.load_index_scene(scene, fine, "MNDWI")
thr2 = core.otsu_threshold(idx2[valid2])
water2 = aoi.clean_water(idx2 > thr2, valid2)
print("fine grid", fine.width, fine.height, "water frac", round(float(water2.mean()), 3))

# all water polygons and their areas
import rasterio.features
from shapely.geometry import shape
lpolys = [shape(g) for g, v in rasterio.features.shapes(water2.astype("uint8"), mask=water2,
                                                         transform=fine.transform) if v == 1]
lpolys.sort(key=lambda g: g.area, reverse=True)
print("water polygons:", len(lpolys))
for g in lpolys[:5]:
    print("  area km2", round(g.area / 1e6, 2),
          "bounds", [round(v) for v in g.bounds])

# shoreline components as the production function sees them
land = ~water2 & valid2
try:
    boundary = aoi.waterline_from_mask(water2, valid2, fine, f_xy, reference=roi_line)
    picked = boundary[0]
    print("picked line", round(picked.length / 1000, 2), "km",
          "dist to roi median",
          round(float(np.median([roi_line.distance(aoi.Point(*p)) for p in picked.coords])), 1))
except Exception as exc:  # noqa: BLE001
    print("waterline failed", exc)

# rebuild the components the same way waterline_from_mask does
from rasterio.features import shapes as rshapes
mask = water2 & valid2
polys = [shape(g) for g, v in rshapes(mask.astype("uint8"), mask=mask,
                                      transform=fine.transform) if v == 1]
polys.sort(key=lambda g: g.area, reverse=True)
primary = polys[0]
others = unary_union(polys[1:]) if len(polys) > 1 else None
land_u = unary_union([shape(g) for g, v in rshapes((~water2 & valid2).astype("uint8"),
                                                   mask=(~water2 & valid2),
                                                   transform=fine.transform) if v == 1])
shore = primary.boundary.intersection(land_u.buffer(fine.transform.a * 1.5))
comps = aoi._merge_lines(shore)
comps = [c for c in comps if c.length >= aoi.MIN_COMPONENT_KM * 1000.0]
comps.sort(key=lambda c: c.length, reverse=True)
print("components >= 1 km:", len(comps))
for c in comps[:8]:
    ds = np.array([roi_line.distance(aoi.Point(*p)) for p in list(c.coords)[::2]])
    print(f"  len {c.length/1000:5.2f} km  median_dist_roi {np.median(ds):7.1f} m  "
          f"min {ds.min():7.1f} m  span {aoi.LineString(c).length/1000:5.2f}")
