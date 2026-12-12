"""Satellite catalogue search, provider health, and asset verification routes."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import DiscoveryRun, SatelliteAsset, SatelliteProviderRecord, SatelliteScene
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission
from backend.services.providers.catalogue import catalogue_service

router = APIRouter(prefix="/api/v1/catalogue", tags=["Satellite Catalogue"])


class CatalogueSearchRequest(BaseModel):
    study_area_id: str
    start_date: str | None = None
    end_date: str | None = None
    sensors: list[str] | None = None
    max_cloud_pct: float | None = None
    min_aoi_coverage: float | None = None
    limit: int = 50


def _scene_age_hours(acq_time: str) -> float | None:
    try:
        dt = datetime.fromisoformat(acq_time.replace("Z", "+00:00"))
        return round((datetime.now(timezone.utc) - dt).total_seconds() / 3600.0, 1)
    except Exception:
        return None


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)):
    rows = db.query(SatelliteProviderRecord).all()
    return {
        "providers": [
            {
                "id": r.id,
                "name": r.name,
                "provider_type": r.provider_type,
                "stac_url": r.stac_url,
                "auth_required": r.auth_required,
                "auth_configured": r.auth_configured,
                "status": r.status,
                "last_checked_at": r.last_checked_at,
                "last_success_at": r.last_success_at,
                "last_error": r.last_error,
            }
            for r in rows
        ]
    }


@router.post("/providers/check")
def check_providers(
    ctx: CurrentUserContext = Depends(require_permission("catalogue:search")),
    db: Session = Depends(get_db),
):
    results = catalogue_service.check_all_providers(db)
    record_audit_event(db, action="PROVIDERS_HEALTH_CHECK", resource_type="provider", user=ctx.user)
    db.commit()
    return {"providers": results}


@router.post("/search")
def search_catalogue(
    body: CatalogueSearchRequest,
    ctx: CurrentUserContext = Depends(require_permission("catalogue:search")),
    db: Session = Depends(get_db),
):
    try:
        res = catalogue_service.discover_for_study_area(
            db,
            body.study_area_id,
            start_date=body.start_date,
            end_date=body.end_date,
            sensors=body.sensors,
            max_cloud_pct=body.max_cloud_pct,
            min_aoi_coverage=body.min_aoi_coverage,
            trigger_type="manual",
            limit=body.limit,
        )
        record_audit_event(
            db,
            action="CATALOGUE_SEARCH",
            resource_type="study_area",
            resource_id=body.study_area_id,
            details=res,
            user=ctx.user,
        )
        db.commit()
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Satellite catalogue search failed: {exc}") from exc


@router.get("/scenes")
def list_scenes(
    study_area_id: str | None = None,
    sensor: str | None = None,
    eligibility_status: str | None = None,
    processing_status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(SatelliteScene)
    if study_area_id and study_area_id != "all":
        q = q.filter(SatelliteScene.study_area_id == study_area_id)
    if sensor:
        q = q.filter(SatelliteScene.sensor.ilike(f"%{sensor}%"))
    if eligibility_status:
        q = q.filter(SatelliteScene.eligibility_status == eligibility_status)
    if processing_status:
        q = q.filter(SatelliteScene.processing_status == processing_status)

    total = q.count()
    items = (
        q.order_by(SatelliteScene.acquisition_time.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "scenes": [
            {
                "id": s.id,
                "provider_id": s.provider_id,
                "collection_id": s.collection_id,
                "study_area_id": s.study_area_id,
                "scene_id": s.scene_id,
                "sensor": s.sensor,
                "acquisition_time": s.acquisition_time,
                "catalogue_publication_time": s.catalogue_publication_time,
                "data_availability_time": s.data_availability_time,
                "download_completion_time": s.download_completion_time,
                "age_hours": _scene_age_hours(s.acquisition_time),
                "cloud_cover_pct": s.cloud_cover_pct,
                "aoi_coverage_frac": s.aoi_coverage_frac,
                "bbox": json.loads(s.bbox_json) if s.bbox_json else None,
                "footprint_geojson": json.loads(s.footprint_geojson) if s.footprint_geojson else None,
                "crs": s.crs,
                "eligibility_status": s.eligibility_status,
                "rejection_reason": s.rejection_reason,
                "download_status": s.download_status,
                "processing_status": s.processing_status,
            }
            for s in items
        ],
    }


@router.get("/scenes/{scene_db_id}")
def get_scene_detail(scene_db_id: str, db: Session = Depends(get_db)):
    s = db.query(SatelliteScene).filter(SatelliteScene.id == scene_db_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found.")
    assets = db.query(SatelliteAsset).filter(SatelliteAsset.satellite_scene_id == s.id).all()
    return {
        "scene": {
            "id": s.id,
            "provider_id": s.provider_id,
            "collection_id": s.collection_id,
            "study_area_id": s.study_area_id,
            "scene_id": s.scene_id,
            "sensor": s.sensor,
            "acquisition_time": s.acquisition_time,
            "catalogue_publication_time": s.catalogue_publication_time,
            "data_availability_time": s.data_availability_time,
            "download_completion_time": s.download_completion_time,
            "cloud_cover_pct": s.cloud_cover_pct,
            "aoi_coverage_frac": s.aoi_coverage_frac,
            "eligibility_status": s.eligibility_status,
            "rejection_reason": s.rejection_reason,
            "download_status": s.download_status,
            "processing_status": s.processing_status,
            "extra": json.loads(s.extra_json or "{}"),
        },
        "assets": [
            {
                "id": a.id,
                "asset_key": a.asset_key,
                "href": a.href,
                "media_type": a.media_type,
                "is_available": a.is_available,
                "local_path_present": bool(a.local_path),
            }
            for a in assets
        ],
    }


@router.post("/scenes/{scene_db_id}/verify-assets")
def verify_scene_assets(
    scene_db_id: str,
    ctx: CurrentUserContext = Depends(require_permission("catalogue:search")),
    db: Session = Depends(get_db),
):
    s = db.query(SatelliteScene).filter(SatelliteScene.id == scene_db_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found.")
    assets = db.query(SatelliteAsset).filter(SatelliteAsset.satellite_scene_id == s.id).all()
    checks = {}
    for a in assets:
        if a.asset_key in ("green", "swir1", "nir", "scl", "qa"):
            ok, detail = catalogue_service.download_manager.verify_remote_asset(s.provider_id, a.href, a.asset_key)
            a.is_available = ok
            checks[a.asset_key] = {"available": ok, "detail": "Range GET verified" if ok else detail}
    db.commit()
    return {"scene_id": s.scene_id, "checks": checks}


@router.get("/discovery-runs")
def list_discovery_runs(study_area_id: str | None = None, limit: int = 25, db: Session = Depends(get_db)):
    q = db.query(DiscoveryRun)
    if study_area_id and study_area_id != "all":
        q = q.filter(DiscoveryRun.study_area_id == study_area_id)
    rows = q.order_by(DiscoveryRun.started_at.desc()).limit(limit).all()
    return {
        "discovery_runs": [
            {
                "id": r.id,
                "study_area_id": r.study_area_id,
                "trigger_type": r.trigger_type,
                "status": r.status,
                "scenes_found": r.scenes_found,
                "new_scenes": r.new_scenes,
                "eligible_scenes": r.eligible_scenes,
                "jobs_queued": r.jobs_queued,
                "provider_errors": json.loads(r.provider_errors_json or "{}"),
                "started_at": r.started_at,
                "completed_at": r.completed_at,
            }
            for r in rows
        ]
    }
