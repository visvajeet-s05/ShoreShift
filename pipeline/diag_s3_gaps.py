"""Gap widths across the shoreline for S3 S2 transects with no crossing."""
import sys
from collections import Counter

sys.path.insert(0, ".")

import numpy as np

from pipeline.shoreline import core, extract

sid = "S3"
scene = extract.scenes_index(sid)["S2A_43PHK_20220108_0_L2A"]
grid = extract.grid_for(sid, 10.0)
transects = extract.transects_from_geojson(
    __import__("pathlib").Path(f"data/processed/pilot/{sid}/transects.geojson"))
index, valid, cf = core.load_index_scene(scene, grid, "MNDWI")
thr = core.otsu_threshold(index[valid])
rows = core.sample_along_transects(index, valid, grid, transects, thr)
bad = [i for i, r in enumerate(rows) if r["quality"] == "NO_CROSSING"]

inv = ~grid.transform
dist = np.arange(-300.0, 300.0 + 1e-9, 2.5)
gaps = []
for i in bad:
    t = transects[i]
    xs, ys = t.sample(dist)
    cols = inv.a * xs + inv.b * ys + inv.c
    rws = inv.d * xs + inv.e * ys + inv.f
    vals = core.map_coordinates(np.nan_to_num(index, nan=0.0), [rws, cols], order=1,
                                mode="constant", cval=np.nan)
    ok = core.map_coordinates(valid.astype("float32"), [rws, cols], order=0,
                              mode="constant", cval=0.0) > 0.5
    vi = np.where(ok)[0]
    for a, b in zip(vi[:-1], vi[1:]):
        if b == a + 1:
            continue
        va, vb = vals[a] - thr, vals[b] - thr
        if np.isfinite(va) and np.isfinite(vb) and va * vb <= 0 and not (va == 0 and vb == 0):
            gaps.append(dist[b] - dist[a])
            break

print("no-crossing transects:", len(bad))
print("gaps that straddle the threshold:", len(gaps))
print(sorted(Counter(round(g) for g in gaps).items()))
print("median gap m:", np.median(gaps) if gaps else None)
