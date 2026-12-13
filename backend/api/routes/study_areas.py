"""Study Area & AOI geometry management routes."""
from __future__ import annotations

import json
import secrets
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from shapely.geometry import shape
from shapely.validation import explain_validity
from sqlalchemy.orm import Session

from backend.db.models import AOIGeometry, Baseline, SatelliteScene, StudyArea, TransectRecord
from backend.db.session import get_db
from backend.security.auth import CurrentUserContext, record_audit_event, require_permission, utc_now_iso

router = APIRouter(prefix="/api/v1/study-areas", tags=["Study Areas"])


def _validate_geojson_polygon(raw_geojson: str | dict) -> tuple[dict, object, list[float]]:
    obj = json.loads(raw_geojson) if isinstance(raw_geojson, str) else raw_geojson
    if not isinstance(obj, dict) or "type" not in obj:
        raise ValueError("Boundary must be valid GeoJSON.")
    if obj["type"] == "FeatureCollection":
        feats = obj.get("features") or []
        if not feats:
            raise ValueError("GeoJSON FeatureCollection is empty.")
        geom_dict = feats[0].get("geometry")
        feature_obj = feats[0]
    elif obj["type"] == "Feature":
        geom_dict = obj.get("geometry")
        feature_obj = obj
    else:
        geom_dict = obj
        feature_obj = {"type": "Feature", "properties": {}, "geometry": obj}

    if not geom_dict:
        raise ValueError("GeoJSON Feature is missing geometry.")
    shp = shape(geom_dict)
    if shp.is_empty:
        raise ValueError("AOI geometry is empty.")
    if not shp.is_valid:
        raise ValueError(f"Invalid AOI geometry topology: {explain_validity(shp)}")
    if shp.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"AOI boundary must be Polygon or MultiPolygon, got {shp.geom_type}.")
    minx, miny, maxx, maxy = shp.bounds
    if not (-180 <= minx < maxx <= 180 and -90 <= miny < maxy <= 90):
        raise ValueError("AOI coordinates must be valid WGS84 (EPSG:4326) lon/lat bounds.")
    # Guard against accidental continent-sized boxes
    if (maxx - minx) > 2.0 or (maxy - miny) > 2.0:
        raise ValueError("AOI span exceeds 2 degrees; please define a focused coastal monitoring corridor.")
    return feature_obj, shp, [minx, miny, maxx, maxy]


class CreateStudyAreaRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    latitude: float | None = None
    longitude: float | None = None
    environment_type: str = Field(..., min_length=2, max_length=128)
    boundary_geojson: dict | str | None = None
    beach_slope_deg: float | None = None
    slope_uncertainty_deg: float | None = None
    researcher_notes: str | None = None
    monitoring_enabled: bool = True
    sensors: list[str] = Field(default_factory=lambda: ["sentinel-2", "landsat-8", "landsat-9"])
    max_cloud_pct: float = 30.0
    min_aoi_coverage: float = 0.95
    min_crossings_frac: float = 0.50
    max_bridge_m: float = 30.0
    schedule_interval_minutes: int = 360
    processing_priority: int = 5
    auto_process: bool = False


class UpdateStudyAreaRequest(BaseModel):
    name: str | None = None
    environment_type: str | None = None
    suitability_confirmed: int | None = None
    beach_slope_deg: float | None = None
    slope_uncertainty_deg: float | None = None
    researcher_notes: str | None = None
    boundary_geojson: dict | str | None = None
    monitoring_enabled: bool | None = None
    sensors: list[str] | None = None
    date_start: str | None = None
    date_end: str | None = None
    max_cloud_pct: float | None = None
    min_aoi_coverage: float | None = None
    min_crossings_frac: float | None = None
    max_bridge_m: float | None = None
    schedule_interval_minutes: int | None = None
    processing_priority: int | None = None
    auto_process: bool | None = None


def _serialize_study_area(db: Session, sa: StudyArea) -> dict:
    aoi = (
        db.query(AOIGeometry)
        .filter(AOIGeometry.study_area_id == sa.id, AOIGeometry.is_active.is_(True))
        .order_by(AOIGeometry.version.desc())
        .first()
    )
    baseline = (
        db.query(Baseline)
        .filter(Baseline.study_area_id == sa.id, Baseline.is_active.is_(True))
        .order_by(Baseline.version.desc())
        .first()
    )
    latest_scene = (
        db.query(SatelliteScene)
        .filter(SatelliteScene.study_area_id == sa.id, SatelliteScene.eligibility_status == "ELIGIBLE")
        .order_by(SatelliteScene.acquisition_time.desc())
        .first()
    )
    return {
        "id": sa.id,
        "name": sa.name,
        "latitude": sa.latitude,
        "longitude": sa.longitude,
        "environment_type": sa.environment_type,
        "boundary_geojson": sa.boundary_geojson,
        "beach_slope_deg": sa.beach_slope_deg,
        "slope_uncertainty_deg": sa.slope_uncertainty_deg,
        "suitability_confirmed": sa.suitability_confirmed,
        "researcher_notes": sa.researcher_notes,
        "created_at": sa.created_at,
        "is_path_c_site": sa.id in ("S1", "S2", "S3", "S4"),
        "aoi": (
            {
                "id": aoi.id,
                "version": aoi.version,
                "bbox": [aoi.bbox_minx, aoi.bbox_miny, aoi.bbox_maxx, aoi.bbox_maxy],
                "baseline_stage": aoi.baseline_stage,
                "baseline_reason": aoi.baseline_reason,
                "waterline_km": aoi.waterline_km,
                "alignment_deg": aoi.alignment_deg,
                "monitoring_enabled": aoi.monitoring_enabled,
                "sensors": json.loads(aoi.sensors_json or "[]"),
                "date_start": aoi.date_start,
                "date_end": aoi.date_end,
                "max_cloud_pct": aoi.max_cloud_pct,
                "min_aoi_coverage": aoi.min_aoi_coverage,
                "min_crossings_frac": aoi.min_crossings_frac,
                "max_bridge_m": aoi.max_bridge_m,
                "schedule_interval_minutes": aoi.schedule_interval_minutes,
                "processing_priority": aoi.processing_priority,
                "auto_process": aoi.auto_process,
                "last_discovery_at": aoi.last_discovery_at,
            }
            if aoi
            else None
        ),
        "baseline": (
            {
                "id": baseline.id,
                "baseline_type": baseline.baseline_type,
                "fallback_used": baseline.fallback_used,
                "fallback_reason": baseline.fallback_reason,
                "waterline_km": baseline.waterline_km,
                "alignment_deg": baseline.alignment_deg,
            }
            if baseline
            else None
        ),
        "latest_usable_scene": (
            {
                "scene_id": latest_scene.scene_id,
                "sensor": latest_scene.sensor,
                "acquisition_time": latest_scene.acquisition_time,
                "processing_status": latest_scene.processing_status,
            }
            if latest_scene
            else None
        ),
    }


@router.get("")
def list_study_areas(db: Session = Depends(get_db)):
    rows = db.query(StudyArea).order_by(StudyArea.created_at.asc()).all()
    return {"study_areas": [_serialize_study_area(db, r) for r in rows]}


@router.get("/{study_area_id}")
def get_study_area(study_area_id: str, db: Session = Depends(get_db)):
    sa = db.query(StudyArea).filter(StudyArea.id == study_area_id).first()
    if not sa:
        raise HTTPException(status_code=404, detail="Study area not found.")
    return {"study_area": _serialize_study_area(db, sa)}


@router.post("", status_code=201)
def create_study_area(
    body: CreateStudyAreaRequest,
    ctx: CurrentUserContext = Depends(require_permission("study_areas:write")),
    db: Session = Depends(get_db),
):
    now = utc_now_iso()
    if body.boundary_geojson:
        try:
            feat, shp, bounds = _validate_geojson_polygon(body.boundary_geojson)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        lat = body.latitude if body.latitude is not None else shp.centroid.y
        lon = body.longitude if body.longitude is not None else shp.centroid.x
        boundary_str = json.dumps(feat)
    else:
        if body.latitude is None or body.longitude is None:
            raise HTTPException(status_code=400, detail="Provide either boundary_geojson or latitude + longitude.")
        lat, lon = body.latitude, body.longitude
        feat = {
            "type": "Feature",
            "properties": {"name": f"{body.name.strip()} AOI"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [lon - 0.015, lat - 0.015],
                        [lon + 0.015, lat - 0.015],
                        [lon + 0.015, lat + 0.015],
                        [lon - 0.015, lat + 0.015],
                        [lon - 0.015, lat - 0.015],
                    ]
                ],
            },
        }
        _, shp, bounds = _validate_geojson_polygon(feat)
        boundary_str = json.dumps(feat)

    sa_id = f"sa-{secrets.token_hex(5)}"
    sa = StudyArea(
        id=sa_id,
        name=body.name.strip(),
        latitude=lat,
        longitude=lon,
        environment_type=body.environment_type,
        boundary_geojson=boundary_str,
        beach_slope_deg=body.beach_slope_deg,
        slope_uncertainty_deg=body.slope_uncertainty_deg,
        suitability_confirmed=0,
        researcher_notes=body.researcher_notes,
        created_at=now,
    )
    db.add(sa)
    db.flush()

    aoi = AOIGeometry(
        id=f"aoi-{sa_id}",
        study_area_id=sa_id,
        version=1,
        kind="aoi",
        geojson_text=boundary_str,
        wkt_text=shp.wkt,
        bbox_minx=bounds[0],
        bbox_miny=bounds[1],
        bbox_maxx=bounds[2],
        bbox_maxy=bounds[3],
        crs="EPSG:4326",
        is_active=True,
        monitoring_enabled=body.monitoring_enabled,
        sensors_json=json.dumps(body.sensors),
        max_cloud_pct=body.max_cloud_pct,
        min_aoi_coverage=body.min_aoi_coverage,
        min_crossings_frac=body.min_crossings_frac,
        max_bridge_m=body.max_bridge_m,
        schedule_interval_minutes=body.schedule_interval_minutes,
        processing_priority=body.processing_priority,
        auto_process=body.auto_process,
        created_at=now,
    )
    db.add(aoi)
    record_audit_event(db, action="STUDY_AREA_CREATED", resource_type="study_area", resource_id=sa_id, user=ctx.user)
    db.commit()
    return {"study_area": _serialize_study_area(db, sa)}


@router.patch("/{study_area_id}")
def update_study_area(
    study_area_id: str,
    body: UpdateStudyAreaRequest,
    ctx: CurrentUserContext = Depends(require_permission("study_areas:write")),
    db: Session = Depends(get_db),
):
    sa = db.query(StudyArea).filter(StudyArea.id == study_area_id).first()
    if not sa:
        raise HTTPException(status_code=404, detail="Study area not found.")

    if body.name is not None:
        sa.name = body.name.strip()
    if body.environment_type is not None:
        sa.environment_type = body.environment_type
    if body.suitability_confirmed is not None:
        sa.suitability_confirmed = 1 if body.suitability_confirmed else 0
    if body.beach_slope_deg is not None:
        sa.beach_slope_deg = body.beach_slope_deg
    if body.slope_uncertainty_deg is not None:
        sa.slope_uncertainty_deg = body.slope_uncertainty_deg
    if body.researcher_notes is not None:
        sa.researcher_notes = body.researcher_notes

    aoi = (
        db.query(AOIGeometry)
        .filter(AOIGeometry.study_area_id == study_area_id, AOIGeometry.is_active.is_(True))
        .order_by(AOIGeometry.version.desc())
        .first()
    )
    if body.boundary_geojson is not None:
        try:
            feat, shp, bounds = _validate_geojson_polygon(body.boundary_geojson)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        b_str = json.dumps(feat)
        sa.boundary_geojson = b_str
        sa.latitude = shp.centroid.y
        sa.longitude = shp.centroid.x
        next_ver = (aoi.version + 1) if aoi else 1
        if aoi:
            aoi.is_active = False
        new_aoi = AOIGeometry(
            id=f"aoi-{study_area_id}-v{next_ver}",
            study_area_id=study_area_id,
            version=next_ver,
            kind="aoi",
            geojson_text=b_str,
            wkt_text=shp.wkt,
            bbox_minx=bounds[0],
            bbox_miny=bounds[1],
            bbox_maxx=bounds[2],
            bbox_maxy=bounds[3],
            crs="EPSG:4326",
            is_active=True,
            monitoring_enabled=body.monitoring_enabled if body.monitoring_enabled is not None else (aoi.monitoring_enabled if aoi else True),
            sensors_json=json.dumps(body.sensors) if body.sensors is not None else (aoi.sensors_json if aoi else '["sentinel-2","landsat-8","landsat-9"]'),
            date_start=body.date_start if body.date_start is not None else (aoi.date_start if aoi else None),
            date_end=body.date_end if body.date_end is not None else (aoi.date_end if aoi else None),
            max_cloud_pct=body.max_cloud_pct if body.max_cloud_pct is not None else (aoi.max_cloud_pct if aoi else 30.0),
            min_aoi_coverage=body.min_aoi_coverage if body.min_aoi_coverage is not None else (aoi.min_aoi_coverage if aoi else 0.95),
            min_crossings_frac=body.min_crossings_frac if body.min_crossings_frac is not None else (aoi.min_crossings_frac if aoi else 0.50),
            max_bridge_m=body.max_bridge_m if body.max_bridge_m is not None else (aoi.max_bridge_m if aoi else 30.0),
            schedule_interval_minutes=body.schedule_interval_minutes if body.schedule_interval_minutes is not None else (aoi.schedule_interval_minutes if aoi else 360),
            processing_priority=body.processing_priority if body.processing_priority is not None else (aoi.processing_priority if aoi else 5),
            auto_process=body.auto_process if body.auto_process is not None else (aoi.auto_process if aoi else False),
            created_at=utc_now_iso(),
        )
        db.add(new_aoi)
    elif aoi:
        if body.monitoring_enabled is not None:
            aoi.monitoring_enabled = body.monitoring_enabled
        if body.sensors is not None:
            aoi.sensors_json = json.dumps(body.sensors)
        if body.date_start is not None:
            aoi.date_start = body.date_start
        if body.date_end is not None:
            aoi.date_end = body.date_end
        if body.max_cloud_pct is not None:
            aoi.max_cloud_pct = body.max_cloud_pct
        if body.min_aoi_coverage is not None:
            aoi.min_aoi_coverage = body.min_aoi_coverage
        if body.min_crossings_frac is not None:
            aoi.min_crossings_frac = body.min_crossings_frac
        if body.max_bridge_m is not None:
            aoi.max_bridge_m = body.max_bridge_m
        if body.schedule_interval_minutes is not None:
            aoi.schedule_interval_minutes = body.schedule_interval_minutes
        if body.processing_priority is not None:
            aoi.processing_priority = body.processing_priority
        if body.auto_process is not None:
            aoi.auto_process = body.auto_process

    record_audit_event(db, action="STUDY_AREA_UPDATED", resource_type="study_area", resource_id=study_area_id, user=ctx.user)
    db.commit()
    return {"study_area": _serialize_study_area(db, sa)}


@router.post("/{study_area_id}/validate-aoi")
def validate_aoi(study_area_id: str, db: Session = Depends(get_db)):
    sa = db.query(StudyArea).filter(StudyArea.id == study_area_id).first()
    if not sa:
        raise HTTPException(status_code=404, detail="Study area not found.")
    if not sa.boundary_geojson:
        return {"valid": False, "errors": ["No boundary GeoJSON configured."]}
    try:
        _, shp, bounds = _validate_geojson_polygon(sa.boundary_geojson)
        return {
            "valid": True,
            "geometry_type": shp.geom_type,
            "bbox_wgs84": bounds,
            "centroid": [round(shp.centroid.x, 6), round(shp.centroid.y, 6)],
            "approx_area_km2": round(shp.area * (111.0 * 111.0), 3),
        }
    except Exception as exc:
        return {"valid": False, "errors": [str(exc)]}


@router.post("/{study_area_id}/upload-boundary")
async def upload_boundary(
    study_area_id: str,
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(require_permission("study_areas:write")),
    db: Session = Depends(get_db),
):
    sa = db.query(StudyArea).filter(StudyArea.id == study_area_id).first()
    if not sa:
        raise HTTPException(status_code=404, detail="Study area not found.")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".geojson", ".json", ".gpkg"):
        raise HTTPException(status_code=400, detail="Upload .geojson, .json, or .gpkg file for AOI boundary.")

    max_bytes = 25 * 1024 * 1024
    if file.size is not None and file.size > max_bytes:
        raise HTTPException(status_code=400, detail="Boundary file exceeds 25 MB limit.")
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(status_code=400, detail="Boundary file exceeds 25 MB limit.")

    if ext in (".geojson", ".json"):
        try:
            geojson_obj = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid GeoJSON: {exc}") from exc
    else:
        # Read first polygon feature from OGC GeoPackage (.gpkg)
        from shapely import wkb

        with tempfile.NamedTemporaryFile(suffix=".gpkg", delete=False) as tf:
            tf.write(raw)
            tmp_path = Path(tf.name)
        try:
            with closing(sqlite3.connect(tmp_path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
                conn.execute("PRAGMA trusted_schema=OFF")
                tbl_row = conn.execute(
                    "SELECT table_name, column_name FROM gpkg_geometry_columns LIMIT 1"
                ).fetchone()
                if not tbl_row:
                    raise ValueError("GeoPackage contains no geometry tables.")
                tname, gcol = (name.replace('"', '""') for name in tbl_row)
                row = conn.execute(f'SELECT "{gcol}" FROM "{tname}" LIMIT 1').fetchone()
            if not row or not row[0]:
                raise ValueError("GeoPackage table has no geometry rows.")
            blob: bytes = row[0]
            # Strip GeoPackage binary header (starts with GP, flags byte at index 3)
            if blob[:2] == b"GP":
                flags = blob[3]
                env_ind = (flags >> 1) & 0x07
                env_sizes = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
                hdr_len = 8 + env_sizes.get(env_ind, 0)
                geom = wkb.loads(blob[hdr_len:])
            else:
                geom = wkb.loads(blob)
            from shapely.geometry import mapping

            geojson_obj = {"type": "Feature", "properties": {"source": file.filename}, "geometry": mapping(geom)}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid GeoPackage boundary: {exc}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    return update_study_area(
        study_area_id,
        UpdateStudyAreaRequest(boundary_geojson=geojson_obj),
        ctx=ctx,
        db=db,
    )


@router.get("/{study_area_id}/baselines-transects")
def get_baselines_and_transects(study_area_id: str, db: Session = Depends(get_db)):
    baseline = (
        db.query(Baseline)
        .filter(Baseline.study_area_id == study_area_id, Baseline.is_active.is_(True))
        .order_by(Baseline.version.desc())
        .first()
    )
    transects = (
        db.query(TransectRecord)
        .filter(TransectRecord.baseline_id == baseline.id)
        .order_by(TransectRecord.transect_index.asc())
        .all()
        if baseline
        else []
    )
    return {
        "study_area_id": study_area_id,
        "baseline": (
            {
                "id": baseline.id,
                "baseline_type": baseline.baseline_type,
                "fallback_used": baseline.fallback_used,
                "fallback_reason": baseline.fallback_reason,
                "geojson": json.loads(baseline.geojson_text),
            }
            if baseline
            else None
        ),
        "transects_geojson": {
            "type": "FeatureCollection",
            "features": [json.loads(t.geojson_text) for t in transects],
        },
    }
