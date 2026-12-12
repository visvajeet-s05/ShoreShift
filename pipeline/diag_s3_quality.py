"""Quality-flag breakdown for an S3 scene on the current AOI grid."""
import json
import sys
from collections import Counter

sys.path.insert(0, ".")

from pipeline.shoreline import core, extract

sid = sys.argv[1] if len(sys.argv) > 1 else "S2A_43PHK_20220108_0_L2A"
scenes = extract.scenes_index("S3")
scene = scenes[sid]
grid = extract.grid_for("S3", 10.0)
transects = extract.transects_from_geojson(
    __import__("pathlib").Path("data/processed/pilot/S3/transects.geojson"))
index, valid, cf = core.load_index_scene(scene, grid, "MNDWI")
thr = core.otsu_threshold(index[valid])
rows = core.sample_along_transects(index, valid, grid, transects, thr)
print(f"{sid} thr={thr:.4f} cloud={cf:.3f} grid={grid.width}x{grid.height}")
print(Counter(r["quality"] for r in rows))
print("n_crossings", Counter(min(r["n_crossings"], 9) for r in rows))
print("valid_frac median", sorted(r["valid_frac"] for r in rows)[len(rows) // 2])
