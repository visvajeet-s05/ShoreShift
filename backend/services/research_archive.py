"""Immutable read-only access to the completed Path C scientific research archive.

Preserves all verified four-site (S1-S4) Path C results, manifests, limitations,
and GeoJSON/CSV artifacts without modifying any research files on disk.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from backend.config import settings

SITES = ("S1", "S2", "S3", "S4")
RESEARCH_STATUS = "IMPLEMENTED_WITH_LIMITATIONS"

LIMITATIONS = [
    "No independent reference shoreline, DGPS survey, or lidar exists: absolute positional accuracy, bias correction, and geographic transfer remain unvalidated.",
    "Tide (FES2022) and wave (ERA5) hydrodynamic forcing are unavailable; water-level differences remain inside cross-sensor disagreement.",
    "Cross-sensor consistency between Landsat (30 m) and Sentinel-2 (10-20 m) is not ground truth.",
    "S1 and S3 use coarse fallback baselines (82 deg fine-vs-coast rejection at S1; 6.8 km inlet hook rejection at S3).",
    "Surf-gap crossings up to 30 m (flagged with gap_m > 0) are interpolated across masked white-water bands, not direct crossings.",
    "Reliability thresholds are site-fitted on the earlier half of pairs and evaluated on the later half; they are descriptive, not probabilistic accuracy guarantees.",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _num(val: Any) -> float | int | None:
    if val is None or val == "":
        return None
    try:
        f = float(val)
        if f != f:
            return None
        return int(f) if f.is_integer() and "." not in str(val) else f
    except (TypeError, ValueError):
        return None


def get_archive_summary() -> dict[str, Any]:
    res = settings.data_dir / "results"
    proc = settings.data_dir / "processed"
    logs = settings.data_dir / "logs"

    four_site = _read_csv(res / "final_four_site_summary.csv")
    site_val = _read_csv(res / "final_site_validation.csv")
    pair_manifest = _read_csv(res / "final_pair_manifest.csv")
    s1_fallback = _read_csv(res / "s1_fallback_validation.csv")
    manifest = _read_json(res / "FINAL_SHORESHIFT_MANIFEST.json") or {}

    val_files = sorted(logs.glob("validation_*.json"), key=lambda p: p.stat().st_mtime)
    latest_val = _read_json(val_files[-1]) if val_files else None

    sites_out = []
    for row in four_site:
        sid = row["site_id"]
        sv = next((x for x in site_val if x["site_id"] == sid), {})
        rel = _read_json(res / f"reliability_summary_{sid}.json") or {}
        chg = _read_json(res / f"change_summary_{sid}.json") or {}
        sites_out.append(
            {
                "site_id": sid,
                "site_name": sv.get("site_name", sid),
                "crs": sv.get("crs"),
                "baseline_stage": sv.get("baseline_stage"),
                "fine_status": sv.get("fine_status"),
                "waterline_km": _num(sv.get("waterline_km")),
                "baseline_alignment_deg": _num(sv.get("baseline_alignment_deg")),
                "landsat_scenes": _num(row.get("landsat_scenes")),
                "sentinel2_scenes": _num(row.get("sentinel2_scenes")),
                "inventory_scenes": _num(row.get("inventory_scenes")),
                "temporal_pairs": _num(row.get("temporal_pairs")),
                "pilot_scenes_considered": _num(row.get("pilot_scenes_considered")),
                "pilot_scenes_extracted": _num(row.get("pilot_scenes_extracted")),
                "pilot_scenes_skipped": _num(row.get("pilot_scenes_skipped")),
                "transects_per_scene": _num(row.get("transects_per_scene")),
                "transect_observations": _num(row.get("transect_observations")),
                "transects_ok": _num(row.get("transects_ok")),
                "transects_rejected": _num(row.get("transects_rejected")),
                "transects_bridged": _num(row.get("transects_bridged")),
                "max_bridge_m": _num(row.get("max_bridge_m")),
                "pairs_attempted": _num(row.get("pairs_attempted")),
                "pairs_ok": _num(row.get("pairs_ok")),
                "pairs_too_few": _num(row.get("pairs_too_few")),
                "pairs_cloudy": _num(row.get("pairs_cloudy")),
                "pairs_read_failed": _num(row.get("pairs_read_failed")),
                "pooled_median_abs_m": _num(row.get("pooled_median_abs_m")),
                "median_abs_ci_low_m": _num(row.get("median_abs_ci_low_m")),
                "median_abs_ci_high_m": _num(row.get("median_abs_ci_high_m")),
                "disagreement_floor_m": _num(row.get("disagreement_floor_m")),
                "change_summary": chg,
                "reliability_summary": rel,
            }
        )

    total_attempted = len(pair_manifest)
    total_ok = sum(1 for p in pair_manifest if p.get("comparison_status") == "COMPARISON_SUCCESS")
    total_cloudy = sum(1 for p in pair_manifest if p.get("comparison_status") == "SKIPPED_CLOUDY_AOI")
    total_too_few = sum(1 for p in pair_manifest if p.get("comparison_status") == "TOO_FEW_COMMON_TRANSECTS")

    return {
        "environment": "RESEARCH_ARCHIVE_IMMUTABLE",
        "research_status": RESEARCH_STATUS,
        "title": "ShoreShift: An Inter-Sensor Consistency and Reliability-Aware Framework for Satellite-Derived Shoreline Change Assessment along the Tamil Nadu Coast",
        "limitations": LIMITATIONS,
        "totals": {
            "sites": len(sites_out),
            "candidate_pairs": total_attempted,
            "successful_comparisons": total_ok,
            "skipped_cloudy": total_cloudy,
            "too_few_common_transects": total_too_few,
            "manifest_entries": len(manifest.get("entries", [])),
            "manifest_generated_utc": manifest.get("generated_utc"),
        },
        "validation_report": {
            "n_pass": latest_val.get("n_pass") if latest_val else None,
            "n_fail": latest_val.get("n_fail") if latest_val else None,
            "n_warn": latest_val.get("n_warn") if latest_val else None,
            "run_timestamp_utc": latest_val.get("run_timestamp_utc") if latest_val else None,
        },
        "sites": sites_out,
        "pairs": pair_manifest,
        "s1_fallback_validation": s1_fallback,
        "aoi_file_present": (proc / "path_c_imagery_aoi.geojson").exists(),
    }


def get_archive_site_detail(site_id: str) -> dict[str, Any]:
    sid = site_id.upper()
    if sid not in SITES:
        raise ValueError(f"Unknown Path C archive site '{site_id}'. Expected one of {SITES}.")

    res = settings.data_dir / "results"
    proc = settings.data_dir / "processed"
    pilot_dir = proc / "pilot" / sid

    shoreline_files = sorted(pilot_dir.glob("shoreline_*.geojson"))
    shorelines = []
    for sf in shoreline_files:
        gj = _read_json(sf)
        if gj:
            shorelines.append({"filename": sf.name, "geojson": gj})

    transects_gj = _read_json(pilot_dir / "transects.geojson")
    positions = _read_csv(pilot_dir / "shoreline_positions_all.csv")

    cross_metrics = _read_csv(res / f"cross_sensor_metrics_{sid}.csv")
    method_sens = _read_csv(res / f"method_sensitivity_{sid}.csv")
    change_rates = _read_csv(res / f"change_rates_{sid}.csv")
    change_summary = _read_json(res / f"change_summary_{sid}.json")
    rel_summary = _read_json(res / f"reliability_summary_{sid}.json")
    rel_curve = _read_csv(res / f"reliability_coverage_risk_{sid}.csv")

    n_ok = sum(1 for r in positions if r.get("quality") == "OK")
    gaps = [float(r["gap_m"]) for r in positions if r.get("quality") == "OK" and r.get("gap_m") and float(r["gap_m"]) > 0]
    n_direct = n_ok - len(gaps)

    return {
        "environment": "RESEARCH_ARCHIVE_IMMUTABLE",
        "research_status": RESEARCH_STATUS,
        "site_id": sid,
        "transects_geojson": transects_gj,
        "shorelines": shorelines,
        "crossing_stats": {
            "total_observations": len(positions),
            "usable_ok": n_ok,
            "direct_crossings": n_direct,
            "bridged_crossings": len(gaps),
            "pct_bridged": round((len(gaps) / n_ok * 100.0), 2) if n_ok else 0.0,
            "median_bridge_m": round(sorted(gaps)[len(gaps) // 2], 2) if gaps else 0.0,
            "max_bridge_m": round(max(gaps), 2) if gaps else 0.0,
            "rejected_or_no_crossing": len(positions) - n_ok,
        },
        "cross_sensor_metrics": cross_metrics,
        "method_sensitivity": method_sens,
        "change_rates": change_rates,
        "change_summary": change_summary,
        "reliability_summary": rel_summary,
        "reliability_coverage_risk": rel_curve,
    }


def get_archive_inventory(site_id: str | None = None, sensor: str | None = None, limit: int = 100, offset: int = 0) -> dict:
    rows = _read_csv(settings.data_dir / "processed" / "path_c_scene_inventory.csv")
    if site_id:
        rows = [r for r in rows if r.get("site_id") == site_id]
    if sensor:
        rows = [r for r in rows if sensor.lower() in r.get("sensor", "").lower()]
    total = len(rows)
    return {"total": total, "items": rows[offset : offset + limit]}


def get_archive_aois_geojson() -> dict:
    path = settings.data_dir / "processed" / "path_c_imagery_aoi.geojson"
    return _read_json(path) or {"type": "FeatureCollection", "features": []}
