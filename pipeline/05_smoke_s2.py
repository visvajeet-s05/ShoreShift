"""Path C step 05 - real-imagery smoke test.

Proves the core library can, with no synthetic data:
  * query Earth Search for a real Sentinel-2 L2A scene over a configured bbox
  * read green/nir/swir16/scl COGs through /vsicurl onto a metric grid
  * convert to surface reflectance, mask clouds, compute MNDWI
  * threshold and report water fraction

Writes data/logs/smoke_s2_<stamp>.json and data/processed/smoke_s2_preview.png.
Exits non-zero if any stage fails, so it is usable as a CI-style gate.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import json
import time
from datetime import datetime, timezone

import numpy as np

from pipeline.shoreline import core

ROOT = core.ROOT


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", default="77.85,8.25,78.20,8.55", help="lon0,lat0,lon1,lat1")
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2024-06-30")
    ap.add_argument("--res-m", type=float, default=30.0)
    args = ap.parse_args()

    bbox = tuple(float(v) for v in args.bbox.split(","))
    t0 = time.time()
    print(f"searching Sentinel-2 over bbox={bbox} {args.start}..{args.end}", flush=True)
    scenes = core.search_sentinel2(bbox, args.start, args.end, max_cloud=15.0, limit=100)
    if not scenes:
        raise SystemExit("no scenes returned by Earth Search")
    scene = scenes[0]
    print(f"scene {scene.scene_id} {scene.date} cloud={scene.cloud_cover}", flush=True)

    grid = core.make_grid(bbox, res_m=args.res_m)
    print(f"grid {grid.width}x{grid.height} {grid.crs} at {args.res_m} m", flush=True)

    index, valid, cloud_frac = core.load_index_scene(scene, grid, "MNDWI")
    vals = index[valid]
    if vals.size < 500:
        raise SystemExit("too few usable pixels")
    thr = core.otsu_threshold(vals)
    water_fraction = float(np.mean(valid & (index > thr)))

    report = {
        "run_timestamp_utc": core.utc_stamp(),
        "bbox_wgs84": list(bbox),
        "scene": {**scene.to_row(), "assets": scene.assets},
        "grid": {"width": grid.width, "height": grid.height, "crs": str(grid.crs),
                 "res_m": args.res_m},
        "usable_pixel_fraction": round(float(valid.mean()), 4),
        "cloud_fraction_aoi": round(cloud_frac, 4),
        "mndwi": {
            "min": round(float(np.nanmin(index)), 4),
            "median": round(float(np.nanmedian(index)), 4),
            "max": round(float(np.nanmax(index)), 4),
            "otsu_threshold": round(thr, 5),
        },
        "water_fraction_of_usable": round(water_fraction, 4),
        "elapsed_seconds": round(time.time() - t0, 1),
        "status": "OK",
    }
    log = ROOT / "data" / "logs" / f"smoke_s2_{core.utc_stamp()}.json"
    core.write_json(log, report)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    ax[0].imshow(np.where(valid, index, np.nan), cmap="RdBu", vmin=-0.7, vmax=0.7)
    ax[0].set_title("MNDWI (cloud-masked)")
    ax[1].imshow(valid & (index > thr), cmap="Blues")
    ax[1].set_title(f"water mask, Otsu={thr:.3f}")
    fig.suptitle(f"{scene.scene_id} {scene.date}")
    out = ROOT / "data" / "processed" / "smoke_s2_preview.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    plt.close(fig)

    print(json.dumps(report["mndwi"], indent=2))
    print(f"usable={report['usable_pixel_fraction']} cloud={report['cloud_fraction_aoi']} "
          f"water={report['water_fraction_of_usable']} in {report['elapsed_seconds']}s")
    print(f"wrote {log}\nwrote {out}")


if __name__ == "__main__":
    main()
