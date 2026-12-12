import sys

sys.path.insert(0, ".")

import json

from pyproj import Transformer
from shapely.geometry import LineString, shape

tr = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)

aoi = json.load(open("data/processed/path_c_imagery_aoi.geojson", encoding="utf-8"))
ne = json.load(open("data/processed/path_c_verified_boundaries.geojson", encoding="utf-8"))

base = None
for f in aoi["features"]:
    p = f["properties"]
    if p.get("site_id") == "S3" and p.get("kind") == "transect_baseline":
        base = shape(f["geometry"])
print("baseline type", base.geom_type, "npts", len(base.coords))

sub = None
for f in ne["features"]:
    p = f["properties"]
    if p.get("site_id") == "S3" and p.get("kind") == "coastline_substretch":
        sub = shape(f["geometry"])

for name, g in (("baseline", base), ("ne substretch", sub)):
    xs, ys = tr.transform(*zip(*list(g.coords)))
    print(name, "UTM start", (round(xs[0]), round(ys[0])),
          "end", (round(xs[-1]), round(ys[-1])), "len_km", round(g.length * 111, 2))

# distance and side: is the baseline north or south of the NE line?
for pt in [base.coords[0], base.coords[len(base.coords) // 2], base.coords[-1]]:
    print(" baseline pt", [round(v, 4) for v in pt],
          "dist_to_NE_km", round(sub.distance(LineString([pt])) * 111, 2))

# nearest point on NE line to each baseline end
for label, pt in (("start", base.coords[0]), ("end", base.coords[-1])):
    q = sub.interpolate(sub.project(LineString([pt]).centroid))
    print("nearest NE to", label, [round(v, 4) for v in (q.x, q.y)])

# bearing
import math
xs, ys = tr.transform(*zip(*list(base.coords)))
print("baseline bearing deg", round(math.degrees(math.atan2(xs[-1] - xs[0], ys[-1] - ys[0])) % 360, 1))
xs, ys = tr.transform(*zip(*list(sub.coords)))
print("NE bearing deg", round(math.degrees(math.atan2(xs[-1] - xs[0], ys[-1] - ys[0])) % 360, 1))
