"""Path C step 60 - generate figures strictly from produced result tables."""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RES = ROOT / "data" / "results"
FIG = ROOT / "docs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def fig_aoi_map() -> Path | None:
    src = PROC / "path_c_imagery_aoi.geojson"
    if not src.exists():
        src = PROC / "path_c_verified_boundaries.geojson"
    if not src.exists():
        return None
    gj = json.loads(src.read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(8, 10))
    colors = {"S1": "#1f77b4", "S2": "#2ca02c", "S3": "#d62728", "S4": "#9467bd"}
    drawn_baseline = set()
    for f in gj["features"]:
        p = f["properties"]
        sid = p["site_id"]
        geom = f["geometry"]
        c = colors.get(sid, "k")
        kind = p.get("kind")
        if kind == "aoi" or (kind not in ("aoi", "transect_baseline", "reference_waterline")
                             and geom["type"] == "Polygon"):
            for ring in (geom["coordinates"] if geom["type"] == "Polygon"
                         else [geom["coordinates"][0]]):
                xs, ys = zip(*ring)
                ax.fill(xs, ys, alpha=0.18, color=c)
                ax.plot(xs, ys, color=c, lw=0.8)
            cx = sum(x for x, _ in geom["coordinates"][0]) / len(geom["coordinates"][0])
            cy = sum(y for _, y in geom["coordinates"][0]) / len(geom["coordinates"][0])
            ax.annotate(sid, (cx, cy), color=c, fontsize=11, fontweight="bold")
        elif kind in ("transect_baseline", "coastline_substretch") and sid not in drawn_baseline:
            xs, ys = zip(*geom["coordinates"])
            ax.plot(xs, ys, color=c, lw=2.2)
            drawn_baseline.add(sid)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_aspect(1 / np.cos(np.radians(10.5)))
    ax.set_title("ShoreShift Path C AOIs and transect baselines\n"
                 "(axis = measured Sentinel-2 waterline, corridor = 1 km buffer)")
    out = FIG / "path_c_aoi_map.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_scene_timeline() -> Path | None:
    p = PROC / "path_c_scene_inventory.csv"
    if not p.exists():
        return None
    counts: dict[int, Counter] = defaultdict(Counter)
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            year = int(r["date"][:4])
            fam = "Sentinel-2" if r["sensor"] == "sentinel-2" else "Landsat"
            counts[year][fam] += 1
    years = sorted(counts)
    s2 = [counts[y]["Sentinel-2"] for y in years]
    ls = [counts[y]["Landsat"] for y in years]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(years, s2, label="Sentinel-2", color="#2ca02c")
    ax.bar(years, ls, bottom=s2, label="Landsat", color="#1f77b4")
    ax.set_xlabel("acquisition year")
    ax.set_ylabel("scenes in inventory")
    ax.set_title("Scene inventory by year and sensor family")
    ax.legend()
    out = FIG / "path_c_scene_timeline.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_disagreement(site: str) -> Path | None:
    p = RES / f"cross_sensor_transects_{site}.csv"
    if not p.exists():
        return None
    vals = []
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if str(r.get("ok", "")).lower() in ("true", "1"):
                try:
                    vals.append(float(r["disagreement_m"]))
                except (TypeError, ValueError):
                    pass
    if not vals:
        return None
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(vals, bins=40, color="#1f77b4", alpha=0.85)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("Sentinel-2 minus Landsat shoreline position (m)")
    ax.set_ylabel("transect comparisons")
    ax.set_title(f"{site} cross-sensor disagreement (n={len(vals)})")
    out = FIG / f"path_c_disagreement_{site}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_change_map(site: str) -> Path | None:
    p = RES / f"change_rates_{site}.csv"
    if not p.exists():
        return None
    style = {
        "DETECTABLE_EROSION": ("#d62728", "o"),
        "DETECTABLE_ACCRETION": ("#1f77b4", "o"),
        "NO_DETECTABLE_CHANGE": ("#7f7f7f", "."),
        "INCONCLUSIVE": ("#ff7f0e", "x"),
    }
    fig, ax = plt.subplots(figsize=(9, 6))
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            c, m = style.get(r["decision"], ("k", "."))
            ax.plot(float(r["lon"]), float(r["lat"]), m, color=c, ms=4, label=r["decision"])
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles))
    ax.legend(uniq.values(), uniq.keys(), fontsize=8)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_aspect(1 / np.cos(np.radians(8.5)))
    ax.set_title(f"{site} shoreline-change decisions (uncertainty-aware)")
    out = FIG / f"path_c_change_map_{site}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_coverage_risk(site: str) -> Path | None:
    p = RES / f"reliability_coverage_risk_{site}.csv"
    if not p.exists():
        return None
    cov, err = [], []
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["coverage_fraction"] and r["median_abs_disagreement_m"]:
                cov.append(float(r["coverage_fraction"]))
                err.append(float(r["median_abs_disagreement_m"]))
    if not cov:
        return None
    order = np.argsort(cov)
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.plot(np.array(cov)[order], np.array(err)[order], "o-", color="#2ca02c")
    ax.set_xlabel("coverage (fraction of comparisons retained)")
    ax.set_ylabel("median absolute disagreement (m)")
    ax.set_title(f"{site} reliability screening: coverage vs disagreement")
    ax.invert_xaxis()
    out = FIG / f"path_c_coverage_risk_{site}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", default="S1,S2,S3,S4")
    args = ap.parse_args()
    made = [fig_aoi_map(), fig_scene_timeline()]
    for sid in [s.strip() for s in args.sites.split(",") if s.strip()]:
        made += [fig_disagreement(sid), fig_change_map(sid), fig_coverage_risk(sid)]
    for m in [x for x in made if x]:
        print(f"wrote {m}")
    missing = [x for x in made if not x]
    if missing:
        print(f"{len(missing)} figures not produced (upstream outputs absent)")


if __name__ == "__main__":
    main()
