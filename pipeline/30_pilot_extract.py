"""Path C step 30 - real shoreline extraction pilot on actual imagery.

For one verified site:
  * pick eligible scenes from the live STAC manifest
  * read the index bands onto a common metric grid
  * Otsu water/land threshold, cloud/shadow masked
  * build stable seaward-oriented transects from the extracted water body
  * sub-pixel shoreline position per transect per scene
  * persist water masks, previews, position tables and provenance

Outputs (per site):
  data/processed/pilot/<site>/water_mask_<scene>.tif
  data/processed/pilot/<site>/preview_<scene>.png
  data/processed/pilot/<site>/positions_<scene>.csv
  data/processed/pilot/<site>/transects.geojson
  data/processed/pilot/<site>/shoreline_positions_all.csv
  data/logs/pilot_<site>_<stamp>.json
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.crs import CRS
from rasterio.transform import Affine
from shapely.geometry import shape

from pipeline.shoreline import core, extract

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "data" / "manifests"
PILOT = ROOT / "data" / "processed" / "pilot"
LOGS = ROOT / "data" / "logs"


def load_site(sid: str):
    """AOI polygon and transect baseline (imagery-derived when available)."""
    return extract.load_verified(sid)


# A shoreline is only written when the threshold is physically plausible for the
# index and enough transects actually cross water. One hazy or mostly-water scene
# can otherwise shift the Otsu cut far below the land/water separation and turn
# almost every transect into "no crossing" or into a bogus position.
THRESHOLD_RANGE = {
    "NDWI": (-0.55, 0.80),
    "MNDWI": (-0.45, 0.80),
    "AWEI": (-0.60, 0.80),
}
MIN_TRANSECT_OK_FRACTION = 0.50


def scenes_from_manifest(sid: str) -> list[core.Scene]:
    path = MANIFESTS / f"scene_manifest_{sid}.json"
    if not path.exists():
        raise SystemExit(f"missing {path}; run 20_scene_manifest.py first")
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[core.Scene] = []
    for key in ("sentinel2", "landsat"):
        for r in data.get(key, []):
            out.append(core.Scene(
                sensor=r["sensor"], scene_id=r["scene_id"], datetime_utc=r["datetime_utc"],
                cloud_cover=r.get("cloud_cover_pct"), assets=r["assets"],
                collection=r["collection"], endpoint=r["endpoint"],
                extra={"boa_offset_applied": r.get("boa_offset_applied"),
                       "scene_bbox": r.get("scene_bbox")},
            ))
    out.sort(key=lambda s: s.datetime_utc)
    return out


def usable_for(scene: core.Scene, index: str, aoi) -> bool:
    """A scene can be extracted only if it has the bands and covers the AOI.

    Coverage must be near-complete: an edge-of-swath scene that clips half the
    corridor would silently shift the transect statistics.
    """
    if set(core.INDEX_REQUIREMENTS[index]) - set(scene.assets):
        return False
    sb = scene.extra.get("scene_bbox")
    if not sb:
        return True
    b = aoi.bounds
    area = (b[2] - b[0]) * (b[3] - b[1])
    if area <= 0:
        return False
    ix = max(0.0, min(sb[2], b[2]) - max(sb[0], b[0]))
    iy = max(0.0, min(sb[3], b[3]) - max(sb[1], b[1]))
    return (ix * iy) / area >= 0.95


def select_even(scenes: list[core.Scene], n: int) -> list[core.Scene]:
    if len(scenes) <= n:
        return scenes
    idx = np.linspace(0, len(scenes) - 1, n).round().astype(int)
    return [scenes[i] for i in sorted(set(idx.tolist()))]


def save_mask(path: Path, mask: np.ndarray, grid: core.Grid) -> None:
    with rasterio.open(
        path, "w", driver="GTiff", height=grid.height, width=grid.width, count=1,
        dtype="uint8", crs=grid.crs, transform=grid.transform, compress="deflate",
    ) as ds:
        ds.write(mask.astype("uint8"), 1)


def save_preview(path: Path, index: np.ndarray, mask: np.ndarray, positions: list[dict],
                 transects, grid: core.Grid, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(14, 6), constrained_layout=True)
    ext = [grid.transform.c, grid.transform.c + grid.transform.a * grid.width,
           grid.transform.f + grid.transform.e * grid.height, grid.transform.f]
    im = ax[0].imshow(index, cmap="RdBu", vmin=-0.7, vmax=0.7, extent=ext)
    ax[0].set_title("water index")
    fig.colorbar(im, ax=ax[0], shrink=0.8)
    ax[1].imshow(mask, cmap="Blues", extent=ext)
    ax[1].set_title("water mask (after cloud masking)")
    for r in positions:
        if not np.isfinite(r["position_m"]) or r["quality"] != "OK":
            continue
        t = transects[r["transect_id"]]
        x, y = t.point_at(r["position_m"])
        tr = Transformer.from_crs(grid.crs, "EPSG:4326", always_xy=True)
        ax[1].plot(x, y, "r.", ms=3)
    for a in ax:
        a.set_aspect("equal")
        a.set_xlabel("easting (m)")
    fig.suptitle(title)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def read_transform(grid: core.Grid) -> tuple[CRS, Affine]:
    return grid.crs, grid.transform


def baseline_to_xy(baseline, grid: core.Grid) -> np.ndarray:
    tr = Transformer.from_crs(core.WGS84, grid.crs, always_xy=True)
    xs, ys = tr.transform(*zip(*list(baseline.coords)))
    return np.column_stack([xs, ys])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--index", default="MNDWI", choices=list(core.INDEX_REQUIREMENTS))
    ap.add_argument("--max-scenes", type=int, default=8)
    ap.add_argument("--sensor", default="", help="filter: sentinel-2 | landsat")
    ap.add_argument("--year-start", default="")
    ap.add_argument("--year-end", default="")
    ap.add_argument("--spacing-m", type=float, default=100.0)
    ap.add_argument("--res-m", type=float, default=10.0)
    ap.add_argument("--max-cloud", type=float, default=25.0)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    sid = args.site
    outdir = PILOT / sid
    outdir.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    aoi, baseline = load_site(sid)
    grid = core.make_grid(tuple(aoi.bounds), res_m=args.res_m)
    baseline_xy = baseline_to_xy(baseline, grid)

    scenes = scenes_from_manifest(sid)
    if args.sensor:
        scenes = [s for s in scenes if s.sensor == args.sensor]
    if args.year_start:
        scenes = [s for s in scenes if s.date >= args.year_start]
    if args.year_end:
        scenes = [s for s in scenes if s.date <= args.year_end]
    scenes = [s for s in scenes if (s.cloud_cover or 0) <= args.max_cloud]
    scenes = [s for s in scenes if usable_for(s, args.index, aoi)]
    scenes = select_even(scenes, args.max_scenes)
    if not scenes:
        raise SystemExit("no eligible scenes for the requested filters")
    print(f"{sid}: {len(scenes)} scenes selected for {args.index} extraction")

    log = {"site_id": sid, "index": args.index, "grid_res_m": args.res_m,
           "grid_shape": [grid.height, grid.width], "crs": str(grid.crs),
           "aoi_bounds_wgs84": list(aoi.bounds), "run_timestamp_utc": core.utc_stamp(),
           "scenes": []}

    transects = None
    all_rows: list[dict] = []
    previewed_sensors: set[str] = set()

    for i, scene in enumerate(scenes):
        print(f"  [{i + 1}/{len(scenes)}] {scene.sensor} {scene.scene_id} "
              f"{scene.date} cloud={scene.cloud_cover}", flush=True)
        index, valid, cloud_frac = core.load_index_scene(scene, grid, args.index)
        vals = index[valid]
        if cloud_frac > 0.60:
            print(f"    skipped: AOI cloud fraction {cloud_frac:.2f}")
            log["scenes"].append({"scene_id": scene.scene_id, "sensor": scene.sensor,
                                  "date": scene.date, "status": "SKIPPED_CLOUDY_AOI",
                                  "cloud_fraction_aoi": round(cloud_frac, 4)})
            continue
        if vals.size < 500:
            print("    skipped: too few usable pixels after cloud masking")
            log["scenes"].append({"scene_id": scene.scene_id, "status": "SKIPPED_TOO_FEW_PIXELS",
                                  "cloud_fraction": cloud_frac})
            continue
        thr = core.otsu_threshold(vals)
        lo, hi = THRESHOLD_RANGE.get(args.index, (-1.0, 1.0))
        if not (lo <= thr <= hi):
            print(f"    skipped: Otsu threshold {thr:.4f} outside plausible "
                  f"{args.index} range [{lo}, {hi}]")
            log["scenes"].append({"scene_id": scene.scene_id, "sensor": scene.sensor,
                                  "date": scene.date, "status": "SKIPPED_IMPLAUSIBLE_THRESHOLD",
                                  "otsu_threshold": round(thr, 5),
                                  "threshold_range": [lo, hi],
                                  "cloud_fraction_aoi": round(cloud_frac, 4)})
            continue

        if transects is None:
            water_pts = core.water_reference_points(index, valid, grid, thr)
            transects = core.build_transects(baseline_xy, args.spacing_m,
                                             seaward_reference=water_pts)
            gj = core.transects_to_geojson(transects, grid)
            core.write_json(outdir / "transects.geojson", gj)
            print(f"    built {len(transects)} transects (seaward-oriented from water body)")

        positions = core.sample_along_transects(index, valid, grid, transects, thr,
                                                auto_orient=False)
        n_ok = sum(1 for r in positions if r["quality"] == "OK")
        n_gap = sum(1 for r in positions if r["quality"] == "OK" and r.get("gap_m", 0.0) > 0.0)
        print(f"    threshold={thr:.4f} cloud_frac={cloud_frac:.3f} usable={n_ok}/{len(positions)}"
              + (f" ({n_gap} across a masked surf gap)" if n_gap else ""))
        if len(positions) and n_ok / len(positions) < MIN_TRANSECT_OK_FRACTION:
            print(f"    skipped: only {n_ok}/{len(positions)} transects produced a "
                  f"clean crossing (< {MIN_TRANSECT_OK_FRACTION:.0%})")
            log["scenes"].append({"scene_id": scene.scene_id, "sensor": scene.sensor,
                                  "date": scene.date,
                                  "status": "SKIPPED_TOO_FEW_CROSSINGS",
                                  "otsu_threshold": round(thr, 5),
                                  "transects_ok": n_ok, "transects_total": len(positions),
                                  "cloud_fraction_aoi": round(cloud_frac, 4)})
            continue

        mask = (valid & (index > thr)).astype("uint8")
        save_mask(outdir / f"water_mask_{scene.scene_id}.tif", mask, grid)
        # one preview per sensor plus the first few scenes: enough to inspect the
        # mask and the transect hits without writing a figure for every scene
        if i < 3 or scene.sensor not in previewed_sensors:
            previewed_sensors.add(scene.sensor)
            save_preview(outdir / f"preview_{scene.scene_id}.png", index, mask, positions,
                         transects, grid,
                         f"{sid} {scene.sensor} {scene.date} {args.index} thr={thr:.3f}")

        ll = core.transect_lonlat(transects, grid)

        # vector shoreline through the accepted transect positions
        tr_ll = Transformer.from_crs(grid.crs, core.WGS84, always_xy=True)
        pts = []
        for r in sorted(positions, key=lambda z: z["transect_id"]):
            if r["quality"] != "OK" or not np.isfinite(r["position_m"]):
                continue
            x, y = transects[r["transect_id"]].point_at(r["position_m"])
            pts.append(list(tr_ll.transform(x, y)))
        if len(pts) >= 2:
            core.write_json(outdir / f"shoreline_{scene.scene_id}.geojson", {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "properties": {
                        "site_id": sid, "sensor": scene.sensor,
                        "scene_id": scene.scene_id, "date": scene.date,
                        "cloud_cover_pct": scene.cloud_cover,
                        "index": args.index, "otsu_threshold": round(thr, 5),
                        "n_points": len(pts), "quality": "accepted_transects_only",
                        "crs": "EPSG:4326",
                        "method": "sub-pixel transect intersection of the Otsu water mask",
                    },
                    "geometry": {"type": "LineString", "coordinates": pts},
                }],
            })
        with (outdir / f"positions_{scene.scene_id}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["transect_id", "position_m", "quality",
                                              "n_crossings", "gradient", "valid_frac",
                                              "gap_m", "lon", "lat", "threshold", "index",
                                              "sensor", "scene_id", "date", "cloud_cover_pct",
                                              "cloud_fraction_aoi"])
            w.writeheader()
            for r in positions:
                r2 = dict(r)
                r2.update({"lon": ll[r["transect_id"], 0], "lat": ll[r["transect_id"], 1],
                           "threshold": thr, "index": args.index, "sensor": scene.sensor,
                           "scene_id": scene.scene_id, "date": scene.date,
                           "cloud_cover_pct": scene.cloud_cover,
                           "cloud_fraction_aoi": cloud_frac})
                w.writerow(r2)
                all_rows.append(r2)

        log["scenes"].append({
            "scene_id": scene.scene_id, "sensor": scene.sensor, "date": scene.date,
            "cloud_cover_pct": scene.cloud_cover, "status": "EXTRACTED",
            "otsu_threshold": thr, "cloud_fraction_aoi": cloud_frac,
            "transects_ok": n_ok, "transects_total": len(positions),
            "transects_across_gap": n_gap,
            "assets": scene.assets,
        })

    if all_rows:
        all_path = outdir / "shoreline_positions_all.csv"
        with all_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0]))
            w.writeheader()
            w.writerows(all_rows)
        print(f"\nwrote {all_path} ({len(all_rows)} transect observations)")

    log_path = LOGS / f"pilot_{sid}_{core.utc_stamp()}.json"
    core.write_json(log_path, log)
    print(f"wrote {log_path}")

    ok = [r for r in all_rows if r["quality"] == "OK"]
    extracted = sum(1 for s in log["scenes"] if s.get("status") == "EXTRACTED")
    skipped = len(log["scenes"]) - extracted
    print(f"\nSummary {sid}: {extracted} scenes extracted"
          + (f", {skipped} skipped" if skipped else "")
          + f"; {len(ok)}/{len(all_rows)} transect observations usable")


if __name__ == "__main__":
    main()
