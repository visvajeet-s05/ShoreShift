"""Why do S3 S2 transects have no crossing? Profile and geography."""
import json
import sys

sys.path.insert(0, ".")

import numpy as np
from rasterio.transform import rowcol

from pipeline.shoreline import core, extract

sid = "S3"
scene_id = sys.argv[1] if len(sys.argv) > 1 else "S2A_43PHK_20220108_0_L2A"
scene = extract.scenes_index(sid)[scene_id]
grid = extract.grid_for(sid, 10.0)
transects = extract.transects_from_geojson(
    __import__("pathlib").Path(f"data/processed/pilot/{sid}/transects.geojson"))
index, valid, cf = core.load_index_scene(scene, grid, "MNDWI")
thr = core.otsu_threshold(index[valid])
rows = core.sample_along_transects(index, valid, grid, transects, thr)

bad = [i for i, r in enumerate(rows) if r["quality"] == "NO_CROSSING"]
print(f"{len(bad)} no-crossing of {len(rows)}; first/last ids",
      bad[0], bad[-1], "spread", bad[0], "->", bad[-1])

# where along the baseline are they?
for i in bad[:: max(1, len(bad) // 12)][:12]:
    t = transects[i]
    print(f"  id={t.transect_id} base=({t.x:.0f},{t.y:.0f})")

# full profile for the middle no-crossing transect
for i in (bad[len(bad) // 2], bad[0]):
    t = transects[i]
    dist = np.arange(-300.0, 300.0 + 1e-9, 25.0)
    xs, ys = t.sample(dist)
    inv = ~grid.transform
    cols = inv.a * xs + inv.b * ys + inv.c
    rws = inv.d * xs + inv.e * ys + inv.f
    vals = core.map_coordinates(np.nan_to_num(index, nan=0.0), [rws, cols], order=1,
                                mode="constant", cval=np.nan)
    ok = core.map_coordinates(valid.astype("float32"), [rws, cols], order=0,
                              mode="constant", cval=0.0) > 0.5
    print(f"\ntransect {t.transect_id} at ({t.x:.0f},{t.y:.0f}) dir=({t.nx:.2f},{t.ny:.2f})")
    for d, v, k in zip(dist, vals, ok):
        flag = "" if k else "  invalid"
        print(f"  {d:+7.1f} m  {v:+.3f}{flag}")
