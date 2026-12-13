"""Immutable read-only access to the completed Path C scientific research archive.

Preserves all verified four-site (S1-S4) Path C results, manifests, limitations,
and GeoJSON/CSV artifacts without modifying any research files on disk.
"""
from __future__ import annotations

import csv
import json
from functools import lru_cache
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


@lru_cache(maxsize=32)
def _parse_archive_file(path: Path, revision: tuple[int, int, int], columns: tuple[str, ...]) -> Any:
    """Reuse parsed immutable inputs while their filesystem revision is unchanged."""
    if not columns:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, strict=True)
        if not set(columns).issubset(reader.fieldnames or ()):
            raise ValueError("Missing required CSV columns")
        rows = list(reader)
        if any(None in row or any(not row.get(col) for col in columns) for row in rows):
            raise ValueError("Invalid CSV record")
        return rows


def _checked_file(path: Path, columns: tuple[str, ...] = (), list_key: str | None = None) -> tuple[Any, str]:
    try:
        stat = path.stat()
        data = _parse_archive_file(path, (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size), columns)
        if not columns and (
            not isinstance(data, dict) or (list_key and not isinstance(data.get(list_key), list))
        ):
            raise ValueError("Unexpected JSON structure")
        if list_key == "features" and data.get("type") != "FeatureCollection":
            raise ValueError("Expected a GeoJSON feature collection")
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError, csv.Error):
        return None, "invalid"
    return data, "readable"


def _archive_csv(path: Path, *columns: str) -> list[dict[str, str]]:
    rows, _ = _checked_file(path, columns)
    return rows or []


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

    files: dict[str, str] = {}

    def required(path: Path, columns: tuple[str, ...] = (), list_key: str | None = None) -> Any:
        data, files[path.relative_to(settings.data_dir).as_posix()] = _checked_file(path, columns, list_key)
        return data

    four_site = required(res / "final_four_site_summary.csv", ("site_id",))
    site_val = required(res / "final_site_validation.csv", ("site_id",))
    pair_manifest = required(res / "final_pair_manifest.csv", ("comparison_status",))
    manifest = required(res / "FINAL_SHORESHIFT_MANIFEST.json", list_key="entries")
    aoi = required(proc / "path_c_imagery_aoi.geojson", list_key="features")
    s1_fallback, _ = _checked_file(res / "s1_fallback_validation.csv", ("site_id",))

    val_files = sorted(logs.glob("validation_*.json"), key=lambda p: p.stat().st_mtime)
    latest_val, _ = _checked_file(val_files[-1]) if val_files else (None, "missing")

    sites_out = []
    for row in four_site or []:
        sid = row["site_id"]
        if sid not in SITES:
            continue
        sv = next((x for x in site_val or [] if x["site_id"] == sid), {})
        rel, _ = _checked_file(res / f"reliability_summary_{sid}.json")
        chg, _ = _checked_file(res / f"change_summary_{sid}.json")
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
                "change_summary": chg or {},
                "reliability_summary": rel or {},
            }
        )

    states = set(files.values())
    availability = (
        "invalid" if "invalid" in states else
        "unavailable" if states == {"missing"} else
        "available" if states == {"readable"} else "partial"
    )

    def pair_count(status: str) -> int | None:
        return None if pair_manifest is None else sum(p["comparison_status"] == status for p in pair_manifest)

    return {
        "environment": "RESEARCH_ARCHIVE_IMMUTABLE",
        "research_status": RESEARCH_STATUS,
        "availability": availability,
        "summary_files": files,
        "title": "ShoreShift: An Inter-Sensor Consistency and Reliability-Aware Framework for Satellite-Derived Shoreline Change Assessment along the Tamil Nadu Coast",
        "limitations": LIMITATIONS,
        "totals": {
            "sites": None if four_site is None else len(sites_out),
            "candidate_pairs": None if pair_manifest is None else len(pair_manifest),
            "successful_comparisons": pair_count("COMPARISON_SUCCESS"),
            "skipped_cloudy": pair_count("SKIPPED_CLOUDY_AOI"),
            "too_few_common_transects": pair_count("TOO_FEW_COMMON_TRANSECTS"),
            "manifest_entries": None if manifest is None else len(manifest["entries"]),
            "manifest_generated_utc": (manifest or {}).get("generated_utc"),
        },
        "validation_report": {
            "n_pass": latest_val.get("n_pass") if latest_val else None,
            "n_fail": latest_val.get("n_fail") if latest_val else None,
            "n_warn": latest_val.get("n_warn") if latest_val else None,
            "run_timestamp_utc": latest_val.get("run_timestamp_utc") if latest_val else None,
        },
        "sites": sites_out,
        "pairs": pair_manifest or [],
        "s1_fallback_validation": s1_fallback or [],
        "aoi_file_present": aoi is not None,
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
        gj, _ = _checked_file(sf)
        if gj:
            shorelines.append({"filename": sf.name, "geojson": gj})

    transects_gj, _ = _checked_file(pilot_dir / "transects.geojson", list_key="features")
    positions, positions_status = _checked_file(pilot_dir / "shoreline_positions_all.csv", ("quality",))

    cross_metrics = _archive_csv(res / f"cross_sensor_metrics_{sid}.csv", "status")
    method_sens = _archive_csv(res / f"method_sensitivity_{sid}.csv", "scene_id")
    change_rates, _ = _checked_file(res / f"change_rates_{sid}.csv", ("transect_id",))
    change_summary, _ = _checked_file(res / f"change_summary_{sid}.json")
    rel_summary, _ = _checked_file(res / f"reliability_summary_{sid}.json")
    rel_curve, _ = _checked_file(res / f"reliability_coverage_risk_{sid}.csv", ("gradient_quantile",))

    n_ok = sum(1 for r in positions or [] if r.get("quality") == "OK")
    gaps = [gap for r in positions or [] if r.get("quality") == "OK" and (gap := _num(r.get("gap_m"))) and gap > 0]
    n_direct = n_ok - len(gaps)

    return {
        "environment": "RESEARCH_ARCHIVE_IMMUTABLE",
        "research_status": RESEARCH_STATUS,
        "site_id": sid,
        "crossing_data_status": positions_status,
        "transects_geojson": transects_gj,
        "shorelines": shorelines,
        "crossing_stats": None if positions is None else {
            "total_observations": len(positions),
            "usable_ok": n_ok,
            "direct_crossings": n_direct,
            "bridged_crossings": len(gaps),
            "pct_bridged": round((len(gaps) / n_ok * 100.0), 2) if n_ok else None,
            "median_bridge_m": round(sorted(gaps)[len(gaps) // 2], 2) if gaps else None,
            "max_bridge_m": round(max(gaps), 2) if gaps else None,
            "rejected_or_no_crossing": len(positions) - n_ok,
        },
        "cross_sensor_metrics": cross_metrics,
        "method_sensitivity": method_sens,
        "change_rates": change_rates or [],
        "change_summary": change_summary,
        "reliability_summary": rel_summary,
        "reliability_coverage_risk": rel_curve or [],
    }


def get_archive_inventory(site_id: str | None = None, sensor: str | None = None, limit: int = 100, offset: int = 0) -> dict:
    rows, availability = _checked_file(settings.data_dir / "processed" / "path_c_scene_inventory.csv", ("site_id", "sensor"))
    if rows is None:
        return {"total": None, "items": [], "availability": availability}
    if site_id:
        rows = [r for r in rows if r.get("site_id") == site_id]
    if sensor:
        rows = [r for r in rows if sensor.lower() in r.get("sensor", "").lower()]
    total = len(rows)
    return {"total": total, "items": rows[offset : offset + limit], "availability": availability}


def get_archive_aois_geojson() -> dict:
    path = settings.data_dir / "processed" / "path_c_imagery_aoi.geojson"
    data, availability = _checked_file(path, list_key="features")
    return {**(data or {"type": "FeatureCollection", "features": []}), "availability": availability}
