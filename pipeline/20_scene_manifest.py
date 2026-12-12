"""Path C step 20 - build real satellite scene inventories for verified AOIs.

Reads data/processed/path_c_imagery_aoi.geojson (the corridor built in step 15),
queries Earth Search (Sentinel-2 L2A) and Planetary Computer (Landsat C2 L2),
and writes:

  data/processed/path_c_scene_inventory.csv   one row per scene
  data/processed/path_c_scene_summary.csv     site x sensor counts
  data/processed/path_c_temporal_pairs.csv    Landsat/Sentinel-2 pairs <= N days
  data/manifests/scene_manifest_<site>.json   asset hrefs + provenance

Every identifier, date and cloud value comes from the live STAC response.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from shapely.geometry import shape

from pipeline.shoreline import core

ROOT = Path(__file__).resolve().parents[1]
IMAGERY_AOI = ROOT / "data" / "processed" / "path_c_imagery_aoi.geojson"
OUT = ROOT / "data" / "processed"
MANIFESTS = ROOT / "data" / "manifests"
OUT.mkdir(parents=True, exist_ok=True)
MANIFESTS.mkdir(parents=True, exist_ok=True)


def load_aois() -> dict[str, dict]:
    """Corridors and reference provenance from the imagery-derived AOI."""
    if not IMAGERY_AOI.exists():
        raise SystemExit(f"missing {IMAGERY_AOI}; run 15_aoi_from_imagery.py first")
    gj = json.loads(IMAGERY_AOI.read_text(encoding="utf-8"))
    aois: dict[str, dict] = {}
    for feat in gj["features"]:
        p = feat["properties"]
        if p.get("kind") != "aoi":
            continue
        sid = p["site_id"]
        geom = shape(feat["geometry"])
        aois[sid] = {"bbox": tuple(round(v, 6) for v in geom.bounds),
                     "baseline_source": p.get("source", ""),
                     "reference_scene": p.get("reference_scene", ""),
                     "reference_date": p.get("reference_date", "")}
    if not aois:
        raise SystemExit(f"no 'aoi' features in {IMAGERY_AOI}")
    return aois


def scene_eligibility(scene: core.Scene, bbox: tuple[float, ...]) -> tuple[bool, str]:
    """Whether a scene can be used for extraction over this AOI.

    The scene footprint must contain at least 95% of the AOI (a STAC search
    returns scenes that merely intersect the search box, and an edge-of-swath
    scene gives no data over most of a small corridor), and every band the index
    needs must be present.
    """
    sb = scene.extra.get("scene_bbox")
    if sb:
        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
        if area <= 0:
            return False, "degenerate AOI box"
        ix = max(0.0, min(sb[2], bbox[2]) - max(sb[0], bbox[0]))
        iy = max(0.0, min(sb[3], bbox[3]) - max(sb[1], bbox[1]))
        frac = (ix * iy) / area
        if frac < 0.95:
            return False, f"scene footprint covers {frac:.0%} of AOI"
    missing = sorted(set(core.INDEX_REQUIREMENTS["MNDWI"]) - set(scene.assets))
    if missing:
        return False, "missing required bands: " + ",".join(missing)
    return True, ""


def merge_rows(path: Path, rows: list[dict], fields: list[str], wanted: set[str],
               sort_key=None) -> list[dict]:
    """Write `rows`, keeping rows for sites not in `wanted` from an existing file.

    A single-site inventory run (`--sites S4`) must not erase the other sites'
    scenes, summaries or pairs.
    """
    keep: list[dict] = []
    if path.exists():
        try:
            with path.open(encoding="utf-8") as f:
                keep = [r for r in csv.DictReader(f) if r.get("site_id") not in wanted]
        except Exception:  # noqa: BLE001 - an unreadable old file is replaced
            keep = []
    merged = keep + rows
    if sort_key is not None:
        merged.sort(key=sort_key)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(merged)
    return merged


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--max-cloud", type=float, default=30.0)
    ap.add_argument("--pair-days", type=int, default=3)
    ap.add_argument("--sites", default="")
    args = ap.parse_args()

    aois = load_aois()
    wanted = [s.strip() for s in args.sites.split(",") if s.strip()] or sorted(aois)

    inventory_rows: list[dict] = []
    summary_rows: list[dict] = []
    all_s2: dict[str, list[core.Scene]] = {}
    all_ls: dict[str, list[core.Scene]] = {}
    eligible_ids: set[str] = set()

    for sid in wanted:
        aoi = aois[sid]
        bbox = aoi["bbox"]
        print(f"\n{sid} AOI bbox={bbox} reference={aoi['reference_scene']} "
              f"{aoi['reference_date']}", flush=True)

        s2: list[core.Scene] = []
        ls: list[core.Scene] = []
        status = "SUCCESS"
        for attempt in range(3):
            try:
                s2 = core.search_sentinel2(bbox, args.start, args.end, args.max_cloud)
                ls = core.search_landsat(
                    bbox, args.start, args.end, args.max_cloud,
                    platforms=("landsat-5", "landsat-7", "landsat-8", "landsat-9"))
                status = "SUCCESS"
                break
            except Exception as exc:  # noqa: BLE001 - one site must not stop the run
                status = f"QUERY_FAILED: {type(exc).__name__}"
                print(f"  query attempt {attempt + 1} failed: {type(exc).__name__}: {exc}",
                      flush=True)
                if attempt < 2:
                    time.sleep(20.0 * (attempt + 1))
        all_s2[sid], all_ls[sid] = s2, ls
        print(f"  Sentinel-2 scenes : {len(s2)} ({status})")
        print(f"  Landsat scenes    : {len(ls)}")

        for scene_list, label in ((s2, "Sentinel-2"), (ls, "Landsat")):
            clouds = [s.cloud_cover for s in scene_list if s.cloud_cover is not None]
            summary_rows.append({
                "site_id": sid,
                "sensor_family": label,
                "scene_count": len(scene_list),
                "first_date": scene_list[0].date if scene_list else "",
                "last_date": scene_list[-1].date if scene_list else "",
                "median_cloud_pct": round(float(np.median(clouds)), 2) if clouds else "",
                "aoi_bbox_wgs84": ",".join(f"{v:.6f}" for v in bbox),
                "search_start": args.start,
                "search_end": args.end,
                "max_cloud_filter_pct": args.max_cloud,
                "query_status": (status if scene_list
                                 else ("EMPTY_RESULT" if status == "SUCCESS" else status)),
                "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            })

        for s in s2 + ls:
            row = s.to_row()
            eligible, reason = scene_eligibility(s, bbox)
            if eligible:
                eligible_ids.add(f"{sid}|{s.scene_id}")
            row.update({
                "site_id": sid,
                "aoi_bbox_wgs84": ",".join(f"{v:.6f}" for v in bbox),
                "pilot_eligible": eligible,
                "rejection_reason": reason,
                "asset_count": len(s.assets),
            })
            inventory_rows.append(row)

        core.write_json(MANIFESTS / f"scene_manifest_{sid}.json", {
            "site_id": sid,
            "aoi_bbox_wgs84": bbox,
            "aoi_label": f"{aoi['baseline_source']} {aoi['reference_scene']}",
            "search_window": [args.start, args.end],
            "max_cloud_pct": args.max_cloud,
            "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "sentinel2": [{**s.to_row(), "assets": s.assets,
                           "boa_offset_applied": s.extra.get("boa_offset_applied"),
                           "scene_bbox": s.extra.get("scene_bbox")}
                          for s in s2],
            "landsat": [{**s.to_row(), "assets": s.assets,
                         "scene_bbox": s.extra.get("scene_bbox")} for s in ls],
        })

    # ---- inventory CSV ---------------------------------------------------- #
    fields = ["site_id", "sensor", "scene_id", "datetime_utc", "date", "cloud_cover_pct",
              "collection", "endpoint", "aoi_bbox_wgs84", "pilot_eligible",
              "rejection_reason", "asset_count"]
    inv_path = OUT / "path_c_scene_inventory.csv"
    inv_all = merge_rows(inv_path, inventory_rows, fields, set(wanted),
                         sort_key=lambda r: (r.get("site_id", ""), r.get("sensor", ""),
                                             r.get("datetime_utc", "")))
    print(f"\nwrote {inv_path} ({len(inv_all)} scenes)")

    sum_path = OUT / "path_c_scene_summary.csv"
    summary_fields = ["site_id", "sensor_family", "scene_count", "first_date", "last_date",
                      "median_cloud_pct", "aoi_bbox_wgs84", "search_start", "search_end",
                      "max_cloud_filter_pct", "query_status", "run_timestamp_utc"]
    summary_all = merge_rows(sum_path, summary_rows, summary_fields, set(wanted),
                             sort_key=lambda r: (r.get("site_id", ""),
                                                 r.get("sensor_family", "")))
    print(f"wrote {sum_path} ({len(summary_all)} rows)")

    # ---- temporal pairs --------------------------------------------------- #
    def day_diff(a: core.Scene, b: core.Scene) -> float:
        return abs((a.dt - b.dt).total_seconds()) / 86400.0

    pair_rows = []
    for sid in wanted:
        s2_ok = [s for s in all_s2[sid] if f"{sid}|{s.scene_id}" in eligible_ids]
        for ls in all_ls[sid]:
            if f"{sid}|{ls.scene_id}" not in eligible_ids:
                continue
            best = min(s2_ok, key=lambda s: day_diff(s, ls), default=None)
            if best is None:
                continue
            dd = day_diff(best, ls)
            if dd <= args.pair_days:
                pair_rows.append({
                    "site_id": sid,
                    "landsat_scene": ls.scene_id,
                    "landsat_date": ls.datetime_utc,
                    "landsat_cloud_pct": ls.cloud_cover,
                    "sentinel2_scene": best.scene_id,
                    "sentinel2_date": best.datetime_utc,
                    "sentinel2_cloud_pct": best.cloud_cover,
                    "date_separation_days": round(dd, 4),
                })
    pair_rows.sort(key=lambda r: (r["site_id"], r["landsat_date"]))
    pair_path = OUT / "path_c_temporal_pairs.csv"
    pair_fields = ["site_id", "landsat_scene", "landsat_date", "landsat_cloud_pct",
                   "sentinel2_scene", "sentinel2_date", "sentinel2_cloud_pct",
                   "date_separation_days"]
    pair_all = merge_rows(pair_path, pair_rows, pair_fields, set(wanted),
                          sort_key=lambda r: (r.get("site_id", ""),
                                              r.get("landsat_date", "")))
    print(f"wrote {pair_path} ({len(pair_all)} cross-sensor pairs <= {args.pair_days} d)")


if __name__ == "__main__":
    main()
