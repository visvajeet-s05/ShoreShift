"""Path C step 06 - Landsat smoke test (Planetary Computer + SAS signing).

Proves the Landsat branch works with no synthetic data:
  * STAC search on `landsat-c2-l2`
  * per-asset SAS signing
  * windowed COG read, reflectance scaling, qa_pixel masking
  * MNDWI + Otsu

Writes data/logs/smoke_landsat_<stamp>.json and data/processed/smoke_landsat_preview.png.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import json
import time

import numpy as np

from pipeline.shoreline import core

ROOT = core.ROOT


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", default="77.85,8.25,78.20,8.55")
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2024-06-30")
    ap.add_argument("--res-m", type=float, default=30.0)
    args = ap.parse_args()

    bbox = tuple(float(v) for v in args.bbox.split(","))
    t0 = time.time()
    print(f"searching Landsat over bbox={bbox} {args.start}..{args.end}", flush=True)
    scenes = core.search_landsat(bbox, args.start, args.end, max_cloud=20.0,
                                 platforms=("landsat-8", "landsat-9"))
    if not scenes:
        raise SystemExit("no Landsat scenes returned by Planetary Computer")
    scene = scenes[0]
    print(f"scene {scene.scene_id} {scene.date} cloud={scene.cloud_cover} "
          f"assets={sorted(scene.assets)}", flush=True)

    grid = core.make_grid(bbox, res_m=args.res_m)
    print(f"grid {grid.width}x{grid.height} {grid.crs}", flush=True)

    index, valid, cloud_frac = core.load_index_scene(scene, grid, "MNDWI")
    vals = index[valid]
    if vals.size < 500:
        raise SystemExit("too few usable pixels after masking")
    thr = core.otsu_threshold(vals)
    water_fraction = float(np.mean(valid & (index > thr)))

    report = {
        "run_timestamp_utc": core.utc_stamp(),
        "bbox_wgs84": list(bbox),
        "scene": {**scene.to_row(), "assets": scene.assets},
        "grid": {"width": grid.width, "height": grid.height, "crs": str(grid.crs)},
        "usable_pixel_fraction": round(float(valid.mean()), 4),
        "cloud_fraction_aoi": round(cloud_frac, 4),
        "mndwi_usable": {
            "min": round(float(np.min(vals)), 4),
            "median": round(float(np.median(vals)), 4),
            "max": round(float(np.max(vals)), 4),
            "p01": round(float(np.percentile(vals, 1)), 4),
            "p99": round(float(np.percentile(vals, 99)), 4),
            "otsu_threshold": round(thr, 5),
        },
        "water_fraction_of_usable": round(water_fraction, 4),
        "elapsed_seconds": round(time.time() - t0, 1),
        "status": "OK",
    }
    log = ROOT / "data" / "logs" / f"smoke_landsat_{core.utc_stamp()}.json"
    core.write_json(log, report)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    ax[0].imshow(np.where(valid, index, np.nan), cmap="RdBu", vmin=-0.7, vmax=0.7)
    ax[0].set_title("MNDWI (qa_pixel masked)")
    ax[1].imshow(valid & (index > thr), cmap="Blues")
    ax[1].set_title(f"water mask, Otsu={thr:.3f}")
    fig.suptitle(f"{scene.scene_id} {scene.date}")
    out = ROOT / "data" / "processed" / "smoke_landsat_preview.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    plt.close(fig)

    print(json.dumps(report["mndwi_usable"], indent=2))
    print(f"usable={report['usable_pixel_fraction']} cloud={report['cloud_fraction_aoi']} "
          f"water={report['water_fraction_of_usable']} in {report['elapsed_seconds']}s")
    print(f"wrote {log}\nwrote {out}")


if __name__ == "__main__":
    main()
