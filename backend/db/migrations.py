"""Idempotent controlled database migrations and operational baseline seeding."""
from __future__ import annotations

import csv
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

from shapely.geometry import shape
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import (
    AOIGeometry,
    AppSetting,
    Baseline,
    ProcessingConfiguration,
    Role,
    SatelliteCollectionRecord,
    SatelliteProviderRecord,
    SchemaMigration,
    StudyArea,
    TransectRecord,
    User,
)
from backend.db.session import Base, engine, is_postgres
from backend.security.auth import hash_password
from backend.storage import ensure_storage_tree


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_migrations() -> None:
    """Create/upgrade tables and apply controlled seed migrations without altering Path C archive files."""
    ensure_storage_tree()
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    # Ensure PostGIS extension if PostgreSQL is used
    if is_postgres():
        with engine.begin() as conn:
            try:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            except Exception:
                pass

    # Create all declared tables if missing (never drops existing data)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        _apply_migration(db, "001_roles_and_users", _seed_roles_and_users)
        _apply_migration(db, "002_providers_and_collections", _seed_providers_and_collections)
        _apply_migration(db, "003_processing_config_v1", _seed_processing_config)
        _apply_migration(db, "004_ingest_path_c_aois_and_transects", _seed_path_c_aois_and_transects)
        _apply_migration(db, "005_default_settings", _seed_default_settings)
        db.commit()


def _apply_migration(db: Session, version: str, fn) -> None:
    if db.query(SchemaMigration).filter(SchemaMigration.version == version).first():
        return
    fn(db)
    db.add(SchemaMigration(version=version, name=version, applied_at=_now()))
    db.flush()


def _seed_roles_and_users(db: Session) -> None:
    now = _now()
    roles = [
        ("role-admin", "admin", "Full operational, scientific, and system administration access", ["*"]),
        (
            "role-analyst",
            "analyst",
            "Coastal remote sensing operator: manage AOIs, discover scenes, run jobs, export results",
            [
                "study_areas:read",
                "study_areas:write",
                "catalogue:read",
                "catalogue:search",
                "jobs:read",
                "jobs:write",
                "analysis:read",
                "analysis:write",
                "exports:read",
                "exports:write",
            ],
        ),
        (
            "role-viewer",
            "viewer",
            "Read-only access to maps, research archive, operational results, and exports",
            ["study_areas:read", "catalogue:read", "jobs:read", "analysis:read", "exports:read"],
        ),
    ]
    for rid, name, desc, perms in roles:
        if not db.query(Role).filter(Role.id == rid).first():
            db.add(
                Role(
                    id=rid,
                    name=name,
                    description=desc,
                    permissions_json=json.dumps(perms),
                    created_at=now,
                )
            )
    db.flush()

    users = [
        (
            "usr-admin",
            settings.seed_admin_username,
            "admin@shoreshift.local",
            "ShoreShift Administrator",
            settings.seed_admin_password,
            "role-admin",
        ),
        (
            "usr-analyst",
            settings.seed_analyst_username,
            "analyst@shoreshift.local",
            "Tamil Nadu Coastal Analyst",
            settings.seed_analyst_password,
            "role-analyst",
        ),
    ]
    for uid, uname, email, fname, pw, rid in users:
        if not db.query(User).filter(User.username == uname).first():
            db.add(
                User(
                    id=uid,
                    username=uname,
                    email=email,
                    full_name=fname,
                    password_hash=hash_password(pw),
                    role_id=rid,
                    is_active=True,
                    created_at=now,
                )
            )


def _seed_providers_and_collections(db: Session) -> None:
    cdse_auth = bool(settings.cdse_client_id and settings.cdse_client_secret) or bool(
        settings.cdse_username and settings.cdse_password
    )
    usgs_auth = bool(settings.usgs_username and settings.usgs_token)

    providers = [
        SatelliteProviderRecord(
            id="prov-sentinel2-cdse-es",
            name="Copernicus CDSE + Earth Search Sentinel-2",
            provider_type="sentinel-2",
            stac_url=settings.cdse_stac_url,
            auth_required=False,  # Public Earth Search STAC fallback + CDSE OAuth2 when credentials provided
            auth_configured=cdse_auth,
            status="UNKNOWN",
            config_json=json.dumps(
                {
                    "primary_stac": settings.cdse_stac_url,
                    "fallback_cog_stac": settings.earth_search_url,
                    "token_url": settings.cdse_token_url,
                    "note": "Discovers via CDSE STAC & Earth Search STAC; reads COG windows via Earth Search / public S3 HTTPS or authenticated CDSE.",
                }
            ),
        ),
        SatelliteProviderRecord(
            id="prov-landsat-usgs-pc",
            name="USGS LandsatLook + Planetary Computer C2 L2",
            provider_type="landsat",
            stac_url=settings.usgs_stac_url,
            auth_required=False,  # USGS STAC discovery is public; PC SAS signing provides public COG reads; USGS M2M uses creds
            auth_configured=usgs_auth,
            status="UNKNOWN",
            config_json=json.dumps(
                {
                    "primary_stac": settings.usgs_stac_url,
                    "fallback_cog_stac": settings.planetary_computer_url,
                    "m2m_url": settings.usgs_m2m_url,
                    "sas_url": settings.planetary_computer_sas_url,
                    "note": "Discovers via USGS LandsatLook STAC & Planetary Computer STAC; signs COG assets via PC SAS or USGS M2M.",
                }
            ),
        ),
    ]
    for p in providers:
        if not db.query(SatelliteProviderRecord).filter(SatelliteProviderRecord.id == p.id).first():
            db.add(p)

    collections = [
        SatelliteCollectionRecord(
            id="col-s2-l2a",
            provider_id="prov-sentinel2-cdse-es",
            collection_id="sentinel-2-l2a",
            sensor_family="sentinel-2",
            spatial_resolution_m=10.0,
            revisit_days=5,
            description="Sentinel-2 MSI Level-2A Surface Reflectance (10m Green/NIR, 20m SWIR1/SCL)",
        ),
        SatelliteCollectionRecord(
            id="col-landsat-c2-l2",
            provider_id="prov-landsat-usgs-pc",
            collection_id="landsat-c2-l2",
            sensor_family="landsat",
            spatial_resolution_m=30.0,
            revisit_days=16,
            description="USGS Landsat Collection 2 Level-2 Surface Reflectance (Landsat 8/9 OLI & Landsat 7/5)",
        ),
    ]
    for c in collections:
        if not db.query(SatelliteCollectionRecord).filter(SatelliteCollectionRecord.id == c.id).first():
            db.add(c)


def _seed_processing_config(db: Session) -> None:
    if db.query(ProcessingConfiguration).filter(ProcessingConfiguration.version == "pathc-v1.0").first():
        return
    db.add(
        ProcessingConfiguration(
            id="cfg-pathc-v1",
            version="pathc-v1.0",
            name="Path C Standard Configuration (MNDWI + Otsu + 30m Surf-Gap Bridge)",
            index_name="MNDWI",
            res_m=settings.default_res_m,
            transect_spacing_m=settings.default_spacing_m,
            max_cloud_pct=settings.default_max_cloud_pct,
            min_aoi_coverage=settings.default_min_aoi_coverage,
            min_crossings_frac=settings.default_min_crossings_frac,
            max_bridge_m=settings.default_max_bridge_m,
            pair_max_days=settings.default_pair_max_days,
            baseline_fallback_enabled=True,
            is_active=True,
            config_json=json.dumps(
                {
                    "indexes_evaluated": ["MNDWI", "NDWI", "AWEI"],
                    "primary_index": "MNDWI",
                    "otsu_bins": 256,
                    "max_aoi_cloud_fraction": 0.60,
                    "min_common_transects": 10,
                    "max_temporal_separation_days": 3.0,
                    "min_valid_fraction": 0.50,
                    "bootstrap_block_size": 10,
                    "bootstrap_reps": 2000,
                    "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
                }
            ),
            created_by="system",
            created_at=_now(),
        )
    )


def _seed_path_c_aois_and_transects(db: Session) -> None:
    """Register Path C AOIs (S1-S4) and existing study areas into operational AOIGeometry, Baseline, TransectRecord."""
    now = _now()
    proc_dir = settings.data_dir / "processed"
    aoi_path = proc_dir / "path_c_imagery_aoi.geojson"
    metrics_path = proc_dir / "path_c_aoi_metrics.csv"

    metrics_by_site: dict[str, dict] = {}
    if metrics_path.exists():
        with metrics_path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                metrics_by_site[row["site_id"]] = row

    aoi_features_by_site: dict[str, dict] = {}
    baseline_features_by_site: dict[str, dict] = {}
    if aoi_path.exists():
        gj = json.loads(aoi_path.read_text(encoding="utf-8"))
        for feat in gj.get("features", []):
            props = feat.get("properties", {})
            sid = props.get("site_id")
            if not sid:
                continue
            if props.get("kind") == "aoi":
                aoi_features_by_site[sid] = feat
            elif props.get("kind") == "transect_baseline":
                baseline_features_by_site[sid] = feat

    study_areas = db.query(StudyArea).all()
    for sa in study_areas:
        sid = sa.id
        # Register AOIGeometry if absent
        if not db.query(AOIGeometry).filter(AOIGeometry.study_area_id == sid).first():
            feat = aoi_features_by_site.get(sid)
            gj_str = json.dumps(feat) if feat else sa.boundary_geojson
            if gj_str:
                try:
                    parsed = json.loads(gj_str)
                    geom_obj = parsed["geometry"] if parsed.get("type") == "Feature" else parsed
                    shp = shape(geom_obj)
                    minx, miny, maxx, maxy = shp.bounds
                    m = metrics_by_site.get(sid, {})
                    stage = m.get("stage") or None
                    fine_status = m.get("fine_status") or None
                    wkm = float(m["waterline_km"]) if m.get("waterline_km") else None
                    adeg = float(m["baseline_alignment_deg"]) if m.get("baseline_alignment_deg") else None
                    db.add(
                        AOIGeometry(
                            id=f"aoi-{sid}",
                            study_area_id=sid,
                            version=1,
                            kind="aoi",
                            geojson_text=gj_str,
                            wkt_text=shp.wkt,
                            bbox_minx=minx,
                            bbox_miny=miny,
                            bbox_maxx=maxx,
                            bbox_maxy=maxy,
                            crs="EPSG:4326",
                            baseline_stage=stage,
                            baseline_reason=fine_status,
                            waterline_km=wkm,
                            alignment_deg=adeg,
                            is_active=True,
                            monitoring_enabled=sid in ("S1", "S2", "S3", "S4"),
                            sensors_json=json.dumps(["sentinel-2", "landsat-8", "landsat-9"]),
                            max_cloud_pct=30.0,
                            min_aoi_coverage=0.95,
                            min_crossings_frac=0.50,
                            max_bridge_m=30.0,
                            schedule_interval_minutes=360,
                            processing_priority=5,
                            auto_process=False,
                            created_at=now,
                        )
                    )
                except Exception:
                    pass

        # Register Path C baseline + transects if present on disk
        b_feat = baseline_features_by_site.get(sid)
        if b_feat and not db.query(Baseline).filter(Baseline.study_area_id == sid).first():
            m = metrics_by_site.get(sid, {})
            stage = m.get("stage") or "fine"
            fine_status = m.get("fine_status") or ""
            baseline_id = f"base-{sid}-v1"
            db.add(
                Baseline(
                    id=baseline_id,
                    study_area_id=sid,
                    version=1,
                    baseline_type=stage,
                    fallback_used=(stage == "coarse"),
                    fallback_reason=fine_status or None,
                    crs=m.get("grid_crs") or "EPSG:32644",
                    geojson_text=json.dumps(b_feat),
                    waterline_km=float(m["waterline_km"]) if m.get("waterline_km") else None,
                    alignment_deg=float(m["baseline_alignment_deg"]) if m.get("baseline_alignment_deg") else None,
                    is_active=True,
                    created_at=now,
                )
            )
            t_path = proc_dir / "pilot" / sid / "transects.geojson"
            if t_path.exists():
                t_gj = json.loads(t_path.read_text(encoding="utf-8"))
                for tf in t_gj.get("features", []):
                    tp = tf.get("properties", {})
                    coords = tf.get("geometry", {}).get("coordinates", [[0, 0]])
                    t_idx = int(tp["transect_id"])
                    db.add(
                        TransectRecord(
                            id=f"tr-{sid}-v1-{t_idx:04d}",
                            study_area_id=sid,
                            baseline_id=baseline_id,
                            transect_index=t_idx,
                            baseline_x=float(tp["baseline_x"]),
                            baseline_y=float(tp["baseline_y"]),
                            seaward_nx=float(tp["seaward_nx"]),
                            seaward_ny=float(tp["seaward_ny"]),
                            lon=float(coords[0][0]),
                            lat=float(coords[0][1]),
                            crs=m.get("grid_crs") or "EPSG:32644",
                            geojson_text=json.dumps(tf),
                        )
                    )


def _seed_default_settings(db: Session) -> None:
    now = _now()
    defaults = {
        "cloud_threshold_pct": "30",
        "z_critical": "1.96",
        "selection_split_ratio": "0.5",
        "max_bridge_m": "30",
        "pair_max_days": "3",
        "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
        "monsoon_definition": "Tamil Nadu: Post-monsoon (Jan-Feb), Pre-monsoon (Mar-May), Monsoon SW+NE (Jun-Dec)",
    }
    for k, v in defaults.items():
        if not db.query(AppSetting).filter(AppSetting.key == k).first():
            db.add(AppSetting(key=k, value=v, updated_at=now))
