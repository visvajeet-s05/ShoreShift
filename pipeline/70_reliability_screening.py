"""Path C step 70 - reliability-aware screening of cross-sensor comparisons.

Screening uses only indicators that are available BEFORE looking at the
disagreement outcome: extraction-quality flags, spectral gradient at the
detected waterline, unmasked fraction, and acquisition-date separation.

Threshold selection is done on the earlier half of the matched pairs
(calibration split) and evaluated unchanged on the later half (evaluation
split). That prevents tuning on the evaluation outcomes.

Outputs:
  data/results/reliability_screening_<site>.csv
  data/results/reliability_coverage_risk_<site>.csv
  data/results/reliability_summary_<site>.json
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
RESULTS = ROOT / "data" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

MIN_VALID_FRAC = 0.50      # fixed a priori
MAX_TEMPORAL_DAYS = 3.0    # fixed a priori


def load_rows(site: str) -> list[dict]:
    path = RESULTS / f"cross_sensor_transects_{site}.csv"
    if not path.exists():
        raise SystemExit(f"missing {path}; run 40_cross_sensor.py first")
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                r["disagreement_m"] = float(r["disagreement_m"])
            except (TypeError, ValueError):
                continue
            for k in ("landsat_gradient", "sentinel2_gradient", "landsat_valid_frac",
                      "sentinel2_valid_frac"):
                try:
                    r[k] = float(r[k])
                except (TypeError, ValueError):
                    r[k] = np.nan
            r["ok"] = str(r.get("ok", "")).lower() in ("true", "1", "yes")
            rows.append(r)
    # attach date separation per pair
    mpath = RESULTS / f"cross_sensor_metrics_{site}.csv"
    sep = {}
    if mpath.exists():
        with mpath.open(encoding="utf-8") as f:
            for m in csv.DictReader(f):
                sep[(m.get("landsat_scene"), m.get("sentinel2_scene"))] = float(
                    m.get("date_separation_days") or 0)
    for r in rows:
        r["date_separation_days"] = sep.get((r["landsat_scene"], r["sentinel2_scene"]), np.nan)
    return rows


def pair_dates(rows: list[dict]) -> list[str]:
    return sorted({r["landsat_date"] for r in rows})


def split_pairs(rows: list[dict]) -> tuple[set[str], set[str]]:
    dates = pair_dates(rows)
    if len(dates) <= 1:
        return set(dates), set()
    mid = len(dates) // 2
    return set(dates[:mid]), set(dates[mid:])


def category(r: dict, grad_threshold: float) -> str:
    if not r["ok"]:
        return "excluded_invalid_geometry"
    if not np.isfinite(r["date_separation_days"]) or r["date_separation_days"] > MAX_TEMPORAL_DAYS:
        return "excluded_temporal_mismatch"
    if not np.isfinite(r["landsat_valid_frac"]) or not np.isfinite(r["sentinel2_valid_frac"]):
        return "insufficient_evidence"
    if min(r["landsat_valid_frac"], r["sentinel2_valid_frac"]) < MIN_VALID_FRAC:
        return "insufficient_evidence"
    # both gradients must exist: a missing gradient is not evidence of contrast
    grads = np.array([r["landsat_gradient"], r["sentinel2_gradient"]], dtype=float)
    if not np.isfinite(grads).all():
        return "insufficient_evidence"
    g = float(grads.min())
    if g < grad_threshold * 0.5:
        return "insufficient_evidence"
    if g < grad_threshold:
        return "suitable_with_limitations"
    return "suitable"


def median_abs(values: list[float]) -> float | None:
    vals = [abs(float(v)) for v in values if np.isfinite(float(v))]
    return round(float(np.median(vals)), 3) if vals else None


def finite_min(values) -> float:
    """Minimum of the finite entries, or NaN. Avoids the all-NaN axis warning."""
    arr = np.asarray(values, dtype=float)
    ok = np.isfinite(arr)
    return float(arr[ok].min()) if ok.any() else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--calibration-quantile", type=float, default=0.25)
    args = ap.parse_args()

    site = args.site
    rows = load_rows(site)
    if not rows:
        raise SystemExit("no rows")

    cal, evl = split_pairs(rows)
    cal_rows = [r for r in rows if r["landsat_date"] in cal]
    evl_rows = [r for r in rows if r["landsat_date"] in evl]
    if not cal_rows:
        cal_rows, evl_rows = rows, []

    gradients = [finite_min([r["landsat_gradient"], r["sentinel2_gradient"]])
                 for r in cal_rows]
    gradients = [g for g in gradients if np.isfinite(g)]
    grad_threshold = float(np.quantile(gradients, args.calibration_quantile)) if gradients else 0.0

    for r in rows:
        r["category"] = category(r, grad_threshold)
        r["min_gradient"] = finite_min([r["landsat_gradient"], r["sentinel2_gradient"]])
        r["min_valid_frac"] = finite_min([r["landsat_valid_frac"], r["sentinel2_valid_frac"]])

    out = RESULTS / f"reliability_screening_{site}.csv"
    fields = ["site_id", "landsat_date", "sentinel2_date", "transect_id", "lon", "lat",
              "disagreement_m", "ok", "min_gradient", "min_valid_frac",
              "date_separation_days", "category"]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    def summarise(rs: list[dict], label: str) -> dict:
        cats: dict[str, int] = {}
        for r in rs:
            cats[r["category"]] = cats.get(r["category"], 0) + 1
        # Only comparisons where both sensors produced a valid crossing can be
        # scored. Rows with no geometry are counted, but not called "rejected":
        # they were never evaluable.
        evaluable = [r for r in rs if r["ok"] and np.isfinite(r["disagreement_m"])]
        accepted = [r for r in evaluable
                    if r["category"] in ("suitable", "suitable_with_limitations")]
        rejected = [r for r in evaluable if r not in accepted]
        return {
            "split": label,
            "n_comparisons": len(rs),
            "n_evaluable": len(evaluable),
            "categories": cats,
            "accepted_fraction_of_evaluable": (round(len(accepted) / len(evaluable), 4)
                                               if evaluable else None),
            "median_abs_disagreement_accepted_m": median_abs(
                [r["disagreement_m"] for r in accepted]),
            "median_abs_disagreement_rejected_m": median_abs(
                [r["disagreement_m"] for r in rejected]),
        }

    summary = {
        "site_id": site,
        "calibration_gradient_quantile": args.calibration_quantile,
        "gradient_threshold": round(grad_threshold, 6),
        "min_valid_fraction_rule": MIN_VALID_FRAC,
        "max_temporal_separation_days": MAX_TEMPORAL_DAYS,
        "calibration": summarise(cal_rows, "calibration"),
        "evaluation": summarise(evl_rows, "evaluation") if evl_rows else None,
        "note": ("The screen does not certify accuracy. It flags comparisons with weak "
                 "spectral contrast, masked pixels or date mismatch that should not be "
                 "used to support a change decision."),
    }
    core.write_json(RESULTS / f"reliability_summary_{site}.json", summary)

    # coverage-risk curve on the evaluation split (or all rows if no split)
    curve_rows = []
    base = evl_rows or rows
    gvals = sorted({round(float(finite_min([r["landsat_gradient"], r["sentinel2_gradient"]])), 6)
                    for r in base
                    if np.isfinite(finite_min([r["landsat_gradient"], r["sentinel2_gradient"]]))})
    for q in [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]:
        thr = float(np.quantile(gvals, q)) if gvals else 0.0
        kept = [r["disagreement_m"] for r in base
                if np.isfinite(finite_min([r["landsat_gradient"], r["sentinel2_gradient"]]))
                and finite_min([r["landsat_gradient"], r["sentinel2_gradient"]]) >= thr
                and r["ok"] and np.isfinite(r["disagreement_m"])]
        curve_rows.append({
            "site_id": site, "gradient_quantile": q, "gradient_threshold": round(thr, 6),
            "coverage_fraction": round(len(kept) / len(base), 4) if base else None,
            "n_kept": len(kept),
            "median_abs_disagreement_m": median_abs(kept),
        })
    cr = RESULTS / f"reliability_coverage_risk_{site}.csv"
    with cr.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(curve_rows[0]))
        w.writeheader()
        w.writerows(curve_rows)

    print(json.dumps(summary, indent=2))
    print(f"\nwrote {out}\nwrote {cr}")


if __name__ == "__main__":
    main()
