"""Cross-sensor consistency engine routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import CrossSensorComparison, ExtractedShoreline, ProcessingConfiguration
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission
from backend.services.cross_sensor import compare_shoreline_pair, site_comparison_summary

router = APIRouter(prefix="/api/v1/comparisons", tags=["Cross-Sensor Comparisons"])


class CreateComparisonRequest(BaseModel):
    study_area_id: str
    landsat_shoreline_id: str
    sentinel2_shoreline_id: str


def _serialize_comparison(c: CrossSensorComparison) -> dict:
    return {
        "id": c.id,
        "job_id": c.job_id,
        "study_area_id": c.study_area_id,
        "landsat_scene_id": c.landsat_scene_id,
        "sentinel2_scene_id": c.sentinel2_scene_id,
        "landsat_date": c.landsat_date,
        "sentinel2_date": c.sentinel2_date,
        "date_separation_days": c.date_separation_days,
        "extraction_method": c.extraction_method,
        "read_status": c.read_status,
        "comparison_status": c.comparison_status,
        "failure_reason": c.failure_reason,
        "common_transects": c.common_transects,
        "excluded_transects": c.excluded_transects,
        "median_abs_m": c.median_abs_m,
        "pooled_median_m": c.pooled_median_m,
        "median_signed_m": c.median_signed_m,
        "mean_signed_m": c.mean_signed_m,
        "rmse_m": c.rmse_m,
        "sd_m": c.sd_m,
        "p05_m": c.p05_m,
        "p95_m": c.p95_m,
        "method_spread_m": c.method_spread_m,
        "bootstrap_ci_low_m": c.bootstrap_ci_low_m,
        "bootstrap_ci_high_m": c.bootstrap_ci_high_m,
        "bootstrap_config": json.loads(c.bootstrap_config_json or "{}"),
        "config_version": c.config_version,
        "created_at": c.created_at,
    }


@router.post("", status_code=201)
def create_comparison(
    body: CreateComparisonRequest,
    ctx: CurrentUserContext = Depends(require_permission("analysis:write")),
    db: Session = Depends(get_db),
):
    ls = db.query(ExtractedShoreline).filter(ExtractedShoreline.id == body.landsat_shoreline_id).first()
    s2 = db.query(ExtractedShoreline).filter(ExtractedShoreline.id == body.sentinel2_shoreline_id).first()
    if not ls or not s2:
        raise HTTPException(status_code=404, detail="One or both extracted shorelines not found.")
    if ls.study_area_id != body.study_area_id or s2.study_area_id != body.study_area_id:
        raise HTTPException(status_code=400, detail="Both shorelines must belong to the target study area.")
    cfg = db.query(ProcessingConfiguration).filter(ProcessingConfiguration.is_active.is_(True)).first()
    if not cfg:
        raise HTTPException(status_code=500, detail="No active processing configuration.")

    comp = compare_shoreline_pair(
        db,
        study_area_id=body.study_area_id,
        landsat_shoreline=ls,
        sentinel2_shoreline=s2,
        config=cfg,
    )
    record_audit_event(
        db,
        action="COMPARISON_CREATED",
        resource_type="cross_sensor_comparison",
        resource_id=comp.id,
        user=ctx.user,
    )
    db.commit()
    return {"comparison": _serialize_comparison(comp)}


@router.get("")
def list_comparisons(study_area_id: str | None = None, db: Session = Depends(get_db)):
    q = db.query(CrossSensorComparison)
    if study_area_id and study_area_id != "all":
        q = q.filter(CrossSensorComparison.study_area_id == study_area_id)
    rows = q.order_by(CrossSensorComparison.created_at.desc()).all()
    return {"comparisons": [_serialize_comparison(r) for r in rows]}


@router.get("/summary/{study_area_id}")
def get_site_comparison_summary(study_area_id: str, db: Session = Depends(get_db)):
    return site_comparison_summary(db, study_area_id)


@router.get("/{comparison_id}")
def get_comparison(comparison_id: str, db: Session = Depends(get_db)):
    row = db.query(CrossSensorComparison).filter(CrossSensorComparison.id == comparison_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return {"comparison": _serialize_comparison(row)}
