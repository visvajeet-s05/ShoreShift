"""Operational Reliability Screening & Uncertainty Engine.

Produces explicit operational statuses:
  - RELIABLE_FOR_SCREENING
  - REQUIRES_REVIEW
  - LOW_RELIABILITY
  - INSUFFICIENT_EVIDENCE

Uses observable data-quality indicators only; never invents probability scores
or calibrated accuracy claims.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.db.models import (
    Baseline,
    CrossSensorComparison,
    ExtractedShoreline,
    QualityWarning,
    ReliabilityAssessment,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def assess_shoreline_reliability(
    db: Session,
    *,
    shoreline: ExtractedShoreline,
    baseline: Baseline | None,
    comparison: CrossSensorComparison | None = None,
    method_disagreement_m: float | None = None,
    job_id: str | None = None,
) -> ReliabilityAssessment:
    """Evaluate reliability of an extracted shoreline using observable quality rules."""
    now = _utc_now()
    explanation_codes: list[str] = []

    cloud_contam = shoreline.cloud_fraction_aoi
    valid_img_cov = (1.0 - cloud_contam) if cloud_contam is not None else None
    valid_transect_cov = (
        round((shoreline.n_direct_crossings + shoreline.n_bridged_positions) / shoreline.n_transects_total, 4)
        if shoreline.n_transects_total > 0
        else 0.0
    )
    direct_pct = (
        round(shoreline.n_direct_crossings / max(1, shoreline.n_transects_total) * 100.0, 2)
        if shoreline.n_transects_total > 0
        else 0.0
    )
    bridged_pct = shoreline.pct_bridged
    fallback_used = bool(baseline.fallback_used) if baseline else False
    cross_disagree = comparison.median_abs_m if comparison and comparison.comparison_status == "COMPARISON_SUCCESS" else None

    if shoreline.validity_status != "VALID":
        explanation_codes.append("INVALID_SHORELINE_OUTPUT")
    if cloud_contam is None:
        explanation_codes.append("MISSING_CLOUD_METADATA")
    elif cloud_contam > 0.60:
        explanation_codes.append("EXCESSIVE_AOI_CLOUD")
    elif cloud_contam > 0.30:
        explanation_codes.append("MODERATE_AOI_CLOUD")

    if valid_transect_cov < 0.50:
        explanation_codes.append("INSUFFICIENT_TRANSECT_COVERAGE")
    elif valid_transect_cov < 0.70:
        explanation_codes.append("PARTIAL_TRANSECT_COVERAGE")

    if bridged_pct > 25.0:
        explanation_codes.append("HIGH_SURF_GAP_BRIDGING")
    elif bridged_pct > 5.0:
        explanation_codes.append("MODERATE_SURF_GAP_BRIDGING")

    if fallback_used:
        explanation_codes.append("COARSE_BASELINE_FALLBACK")

    if method_disagreement_m is not None and method_disagreement_m > 20.0:
        explanation_codes.append("HIGH_INDEX_SENSITIVITY")

    if cross_disagree is not None and cross_disagree > 15.0:
        explanation_codes.append("ELEVATED_CROSS_SENSOR_DISAGREEMENT")

    # Missing independent reference & tide/wave forcing are always documented limitations
    explanation_codes.append("NO_INDEPENDENT_REFERENCE_SHORELINE")
    explanation_codes.append("NO_TIDE_WAVE_NORMALIZATION")

    # Determine status strictly from observable gates
    if (
        shoreline.validity_status != "VALID"
        or (cloud_contam is not None and cloud_contam > 0.60)
        or valid_transect_cov < 0.50
        or shoreline.n_direct_crossings < 5
    ):
        status = "INSUFFICIENT_EVIDENCE"
    elif (
        (cloud_contam is not None and cloud_contam > 0.35)
        or bridged_pct > 30.0
        or (cross_disagree is not None and cross_disagree > 25.0)
        or (method_disagreement_m is not None and method_disagreement_m > 30.0)
    ):
        status = "LOW_RELIABILITY"
    elif (
        fallback_used
        or bridged_pct > 5.0
        or valid_transect_cov < 0.75
        or (cloud_contam is not None and cloud_contam > 0.20)
        or (method_disagreement_m is not None and method_disagreement_m > 15.0)
    ):
        status = "REQUIRES_REVIEW"
    else:
        status = "RELIABLE_FOR_SCREENING"

    evidence = {
        "cloud_contamination": cloud_contam,
        "valid_image_coverage": valid_img_cov,
        "valid_transect_coverage": valid_transect_cov,
        "direct_crossings": shoreline.n_direct_crossings,
        "bridged_positions": shoreline.n_bridged_positions,
        "direct_crossing_pct": direct_pct,
        "bridged_crossing_pct": bridged_pct,
        "max_bridge_m": shoreline.max_bridge_m,
        "method_disagreement_m": method_disagreement_m,
        "cross_sensor_disagreement_m": cross_disagree,
        "baseline_fallback_used": fallback_used,
        "baseline_type": baseline.baseline_type if baseline else None,
        "disclaimer": (
            "Descriptive operational screening status only; not a calibrated probability "
            "or empirical positional accuracy guarantee."
        ),
    }

    provenance = {
        "shoreline_id": shoreline.id,
        "scene_id": shoreline.scene_id,
        "sensor": shoreline.sensor,
        "extraction_method": shoreline.extraction_method,
        "processing_version": shoreline.processing_version,
        "comparison_id": comparison.id if comparison else None,
    }

    rec = ReliabilityAssessment(
        id=f"rel-{secrets.token_hex(6)}",
        job_id=job_id,
        study_area_id=shoreline.study_area_id,
        extracted_shoreline_id=shoreline.id,
        comparison_id=comparison.id if comparison else None,
        reliability_status=status,
        cloud_contamination=cloud_contam,
        valid_image_coverage=valid_img_cov,
        valid_transect_coverage=valid_transect_cov,
        direct_crossing_pct=direct_pct,
        bridged_crossing_pct=bridged_pct,
        max_bridge_m=shoreline.max_bridge_m,
        method_disagreement_m=method_disagreement_m,
        cross_sensor_disagreement_m=cross_disagree,
        baseline_fallback_used=fallback_used,
        explanation_codes_json=json.dumps(explanation_codes),
        evidence_json=json.dumps(evidence),
        provenance_json=json.dumps(provenance),
        created_at=now,
    )
    db.add(rec)

    if status in ("LOW_RELIABILITY", "INSUFFICIENT_EVIDENCE"):
        db.add(
            QualityWarning(
                id=f"wrn-{secrets.token_hex(6)}",
                study_area_id=shoreline.study_area_id,
                job_id=job_id,
                scene_db_id=shoreline.scene_db_id,
                extracted_shoreline_id=shoreline.id,
                severity="WARNING" if status == "LOW_RELIABILITY" else "CRITICAL",
                warning_code=f"RELIABILITY_{status}",
                message=f"{shoreline.scene_id} screened as {status}: {', '.join(explanation_codes[:4])}",
                details_json=json.dumps(evidence),
                created_at=now,
            )
        )

    db.flush()
    return rec
