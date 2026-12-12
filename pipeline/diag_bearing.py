import json
import math
import sys

sys.path.insert(0, ".")

from pyproj import Transformer
from shapely.geometry import LineString, shape

aoi = json.load(open("data/processed/path_c_imagery_aoi.geojson", encoding="utf-8"))
ne = json.load(open("data/processed/path_c_verified_boundaries.geojson", encoding="utf-8"))

bases = {}
for f in aoi["features"]:
    p = f["properties"]
    if p.get("kind") == "transect_baseline":
        bases[p["site_id"]] = shape(f["geometry"])
subs = {}
for f in ne["features"]:
    p = f["properties"]
    if p.get("kind") == "coastline_substretch":
        subs.setdefault(p["site_id"], []).append(shape(f["geometry"]))

for sid in sorted(bases):
    b = bases[sid]
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32644" if sid in ("S3", "S4") else "EPSG:32644",
                              always_xy=True)
    # choose local UTM by centroid
    lon, lat = b.centroid.x, b.centroid.y
    zone = int((lon + 180) // 6) + 1
    tr = Transformer.from_crs("EPSG:4326", f"EPSG:326{zone:02d}", always_xy=True)
    bx, by = tr.transform(*zip(*list(b.coords)))

    def bearing(xs, ys):
        # average direction over the middle 60% to reduce zig-zag noise
        n = len(xs)
        i0, i1 = int(n * 0.2), int(n * 0.8)
        return math.degrees(math.atan2(xs[i1] - xs[i0], ys[i1] - ys[i0])) % 360

    bb = bearing(bx, by)
    for sub in subs.get(sid, []):
        sx, sy = tr.transform(*zip(*list(sub.coords)))
        sb = bearing(sx, sy)
        diff = min(abs(bb - sb), 360 - abs(bb - sb))
        print(f"{sid} baseline {bb:6.1f} deg  NE {sb:6.1f} deg  diff {diff:5.1f} deg "
              f"len {b.length*111:5.1f}/{sub.length*111:5.1f} km  dist {b.distance(sub)*111:5.2f} km")
