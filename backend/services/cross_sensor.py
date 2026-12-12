"""Operational Cross-Sensor Consistency Engine reusing Path C statistical rules."""
from __future__ import annotations

import json
import math
import random
import secrets
import statistics
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from backend.db.models import (
    CrossSensorComparison,
    ExtractedShoreline,
    ProcessingConfiguration,
    SatelliteScene,
    TransectObservation,
)
from backend.storage import write_versioned_json
from pipeline.shoreline import core


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def block_bootstrap_median_ci(
    abs_diffs: list[float], block: int = 10, reps: int = 2000, seed: int = 20261210
) -> tuple[float | None, float | None]:
    n = len(abs_diffs)
    if n < 2:
        return None, None
    b = min(block, n)
    n_blocks = math.ceil(n / b)
    starts = range(0, max(1, n - b + 1))
    rng = random.Random(seed)
    meds: list[float] = []
    for _ in range(reps):
        sample: list[float] = []
        for _ in range(n_blocks):
            s = rng.choice(starts)
            sample.extend(abs_diffs[s : s + b])
        meds.append(statistics.median(sample))
    meds.sort()
    return round(meds[int(0.025 * len(meds))], 3), round(meds[int(0.975 * len(meds)) - 1], 3)


def compare_shoreline_pair(
    db: Session,
    *,
    study_area_id: str,
    landsat_shoreline: ExtractedShoreline,
    sentinel2_shoreline: ExtractedShoreline,
    config: ProcessingConfiguration,
    job_id: str | None = None,
    method_spread_m: float | None = None,
) -> CrossSensorComparison:
    """Compare a Landsat and Sentinel-2 extracted shoreline across common OK transects."""
    now = _utc_now()

    ls_dt = datetime.fromisoformat(landsat_shoreline.acquisition_date[:10])
    s2_dt = datetime.fromisoformat(sentinel2_shoreline.acquisition_date[:10])
    # Use scene acquisition_time if available for sub-day accuracy
    ls_scene = db.query(SatelliteScene).filter(SatelliteScene.id == landsat_shoreline.scene_db_id).first()
    s2_scene = db.query(SatelliteScene).filter(SatelliteScene.id == sentinel2_shoreline.scene_db_id).first()
    if ls_scene and s2_scene:
        try:
            ls_dt = datetime.fromisoformat(ls_scene.acquisition_time.replace("Z", "+00:00"))
            s2_dt = datetime.fromisoformat(s2_scene.acquisition_time.replace("Z", "+00:00"))
        except Exception:
            pass
    sep_days = round(abs((ls_dt - s2_dt).total_seconds()) / 86400.0, 4)

    ls_obs = {
        o.transect_index: o
        for o in db.query(TransectObservation)
        .filter(TransectObservation.extracted_shoreline_id == landsat_shoreline.id)
        .all()
    }
    s2_obs = {
        o.transect_index: o
        for o in db.query(TransectObservation)
        .filter(TransectObservation.extracted_shoreline_id == sentinel2_shoreline.id)
        .all()
    }

    all_idx = sorted(set(ls_obs.keys()) | set(s2_obs.keys()))
    common_ls: list[float] = []
    common_s2: list[float] = []
    per_transect_rows: list[dict] = []

    for idx in all_idx:
        a = ls_obs.get(idx)
        b = s2_obs.get(idx)
        ok = (
            a is not None
            and b is not None
            and a.intersection_status == "OK"
            and b.intersection_status == "OK"
            and a.position_m is not None
            and b.position_m is not None
        )
        if ok:
            common_ls.append(float(a.position_m))
            common_s2.append(float(b.position_m))
            per_transect_rows.append(
                {
                    "transect_index": idx,
                    "landsat_m": a.position_m,
                    "sentinel2_m": b.position_m,
                    "disagreement_m": round(float(b.position_m) - float(a.position_m), 4),
                    "landsat_bridged": a.is_bridged,
                    "sentinel2_bridged": b.is_bridged,
                    "landsat_gradient": a.gradient,
                    "sentinel2_gradient": b.gradient,
                    "landsat_valid_frac": a.valid_frac,
                    "sentinel2_valid_frac": b.valid_frac,
                    "ok": True,
                }
            )
        else:
            per_transect_rows.append(
                {
                    "transect_index": idx,
                    "landsat_m": a.position_m if a else None,
                    "sentinel2_m": b.position_m if b else None,
                    "disagreement_m": None,
                    "ok": False,
                }
            )

    n_common = len(common_ls)
    n_excluded = len(all_idx) - n_common

    # Check cloud threshold (0.60 AOI cloud limit from Path C)
    max_cloud_aoi = max(
        landsat_shoreline.cloud_fraction_aoi or 0.0,
        sentinel2_shoreline.cloud_fraction_aoi or 0.0,
    )
    if max_cloud_aoi > 0.60:
        comp = CrossSensorComparison(
            id=f"cmp-{secrets.token_hex(6)}",
            job_id=job_id,
            study_area_id=study_area_id,
            landsat_scene_id=landsat_shoreline.scene_id,
            sentinel2_scene_id=sentinel2_shoreline.scene_id,
            landsat_date=landsat_shoreline.acquisition_date[:10],
            sentinel2_date=sentinel2_shoreline.acquisition_date[:10],
            date_separation_days=sep_days,
            extraction_method=landsat_shoreline.extraction_method,
            read_status="READ_SUCCESS",
            comparison_status="SKIPPED_AOI_CLOUD",
            failure_reason=f"AOI cloud fraction {max_cloud_aoi:.2f} exceeds 0.60",
            common_transects=n_common,
            excluded_transects=n_excluded,
            config_version=config.version,
            created_at=now,
        )
        db.add(comp)
        db.flush()
        return comp

    if n_common < 10:
        comp = CrossSensorComparison(
            id=f"cmp-{secrets.token_hex(6)}",
            job_id=job_id,
            study_area_id=study_area_id,
            landsat_scene_id=landsat_shoreline.scene_id,
            sentinel2_scene_id=sentinel2_shoreline.scene_id,
            landsat_date=landsat_shoreline.acquisition_date[:10],
            sentinel2_date=sentinel2_shoreline.acquisition_date[:10],
            date_separation_days=sep_days,
            extraction_method=landsat_shoreline.extraction_method,
            read_status="READ_SUCCESS",
            comparison_status="TOO_FEW_COMMON_TRANSECTS",
            failure_reason=f"Only {n_common} common valid transects (< 10 minimum)",
            common_transects=n_common,
            excluded_transects=n_excluded,
            config_version=config.version,
            created_at=now,
        )
        db.add(comp)
        db.flush()
        return comp

    stats = core.disagreement_stats(np.array(common_s2), np.array(common_ls))
    abs_diffs = [abs(b - a) for a, b in zip(common_ls, common_s2)]
    ci_lo, ci_hi = block_bootstrap_median_ci(abs_diffs, block=10, reps=2000)

    comp = CrossSensorComparison(
        id=f"cmp-{secrets.token_hex(6)}",
        job_id=job_id,
        study_area_id=study_area_id,
        landsat_scene_id=landsat_shoreline.scene_id,
        sentinel2_scene_id=sentinel2_shoreline.scene_id,
        landsat_date=landsat_shoreline.acquisition_date[:10],
        sentinel2_date=sentinel2_shoreline.acquisition_date[:10],
        date_separation_days=sep_days,
        extraction_method=landsat_shoreline.extraction_method,
        read_status="READ_SUCCESS",
        comparison_status="COMPARISON_SUCCESS",
        failure_reason=None,
        common_transects=n_common,
        excluded_transects=n_excluded,
        median_abs_m=round(stats["median_abs_m"], 3),
        pooled_median_m=round(stats["median_abs_m"], 3),
        median_signed_m=round(stats["median_signed_m"], 3),
        mean_signed_m=round(stats["mean_signed_m"], 3),
        rmse_m=round(stats["rmse_m"], 3),
        sd_m=round(stats["sd_m"], 3) if math.isfinite(stats["sd_m"]) else None,
        p05_m=round(stats["p05_m"], 3),
        p95_m=round(stats["p95_m"], 3),
        method_spread_m=method_spread_m,
        bootstrap_ci_low_m=ci_lo,
        bootstrap_ci_high_m=ci_hi,
        bootstrap_config_json=json.dumps({"block": 10, "reps": 2000, "seed": 20261210}),
        config_version=config.version,
        created_at=now,
    )
    db.add(comp)
    db.flush()

    write_versioned_json(
        "comparisons",
        f"{comp.id}_{study_area_id}.json",
        {
            "comparison_id": comp.id,
            "study_area_id": study_area_id,
            "landsat_scene_id": comp.landsat_scene_id,
            "sentinel2_scene_id": comp.sentinel2_scene_id,
            "date_separation_days": sep_days,
            "comparison_status": comp.comparison_status,
            "caveat": "Inter-sensor agreement is a consistency measure, not absolute positional accuracy.",
            "transects": per_transect_rows,
        },
    )
    return comp


def site_comparison_summary(db: Session, study_area_id: str) -> dict:
    rows = (
        db.query(CrossSensorComparison)
        .filter(CrossSensorComparison.study_area_id == study_area_id)
        .order_by(CrossSensorComparison.created_at.desc())
        .all()
    )
    ok_rows = [r for r in rows if r.comparison_status == "COMPARISON_SUCCESS" and r.median_abs_m is not None]
    med_pair_medians = round(float(statistics.median([r.median_abs_m for r in ok_rows])), 3) if ok_rows else None
    med_rmse = round(float(statistics.median([r.rmse_m for r in ok_rows if r.rmse_m is not None])), 3) if ok_rows else None
    return {
        "study_area_id": study_area_id,
        "total_comparisons": len(rows),
        "successful_comparisons": len(ok_rows),
        "too_few_common_transects": sum(1 for r in rows if r.comparison_status == "TOO_FEW_COMMON_TRANSECTS"),
        "skipped_aoi_cloud": sum(1 for r in rows if r.comparison_status == "SKIPPED_AOI_CLOUD"),
        "read_failures": sum(1 for r in rows if r.comparison_status == "READ_FAILURE"),
        "median_of_pair_medians_m": med_pair_medians,
        "median_rmse_m": med_rmse,
        "note": "Consistency metrics only; cross-sensor agreement is not absolute positional accuracy.",
    }
