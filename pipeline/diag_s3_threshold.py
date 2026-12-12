import sys

sys.path.insert(0, ".")

import numpy as np

from pipeline.shoreline import core, extract

sid = "S3"
grid = extract.grid_for(sid, 10.0)
scenes = extract.scenes_index(sid)
for scene_id in ("S2A_43PHK_20220108_0_L2A", "S2B_43PHK_20241029_0_L2A"):
    sc = scenes[scene_id]
    idx, valid, cf = core.load_index_scene(sc, grid, "MNDWI")
    v = idx[valid]
    thr = core.otsu_threshold(v)
    print(scene_id, "boa", sc.extra.get("boa_offset_applied"), "cloud", round(cf, 3))
    print("  n", v.size, "pct", [round(float(np.percentile(v, p)), 3)
                                 for p in (1, 5, 25, 50, 75, 95, 99)])
    print("  water frac at otsu", round(float((v > thr).mean()), 3), "thr", round(thr, 3))
    b = sc.assets
    for key in ("green", "swir1"):
        arr = core.validated_band(sc, key, grid)
        vals = arr[valid]
        print(" ", key, "pct", [round(float(np.percentile(vals, p)), 3)
                               for p in (5, 50, 95)], "min", round(float(vals.min()), 3))
