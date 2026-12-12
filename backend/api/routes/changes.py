"""Operational shoreline-change analysis routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import ShorelineChangeResult
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission
from backend.services.change_analysis import compute_operational_change

router = APIRouter(prefix="/api/v1/changes", tags=["Change Monitoring"])


class ChangeAnalyzeRequest(BaseModel):
    study_area_id: str
    mode: str = "historical"  # historical | latest_vs_previous | date_pair
    shoreline_a_id: str | None = None
    shoreline_b_id: str | None = None
    min_observations: int = 3


def _serialize_change(c: ShorelineChangeResult, include_transects: bool = False) -> dict:
    out = {
        "id": c.id,
        "job_id": c.job_id,
        "study_area_id": c.study_area_id,
        "analysis_mode": c.analysis_mode,
        "start_date": c.start_date,
        "end_date": c.end_date,
        "observation_interval_days": c.observation_interval_days,
        "n_observations": c.n_observations,
        "n_transects_evaluated": c.n_transects_evaluated,
        "n_erosion": c.n_erosion,
        "n_accretion": c.n_accretion,
        "n_no_detectable_change": c.n_no_detectable_change,
        "n_inconclusive": c.n_inconclusive,
        "median_displacement_m": c.median_displacement_m,
        "median_lrr_m_yr": c.median_lrr_m_yr,
        "disagreement_floor_m": c.disagreement_floor_m,
        "reliability_status": c.reliability_status,
        "data_sufficiency_status": c.data_sufficiency_status,
        "conclusion": c.conclusion,
        "uncertainty_summary": json.loads(c.uncertainty_summary_json or "{}"),
        "created_at": c.created_at,
    }
    if include_transects:
        out["transects"] = json.loads(c.transect_results_json or "[]")
    return out


@router.get("")
def list_changes(study_area_id: str | None = None, db: Session = Depends(get_db)):
    q = db.query(ShorelineChangeResult)
    if study_area_id and study_area_id != "all":
        q = q.filter(ShorelineChangeResult.study_area_id == study_area_id)
    rows = q.order_by(ShorelineChangeResult.created_at.desc()).all()
    return {"changes": [_serialize_change(r, include_transects=False) for r in rows]}


@router.post("/analyze", status_code=201)
def run_change_analysis(
    body: ChangeAnalyzeRequest,
    ctx: CurrentUserContext = Depends(require_permission("analysis:write")),
    db: Session = Depends(get_db),
):
    if body.mode not in ("historical", "latest_vs_previous", "date_pair"):
        raise HTTPException(status_code=400, detail="mode must be historical, latest_vs_previous, or date_pair.")
    res = compute_operational_change(
        db,
        study_area_id=body.study_area_id,
        mode=body.mode,
        shoreline_a_id=body.shoreline_a_id,
        shoreline_b_id=body.shoreline_b_id,
        min_observations=body.min_observations,
    )
    record_audit_event(
        db,
        action="CHANGE_ANALYSIS_RUN",
        resource_type="shoreline_change",
        resource_id=res.id,
        user=ctx.user,
    )
    db.commit()
    return {"change": _serialize_change(res, include_transects=True)}


@router.get("/{change_id}")
def get_change_detail(change_id: str, db: Session = Depends(get_db)):
    row = db.query(ShorelineChangeResult).filter(ShorelineChangeResult.id == change_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Shoreline change result not found.")
    return {"change": _serialize_change(row, include_transects=True)}
