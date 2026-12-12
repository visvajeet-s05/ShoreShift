"""Diagnostic: render MNDWI over a whole site box at 80 m from the cached read.

Used to check where the open coast actually lies inside a configured box when
the box centre is inland. Not part of the pipeline.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pipeline.shoreline import core

ROOT = _Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def main(sid: str, scene_id: str) -> None:
    aoi = json.loads((PROC / "path_c_imagery_aoi.geojson").read_text(encoding="utf-8"))
    sites = json.loads((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8")) \
        if False else None  # noqa: F841 - sites read from config via load_sites below
    import importlib.util
    spec = importlib.util.spec_from_file_location("aoi_mod", ROOT / "pipeline" / "15_aoi_from_imagery.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    site = mod.load_sites()[sid]
    la, lo = site["lat_range"], site["lon_range"]
    bbox = (lo[0], la[0], lo[1], la[1])

    sc = core.search_sentinel2(bbox, "2025-07-10", "2025-07-12", max_cloud=100, limit=50)
    scene = next(s for s in sc if s.scene_id == scene_id)
    grid = core.make_grid(bbox, res_m=80.0)
    idx, valid, cf = core.load_index_scene(scene, grid, "MNDWI")
    vals = idx[valid]
    thr = core.otsu_threshold(vals)
    disp = np.where(valid, idx, np.nan)
    fig, ax = plt.subplots(figsize=(8, 8))
    im = ax.imshow(disp, cmap="RdBu", vmin=-0.6, vmax=0.6)
    ax.contour(valid, levels=[0.5], colors="k", linewidths=0.4)
    ax.set_title(f"{sid} box MNDWI 80 m - {scene_id} thr={thr:.3f} cloud={cf:.3f}")
    fig.colorbar(im, ax=ax, shrink=0.7)
    out = PROC / f"diag_box_{sid}.png"
    fig.savefig(out, dpi=110, bbox_inches="tight")
    print("wrote", out)


if __name__ == "__main__":
    main(_sys.argv[1], _sys.argv[2])
