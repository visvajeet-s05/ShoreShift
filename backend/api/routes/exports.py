"""Export generation and secure artifact download routes."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import ExportJob, OutputArtifact
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission
from backend.services.exports import create_export
from backend.storage import confine_any_allowed

router = APIRouter(prefix="/api/v1/exports", tags=["Exports & Artifacts"])


class CreateExportRequest(BaseModel):
    export_format: str  # geojson | gpkg | transect_csv | comparison_csv | change_csv | processing_json | qc_report | site_summary
    study_area_id: str | None = None
    include_archive: bool = True


def _serialize_export(e: ExportJob) -> dict:
    return {
        "id": e.id,
        "study_area_id": e.study_area_id,
        "export_format": e.export_format,
        "scope": e.scope,
        "status": e.status,
        "filename": Path(e.file_path).name if e.file_path else None,
        "sha256_checksum": e.sha256_checksum,
        "size_bytes": e.size_bytes,
        "error_message": e.error_message,
        "requested_by": e.requested_by,
        "created_at": e.created_at,
        "completed_at": e.completed_at,
    }


@router.post("", status_code=201)
def generate_export(
    body: CreateExportRequest,
    ctx: CurrentUserContext = Depends(require_permission("exports:write")),
    db: Session = Depends(get_db),
):
    try:
        job = create_export(
            db,
            export_format=body.export_format,
            study_area_id=body.study_area_id,
            requested_by=ctx.username,
            include_archive=body.include_archive,
        )
        record_audit_event(db, action="EXPORT_GENERATED", resource_type="export_job", resource_id=job.id, user=ctx.user)
        db.commit()
        return {"export": _serialize_export(job)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("")
def list_exports(
    ctx: CurrentUserContext = Depends(require_permission("exports:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ExportJob).order_by(ExportJob.created_at.desc()).limit(50).all()
    arts = db.query(OutputArtifact).order_by(OutputArtifact.created_at.desc()).limit(100).all()
    return {
        "exports": [_serialize_export(r) for r in rows],
        "artifacts": [
            {
                "id": a.id,
                "job_id": a.job_id,
                "study_area_id": a.study_area_id,
                "artifact_type": a.artifact_type,
                "file_format": a.file_format,
                "filename": Path(a.file_path).name,
                "sha256_checksum": a.sha256_checksum,
                "size_bytes": a.size_bytes,
                "created_at": a.created_at,
            }
            for a in arts
        ],
    }


@router.get("/{export_id}/download")
def download_export(export_id: str, db: Session = Depends(get_db)):
    job = db.query(ExportJob).filter(ExportJob.id == export_id).first()
    if not job or not job.file_path:
        raise HTTPException(status_code=404, detail="Export file not found.")
    try:
        safe_path = confine_any_allowed(job.file_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not safe_path.exists():
        raise HTTPException(status_code=404, detail="Export file missing on disk.")
    return FileResponse(path=safe_path, filename=safe_path.name)


@router.get("/artifacts/{artifact_id}/download")
def download_artifact(artifact_id: str, db: Session = Depends(get_db)):
    art = db.query(OutputArtifact).filter(OutputArtifact.id == artifact_id).first()
    if not art:
        raise HTTPException(status_code=404, detail="Artifact not found.")
    try:
        safe_path = confine_any_allowed(art.file_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not safe_path.exists():
        raise HTTPException(status_code=404, detail="Artifact missing on disk.")
    return FileResponse(path=safe_path, filename=safe_path.name)
