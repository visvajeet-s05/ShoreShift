"""Path C step 40 - cross-sensor consistency experiment.

Uses the temporal pairs from 20_scene_manifest.py and the transects produced by
30_pilot_extract.py. For each Landsat/Sentinel-2 pair it extracts shoreline
positions on the SAME transects and computes disagreement statistics.

Outputs:
  data/results/cross_sensor_metrics.csv        one row per scene pair
  data/results/cross_sensor_transects.csv      per-transect disagreement
  data/processed/cross_sensor/<site>/<pair>.csv
  docs artifacts are generated separately from these tables
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
from pathlib import Path

import numpy as np

from pipeline.shoreline import core, extract

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data" / "processed" / "path_c_temporal_pairs.csv"
PILOT = ROOT / "data" / "processed" / "pilot"
RESULTS = ROOT / "data" / "results"
OUT = ROOT / "data" / "processed" / "cross_sensor"
RESULTS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)


MAX_CLOUD_FRACTION_ACCEPT = 0.60

METRIC_FIELDS = [
    "site_id", "index", "landsat_scene", "landsat_date", "landsat_cloud_pct",
    "landsat_cloud_fraction_aoi", "sentinel2_scene", "sentinel2_date",
    "sentinel2_cloud_pct", "sentinel2_cloud_fraction_aoi", "date_separation_days",
    "transects_compared", "mean_signed_m", "median_signed_m", "mean_abs_m",
    "median_abs_m", "rmse_m", "sd_m", "p05_m", "p95_m", "landsat_threshold",
    "sentinel2_threshold", "status",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--index", default="MNDWI", choices=list(core.INDEX_REQUIREMENTS))
    ap.add_argument("--max-pairs", type=int, default=10)
    ap.add_argument("--res-m", type=float, default=10.0)
    args = ap.parse_args()

    sid = args.site
    tpath = PILOT / sid / "transects.geojson"
    if not tpath.exists():
        raise SystemExit(f"missing {tpath}; run 30_pilot_extract.py --site {sid} first")
    grid = extract.grid_for(sid, args.res_m)
    transects = extract.transects_from_geojson(tpath)
    scenes = extract.scenes_index(sid)

    rows = [r for r in csv.DictReader(PAIRS.open(encoding="utf-8")) if r["site_id"] == sid]
    rows.sort(key=lambda r: float(r["date_separation_days"]))
    rows = rows[: args.max_pairs]
    if not rows:
        raise SystemExit(f"no temporal pairs for {sid}; widen --pair-days in step 20")

    outdir = OUT / sid
    outdir.mkdir(parents=True, exist_ok=True)
    metric_rows: list[dict] = []
    per_transect_all: list[dict] = []

    for i, pair in enumerate(rows):
        ls_id, s2_id = pair["landsat_scene"], pair["sentinel2_scene"]
        if ls_id not in scenes or s2_id not in scenes:
            print(f"  [{i + 1}] missing scene in manifest; skipping {ls_id} / {s2_id}")
            continue
        ls_scene, s2_scene = scenes[ls_id], scenes[s2_id]
        print(f"  [{i + 1}/{len(rows)}] {sid} {ls_scene.date} (L) vs {s2_scene.date} (S2) "
              f"sep={pair['date_separation_days']} d", flush=True)
        try:
            e_ls = extract.extract(ls_scene, grid, transects, args.index)
            e_s2 = extract.extract(s2_scene, grid, transects, args.index)
        except Exception as exc:  # noqa: BLE001
            print(f"    extraction failed: {exc}")
            metric_rows.append({"site_id": sid, "index": args.index,
                                "landsat_scene": ls_id, "sentinel2_scene": s2_id,
                                "landsat_date": ls_scene.date,
                                "sentinel2_date": s2_scene.date,
                                "date_separation_days": float(pair["date_separation_days"]),
                                "status": f"EXTRACTION_FAILED: {exc}"})
            continue

        if max(e_ls.cloud_fraction, e_s2.cloud_fraction) > MAX_CLOUD_FRACTION_ACCEPT:
            print(f"    skipped: AOI cloud fraction "
                  f"{e_ls.cloud_fraction:.2f} / {e_s2.cloud_fraction:.2f}")
            metric_rows.append({
                "site_id": sid, "index": args.index,
                "landsat_scene": ls_id, "landsat_date": ls_scene.date,
                "sentinel2_scene": s2_id, "sentinel2_date": s2_scene.date,
                "date_separation_days": float(pair["date_separation_days"]),
                "landsat_cloud_fraction_aoi": round(e_ls.cloud_fraction, 4),
                "sentinel2_cloud_fraction_aoi": round(e_s2.cloud_fraction, 4),
                "status": "SKIPPED_CLOUDY_AOI",
            })
            continue

        pos_ls = np.array([r["position_m"] for r in e_ls.positions], dtype=float)
        pos_s2 = np.array([r["position_m"] for r in e_s2.positions], dtype=float)
        q_ls = [r["quality"] for r in e_ls.positions]
        q_s2 = [r["quality"] for r in e_s2.positions]
        ok = np.array([a == "OK" and b == "OK" for a, b in zip(q_ls, q_s2)])

        stats = core.disagreement_stats(pos_s2[ok], pos_ls[ok])
        metric = {
            "site_id": sid,
            "index": args.index,
            "landsat_scene": ls_id,
            "landsat_date": ls_scene.date,
            "landsat_cloud_pct": ls_scene.cloud_cover,
            "landsat_cloud_fraction_aoi": round(e_ls.cloud_fraction, 4),
            "sentinel2_scene": s2_id,
            "sentinel2_date": s2_scene.date,
            "sentinel2_cloud_pct": s2_scene.cloud_cover,
            "sentinel2_cloud_fraction_aoi": round(e_s2.cloud_fraction, 4),
            "date_separation_days": float(pair["date_separation_days"]),
            "transects_compared": stats.get("n", 0),
            "mean_signed_m": round(stats.get("mean_signed_m", np.nan), 3),
            "median_signed_m": round(stats.get("median_signed_m", np.nan), 3),
            "mean_abs_m": round(stats.get("mean_abs_m", np.nan), 3),
            "median_abs_m": round(stats.get("median_abs_m", np.nan), 3),
            "rmse_m": round(stats.get("rmse_m", np.nan), 3),
            "sd_m": round(stats.get("sd_m", np.nan), 3),
            "p05_m": round(stats.get("p05_m", np.nan), 3),
            "p95_m": round(stats.get("p95_m", np.nan), 3),
            "landsat_threshold": round(e_ls.threshold, 4),
            "sentinel2_threshold": round(e_s2.threshold, 4),
            "status": "OK" if stats.get("n", 0) >= 10 else "TOO_FEW_COMMON_TRANSECTS",
        }
        metric_rows.append(metric)

        ll = core.transect_lonlat(transects, grid)
        with (outdir / f"{ls_scene.date}_L8L9_vs_S2.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["transect_id", "lon", "lat", "landsat_m",
                                              "sentinel2_m", "disagreement_m", "ok",
                                              "landsat_gradient", "sentinel2_gradient",
                                              "landsat_valid_frac", "sentinel2_valid_frac"])
            w.writeheader()
            for t in transects:
                a = pos_ls[t.transect_id]
                b = pos_s2[t.transect_id]
                d = b - a
                rl = e_ls.positions[t.transect_id]
                rs = e_s2.positions[t.transect_id]
                w.writerow({"transect_id": t.transect_id,
                            "lon": ll[t.transect_id, 0], "lat": ll[t.transect_id, 1],
                            "landsat_m": a, "sentinel2_m": b,
                            "disagreement_m": d, "ok": bool(ok[t.transect_id]),
                            "landsat_gradient": rl["gradient"],
                            "sentinel2_gradient": rs["gradient"],
                            "landsat_valid_frac": rl["valid_frac"],
                            "sentinel2_valid_frac": rs["valid_frac"]})
                per_transect_all.append({
                    "site_id": sid, "landsat_scene": ls_id, "sentinel2_scene": s2_id,
                    "landsat_date": ls_scene.date, "sentinel2_date": s2_scene.date,
                    "transect_id": t.transect_id, "lon": ll[t.transect_id, 0],
                    "lat": ll[t.transect_id, 1], "landsat_m": a, "sentinel2_m": b,
                    "disagreement_m": d, "ok": bool(ok[t.transect_id]),
                    "landsat_gradient": rl["gradient"], "sentinel2_gradient": rs["gradient"],
                    "landsat_valid_frac": rl["valid_frac"],
                    "sentinel2_valid_frac": rs["valid_frac"],
                })

    if metric_rows:
        path = RESULTS / f"cross_sensor_metrics_{sid}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=METRIC_FIELDS)
            w.writeheader()
            w.writerows(metric_rows)
        print(f"\nwrote {path}")

    if per_transect_all:
        path = RESULTS / f"cross_sensor_transects_{sid}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(per_transect_all[0]))
            w.writeheader()
            w.writerows(per_transect_all)
        print(f"wrote {path}")

    ok_rows = [m for m in metric_rows if m.get("status") == "OK"]
    if ok_rows:
        print("\nCross-sensor summary")
        print(f"  pairs compared      : {len(ok_rows)}")
        print(f"  median |diff| (m)   : {np.median([m['median_abs_m'] for m in ok_rows]):.2f}")
        print(f"  median RMSE (m)     : {np.median([m['rmse_m'] for m in ok_rows]):.2f}")


if __name__ == "__main__":
    main()
