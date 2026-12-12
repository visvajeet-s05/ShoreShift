import sys

sys.path.insert(0, ".")

import numpy as np

from pipeline.shoreline import core, extract

sid = "S3"
grid = extract.grid_for(sid, 10.0)
scenes = extract.scenes_index(sid)
for scene_id in ("S2A_43PHK_20220108_0_L2A", "S2B_43PHK_20230128_0_L2A"):
    sc = scenes[scene_id]
    print(scene_id, "collection", sc.collection, "boa", sc.extra.get("boa_offset_applied"))
    raw = core.read_onto_grid(sc.assets["green"], grid, dtype="float32")
    print("  raw green pct", [round(float(np.nanpercentile(raw, p)), 1)
                              for p in (1, 5, 25, 50, 75, 95, 99)])
    if "scl" in sc.assets:
        scl = core.read_onto_grid(sc.assets["scl"], grid, resampling="nearest", dtype="uint8")
        vals, counts = np.unique(scl, return_counts=True)
        print("  scl", dict(zip(vals.tolist(), counts.tolist())))
    idx, valid, cf = core.load_index_scene(sc, grid, "MNDWI")
    print("  valid frac", round(float(valid.mean()), 3), "cloud frac", round(cf, 3))
