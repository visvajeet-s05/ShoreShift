"""Operational dashboard, system health, admin, and configuration routes."""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.models import (
    AuditEvent,
    CrossSensorComparison,
    ExtractedShoreline,
    ProcessingConfiguration,
    ProcessingJob,
    QualityWarning,
    ReliabilityAssessment,
    Role,
    SatelliteProviderRecord,
    SatelliteScene,
    ShorelineChangeResult,
    StudyArea,
    User,
)
from backend.db.session import check_db_health, get_db
from backend.security.auth import (
    CurrentUserContext,
    hash_password,
    record_audit_event,
    require_permission,
    require_roles,
    utc_now_iso,
)
from backend.services.research_archive import get_archive_summary
from backend.storage import storage_usage_summary
from backend.workers.queue import ACTIVE_STATES, worker_pool
from backend.workers.scheduler import DiscoveryAlreadyRunning, nrt_scheduler

router = APIRouter(prefix="/api/v1", tags=["Operational Dashboard & Admin"])


def _age_hours(iso_ts: str | None) -> float | None:
    if not iso_ts:
        return None
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return round((datetime.now(timezone.utc) - dt).total_seconds() / 3600.0, 1)
    except Exception:
        return None


@router.get("/dashboard")
def operational_dashboard(study_area_id: str | None = None, db: Session = Depends(get_db)):
    sa_q = db.query(StudyArea)
    sc_q = db.query(SatelliteScene)
    job_q = db.query(ProcessingJob)
    sh_q = db.query(ExtractedShoreline)
    cmp_q = db.query(CrossSensorComparison)
    rel_q = db.query(ReliabilityAssessment)
    chg_q = db.query(ShorelineChangeResult)
    wrn_q = db.query(QualityWarning)

    if study_area_id and study_area_id != "all":
        sc_q = sc_q.filter(SatelliteScene.study_area_id == study_area_id)
        job_q = job_q.filter(ProcessingJob.study_area_id == study_area_id)
        sh_q = sh_q.filter(ExtractedShoreline.study_area_id == study_area_id)
        cmp_q = cmp_q.filter(CrossSensorComparison.study_area_id == study_area_id)
        rel_q = rel_q.filter(ReliabilityAssessment.study_area_id == study_area_id)
        chg_q = chg_q.filter(ShorelineChangeResult.study_area_id == study_area_id)
        wrn_q = wrn_q.filter(QualityWarning.study_area_id == study_area_id)

    latest_usable_scene = (
        sc_q.filter(SatelliteScene.eligibility_status == "ELIGIBLE")
        .order_by(SatelliteScene.acquisition_time.desc())
        .first()
    )
    latest_completed_job = (
        job_q.filter(ProcessingJob.status.in_(["COMPLETED", "COMPLETED_WITH_WARNINGS"]))
        .order_by(ProcessingJob.completed_at.desc())
        .first()
    )
    providers = db.query(SatelliteProviderRecord).all()
    all_jobs = job_q.all()
    pending_jobs = sum(1 for j in all_jobs if j.status in ACTIVE_STATES)
    failed_jobs = sum(1 for j in all_jobs if j.status == "FAILED")
    completed_jobs = sum(1 for j in all_jobs if j.status in ("COMPLETED", "COMPLETED_WITH_WARNINGS"))

    rels = rel_q.all()
    rel_counts = {
        "RELIABLE_FOR_SCREENING": sum(1 for r in rels if r.reliability_status == "RELIABLE_FOR_SCREENING"),
        "REQUIRES_REVIEW": sum(1 for r in rels if r.reliability_status == "REQUIRES_REVIEW"),
        "LOW_RELIABILITY": sum(1 for r in rels if r.reliability_status == "LOW_RELIABILITY"),
        "INSUFFICIENT_EVIDENCE": sum(1 for r in rels if r.reliability_status == "INSUFFICIENT_EVIDENCE"),
    }

    comps = cmp_q.all()
    recent_changes = chg_q.order_by(ShorelineChangeResult.created_at.desc()).limit(5).all()
    warnings = wrn_q.order_by(QualityWarning.created_at.desc()).limit(10).all()

    archive = get_archive_summary()

    return {
        "monitoring_paradigm": "NEAR_REAL_TIME_EVENT_DRIVEN",
        "observation_status": (
            "AVAILABLE" if latest_usable_scene else "NO NEW SUITABLE OBSERVATION AVAILABLE"
        ),
        "latest_usable_observation": (
            {
                "id": latest_usable_scene.id,
                "study_area_id": latest_usable_scene.study_area_id,
                "scene_id": latest_usable_scene.scene_id,
                "sensor": latest_usable_scene.sensor,
                "acquisition_time": latest_usable_scene.acquisition_time,
                "catalogue_publication_time": latest_usable_scene.catalogue_publication_time,
                "data_availability_time": latest_usable_scene.data_availability_time,
                "age_hours": _age_hours(latest_usable_scene.acquisition_time),
                "cloud_cover_pct": latest_usable_scene.cloud_cover_pct,
                "processing_status": latest_usable_scene.processing_status,
            }
            if latest_usable_scene
            else None
        ),
        "latest_successful_job": (
            {
                "id": latest_completed_job.id,
                "study_area_id": latest_completed_job.study_area_id,
                "status": latest_completed_job.status,
                "completed_at": latest_completed_job.completed_at,
                "published_at": latest_completed_job.published_at,
            }
            if latest_completed_job
            else None
        ),
        "counts": {
            "active_study_areas": sa_q.count(),
            "discovered_scenes": sc_q.count(),
            "eligible_scenes": sc_q.filter(SatelliteScene.eligibility_status == "ELIGIBLE").count(),
            "extracted_shorelines": sh_q.count(),
            "pending_jobs": pending_jobs,
            "failed_jobs": failed_jobs,
            "completed_jobs": completed_jobs,
            "operational_comparisons_ok": sum(1 for c in comps if c.comparison_status == "COMPARISON_SUCCESS"),
            "operational_comparisons_total": len(comps),
        },
        "providers": [
            {
                "id": p.id,
                "name": p.name,
                "status": p.status,
                "last_checked_at": p.last_checked_at,
                "last_success_at": p.last_success_at,
                "last_error": p.last_error,
            }
            for p in providers
        ],
        "reliability_summary": rel_counts,
        "recent_changes": [
            {
                "id": c.id,
                "study_area_id": c.study_area_id,
                "analysis_mode": c.analysis_mode,
                "start_date": c.start_date,
                "end_date": c.end_date,
                "conclusion": c.conclusion,
                "reliability_status": c.reliability_status,
                "median_displacement_m": c.median_displacement_m,
                "created_at": c.created_at,
            }
            for c in recent_changes
        ],
        "recent_warnings": [
            {
                "id": w.id,
                "study_area_id": w.study_area_id,
                "severity": w.severity,
                "warning_code": w.warning_code,
                "message": w.message,
                "created_at": w.created_at,
            }
            for w in warnings
        ],
        "research_archive": {
            "research_status": archive["research_status"],
            "totals": archive["totals"],
        },
    }


@router.get("/admin/health")
def system_health(db: Session = Depends(get_db)):
    db_h = check_db_health()
    providers = db.query(SatelliteProviderRecord).all()
    latest_job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.status.in_(["COMPLETED", "COMPLETED_WITH_WARNINGS"]))
        .order_by(ProcessingJob.completed_at.desc())
        .first()
    )
    queued_count = db.query(ProcessingJob).filter(ProcessingJob.status.in_(list(ACTIVE_STATES))).count()
    return {
        "ok": db_h.get("ok", False),
        "service": "ShoreShift Operational API (FastAPI)",
        "database": db_h,
        "workers": worker_pool.status(),
        "scheduler": nrt_scheduler.status(),
        "queue": {"active_or_queued": queued_count},
        "storage": storage_usage_summary(),
        "providers": [
            {"id": p.id, "name": p.name, "status": p.status, "last_checked_at": p.last_checked_at, "last_error": p.last_error}
            for p in providers
        ],
        "latest_successful_processing_time": latest_job.completed_at if latest_job else None,
        "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
    }


@router.get("/admin/configs")
def list_configs(db: Session = Depends(get_db)):
    rows = db.query(ProcessingConfiguration).order_by(ProcessingConfiguration.created_at.desc()).all()
    return {
        "configs": [
            {
                "id": r.id,
                "version": r.version,
                "name": r.name,
                "index_name": r.index_name,
                "res_m": r.res_m,
                "transect_spacing_m": r.transect_spacing_m,
                "max_cloud_pct": r.max_cloud_pct,
                "min_aoi_coverage": r.min_aoi_coverage,
                "min_crossings_frac": r.min_crossings_frac,
                "max_bridge_m": r.max_bridge_m,
                "pair_max_days": r.pair_max_days,
                "baseline_fallback_enabled": r.baseline_fallback_enabled,
                "is_active": r.is_active,
                "created_by": r.created_by,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }


class CreateConfigRequest(BaseModel):
    version: str = Field(..., min_length=2, max_length=64)
    name: str
    index_name: str = "MNDWI"
    res_m: float = 10.0
    transect_spacing_m: float = 100.0
    max_cloud_pct: float = 30.0
    min_aoi_coverage: float = 0.95
    min_crossings_frac: float = 0.50
    max_bridge_m: float = 30.0
    pair_max_days: int = 3
    activate: bool = True


@router.post("/admin/configs", status_code=201)
def create_config(
    body: CreateConfigRequest,
    ctx: CurrentUserContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(ProcessingConfiguration).filter(ProcessingConfiguration.version == body.version).first():
        raise HTTPException(status_code=400, detail=f"Configuration version '{body.version}' already exists.")
    if body.activate:
        db.query(ProcessingConfiguration).update({"is_active": False})
    cfg = ProcessingConfiguration(
        id=f"cfg-{secrets.token_hex(5)}",
        version=body.version,
        name=body.name,
        index_name=body.index_name,
        res_m=body.res_m,
        transect_spacing_m=body.transect_spacing_m,
        max_cloud_pct=body.max_cloud_pct,
        min_aoi_coverage=body.min_aoi_coverage,
        min_crossings_frac=body.min_crossings_frac,
        max_bridge_m=body.max_bridge_m,
        pair_max_days=body.pair_max_days,
        baseline_fallback_enabled=True,
        is_active=body.activate,
        created_by=ctx.username,
        created_at=utc_now_iso(),
    )
    db.add(cfg)
    record_audit_event(db, action="CONFIG_CREATED", resource_type="processing_config", resource_id=cfg.id, user=ctx.user)
    db.commit()
    return {"config_id": cfg.id, "version": cfg.version}


@router.post("/admin/scheduler/trigger")
def trigger_scheduler(
    ctx: CurrentUserContext = Depends(require_permission("catalogue:search")),
    db: Session = Depends(get_db),
):
    try:
        results = nrt_scheduler.run_due_discoveries(force_all=True)
    except DiscoveryAlreadyRunning as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    record_audit_event(db, action="SCHEDULER_MANUAL_TRIGGER", resource_type="scheduler", details={"count": len(results)}, user=ctx.user)
    db.commit()
    return {"results": results}


@router.get("/admin/users")
def list_users(ctx: CurrentUserContext = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    users = db.query(User).all()
    roles = {r.id: r.name for r in db.query(Role).all()}
    return {
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "full_name": u.full_name,
                "role": roles.get(u.role_id, "viewer"),
                "is_active": u.is_active,
                "created_at": u.created_at,
                "last_login_at": u.last_login_at,
            }
            for u in users
        ]
    }


@router.get("/admin/roles")
def list_roles(ctx: CurrentUserContext = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return {
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "permissions": json.loads(r.permissions_json or "[]"),
            }
            for r in db.query(Role).all()
        ]
    }


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=8, max_length=256)
    email: str | None = None
    full_name: str = ""
    role_name: str = "analyst"


@router.post("/admin/users", status_code=201)
def create_user(
    body: CreateUserRequest,
    ctx: CurrentUserContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.username == body.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    role = db.query(Role).filter(Role.name == body.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role_name.")
    u = User(
        id=f"usr-{secrets.token_hex(5)}",
        username=body.username.strip(),
        email=body.email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role_id=role.id,
        is_active=True,
        created_at=utc_now_iso(),
    )
    db.add(u)
    record_audit_event(db, action="USER_CREATED", resource_type="user", resource_id=u.id, user=ctx.user)
    db.commit()
    return {"id": u.id, "username": u.username, "role": role.name}


@router.get("/admin/audit-logs")
def list_audit_logs(
    limit: int = 100,
    ctx: CurrentUserContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit).all()
    return {
        "audit_logs": [
            {
                "id": r.id,
                "username": r.username,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "status": r.status,
                "details": json.loads(r.details_json or "{}"),
                "ip_address": r.ip_address,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }
