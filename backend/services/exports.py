"""Real geospatial and report export generator (GeoJSON, OGC GeoPackage, CSV, JSON, QC & Summary Reports)."""
from __future__ import annotations

import csv
import io
import json
import secrets
import sqlite3
import struct
from datetime import datetime, timezone
from pathlib import Path

from shapely.geometry import shape
from sqlalchemy.orm import Session

from backend.db.models import (
    CrossSensorComparison,
    ExportJob,
    ExtractedShoreline,
    JobExecutionStage,
    OutputArtifact,
    ProcessingJob,
    QualityWarning,
    ReliabilityAssessment,
    ShorelineChangeResult,
    StudyArea,
    TransectObservation,
)
from backend.services.research_archive import get_archive_site_detail, get_archive_summary
from backend.storage import confine_path, ensure_storage_tree, sha256_file


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _duration_seconds(started: str | None, completed: str | None) -> float | None:
    if not started or not completed:
        return None
    try:
        a = datetime.fromisoformat(started.replace("Z", "+00:00"))
        b = datetime.fromisoformat(completed.replace("Z", "+00:00"))
        return round((b - a).total_seconds(), 3)
    except ValueError:
        return None


def _gpkg_geom_blob(geom_geojson: dict, srs_id: int = 4326) -> bytes:
    """Encode Shapely geometry into OGC GeoPackage StandardGeoPackageBinary header + WKB."""
    shp = shape(geom_geojson)
    minx, miny, maxx, maxy = shp.bounds
    # Magic 'GP', version 0, flags: little-endian (1) + standard envelope xy (1<<1 = 2) -> 0x03
    header = struct.pack("<2sBBi4d", b"GP", 0, 0x03, srs_id, minx, maxx, miny, maxy)
    return header + shp.wkb


def _write_geopackage(path: Path, features: list[dict], layer_name: str = "shorelines") -> None:
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    try:
        conn.executescript(
            """
            PRAGMA application_id = 1196444487;
            PRAGMA user_version = 10300;
            CREATE TABLE gpkg_spatial_ref_sys (
              srs_name TEXT NOT NULL,
              srs_id INTEGER NOT NULL PRIMARY KEY,
              organization TEXT NOT NULL,
              organization_coordsys_id INTEGER NOT NULL,
              definition TEXT NOT NULL,
              description TEXT
            );
            INSERT INTO gpkg_spatial_ref_sys VALUES
              ('WGS 84', 4326, 'EPSG', 4326, 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]', 'WGS 84 geodetic');
            CREATE TABLE gpkg_contents (
              table_name TEXT NOT NULL PRIMARY KEY,
              data_type TEXT NOT NULL,
              identifier TEXT UNIQUE,
              description TEXT DEFAULT '',
              last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
              min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE,
              srs_id INTEGER,
              CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
            );
            CREATE TABLE gpkg_geometry_columns (
              table_name TEXT NOT NULL,
              column_name TEXT NOT NULL,
              geometry_type_name TEXT NOT NULL,
              srs_id INTEGER NOT NULL,
              z TINYINT NOT NULL,
              m TINYINT NOT NULL,
              CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
              CONSTRAINT fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
              CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
            );
            """
        )
        conn.execute(
            f"""
            CREATE TABLE "{layer_name}" (
              fid INTEGER PRIMARY KEY AUTOINCREMENT,
              geom BLOB,
              site_id TEXT,
              scene_id TEXT,
              sensor TEXT,
              acquisition_date TEXT,
              extraction_method TEXT,
              threshold_value REAL,
              direct_crossings INTEGER,
              bridged_positions INTEGER,
              pct_bridged REAL,
              source_scope TEXT
            )
            """
        )
        xs: list[float] = []
        ys: list[float] = []
        for feat in features:
            geom = feat.get("geometry")
            props = feat.get("properties", {})
            if not geom:
                continue
            shp = shape(geom)
            b = shp.bounds
            xs.extend([b[0], b[2]])
            ys.extend([b[1], b[3]])
            blob = _gpkg_geom_blob(geom, 4326)
            conn.execute(
                f'INSERT INTO "{layer_name}" (geom, site_id, scene_id, sensor, acquisition_date, extraction_method, threshold_value, direct_crossings, bridged_positions, pct_bridged, source_scope) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                (
                    blob,
                    props.get("site_id"),
                    props.get("scene_id"),
                    props.get("sensor"),
                    props.get("acquisition_date") or props.get("date"),
                    props.get("extraction_method") or props.get("index"),
                    props.get("threshold") or props.get("otsu_threshold"),
                    props.get("direct_crossings"),
                    props.get("bridged_positions"),
                    props.get("pct_bridged"),
                    props.get("source_scope", "operational"),
                ),
            )
        minx, maxx = (min(xs), max(xs)) if xs else (77.0, 81.0)
        miny, maxy = (min(ys), max(ys)) if ys else (8.0, 14.0)
        conn.execute(
            "INSERT INTO gpkg_contents (table_name, data_type, identifier, description, min_x, min_y, max_x, max_y, srs_id) VALUES (?, 'features', ?, 'ShoreShift Extracted Shorelines', ?, ?, ?, ?, 4326)",
            (layer_name, layer_name, minx, miny, maxx, maxy),
        )
        conn.execute(
            "INSERT INTO gpkg_geometry_columns (table_name, column_name, geometry_type_name, srs_id, z, m) VALUES (?, 'geom', 'LINESTRING', 4326, 0, 0)",
            (layer_name,),
        )
        conn.commit()
    finally:
        conn.close()


def _collect_shoreline_features(db: Session, study_area_id: str | None, include_archive: bool) -> list[dict]:
    feats: list[dict] = []
    q = db.query(ExtractedShoreline)
    if study_area_id:
        q = q.filter(ExtractedShoreline.study_area_id == study_area_id)
    for sh in q.order_by(ExtractedShoreline.acquisition_date.asc()).all():
        try:
            gj = json.loads(sh.geometry_geojson)
            for f in gj.get("features", []):
                f.setdefault("properties", {})["source_scope"] = "operational"
                f["properties"]["shoreline_id"] = sh.id
                feats.append(f)
        except Exception:
            pass

    if include_archive:
        sites = [study_area_id] if study_area_id in ("S1", "S2", "S3", "S4") else (["S1", "S2", "S3", "S4"] if not study_area_id else [])
        for sid in sites:
            try:
                det = get_archive_site_detail(sid)
                for item in det["shorelines"]:
                    for f in item["geojson"].get("features", []):
                        f.setdefault("properties", {})["source_scope"] = "research_archive_path_c"
                        feats.append(f)
            except Exception:
                pass
    return feats


def create_export(
    db: Session,
    *,
    export_format: str,  # geojson | gpkg | transect_csv | comparison_csv | change_csv | processing_json | qc_report | site_summary
    study_area_id: str | None,
    requested_by: str,
    include_archive: bool = True,
) -> ExportJob:
    root = ensure_storage_tree()
    exp_id = f"exp-{secrets.token_hex(6)}"
    now = _utc_now()
    site_tag = study_area_id or "all_sites"

    job = ExportJob(
        id=exp_id,
        study_area_id=study_area_id if study_area_id and study_area_id != "all" else None,
        export_format=export_format,
        scope=site_tag,
        status="RUNNING",
        requested_by=requested_by,
        created_at=now,
    )
    db.add(job)
    db.flush()

    try:
        sid = job.study_area_id
        if export_format == "geojson":
            feats = _collect_shoreline_features(db, sid, include_archive)
            dest = confine_path(root / "exports" / f"{exp_id}_shorelines_{site_tag}.geojson", root)
            dest.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, indent=2), encoding="utf-8")

        elif export_format == "gpkg":
            feats = _collect_shoreline_features(db, sid, include_archive)
            dest = confine_path(root / "exports" / f"{exp_id}_shorelines_{site_tag}.gpkg", root)
            _write_geopackage(dest, feats)

        elif export_format == "transect_csv":
            dest = confine_path(root / "exports" / f"{exp_id}_transects_{site_tag}.csv", root)
            buf = io.StringIO()
            fields = [
                "source_scope", "study_area_id", "shoreline_id", "scene_id", "acquisition_date",
                "sensor", "transect_index", "position_m", "intersection_status",
                "is_direct_crossing", "is_bridged", "gap_m", "gradient", "valid_frac", "baseline_type",
            ]
            w = csv.DictWriter(buf, fieldnames=fields)
            w.writeheader()
            q = db.query(TransectObservation, ExtractedShoreline).join(
                ExtractedShoreline, TransectObservation.extracted_shoreline_id == ExtractedShoreline.id
            )
            if sid:
                q = q.filter(ExtractedShoreline.study_area_id == sid)
            for obs, sh in q.all():
                w.writerow({
                    "source_scope": "operational",
                    "study_area_id": sh.study_area_id,
                    "shoreline_id": sh.id,
                    "scene_id": sh.scene_id,
                    "acquisition_date": sh.acquisition_date,
                    "sensor": sh.sensor,
                    "transect_index": obs.transect_index,
                    "position_m": obs.position_m,
                    "intersection_status": obs.intersection_status,
                    "is_direct_crossing": obs.is_direct_crossing,
                    "is_bridged": obs.is_bridged,
                    "gap_m": obs.gap_m,
                    "gradient": obs.gradient,
                    "valid_frac": obs.valid_frac,
                    "baseline_type": obs.baseline_type,
                })
            dest.write_text(buf.getvalue(), encoding="utf-8")

        elif export_format == "comparison_csv":
            dest = confine_path(root / "exports" / f"{exp_id}_comparisons_{site_tag}.csv", root)
            buf = io.StringIO()
            fields = [
                "source_scope", "study_area_id", "landsat_scene_id", "sentinel2_scene_id",
                "landsat_date", "sentinel2_date", "date_separation_days", "comparison_status",
                "failure_reason", "common_transects", "median_abs_m", "rmse_m",
                "bootstrap_ci_low_m", "bootstrap_ci_high_m", "method_spread_m",
            ]
            w = csv.DictWriter(buf, fieldnames=fields)
            w.writeheader()
            q = db.query(CrossSensorComparison)
            if sid:
                q = q.filter(CrossSensorComparison.study_area_id == sid)
            for c in q.all():
                w.writerow({
                    "source_scope": "operational",
                    "study_area_id": c.study_area_id,
                    "landsat_scene_id": c.landsat_scene_id,
                    "sentinel2_scene_id": c.sentinel2_scene_id,
                    "landsat_date": c.landsat_date,
                    "sentinel2_date": c.sentinel2_date,
                    "date_separation_days": c.date_separation_days,
                    "comparison_status": c.comparison_status,
                    "failure_reason": c.failure_reason,
                    "common_transects": c.common_transects,
                    "median_abs_m": c.median_abs_m,
                    "rmse_m": c.rmse_m,
                    "bootstrap_ci_low_m": c.bootstrap_ci_low_m,
                    "bootstrap_ci_high_m": c.bootstrap_ci_high_m,
                    "method_spread_m": c.method_spread_m,
                })
            if include_archive:
                arch = get_archive_summary()
                for p in arch["pairs"]:
                    if sid and p.get("site_id") != sid:
                        continue
                    w.writerow({
                        "source_scope": "research_archive_path_c",
                        "study_area_id": p.get("site_id"),
                        "landsat_scene_id": p.get("scene_a"),
                        "sentinel2_scene_id": p.get("scene_b"),
                        "landsat_date": p.get("date_a"),
                        "sentinel2_date": p.get("date_b"),
                        "date_separation_days": p.get("date_separation_days"),
                        "comparison_status": p.get("comparison_status"),
                        "failure_reason": p.get("failure_reason"),
                        "common_transects": p.get("common_transects"),
                        "median_abs_m": p.get("median_abs_m"),
                        "rmse_m": p.get("rmse_m"),
                        "bootstrap_ci_low_m": "",
                        "bootstrap_ci_high_m": "",
                        "method_spread_m": "",
                    })
            dest.write_text(buf.getvalue(), encoding="utf-8")

        elif export_format == "change_csv":
            dest = confine_path(root / "exports" / f"{exp_id}_change_analysis_{site_tag}.csv", root)
            buf = io.StringIO()
            fields = [
                "source_scope", "study_area_id", "transect_index", "n_obs", "span_years",
                "displacement_m", "lrr_m_per_yr", "se_m_per_yr", "p_value", "r2",
                "decision", "reason", "disagreement_floor_m", "contains_bridged",
            ]
            w = csv.DictWriter(buf, fieldnames=fields)
            w.writeheader()
            q = db.query(ShorelineChangeResult)
            if sid:
                q = q.filter(ShorelineChangeResult.study_area_id == sid)
            latest_by_site: dict[str, ShorelineChangeResult] = {}
            for ch in q.order_by(ShorelineChangeResult.created_at.desc()).all():
                latest_by_site.setdefault(ch.study_area_id, ch)
            for s_id, ch in latest_by_site.items():
                for tr in json.loads(ch.transect_results_json or "[]"):
                    w.writerow({
                        "source_scope": "operational",
                        "study_area_id": s_id,
                        "transect_index": tr.get("transect_index"),
                        "n_obs": tr.get("n_obs"),
                        "span_years": tr.get("span_years"),
                        "displacement_m": tr.get("displacement_m"),
                        "lrr_m_per_yr": tr.get("lrr_m_per_yr"),
                        "se_m_per_yr": tr.get("se_m_per_yr"),
                        "p_value": tr.get("p_value"),
                        "r2": tr.get("r2"),
                        "decision": tr.get("decision"),
                        "reason": tr.get("reason"),
                        "disagreement_floor_m": tr.get("disagreement_floor_m"),
                        "contains_bridged": tr.get("contains_bridged"),
                    })
            if include_archive:
                sites = [sid] if sid in ("S1", "S2", "S3", "S4") else (["S1", "S2", "S3", "S4"] if not sid else [])
                for s_id in sites:
                    try:
                        det = get_archive_site_detail(s_id)
                        for tr in det["change_rates"]:
                            w.writerow({
                                "source_scope": "research_archive_path_c",
                                "study_area_id": s_id,
                                "transect_index": tr.get("transect_id"),
                                "n_obs": tr.get("n_obs"),
                                "span_years": tr.get("span_years"),
                                "displacement_m": "",
                                "lrr_m_per_yr": tr.get("lrr_m_per_yr"),
                                "se_m_per_yr": tr.get("se_m_per_yr"),
                                "p_value": tr.get("p_value"),
                                "r2": tr.get("r2"),
                                "decision": tr.get("decision"),
                                "reason": tr.get("reason"),
                                "disagreement_floor_m": tr.get("disagreement_floor_m"),
                                "contains_bridged": "",
                            })
                    except Exception:
                        pass
            dest.write_text(buf.getvalue(), encoding="utf-8")

        elif export_format == "processing_json":
            dest = confine_path(root / "exports" / f"{exp_id}_processing_{site_tag}.json", root)
            jobs_q = db.query(ProcessingJob)
            if sid:
                jobs_q = jobs_q.filter(ProcessingJob.study_area_id == sid)
            jobs = jobs_q.order_by(ProcessingJob.queued_at.desc()).all()
            job_ids = [j.id for j in jobs]
            stages_by_job: dict[str, list] = {}
            if job_ids:
                for st in (
                    db.query(JobExecutionStage)
                    .filter(JobExecutionStage.job_id.in_(job_ids))
                    .order_by(JobExecutionStage.job_id, JobExecutionStage.stage_order)
                    .all()
                ):
                    stages_by_job.setdefault(st.job_id, []).append(st)
            arts_by_job: dict[str, list] = {}
            arts_q = db.query(OutputArtifact)
            if sid:
                arts_q = arts_q.filter(OutputArtifact.study_area_id == sid)
            all_arts = arts_q.order_by(OutputArtifact.created_at).all()
            for a in all_arts:
                if a.job_id:
                    arts_by_job.setdefault(a.job_id, []).append(a)
            payload = {
                "export_id": exp_id,
                "export_format": "processing_json",
                "generated_utc": _utc_now(),
                "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
                "totals": {
                    "jobs": len(jobs),
                    "completed": sum(1 for j in jobs if j.status in ("COMPLETED", "COMPLETED_WITH_WARNINGS")),
                    "failed": sum(1 for j in jobs if j.status == "FAILED"),
                    "artifacts": len(all_arts),
                },
                "jobs": [
                    {
                        "id": j.id,
                        "study_area_id": j.study_area_id,
                        "scene_ids": json.loads(j.scene_ids_json or "[]"),
                        "sensor": j.sensor,
                        "status": j.status,
                        "config_version": j.config_version,
                        "queued_at": j.queued_at,
                        "started_at": j.started_at,
                        "completed_at": j.completed_at,
                        "duration_seconds": _duration_seconds(j.started_at, j.completed_at),
                        "retry_count": j.retry_count,
                        "validation_status": j.validation_status,
                        "error_code": j.error_code,
                        "error_message": j.error_message,
                        "stages": [
                            {
                                "order": s.stage_order,
                                "name": s.stage_name,
                                "status": s.status,
                                "duration_ms": s.duration_ms,
                                "message": s.message,
                                "metrics": json.loads(s.metrics_json or "{}"),
                            }
                            for s in stages_by_job.get(j.id, [])
                        ],
                        "artifacts": [
                            {
                                "id": a.id,
                                "type": a.artifact_type,
                                "format": a.file_format,
                                "filename": Path(a.file_path).name,
                                "sha256": a.sha256_checksum,
                                "size_bytes": a.size_bytes,
                                "version": a.version,
                            }
                            for a in arts_by_job.get(j.id, [])
                        ],
                    }
                    for j in jobs
                ],
            }
            dest.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

        elif export_format == "qc_report":
            dest = confine_path(root / "exports" / f"{exp_id}_qc_report_{site_tag}.json", root)
            warns_q = db.query(QualityWarning)
            rels_q = db.query(ReliabilityAssessment)
            chg_q = db.query(ShorelineChangeResult)
            sh_q = db.query(ExtractedShoreline)
            if sid:
                warns_q = warns_q.filter(QualityWarning.study_area_id == sid)
                rels_q = rels_q.filter(ReliabilityAssessment.study_area_id == sid)
                chg_q = chg_q.filter(ShorelineChangeResult.study_area_id == sid)
                sh_q = sh_q.filter(ExtractedShoreline.study_area_id == sid)
            warns = warns_q.order_by(QualityWarning.created_at.desc()).all()
            rels = rels_q.order_by(ReliabilityAssessment.created_at.desc()).all()
            shorelines = sh_q.order_by(ExtractedShoreline.acquisition_date.desc()).all()
            by_severity: dict[str, int] = {}
            by_code: dict[str, int] = {}
            for w in warns:
                by_severity[w.severity] = by_severity.get(w.severity, 0) + 1
                by_code[w.warning_code] = by_code.get(w.warning_code, 0) + 1
            rel_counts: dict[str, int] = {}
            for r in rels:
                rel_counts[r.reliability_status] = rel_counts.get(r.reliability_status, 0) + 1
            validity: dict[str, int] = {}
            for s in shorelines:
                validity[s.validity_status] = validity.get(s.validity_status, 0) + 1
            abstentions = [
                c
                for c in chg_q.order_by(ShorelineChangeResult.created_at.desc()).all()
                if c.data_sufficiency_status != "SUFFICIENT"
            ]
            payload = {
                "export_id": exp_id,
                "export_format": "qc_report",
                "generated_utc": _utc_now(),
                "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
                "summary": {
                    "quality_warnings": len(warns),
                    "warnings_by_severity": by_severity,
                    "warnings_by_code": by_code,
                    "reliability_status_counts": rel_counts,
                    "shoreline_validity_counts": validity,
                    "abstention_count": len(abstentions),
                },
                "quality_warnings": [
                    {
                        "id": w.id,
                        "study_area_id": w.study_area_id,
                        "severity": w.severity,
                        "code": w.warning_code,
                        "message": w.message,
                        "created_at": w.created_at,
                    }
                    for w in warns
                ],
                "reliability_assessments": [
                    {
                        "id": r.id,
                        "study_area_id": r.study_area_id,
                        "status": r.reliability_status,
                        "explanation_codes": json.loads(r.explanation_codes_json or "[]"),
                        "evidence": json.loads(r.evidence_json or "{}"),
                    }
                    for r in rels
                ],
                "shoreline_qc": [
                    {
                        "id": s.id,
                        "study_area_id": s.study_area_id,
                        "scene_id": s.scene_id,
                        "acquisition_date": s.acquisition_date,
                        "validity_status": s.validity_status,
                        "cloud_fraction_aoi": s.cloud_fraction_aoi,
                        "n_direct_crossings": s.n_direct_crossings,
                        "n_bridged_positions": s.n_bridged_positions,
                        "max_bridge_m": s.max_bridge_m,
                    }
                    for s in shorelines
                ],
                "abstentions": [
                    {
                        "study_area_id": c.study_area_id,
                        "analysis_mode": c.analysis_mode,
                        "data_sufficiency_status": c.data_sufficiency_status,
                        "n_observations": c.n_observations,
                        "conclusion": c.conclusion,
                        "created_at": c.created_at,
                    }
                    for c in abstentions
                ],
            }
            dest.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

        elif export_format == "site_summary":
            dest = confine_path(root / "exports" / f"{exp_id}_site_summary_{site_tag}.json", root)
            sas_q = db.query(StudyArea).order_by(StudyArea.id)
            if sid:
                sas_q = sas_q.filter(StudyArea.id == sid)
            sites_out = []
            for area in sas_q.all():
                shs = (
                    db.query(ExtractedShoreline)
                    .filter(ExtractedShoreline.study_area_id == area.id)
                    .order_by(ExtractedShoreline.acquisition_date.desc())
                    .all()
                )
                comps = (
                    db.query(CrossSensorComparison)
                    .filter(CrossSensorComparison.study_area_id == area.id)
                    .all()
                )
                latest_rel = (
                    db.query(ReliabilityAssessment)
                    .filter(ReliabilityAssessment.study_area_id == area.id)
                    .order_by(ReliabilityAssessment.created_at.desc())
                    .first()
                )
                latest_ch = (
                    db.query(ShorelineChangeResult)
                    .filter(ShorelineChangeResult.study_area_id == area.id)
                    .order_by(ShorelineChangeResult.created_at.desc())
                    .first()
                )
                sites_out.append(
                    {
                        "study_area_id": area.id,
                        "name": area.name,
                        "environment_type": area.environment_type,
                        "shoreline_count": len(shs),
                        "sensors": sorted({s.sensor for s in shs}),
                        "direct_crossings_total": sum(s.n_direct_crossings or 0 for s in shs),
                        "bridged_positions_total": sum(s.n_bridged_positions or 0 for s in shs),
                        "latest_observation": (
                            {
                                "scene_id": shs[0].scene_id,
                                "sensor": shs[0].sensor,
                                "acquisition_date": shs[0].acquisition_date,
                                "validity_status": shs[0].validity_status,
                            }
                            if shs
                            else None
                        ),
                        "comparisons": {
                            "attempted": len(comps),
                            "comparison_success": sum(
                                1 for c in comps if c.comparison_status == "COMPARISON_SUCCESS"
                            ),
                        },
                        "reliability": (
                            {
                                "status": latest_rel.reliability_status,
                                "created_at": latest_rel.created_at,
                                "explanation_codes": json.loads(latest_rel.explanation_codes_json or "[]"),
                            }
                            if latest_rel
                            else None
                        ),
                        "change": (
                            {
                                "analysis_mode": latest_ch.analysis_mode,
                                "n_observations": latest_ch.n_observations,
                                "data_sufficiency_status": latest_ch.data_sufficiency_status,
                                "reliability_status": latest_ch.reliability_status,
                                "conclusion": latest_ch.conclusion,
                                "median_displacement_m": latest_ch.median_displacement_m,
                                "median_lrr_m_yr": latest_ch.median_lrr_m_yr,
                                "created_at": latest_ch.created_at,
                            }
                            if latest_ch
                            else None
                        ),
                    }
                )
            payload = {
                "export_id": exp_id,
                "export_format": "site_summary",
                "generated_utc": _utc_now(),
                "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
                "sites": sites_out,
                "totals": {
                    "sites": len(sites_out),
                    "shorelines": sum(s["shoreline_count"] for s in sites_out),
                    "comparisons_attempted": sum(s["comparisons"]["attempted"] for s in sites_out),
                    "comparisons_success": sum(s["comparisons"]["comparison_success"] for s in sites_out),
                },
                "research_archive_summary": get_archive_summary() if include_archive else None,
            }
            dest.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        else:
            raise ValueError(f"Unsupported export format '{export_format}'")

        job.status = "COMPLETED"
        job.file_path = str(dest)
        job.sha256_checksum = sha256_file(dest)
        job.size_bytes = dest.stat().st_size
        job.completed_at = _utc_now()
        db.commit()
        return job
    except Exception as exc:
        job.status = "FAILED"
        job.error_message = str(exc)
        job.completed_at = _utc_now()
        db.commit()
        raise
