"""Path C step 45 - extraction-method sensitivity.

Runs NDWI, MNDWI and AWEI over the same transects and scenes, then measures how
much the extracted shoreline position depends on the index. This is a
consistency/sensitivity experiment, NOT an accuracy comparison: no independent
reference observations exist, so no method can be declared more accurate.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
from itertools import combinations
from pathlib import Path

import numpy as np

from pipeline.shoreline import core, extract

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "processed" / "pilot"
RESULTS = ROOT / "data" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--max-scenes", type=int, default=3)
    ap.add_argument("--indexes", default="NDWI,MNDWI,AWEI")
    ap.add_argument("--res-m", type=float, default=10.0)
    ap.add_argument("--max-cloud", type=float, default=20.0)
    args = ap.parse_args()

    sid = args.site
    tpath = PILOT / sid / "transects.geojson"
    if not tpath.exists():
        raise SystemExit(f"missing {tpath}; run 30_pilot_extract.py first")
    grid = extract.grid_for(sid, args.res_m)
    transects = extract.transects_from_geojson(tpath)
    scenes = [s for s in extract.scenes_index(sid).values()
              if (s.cloud_cover or 0) <= args.max_cloud]
    scenes.sort(key=lambda s: s.datetime_utc)
    # spread across the record
    if len(scenes) > args.max_scenes:
        idx = np.linspace(0, len(scenes) - 1, args.max_scenes).round().astype(int)
        scenes = [scenes[i] for i in sorted(set(idx.tolist()))]

    indexes = [i.strip() for i in args.indexes.split(",") if i.strip()]
    rows: list[dict] = []

    for scene in scenes:
        positions: dict[str, dict[int, float]] = {}
        thresholds: dict[str, float] = {}
        for idx_name in indexes:
            try:
                e = extract.extract(scene, grid, transects, idx_name)
            except Exception as exc:  # noqa: BLE001
                print(f"  {scene.scene_id} {idx_name} failed: {exc}")
                continue
            positions[idx_name] = {r["transect_id"]: r["position_m"]
                                   for r in e.positions if r["quality"] == "OK"}
            thresholds[idx_name] = e.threshold
        print(f"  {scene.sensor} {scene.date}: " +
              ", ".join(f"{k}={len(v)} ok" for k, v in positions.items()))

        for a, b in combinations(indexes, 2):
            if a not in positions or b not in positions:
                continue
            common = sorted(set(positions[a]) & set(positions[b]))
            if not common:
                continue
            pa = np.array([positions[a][t] for t in common])
            pb = np.array([positions[b][t] for t in common])
            stats = core.disagreement_stats(pa, pb)
            rows.append({
                "site_id": sid, "sensor": scene.sensor, "scene_id": scene.scene_id,
                "date": scene.date, "index_a": a, "index_b": b,
                "n": stats["n"],
                "mean_signed_m": round(stats["mean_signed_m"], 3),
                "median_signed_m": round(stats["median_signed_m"], 3),
                "mean_abs_m": round(stats["mean_abs_m"], 3),
                "median_abs_m": round(stats["median_abs_m"], 3),
                "rmse_m": round(stats["rmse_m"], 3),
                "threshold_a": round(thresholds.get(a, np.nan), 4),
                "threshold_b": round(thresholds.get(b, np.nan), 4),
            })

    if not rows:
        raise SystemExit("no method comparisons produced")

    out = RESULTS / f"method_sensitivity_{sid}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {out} ({len(rows)} comparisons)")

    print("\nmedian |difference| by method pair (m):")
    pairs: dict[str, list[float]] = {}
    for r in rows:
        pairs.setdefault(f"{r['index_a']} vs {r['index_b']}", []).append(r["median_abs_m"])
    for k, v in sorted(pairs.items()):
        print(f"  {k:16s} {np.median(v):8.2f}  (n scenes={len(v)})")


if __name__ == "__main__":
    main()
