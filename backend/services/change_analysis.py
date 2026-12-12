"""Operational Shoreline Change Analysis reusing Path C LRR + disagreement floor + abstention rules."""
from __future__ import annotations

import json
import secrets
import statistics
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from backend.db.models import (
    CrossSensorComparison,
    ExtractedShoreline,
    ReliabilityAssessment,
    ShorelineChangeResult,
    TransectObservation,
)
from backend.storage import write_versioned_json
from pipeline.shoreline import core


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _decimal_year(date_str: str) -> float:
    parts = date_str[:10].split("-")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    return y + (m - 1) / 12.0 + (d - 1) / 365.25


def _site_disagreement_floor(db: Session, study_area_id: str) -> float | None:
    comps = (
        db.query(CrossSensorComparison)
        .filter(
            CrossSensorComparison.study_area_id == study_area_id,
            CrossSensorComparison.comparison_status == "COMPARISON_SUCCESS",
        )
        .all()
    )
    vals = [c.median_abs_m for c in comps if c.median_abs_m is not None]
    if vals:
        return round(float(statistics.median(vals)), 3)

    # Fallback: check Path C archive floor if operational pairs do not yet exist for S1-S4
    try:
        from backend.services.research_archive import get_archive_summary

        summary = get_archive_summary()
        site = next((s for s in summary["sites"] if s["site_id"] == study_area_id), None)
        if site and site.get("disagreement_floor_m") is not None:
            return float(site["disagreement_floor_m"])
    except Exception:
        pass
    return None


def compute_operational_change(
    db: Session,
    *,
    study_area_id: str,
    mode: str = "historical",  # historical | latest_vs_previous | date_pair
    shoreline_a_id: str | None = None,
    shoreline_b_id: str | None = None,
    min_observations: int = 3,
    job_id: str | None = None,
) -> ShorelineChangeResult:
    """Compute validated shoreline change or abstain with NO DEFENSIBLE CHANGE CONCLUSION."""
    now = _utc_now()
    shorelines = (
        db.query(ExtractedShoreline)
        .filter(
            ExtractedShoreline.study_area_id == study_area_id,
            ExtractedShoreline.validity_status == "VALID",
        )
        .order_by(ExtractedShoreline.acquisition_date.asc())
        .all()
    )

    if mode == "date_pair" and shoreline_a_id and shoreline_b_id:
        selected = [s for s in shorelines if s.id in (shoreline_a_id, shoreline_b_id)]
        selected.sort(key=lambda s: s.acquisition_date)
    elif mode == "latest_vs_previous":
        selected = shorelines[-2:] if len(shorelines) >= 2 else shorelines
    else:
        selected = shorelines

    floor_m = _site_disagreement_floor(db, study_area_id)

    if len(selected) < 2:
        res = ShorelineChangeResult(
            id=f"chg-{secrets.token_hex(6)}",
            job_id=job_id,
            study_area_id=study_area_id,
            analysis_mode=mode,
            start_date=selected[0].acquisition_date[:10] if selected else None,
            end_date=selected[-1].acquisition_date[:10] if selected else None,
            observation_interval_days=0,
            n_observations=len(selected),
            n_transects_evaluated=0,
            n_erosion=0,
            n_accretion=0,
            n_no_detectable_change=0,
            n_inconclusive=0,
            disagreement_floor_m=floor_m,
            reliability_status="INSUFFICIENT_EVIDENCE",
            data_sufficiency_status="INSUFFICIENT_TEMPORAL_OBSERVATIONS",
            conclusion="NO DEFENSIBLE CHANGE CONCLUSION",
            transect_results_json="[]",
            uncertainty_summary_json=json.dumps(
                {"reason": "At least 2 valid shoreline observations are required.", "disagreement_floor_m": floor_m}
            ),
            created_at=now,
        )
        db.add(res)
        db.flush()
        return res

    start_d = selected[0].acquisition_date[:10]
    end_d = selected[-1].acquisition_date[:10]
    interval_days = (datetime.fromisoformat(end_d) - datetime.fromisoformat(start_d)).days

    # Gather per-transect observations (both direct and bridged remain flagged)
    by_transect: dict[int, list[dict]] = {}
    for sh in selected:
        obs_rows = (
            db.query(TransectObservation)
            .filter(
                TransectObservation.extracted_shoreline_id == sh.id,
                TransectObservation.intersection_status == "OK",
            )
            .all()
        )
        for o in obs_rows:
            if o.position_m is None:
                continue
            by_transect.setdefault(o.transect_index, []).append(
                {
                    "date": sh.acquisition_date[:10],
                    "year": _decimal_year(sh.acquisition_date[:10]),
                    "position_m": float(o.position_m),
                    "is_bridged": bool(o.is_bridged),
                    "gap_m": o.gap_m,
                    "sensor": sh.sensor,
                    "scene_id": sh.scene_id,
                }
            )

    transect_results: list[dict] = []
    displacements: list[float] = []
    lrr_vals: list[float] = []
    n_erosion = n_accretion = n_no_det = n_inc = 0

    for t_idx, obs in sorted(by_transect.items()):
        obs.sort(key=lambda x: x["date"])
        disp = round(obs[-1]["position_m"] - obs[0]["position_m"], 3) if len(obs) >= 2 else None
        if disp is not None:
            displacements.append(disp)
        span_yr = max(0.0, obs[-1]["year"] - obs[0]["year"])
        any_bridged = any(o["is_bridged"] for o in obs)

        if mode in ("latest_vs_previous", "date_pair") or len(obs) < max(3, min_observations):
            # Pairwise or <3 points: report displacement against cross-sensor disagreement floor;
            # never fit LRR on <3 points (preserves test_linear_rate_needs_three_points).
            if len(obs) < 2:
                dec = "INCONCLUSIVE"
                reason = "insufficient_observations"
            elif floor_m is not None and abs(disp or 0.0) <= (2.0 * floor_m):
                dec = "INCONCLUSIVE"
                reason = "displacement_within_cross_sensor_disagreement_envelope"
            elif interval_days < 30:
                dec = "INCONCLUSIVE"
                reason = "interval_too_short_for_defensible_change"
            elif floor_m is None:
                dec = "INCONCLUSIVE"
                reason = "no_cross_sensor_disagreement_floor_available"
            else:
                dec = "DETECTABLE_EROSION" if (disp or 0.0) < 0 else "DETECTABLE_ACCRETION"
                reason = "pairwise_displacement_exceeds_2x_disagreement_floor"

            if dec == "DETECTABLE_EROSION":
                n_erosion += 1
            elif dec == "DETECTABLE_ACCRETION":
                n_accretion += 1
            else:
                n_inc += 1

            transect_results.append(
                {
                    "transect_index": t_idx,
                    "n_obs": len(obs),
                    "span_years": round(span_yr, 3),
                    "displacement_m": disp,
                    "lrr_m_per_yr": None,
                    "se_m_per_yr": None,
                    "p_value": None,
                    "r2": None,
                    "decision": dec,
                    "reason": reason,
                    "contains_bridged": any_bridged,
                    "disagreement_floor_m": floor_m,
                }
            )
            continue

        years = np.array([o["year"] for o in obs])
        positions = np.array([o["position_m"] for o in obs])
        rate = core.linear_rate(years, positions)
        cls_out = core.classify_change(rate, floor_m)
        dec = cls_out["decision"]
        if dec == "DETECTABLE_EROSION":
            n_erosion += 1
        elif dec == "DETECTABLE_ACCRETION":
            n_accretion += 1
        elif dec == "NO_DETECTABLE_CHANGE":
            n_no_det += 1
        else:
            n_inc += 1

        if np.isfinite(rate.get("lrr_m_per_yr", np.nan)):
            lrr_vals.append(float(rate["lrr_m_per_yr"]))

        transect_results.append(
            {
                "transect_index": t_idx,
                "n_obs": rate["n"],
                "span_years": round(span_yr, 3),
                "displacement_m": disp,
                "lrr_m_per_yr": round(rate["lrr_m_per_yr"], 4) if np.isfinite(rate["lrr_m_per_yr"]) else None,
                "se_m_per_yr": round(rate["se"], 4) if rate["se"] and np.isfinite(rate["se"]) else None,
                "p_value": round(rate["p_value"], 6) if rate["p_value"] is not None and np.isfinite(rate["p_value"]) else None,
                "r2": round(rate["r2"], 4) if rate["r2"] is not None and np.isfinite(rate["r2"]) else None,
                "decision": dec,
                "reason": cls_out["reason"],
                "contains_bridged": any_bridged,
                "disagreement_floor_m": floor_m,
            }
        )

    # Check overall reliability of participating shorelines
    rel_rows = (
        db.query(ReliabilityAssessment)
        .filter(ReliabilityAssessment.extracted_shoreline_id.in_([s.id for s in selected]))
        .all()
    )
    rel_statuses = [r.reliability_status for r in rel_rows]
    if any(s == "INSUFFICIENT_EVIDENCE" for s in rel_statuses):
        overall_rel = "INSUFFICIENT_EVIDENCE"
    elif any(s == "LOW_RELIABILITY" for s in rel_statuses):
        overall_rel = "LOW_RELIABILITY"
    elif any(s == "REQUIRES_REVIEW" for s in rel_statuses):
        overall_rel = "REQUIRES_REVIEW"
    elif rel_statuses:
        overall_rel = "RELIABLE_FOR_SCREENING"
    else:
        overall_rel = "REQUIRES_REVIEW"

    n_eval = len(transect_results)
    if n_eval == 0 or interval_days < 30 or overall_rel == "INSUFFICIENT_EVIDENCE" or floor_m is None:
        sufficiency = "INSUFFICIENT_EVIDENCE"
        conclusion = "NO DEFENSIBLE CHANGE CONCLUSION"
    elif n_erosion == 0 and n_accretion == 0:
        sufficiency = "SUFFICIENT_NO_DETECTABLE_SIGNAL"
        conclusion = "NO DEFENSIBLE CHANGE CONCLUSION" if n_inc > n_no_det else "NO_DETECTABLE_CHANGE_AT_FLOOR"
    else:
        sufficiency = "SUFFICIENT_FOR_SCREENING"
        if n_erosion > n_accretion:
            conclusion = "PREDOMINANT_DETECTABLE_EROSION"
        elif n_accretion > n_erosion:
            conclusion = "PREDOMINANT_DETECTABLE_ACCRETION"
        else:
            conclusion = "MIXED_EROSION_AND_ACCRETION"

    med_disp = round(float(statistics.median(displacements)), 3) if displacements else None
    med_lrr = round(float(statistics.median(lrr_vals)), 4) if lrr_vals else None

    rec = ShorelineChangeResult(
        id=f"chg-{secrets.token_hex(6)}",
        job_id=job_id,
        study_area_id=study_area_id,
        analysis_mode=mode,
        start_date=start_d,
        end_date=end_d,
        observation_interval_days=interval_days,
        n_observations=len(selected),
        n_transects_evaluated=n_eval,
        n_erosion=n_erosion,
        n_accretion=n_accretion,
        n_no_detectable_change=n_no_det,
        n_inconclusive=n_inc,
        median_displacement_m=med_disp,
        median_lrr_m_yr=med_lrr,
        disagreement_floor_m=floor_m,
        reliability_status=overall_rel,
        data_sufficiency_status=sufficiency,
        conclusion=conclusion,
        transect_results_json=json.dumps(transect_results),
        uncertainty_summary_json=json.dumps(
            {
                "disagreement_floor_m": floor_m,
                "tide_wave_corrected": False,
                "independent_reference_validated": False,
                "note": "NO_DETECTABLE_CHANGE is not proof of physical stability; displacement is screened against cross-sensor disagreement floor.",
            }
        ),
        created_at=now,
    )
    db.add(rec)
    db.flush()

    write_versioned_json(
        "change_results",
        f"{rec.id}_{study_area_id}.json",
        {
            "change_result_id": rec.id,
            "study_area_id": study_area_id,
            "mode": mode,
            "start_date": start_d,
            "end_date": end_d,
            "conclusion": conclusion,
            "data_sufficiency_status": sufficiency,
            "reliability_status": overall_rel,
            "disagreement_floor_m": floor_m,
            "transects": transect_results,
        },
    )
    return rec
