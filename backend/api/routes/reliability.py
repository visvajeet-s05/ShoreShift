"""Reliability monitoring, quality warnings, and insufficient-evidence routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.db.models import QualityWarning, ReliabilityAssessment
from backend.db.session import get_db

router = APIRouter(prefix="/api/v1/reliability", tags=["Reliability Monitoring"])


def _serialize_rel(r: ReliabilityAssessment) -> dict:
    return {
        "id": r.id,
        "job_id": r.job_id,
        "study_area_id": r.study_area_id,
        "extracted_shoreline_id": r.extracted_shoreline_id,
        "comparison_id": r.comparison_id,
        "reliability_status": r.reliability_status,
        "cloud_contamination": r.cloud_contamination,
        "valid_image_coverage": r.valid_image_coverage,
        "valid_transect_coverage": r.valid_transect_coverage,
        "direct_crossing_pct": r.direct_crossing_pct,
        "bridged_crossing_pct": r.bridged_crossing_pct,
        "max_bridge_m": r.max_bridge_m,
        "method_disagreement_m": r.method_disagreement_m,
        "cross_sensor_disagreement_m": r.cross_sensor_disagreement_m,
        "baseline_fallback_used": r.baseline_fallback_used,
        "explanation_codes": json.loads(r.explanation_codes_json or "[]"),
        "evidence": json.loads(r.evidence_json or "{}"),
        "provenance": json.loads(r.provenance_json or "{}"),
        "created_at": r.created_at,
    }


@router.get("")
def list_reliability(
    study_area_id: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    q = db.query(ReliabilityAssessment)
    if study_area_id and study_area_id != "all":
        q = q.filter(ReliabilityAssessment.study_area_id == study_area_id)
    if status_filter:
        q = q.filter(ReliabilityAssessment.reliability_status == status_filter)
    rows = q.order_by(ReliabilityAssessment.created_at.desc()).all()
    return {"assessments": [_serialize_rel(r) for r in rows]}


@router.get("/warnings")
def list_warnings(study_area_id: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    q = db.query(QualityWarning)
    if study_area_id and study_area_id != "all":
        q = q.filter(QualityWarning.study_area_id == study_area_id)
    rows = q.order_by(QualityWarning.created_at.desc()).limit(limit).all()
    return {
        "warnings": [
            {
                "id": w.id,
                "study_area_id": w.study_area_id,
                "job_id": w.job_id,
                "scene_db_id": w.scene_db_id,
                "extracted_shoreline_id": w.extracted_shoreline_id,
                "severity": w.severity,
                "warning_code": w.warning_code,
                "message": w.message,
                "details": json.loads(w.details_json or "{}"),
                "resolved": w.resolved,
                "created_at": w.created_at,
            }
            for w in rows
        ]
    }


@router.get("/insufficient-evidence")
def list_insufficient_evidence(study_area_id: str | None = None, db: Session = Depends(get_db)):
    q = db.query(ReliabilityAssessment).filter(
        ReliabilityAssessment.reliability_status.in_(["INSUFFICIENT_EVIDENCE", "LOW_RELIABILITY"])
    )
    if study_area_id and study_area_id != "all":
        q = q.filter(ReliabilityAssessment.study_area_id == study_area_id)
    rows = q.order_by(ReliabilityAssessment.created_at.desc()).all()
    return {"decisions": [_serialize_rel(r) for r in rows]}
