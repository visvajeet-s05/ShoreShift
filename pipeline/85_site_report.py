"""Path C step 85 - write the site verification report from produced tables.

The report is generated, not typed: every number below is read from a CSV/JSON
that an earlier step wrote from live imagery. If a table is missing the
corresponding section says so explicitly instead of guessing.

Output: docs/PATH_C_SITE_VERIFICATION.md
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RES = ROOT / "data" / "results"
LOGS = ROOT / "data" / "logs"
DOCS = ROOT / "docs"


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fmt(v, digits: int = 2) -> str:
    if v in (None, ""):
        return "—"
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return str(v)


def aoi_section() -> list[str]:
    rows = read_csv(PROC / "path_c_aoi_metrics.csv")
    out = ["## 1. Corridor and transect baseline", ""]
    if not rows:
        return out + ["`data/processed/path_c_aoi_metrics.csv` is missing; run "
                      "`pipeline/15_aoi_from_imagery.py` first.", ""]
    out += [
        "The corridor axis is the **measured** MNDWI waterline of one Sentinel-2 "
        "L2A scene per site, not a generalised coastline. A coarse pass (80 m) "
        "locates the coast and the line is trimmed to the site ROI. A fine pass "
        "(20 m) then re-extracts it inside a 3 km corridor; when the fine line "
        "covers less than half of the coarse stretch, or turns across the coast "
        "direction, it is rejected and the smoothed coarse line is used instead. "
        "The stage column records which pass produced each baseline.",
        "",
        "| site | status | reference scene | date | scene cloud % | AOI cloud | stage | "
        "Otsu | waterline km | baseline vertices | baseline align deg | AOI width km | "
        "AOI height km | anchor | km to NE coast |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        out.append("| {sid} | {st} | `{sc}` | {d} | {cl} | {ac} | {stage} | {thr} | "
                   "{wl} | {nv} | {al} | {w} | {h} | {anc} | {ne} |".format(
                       sid=r.get("site_id", "—"), st=r.get("status", "—"),
                       sc=r.get("reference_scene", "—"), d=r.get("reference_date", "—"),
                       cl=fmt(r.get("reference_cloud_pct"), 2),
                       ac=fmt(r.get("cloud_fraction_aoi"), 3),
                       stage=r.get("stage", "—"), thr=fmt(r.get("otsu_threshold"), 4),
                       wl=fmt(r.get("waterline_km")), nv=r.get("waterline_vertices", "—"),
                       al=fmt(r.get("baseline_alignment_deg"), 1),
                       w=fmt(r.get("aoi_bbox_width_km")), h=fmt(r.get("aoi_bbox_height_km")),
                       anc=r.get("anchor_source", "—"),
                       ne=fmt(r.get("baseline_distance_to_ne_km"), 2)))
    short = [r["site_id"] for r in rows if r.get("status") != "OK"]
    out.append("")
    notes = [(r.get("site_id"), r.get("fine_status")) for r in rows
             if r.get("fine_status")]
    for sid, reason in notes:
        out.append(f"* **{sid}** used the coarse baseline: {reason}.")
    if notes:
        out.append("")
    if short:
        out += [f"Sites not usable under the 5 km rule: **{', '.join(short)}**. "
                "They are excluded from extraction and analysis.", ""]
    out += ["Every reference scene above is a real Sentinel-2 L2A item whose "
            "identifier, date and cloud value come from the STAC response. The "
            "waterline is a thresholded image measurement, not a surveyed line.", ""]
    return out


def inventory_section() -> list[str]:
    rows = read_csv(PROC / "path_c_scene_summary.csv")
    pairs = read_csv(PROC / "path_c_temporal_pairs.csv")
    out = ["## 2. Scene inventory", ""]
    if not rows:
        return out + ["`data/processed/path_c_scene_summary.csv` is missing; run "
                      "`pipeline/20_scene_manifest.py` first.", ""]
    out += ["| site | sensor | scenes | first | last | median cloud % | query |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        out.append("| {s} | {f} | {n} | {a} | {b} | {c} | {q} |".format(
            s=r.get("site_id", "—"), f=r.get("sensor_family", "—"),
            n=r.get("scene_count", "—"), a=r.get("first_date", "—"),
            b=r.get("last_date", "—"), c=fmt(r.get("median_cloud_pct"), 1),
            q=r.get("query_status", "—")))
    out.append("")
    if pairs:
        out += [f"{len(pairs)} Landsat/Sentinel-2 pairs fall within the configured "
                "date-separation window. Pair membership is a date rule only; it "
                "does not imply equal water level, view geometry or atmospheric "
                "state.", ""]
    else:
        out += ["No cross-sensor pairs were found within the date-separation "
                "window, so no inter-sensor comparison can be made for these AOIs.", ""]
    return out


def pilot_section() -> list[str]:
    out = ["## 3. Pilot extraction", ""]
    found: list[dict] = []
    for log_path in sorted(LOGS.glob("pilot_*_*.json")):
        try:
            data = json.loads(log_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        data["_mtime"] = log_path.stat().st_mtime
        found.append(data)
    if not found:
        return out + ["No pilot log found; run `pipeline/30_pilot_extract.py`.", ""]
    # A re-run writes a new log; only the newest per site describes the current
    # positions table, otherwise stale scenes reappear in the report.
    latest: dict[str, dict] = {}
    for d in found:
        site = d.get("site_id", "?")
        if site not in latest or d["_mtime"] > latest[site]["_mtime"]:
            latest[site] = d
    found = [latest[s] for s in sorted(latest)]
    out += ["| site | index | grid | scenes extracted | transects OK | scenes |",
            "| --- | --- | --- | --- | --- | --- |"]
    for d in found:
        scenes = d.get("scenes", [])
        extracted = [s for s in scenes if s.get("status") == "EXTRACTED"]
        n_ok = sum(int(s.get("transects_ok", 0)) for s in extracted)
        n_all = sum(int(s.get("transects_total", 0)) for s in extracted)
        out.append("| {s} | {i} | {g} | {e} | {ok}/{all} | {n} |".format(
            s=d.get("site_id", "—"), i=d.get("index", "—"),
            g=f"{d.get('grid_shape', ['?', '?'])[0]}x{d.get('grid_shape', ['?', '?'])[1]}"
              f" @ {d.get('grid_res_m', '?')} m",
            e=len(extracted), ok=n_ok, all=n_all, n=len(scenes)))
    out.append("")
    out += ["Every scene that was considered is listed below, including the ones "
            "rejected by the plausibility gates, so the extraction cannot silently "
            "drop an inconvenient date.", "",
            "| site | scene | sensor | date | status | Otsu | transects OK | across gap |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for d in found:
        for s in d.get("scenes", []):
            ok_n = s.get("transects_ok")
            all_n = s.get("transects_total")
            gap_n = s.get("transects_across_gap")
            out.append("| {s} | `{sc}` | {sen} | {dt} | {st} | {thr} | {ok} | {gap} |".format(
                s=d.get("site_id", "-"), sc=s.get("scene_id", "-"),
                sen=s.get("sensor", "-"), dt=s.get("date", "-"),
                st=s.get("status", "-"), thr=fmt(s.get("otsu_threshold"), 4),
                ok=(f"{ok_n}/{all_n}" if ok_n is not None and all_n is not None else "-"),
                gap=(gap_n if gap_n is not None else "-")))
    out.append("")
    out += ["Positions are metres along each transect from the baseline, sampled "
            "at the sub-pixel crossing of the Otsu water mask. Cloud, shadow and "
            "implausible-reflectance pixels are excluded before thresholding; a "
            "transect that cannot produce one clean crossing is flagged, not "
            "filled. The one exception is a masked surf band no wider than 30 m "
            "at the waterline: there the crossing is interpolated between the last "
            "valid land and first valid water sample and counted under 'across gap'. "
            "S2 surf is frequently labelled cloud by the scene classification, so "
            "those counts are expected to be higher for Sentinel-2 than Landsat.", ""]
    return out


def cross_sensor_section() -> list[str]:
    out = ["## 4. Cross-sensor consistency", ""]
    metric_files = sorted(RES.glob("cross_sensor_metrics_*.csv"))
    if not metric_files:
        return out + ["No cross-sensor metrics; run `pipeline/40_cross_sensor.py`.", ""]
    out += ["Disagreement between sensors is a **consistency** measurement. It "
            "contains real change between acquisition times, water-level "
            "differences, resolution differences and registration error. It is "
            "not an accuracy estimate.", "",
            "Pairs are also summarised by median because the RMSE is dominated by a "
            "few transects that cross a saltpan, reef or lagoon edge, where the two "
            "masks legitimately disagree about which water body is the shore. Those "
            "transects are kept in the distribution and screened in section 5, not "
            "silently deleted.", "",
            "| site | pairs OK / attempted | median \\|diff\\| m | median RMSE m | "
            "median p95 \\|diff\\| m | median date gap d |",
            "| --- | --- | --- | --- | --- | --- |"]
    for path in metric_files:
        all_rows = read_csv(path)
        rows = [r for r in all_rows if r.get("status") == "OK"]
        site = path.stem.replace("cross_sensor_metrics_", "")
        if not rows:
            out.append(f"| {site} | 0 / {len(all_rows)} | — | — | — | — |")
            continue
        import statistics as st
        absd = [float(r["median_abs_m"]) for r in rows if r.get("median_abs_m")]
        rmse = [float(r["rmse_m"]) for r in rows if r.get("rmse_m")]
        gap = [float(r["date_separation_days"]) for r in rows
               if r.get("date_separation_days")]
        # p95 of the per-transect absolute difference is not stored; the pair p95
        # is signed, so report the median of the pair p95 magnitudes instead
        p95 = [max(abs(float(r["p05_m"])), abs(float(r["p95_m"]))) for r in rows
               if r.get("p05_m") and r.get("p95_m")]
        out.append(f"| {site} | {len(rows)} / {len(all_rows)} | {st.median(absd):.2f} | "
                   f"{st.median(rmse):.2f} | {st.median(p95):.2f} | "
                   f"{st.median(gap):.2f} |")
    out.append("")
    return out


def sensitivity_section() -> list[str]:
    out = ["## 6. Index sensitivity", ""]
    files = sorted(RES.glob("method_sensitivity_*.csv"))
    if not files:
        return out + ["No method-sensitivity table; run "
                      "`pipeline/45_method_sensitivity.py`.", ""]
    out += ["The same scenes are extracted with several water indices on the same "
            "transects. A method choice that moves the shoreline by more than the "
            "screened disagreement means the index itself is a source of spread, "
            "not a detail.", "",
            "| site | comparison | scenes | median \\|diff\\| m | median signed m |",
            "| --- | --- | --- | --- | --- |"]
    import statistics as st
    for path in files:
        rows = read_csv(path)
        site = path.stem.replace("method_sensitivity_", "")
        groups: dict[str, list[dict]] = {}
        for r in rows:
            groups.setdefault(f"{r['index_a']} vs {r['index_b']}", []).append(r)
        for name, rs in sorted(groups.items()):
            absd = [float(r["median_abs_m"]) for r in rs if r.get("median_abs_m")]
            signed = [float(r["mean_signed_m"]) for r in rs if r.get("mean_signed_m")]
            out.append(f"| {site} | {name} | {len(rs)} | "
                       f"{st.median(absd):.2f} | {st.median(signed):+.2f} |"
                       if absd and signed else
                       f"| {site} | {name} | {len(rs)} | — | — |")
    out.append("")
    return out


def change_section() -> list[str]:
    out = ["## 7. Change rates", ""]
    files = sorted(RES.glob("change_summary_*.json"))
    if not files:
        return out + ["No change summaries; run `pipeline/50_change_analysis.py`.", ""]
    out += ["Per-transect linear rates use the screened disagreement floor; a rate "
            "smaller than the floor is reported as **NO_DETECTABLE_CHANGE**, which is "
            "not evidence of physical stability.", "",
            "| site | transects | decision | count |",
            "| --- | --- | --- | --- |"]
    for path in files:
        d = json.loads(path.read_text(encoding="utf-8"))
        site = path.stem.replace("change_summary_", "")
        counts = d.get("decision_counts") or {}
        for decision, n in sorted(counts.items()):
            out.append(f"| {site} | {d.get('n_transects', '—')} | {decision} | {n} |")
        out.append(f"| {site} | {d.get('n_transects', '—')} | disagreement floor (m) | "
                   f"{fmt(d.get('disagreement_floor_m'))} |")
    out.append("")
    return out


def reliability_section() -> list[str]:
    out = ["## 5. Reliability screening", ""]
    files = sorted(RES.glob("reliability_summary_*.json"))
    if not files:
        return out + ["No reliability summary; run "
                      "`pipeline/70_reliability_screening.py`.", ""]
    out += ["Screening uses only indicators that exist before the disagreement is "
            "inspected (quality flags, spectral gradient at the waterline, unmasked "
            "fraction, date separation). The gradient threshold is calibrated on "
            "the earlier half of the pairs and applied unchanged to the later half. "
            "Transects where a sensor produced no valid crossing are counted as "
            "excluded, not as screened-out evidence.", "",
            "| site | evaluable / rows | suitable | with limitations | "
            "insufficient evidence | no valid crossing | accepted share | "
            "median \\|diff\\| accepted m | median \\|diff\\| rejected m |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for path in files:
        d = json.loads(path.read_text(encoding="utf-8"))
        site = path.stem.replace("reliability_summary_", "")
        cal = d.get("calibration") or {}
        evl = d.get("evaluation") or cal
        cats = evl.get("categories") or {}
        excl = (cats.get("excluded_invalid_geometry", 0)
                + cats.get("excluded_temporal_mismatch", 0))
        share = evl.get("accepted_fraction_of_evaluable")
        out.append("| {s} | {ne} / {n} | {a} | {b} | {c} | {x} | {sh} | {ma} | {mr} |".format(
            s=site, ne=evl.get("n_evaluable", "—"),
            n=evl.get("n_comparisons", "—"),
            a=cats.get("suitable", 0), b=cats.get("suitable_with_limitations", 0),
            c=cats.get("insufficient_evidence", 0), x=excl,
            sh=(f"{float(share):.1%}" if share is not None else "—"),
            ma=fmt(evl.get("median_abs_disagreement_accepted_m"), 2),
            mr=fmt(evl.get("median_abs_disagreement_rejected_m"), 2)))
    out.append("")
    return out


def main() -> None:
    lines = [
        "# Path C site verification",
        "",
        f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} by "
        "`pipeline/85_site_report.py`. Numbers are copied from the tables named in "
        "each section; none are typed by hand.",
        "",
        "## Scope and standing limitations",
        "",
        "* No independent shoreline reference (survey, DGPS, lidar) exists in this "
        "project. Reference tiers S1–S4 remain **UNCONFIRMED**.",
        "* Absolute positional accuracy, bias and geographic transfer are therefore "
        "**not** validated anywhere in this document.",
        "* Tide (FES2022) and wave (ERA5) forcing are unavailable, so positions are "
        "not tidally corrected. Inter-sensor differences include water-level "
        "differences between acquisition times.",
        "* Natural Earth 1:10M coastline is used only as a coarse cross-check of "
        "the imagery-derived axis; it is not the corridor source.",
        "* Four sites is a small sample. Site-to-site statements are exploratory.",
        "",
    ]
    body = (aoi_section() + inventory_section() + pilot_section()
            + cross_sensor_section() + reliability_section()
            + sensitivity_section() + change_section())
    lines += body
    lines += [
        "## 8. Reproducing these numbers",
        "",
        "```powershell",
        "py pipeline\\verify_environment.py",
        "py pipeline\\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31",
        "py pipeline\\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31",
        "py pipeline\\30_pilot_extract.py --site S3 --max-scenes 8",
        "py pipeline\\40_cross_sensor.py --site S3 --max-pairs 8",
        "py pipeline\\45_method_sensitivity.py --site S3",
        "py pipeline\\50_change_analysis.py --site S3",
        "py pipeline\\70_reliability_screening.py --site S3",
        "py pipeline\\60_figures.py --sites S3",
        "py pipeline\\80_validate_outputs.py",
        "py pipeline\\85_site_report.py",
        "py pipeline\\95_output_manifest.py",
        "```",
        "",
    ]
    out = DOCS / "PATH_C_SITE_VERIFICATION.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
