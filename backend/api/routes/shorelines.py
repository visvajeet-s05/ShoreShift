"""Extracted shoreline, transect crossing, and bridge provenance routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db.models import BridgedPosition, ExtractedShoreline, OutputArtifact, TransectObservation
from backend.db.session import get_db

router = APIRouter(prefix="/api/v1/shorelines", tags=["Shorelines"])


def _serialize_shoreline(s: ExtractedShoreline, include_geojson: bool = False) -> dict:
    out = {
        "id": s.id,
        "job_id": s.job_id,
        "study_area_id": s.study_area_id,
        "scene_db_id": s.scene_db_id,
        "scene_id": s.scene_id,
        "acquisition_date": s.acquisition_date,
        "sensor": s.sensor,
        "spatial_resolution_m": s.spatial_resolution_m,
        "extraction_method": s.extraction_method,
        "threshold_value": s.threshold_value,
        "crs": s.crs,
        "validity_status": s.validity_status,
        "processing_version": s.processing_version,
        "cloud_fraction_aoi": s.cloud_fraction_aoi,
        "n_transects_total": s.n_transects_total,
        "n_direct_crossings": s.n_direct_crossings,
        "n_bridged_positions": s.n_bridged_positions,
        "pct_bridged": s.pct_bridged,
        "median_bridge_m": s.median_bridge_m,
        "max_bridge_m": s.max_bridge_m,
        "n_rejected_crossings": s.n_rejected_crossings,
        "n_unobserved_gaps": s.n_unobserved_gaps,
        "quality_indicators": json.loads(s.quality_indicators_json or "{}"),
        "created_at": s.created_at,
    }
    if include_geojson:
        out["geojson"] = json.loads(s.geometry_geojson)
    return out


@router.get("")
def list_shorelines(
    study_area_id: str | None = None,
    sensor: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    include_geojson: bool = False,
    db: Session = Depends(get_db),
):
    q = db.query(ExtractedShoreline)
    if study_area_id and study_area_id != "all":
        q = q.filter(ExtractedShoreline.study_area_id == study_area_id)
    if sensor:
        q = q.filter(ExtractedShoreline.sensor.ilike(f"%{sensor}%"))
    total = q.count()
    rows = q.order_by(ExtractedShoreline.acquisition_date.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "shorelines": [_serialize_shoreline(r, include_geojson=include_geojson) for r in rows],
    }


@router.get("/{shoreline_id}")
def get_shoreline(shoreline_id: str, db: Session = Depends(get_db)):
    sh = db.query(ExtractedShoreline).filter(ExtractedShoreline.id == shoreline_id).first()
    if not sh:
        raise HTTPException(status_code=404, detail="Extracted shoreline not found.")
    artifacts = db.query(OutputArtifact).filter(OutputArtifact.job_id == sh.job_id).all()
    return {
        "shoreline": _serialize_shoreline(sh, include_geojson=True),
        "artifacts": [
            {
                "id": a.id,
                "artifact_type": a.artifact_type,
                "file_format": a.file_format,
                "size_bytes": a.size_bytes,
                "sha256_checksum": a.sha256_checksum,
            }
            for a in artifacts
        ],
    }


@router.get("/{shoreline_id}/transects")
def get_shoreline_transects(
    shoreline_id: str,
    bridged_only: bool = False,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    sh = db.query(ExtractedShoreline).filter(ExtractedShoreline.id == shoreline_id).first()
    if not sh:
        raise HTTPException(status_code=404, detail="Extracted shoreline not found.")
    q = db.query(TransectObservation).filter(TransectObservation.extracted_shoreline_id == shoreline_id)
    if bridged_only:
        q = q.filter(TransectObservation.is_bridged.is_(True))
    total = q.count()
    rows = q.order_by(TransectObservation.transect_index.asc()).offset(offset).limit(limit).all()
    bridges = db.query(BridgedPosition).filter(BridgedPosition.extracted_shoreline_id == shoreline_id).all()
    return {
        "total": total,
        "observations": [
            {
                "id": r.id,
                "transect_index": r.transect_index,
                "position_m": r.position_m,
                "intersection_status": r.intersection_status,
                "is_direct_crossing": r.is_direct_crossing,
                "is_bridged": r.is_bridged,
                "gap_m": r.gap_m,
                "gradient": r.gradient,
                "valid_frac": r.valid_frac,
                "n_crossings": r.n_crossings,
                "quality_flag": r.quality_flag,
                "extraction_method": r.extraction_method,
                "baseline_type": r.baseline_type,
            }
            for r in rows
        ],
        "bridged_positions": [
            {
                "transect_index": b.transect_index,
                "gap_m": b.gap_m,
                "max_allowed_bridge_m": b.max_allowed_bridge_m,
                "bridged_position_m": b.bridged_position_m,
                "provenance_note": b.provenance_note,
            }
            for b in bridges
        ],
    }
