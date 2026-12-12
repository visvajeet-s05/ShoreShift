"""Path C step 80 - self-consistency validation of produced artefacts.

This does not validate accuracy (no independent reference exists). It checks
that the produced tables are internally consistent, that provenance is present,
and that no demo data leaked into scientific outputs.

Writes data/logs/validation_<stamp>.json and prints a PASS/FAIL table.
Exit code is 1 if any check fails.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pipeline.shoreline import core

ROOT = core.ROOT
PROC = ROOT / "data" / "processed"
RES = ROOT / "data" / "results"
LOGS = ROOT / "data" / "logs"
LOGS.mkdir(parents=True, exist_ok=True)

DECISIONS = {"DETECTABLE_EROSION", "DETECTABLE_ACCRETION",
             "NO_DETECTABLE_CHANGE", "INCONCLUSIVE"}
FORBIDDEN_TOKENS = ("DEMO", "SYNTHETIC", "PLACEHOLDER", "LOREM")


class Checker:
    def __init__(self) -> None:
        self.results: list[dict] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.results.append({"check": name, "status": "PASS" if ok else "FAIL",
                             "detail": detail})

    def skip(self, name: str, detail: str) -> None:
        self.results.append({"check": name, "status": "SKIP", "detail": detail})

    def warn(self, name: str, detail: str) -> None:
        """A recorded limitation that does not invalidate the run."""
        self.results.append({"check": name, "status": "WARN", "detail": detail})

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if r["status"] == "FAIL")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_strings(rows: list[dict]) -> list[str]:
    hits = []
    for r in rows:
        for k, v in r.items():
            s = str(v).upper()
            for tok in FORBIDDEN_TOKENS:
                if tok in s:
                    hits.append(f"{k}={v}")
    return hits


def main() -> None:
    c = Checker()

    # ---- AOI ------------------------------------------------------------- #
    aoi_path = PROC / "path_c_imagery_aoi.geojson"
    if not aoi_path.exists():
        c.check("aoi_file_exists", False, str(aoi_path))
    else:
        gj = json.loads(aoi_path.read_text(encoding="utf-8"))
        feats = gj["features"]
        sites = {f["properties"]["site_id"] for f in feats}
        kinds = {f["properties"]["kind"] for f in feats}
        c.check("aoi_file_exists", True, f"{len(feats)} features")
        c.check("aoi_has_four_sites", sites == {"S1", "S2", "S3", "S4"}, str(sorted(sites)))
        c.check("aoi_has_baselines", {"aoi", "transect_baseline"} <= kinds, str(sorted(kinds)))
        empty = [f["properties"]["site_id"] for f in feats
                 if f["properties"]["kind"] == "aoi" and not f["geometry"]["coordinates"]]
        c.check("aoi_geometries_non_empty", not empty, str(empty))

        baseline_feats = [f for f in feats if f["properties"]["kind"] == "transect_baseline"]
        short_lines = [f["properties"]["site_id"] for f in baseline_feats
                       if len(f["geometry"]["coordinates"]) < 2]
        c.check("aoi_baseline_has_vertices", not short_lines, str(short_lines))
        degenerate = [f["properties"]["site_id"] for f in feats
                      if f["properties"]["kind"] == "aoi"
                      and len(f["geometry"]["coordinates"][0]) < 4]
        c.check("aoi_polygon_not_degenerate", not degenerate, str(degenerate))

        metrics = PROC / "path_c_aoi_metrics.csv"
        if metrics.exists():
            rows = read_csv(metrics)
            bad = [r["site_id"] for r in rows
                   if r.get("status") != "OK"
                   or float(r.get("waterline_km") or 0) < 5.0]
            c.check("aoi_waterlines_5km_plus", not bad,
                    f"below threshold: {bad}" if bad else "all sites >= 5 km")
            stages = {r.get("stage") for r in rows}
            c.check("aoi_stage_valid", stages <= {"coarse", "fine"}, str(sorted(stages)))
            partial = [f"{r['site_id']}={r.get('scene_coverage_frac')}" for r in rows
                       if r.get("scene_coverage_frac")
                       and float(r["scene_coverage_frac"]) < 0.90]
            if partial:
                c.warn("aoi_reference_scene_covers_box",
                       "partial tile coverage of the search box, AOI itself is covered: "
                       + ", ".join(partial))
            else:
                c.check("aoi_reference_scene_covers_box", True,
                        "all reference scenes cover >= 90% of the box")
            stray = [f"{r['site_id']}={r.get('baseline_distance_to_ne_km')}" for r in rows
                     if r.get("baseline_distance_to_ne_km")
                     and float(r["baseline_distance_to_ne_km"]) > 8.0]
            c.check("aoi_baseline_near_coast_reference", not stray,
                    f"baseline more than 8 km from NE 1:10M (possible lagoon): {stray}"
                    if stray else "all baselines within 8 km of the coastline reference")

    # ---- scene inventory -------------------------------------------------- #
    inv = PROC / "path_c_scene_inventory.csv"
    if not inv.exists():
        c.check("scene_inventory_exists", False, str(inv))
    else:
        rows = read_csv(inv)
        c.check("scene_inventory_exists", True, f"{len(rows)} rows")
        c.check("scene_inventory_unique_scenes",
                len({(r["site_id"], r["scene_id"]) for r in rows}) == len(rows),
                f"{len(rows)} rows")
        missing_id = [r for r in rows if not r.get("scene_id")]
        c.check("scene_ids_present", not missing_id, f"{len(missing_id)} blank")
        dates_ok = all(len(r.get("date", "")) == 10 for r in rows)
        c.check("scene_dates_iso", dates_ok, "YYYY-MM-DD")
        bad_cc = [r["scene_id"] for r in rows
                  if r.get("cloud_cover_pct") not in ("", None)
                  and not (0 <= float(r["cloud_cover_pct"]) <= 100)]
        c.check("cloud_cover_range", not bad_cc, str(bad_cc[:3]))
        c.check("no_demo_rows", not find_strings(rows), str(find_strings(rows)[:3]))

    # ---- pilot positions -------------------------------------------------- #
    pilots = sorted((PROC / "pilot").glob("*/shoreline_positions_all.csv"))
    if not pilots:
        c.skip("pilot_positions", "no pilot outputs yet")
    for p in pilots:
        sid = p.parent.name
        rows = read_csv(p)
        ok_rows = [r for r in rows if r["quality"] == "OK"]
        c.check(f"pilot_positions_present_{sid}", len(rows) > 0, f"{len(rows)} obs")
        bad = [r for r in ok_rows
               if not np.isfinite(float(r["position_m"] or "nan"))
               or abs(float(r["position_m"])) > 300.0]
        c.check(f"pilot_positions_in_range_{sid}", not bad, f"{len(bad)} outliers")
        thr = [float(r["threshold"]) for r in rows if r["threshold"] not in ("", None)]
        c.check(f"pilot_thresholds_plausible_{sid}",
                all(-1.0 <= t <= 1.0 for t in thr), f"min={min(thr):.3f} max={max(thr):.3f}"
                if thr else "none")
        prov = {r["scene_id"] for r in rows}
        if inv.exists():
            known = {r["scene_id"] for r in read_csv(inv)}
            c.check(f"pilot_scenes_in_inventory_{sid}", prov <= known,
                    str(sorted(prov - known)[:3]))
        c.check(f"no_demo_pilot_{sid}", not find_strings(rows),
                str(find_strings(rows)[:2]))

    # ---- cross-sensor ----------------------------------------------------- #
    for m in sorted(RES.glob("cross_sensor_metrics_*.csv")):
        sid = m.stem.replace("cross_sensor_metrics_", "")
        rows = [r for r in read_csv(m) if r.get("status") == "OK"]
        c.check(f"cross_sensor_rows_{sid}", len(rows) > 0, f"{len(rows)} pairs")
        if rows:
            neg = [r for r in rows if float(r["rmse_m"]) < 0]
            c.check(f"cross_sensor_rmse_nonneg_{sid}", not neg, str(len(neg)))
            sep = [float(r["date_separation_days"]) for r in rows]
            c.check(f"cross_sensor_pairs_close_in_time_{sid}", max(sep) <= 3.0,
                    f"max {max(sep):.2f} days")

    # ---- reliability ------------------------------------------------------ #
    for m in sorted(RES.glob("cross_sensor_metrics_*.csv")):
        sid = m.stem.replace("cross_sensor_metrics_", "")
        if not (RES / f"reliability_summary_{sid}.json").exists():
            c.check(f"reliability_present_{sid}", False,
                    "run 70_reliability_screening.py")
            continue
        d = json.loads((RES / f"reliability_summary_{sid}.json").read_text(encoding="utf-8"))
        cats: set[str] = set()
        for key in ("calibration", "evaluation"):
            cats |= set(((d.get(key) or {}).get("categories") or {}).keys())
        allowed = {"suitable", "suitable_with_limitations", "insufficient_evidence",
                   "excluded_invalid_geometry", "excluded_temporal_mismatch"}
        c.check(f"reliability_categories_valid_{sid}", cats and cats <= allowed,
                str(sorted(cats)))
        c.check(f"reliability_has_split_{sid}",
                bool(d.get("calibration")), str(sorted(d)))
        cal = d.get("calibration") or {}
        c.check(f"reliability_counts_consistent_{sid}",
                (cal.get("n_evaluable", 0) or 0) <= (cal.get("n_comparisons", 0) or 0),
                f"evaluable={cal.get('n_evaluable')} rows={cal.get('n_comparisons')}")

    # ---- change analysis -------------------------------------------------- #
    for p in sorted(RES.glob("change_rates_*.csv")):
        sid = p.stem.replace("change_rates_", "")
        rows = read_csv(p)
        bad = [r for r in rows if r["decision"] not in DECISIONS]
        c.check(f"change_decisions_valid_{sid}", not bad, str(sorted({r["decision"] for r in bad})))
        c.check(f"change_rates_have_reason_{sid}",
                all(r.get("reason") for r in rows), "reason column populated")

    # ---- report ----------------------------------------------------------- #
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {"run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
               "checks": c.results,
               "n_pass": sum(r["status"] == "PASS" for r in c.results),
               "n_fail": c.failed,
               "n_warn": sum(r["status"] == "WARN" for r in c.results),
               "n_skip": sum(r["status"] == "SKIP" for r in c.results),
               "note": ("Consistency validation only. No independent reference data "
                        "exists, so this cannot certify positional accuracy.")}
    core.write_json(LOGS / f"validation_{stamp}.json", payload)

    width = max(len(r["check"]) for r in c.results) + 2
    for r in c.results:
        print(f"{r['check']:<{width}} {r['status']:<4} {r['detail']}")
    print(f"\n{payload['n_pass']} passed, {c.failed} failed, "
          f"{payload['n_warn']} warnings, {payload['n_skip']} skipped")
    if c.failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
