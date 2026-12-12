"""Background processing job management routes."""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import JobExecutionStage, ProcessingJob, SatelliteScene
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission
from backend.workers.queue import cancel_job, enqueue_scene_job, retry_job

router = APIRouter(prefix="/api/v1/jobs", tags=["Processing Jobs"])


class StartJobRequest(BaseModel):
    study_area_id: str
    scene_db_id: str
    config_id: str | None = None
    priority: int = 5
    force: bool = False


def _duration_seconds(start_iso: str | None, end_iso: str | None) -> float | None:
    if not start_iso:
        return None
    try:
        s = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        e = datetime.fromisoformat(end_iso.replace("Z", "+00:00")) if end_iso else datetime.now(s.tzinfo)
        return round((e - s).total_seconds(), 2)
    except Exception:
        return None


def _serialize_job(j: ProcessingJob) -> dict:
    return {
        "id": j.id,
        "study_area_id": j.study_area_id,
        "scene_db_id": j.scene_db_id,
        "scene_ids": json.loads(j.scene_ids_json or "[]"),
        "sensor": j.sensor,
        "job_type": j.job_type,
        "config_id": j.config_id,
        "config_version": j.config_version,
        "status": j.status,
        "current_stage": j.current_stage,
        "progress_pct": j.progress_pct,
        "priority": j.priority,
        "worker_id": j.worker_id,
        "retry_count": j.retry_count,
        "max_retries": j.max_retries,
        "queued_at": j.queued_at,
        "started_at": j.started_at,
        "completed_at": j.completed_at,
        "published_at": j.published_at,
        "duration_seconds": _duration_seconds(j.started_at, j.completed_at),
        "error_code": j.error_code,
        "error_message": j.error_message,
        "validation_status": j.validation_status,
        "output_refs": json.loads(j.output_refs_json or "{}"),
        "triggered_by": j.triggered_by,
    }


@router.post("", status_code=202)
def start_processing_job(
    body: StartJobRequest,
    ctx: CurrentUserContext = Depends(require_permission("jobs:write")),
    db: Session = Depends(get_db),
):
    sc = db.query(SatelliteScene).filter(SatelliteScene.id == body.scene_db_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Satellite scene not found.")
    if sc.eligibility_status != "ELIGIBLE" and not body.force:
        raise HTTPException(
            status_code=400,
            detail=f"Scene '{sc.scene_id}' failed eligibility validation ({sc.rejection_reason}).",
        )
    try:
        job, created = enqueue_scene_job(
            db,
            study_area_id=body.study_area_id,
            scene_db_id=body.scene_db_id,
            config_id=body.config_id,
            priority=body.priority,
            triggered_by=ctx.username,
            force=body.force,
        )
        record_audit_event(
            db,
            action="JOB_QUEUED" if created else "JOB_DEDUPLICATED",
            resource_type="processing_job",
            resource_id=job.id,
            user=ctx.user,
        )
        db.commit()
        return {"created": created, "job": _serialize_job(job)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("")
def list_jobs(
    study_area_id: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(ProcessingJob)
    if study_area_id and study_area_id != "all":
        q = q.filter(ProcessingJob.study_area_id == study_area_id)
    if status_filter:
        q = q.filter(ProcessingJob.status == status_filter)
    total = q.count()
    rows = q.order_by(ProcessingJob.queued_at.desc()).offset(offset).limit(limit).all()
    return {"total": total, "jobs": [_serialize_job(j) for j in rows]}


@router.get("/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    stages = (
        db.query(JobExecutionStage)
        .filter(JobExecutionStage.job_id == job_id)
        .order_by(JobExecutionStage.stage_order.asc())
        .all()
    )
    return {
        "job": _serialize_job(job),
        "stages": [
            {
                "stage_order": s.stage_order,
                "stage_name": s.stage_name,
                "status": s.status,
                "started_at": s.started_at,
                "completed_at": s.completed_at,
                "duration_ms": s.duration_ms,
                "message": s.message,
                "metrics": json.loads(s.metrics_json or "{}"),
            }
            for s in stages
        ],
    }


@router.post("/{job_id}/retry")
def retry_processing_job(
    job_id: str,
    ctx: CurrentUserContext = Depends(require_permission("jobs:write")),
    db: Session = Depends(get_db),
):
    try:
        job = retry_job(db, job_id)
        record_audit_event(db, action="JOB_RETRIED", resource_type="processing_job", resource_id=job_id, user=ctx.user)
        db.commit()
        return {"job": _serialize_job(job)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{job_id}/cancel")
def cancel_processing_job(
    job_id: str,
    ctx: CurrentUserContext = Depends(require_permission("jobs:write")),
    db: Session = Depends(get_db),
):
    try:
        job = cancel_job(db, job_id)
        record_audit_event(db, action="JOB_CANCELLED", resource_type="processing_job", resource_id=job_id, user=ctx.user)
        db.commit()
        return {"job": _serialize_job(job)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{job_id}/logs")
def get_job_logs(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    stages = (
        db.query(JobExecutionStage)
        .filter(JobExecutionStage.job_id == job_id)
        .order_by(JobExecutionStage.stage_order.asc())
        .all()
    )
    return {
        "job_id": job.id,
        "status": job.status,
        "error_message": job.error_message,
        "logs": [
            {
                "order": s.stage_order,
                "stage": s.stage_name,
                "status": s.status,
                "timestamp": s.completed_at or s.started_at,
                "duration_ms": s.duration_ms,
                "message": s.message,
            }
            for s in stages
        ],
    }
