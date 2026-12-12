"""Path C step 50 - uncertainty-aware shoreline change analysis.

Reads the pilot position table, computes per-transect linear rates (LRR) with
standard errors, and classifies each transect into four decisions:

    DETECTABLE_EROSION | DETECTABLE_ACCRETION |
    NO_DETECTABLE_CHANGE | INCONCLUSIVE

The cross-sensor disagreement floor (median absolute Landsat/Sentinel-2
disagreement, if available) prevents a statistically significant but tiny slope
from being reported as physical change.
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

from pipeline.shoreline import core

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "processed" / "pilot"
RESULTS = ROOT / "data" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)


def decimal_year(date_str: str) -> float:
    y, m, d = (int(x) for x in date_str.split("-"))
    return y + (m - 1) / 12 + (d - 1) / 365.25


def read_positions(path: Path) -> dict[int, list[dict]]:
    by_t: dict[int, list[dict]] = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["quality"] != "OK":
                continue
            try:
                pos = float(r["position_m"])
                if not np.isfinite(pos):
                    continue
            except ValueError:
                continue
            t = int(r["transect_id"])
            by_t.setdefault(t, []).append({
                "year": decimal_year(r["date"]),
                "date": r["date"],
                "position_m": pos,
                "sensor": r["sensor"],
                "scene_id": r["scene_id"],
                "lon": float(r["lon"]),
                "lat": float(r["lat"]),
            })
    return by_t


def disagreement_floor(site: str) -> float | None:
    p = RESULTS / f"cross_sensor_metrics_{site}.csv"
    if not p.exists():
        return None
    vals = []
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") == "OK" and r.get("median_abs_m"):
                vals.append(float(r["median_abs_m"]))
    if not vals:
        return None
    return float(np.median(vals))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--min-obs", type=int, default=4)
    args = ap.parse_args()

    site = args.site
    pos_path = PILOT / site / "shoreline_positions_all.csv"
    if not pos_path.exists():
        raise SystemExit(f"missing {pos_path}; run 30_pilot_extract.py first")
    by_t = read_positions(pos_path)
    floor = disagreement_floor(site)
    print(f"{site}: {len(by_t)} transects with usable positions; "
          f"disagreement floor = {floor if floor is not None else 'unavailable'}")

    rows = []
    for t, obs in sorted(by_t.items()):
        if len(obs) < args.min_obs:
            rows.append({
                "transect_id": t, "lon": obs[0]["lon"], "lat": obs[0]["lat"],
                "n_obs": len(obs), "span_years": round(max(o["year"] for o in obs)
                                                      - min(o["year"] for o in obs), 3),
                "lrr_m_per_yr": "", "se_m_per_yr": "", "p_value": "", "r2": "",
                "decision": "INCONCLUSIVE", "reason": "insufficient_observations",
                "disagreement_floor_m": round(floor, 3) if floor is not None else "",
            })
            continue
        years = np.array([o["year"] for o in obs])
        positions = np.array([o["position_m"] for o in obs])
        rate = core.linear_rate(years, positions)
        dec = core.classify_change(rate, floor)
        rows.append({
            "transect_id": t,
            "lon": obs[0]["lon"], "lat": obs[0]["lat"],
            "n_obs": rate["n"],
            "span_years": round(float(years.max() - years.min()), 3),
            "lrr_m_per_yr": round(rate["lrr_m_per_yr"], 4) if np.isfinite(rate["lrr_m_per_yr"]) else "",
            "se_m_per_yr": round(rate["se"], 4) if rate["se"] and np.isfinite(rate["se"]) else "",
            "p_value": round(rate["p_value"], 6) if rate["p_value"] is not None and np.isfinite(rate["p_value"]) else "",
            "r2": round(rate["r2"], 4) if rate["r2"] is not None and np.isfinite(rate["r2"]) else "",
            "decision": dec["decision"],
            "reason": dec["reason"],
            "disagreement_floor_m": round(floor, 3) if floor is not None else "",
        })

    if not rows:
        raise SystemExit(f"no usable transect positions in {pos_path}")

    out = RESULTS / f"change_rates_{site}.csv"
    fields = ["transect_id", "lon", "lat", "n_obs", "span_years", "lrr_m_per_yr",
              "se_m_per_yr", "p_value", "r2", "decision", "reason",
              "disagreement_floor_m"]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    counts: dict[str, int] = {}
    for r in rows:
        counts[r["decision"]] = counts.get(r["decision"], 0) + 1
    summary = {
        "site_id": site,
        "n_transects": len(rows),
        "decision_counts": counts,
        "disagreement_floor_m": floor,
        "min_observations_required": args.min_obs,
        "note": ("NO_DETECTABLE_CHANGE is not evidence of physical stability; it only "
                 "means no trend was separable from noise at the chosen alpha."),
    }
    core.write_json(RESULTS / f"change_summary_{site}.json", summary)
    print(json.dumps(summary, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
