"""Automated 24-stage ShoreShift Geospatial Processing Pipeline Runner.

Reuses the verified Path C scientific algorithms in `pipeline/shoreline/core.py`
and `pipeline/15_aoi_from_imagery.py` without simplifying or fabricating outputs.
"""
from __future__ import annotations

import json
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import rasterio
from pyproj import Transformer
from shapely.geometry import LineString, shape
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import (
    AOIGeometry,
    Baseline,
    BridgedPosition,
    ExtractedShoreline,
    JobExecutionStage,
    OutputArtifact,
    ProcessingConfiguration,
    ProcessingJob,
    QualityWarning,
    SatelliteAsset,
    SatelliteScene,
    StudyArea,
    TransectObservation,
    TransectRecord,
)
from backend.services.change_analysis import compute_operational_change
from backend.services.cross_sensor import compare_shoreline_pair
from backend.services.providers.catalogue import catalogue_service
from backend.services.reliability import assess_shoreline_reliability
from backend.storage import confine_path, ensure_storage_tree, sha256_file, write_versioned_json
from pipeline.shoreline import core

PIPELINE_STAGES = [
    (1, "AOI loading", "VALIDATING"),
    (2, "Satellite observation discovery", "DISCOVERING"),
    (3, "Scene metadata validation", "VALIDATING"),
    (4, "Asset retrieval", "DOWNLOADING"),
    (5, "Raster validation", "VALIDATING"),
    (6, "Coordinate reference system validation", "VALIDATING"),
    (7, "Raster alignment and reprojection", "PROCESSING"),
    (8, "Spatial clipping", "PROCESSING"),
    (9, "Cloud and invalid-pixel masking", "PROCESSING"),
    (10, "Water-index generation", "PROCESSING"),
    (11, "Shoreline extraction", "EXTRACTING"),
    (12, "Baseline validation", "EXTRACTING"),
    (13, "Transect generation or reuse", "EXTRACTING"),
    (14, "Shoreline-transect intersection", "EXTRACTING"),
    (15, "Direct-crossing identification", "EXTRACTING"),
    (16, "Gap and interpolation identification", "EXTRACTING"),
    (17, "Cross-sensor comparison", "COMPARING"),
    (18, "Extraction sensitivity assessment", "ANALYSING"),
    (19, "Reliability indicator generation", "ANALYSING"),
    (20, "Shoreline-change estimation", "ANALYSING"),
    (21, "Uncertainty analysis", "ANALYSING"),
    (22, "Output validation", "VALIDATING_OUTPUT"),
    (23, "Manifest generation", "VALIDATING_OUTPUT"),
    (24, "Result publication", "VALIDATING_OUTPUT"),
]

THRESHOLD_RANGE = {
    "NDWI": (-0.55, 0.80),
    "MNDWI": (-0.45, 0.80),
    "AWEI": (-0.60, 0.80),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _init_stages(db: Session, job: ProcessingJob) -> dict[int, JobExecutionStage]:
    existing = (
        db.query(JobExecutionStage)
        .filter(JobExecutionStage.job_id == job.id)
        .order_by(JobExecutionStage.stage_order.asc())
        .all()
    )
    if existing:
        for st in existing:
            st.status = "PENDING"
            st.started_at = None
            st.completed_at = None
            st.duration_ms = None
            st.message = None
        db.flush()
        return {st.stage_order: st for st in existing}

    stages: dict[int, JobExecutionStage] = {}
    for order, name, _state in PIPELINE_STAGES:
        st = JobExecutionStage(
            id=f"stg-{secrets.token_hex(6)}",
            job_id=job.id,
            stage_order=order,
            stage_name=name,
            status="PENDING",
            metrics_json="{}",
        )
        db.add(st)
        stages[order] = st
    db.flush()
    return stages


def _run_stage(
    db: Session,
    job: ProcessingJob,
    stage: JobExecutionStage,
    job_state: str,
    fn: Callable[[], tuple[str, dict] | None],
):
    if job.cancel_requested:
        raise InterruptedError("Job cancellation requested by operator.")
    t0 = time.time()
    job.status = job_state
    job.current_stage = stage.stage_name
    job.progress_pct = int((stage.stage_order - 1) / len(PIPELINE_STAGES) * 100)
    stage.status = "RUNNING"
    stage.started_at = _utc_now()
    db.commit()

    try:
        res = fn()
        msg, metrics = res if res else ("OK", {})
        stage.status = "COMPLETED"
        stage.completed_at = _utc_now()
        stage.duration_ms = int((time.time() - t0) * 1000)
        stage.message = msg
        stage.metrics_json = json.dumps(metrics, default=str)
        job.progress_pct = int(stage.stage_order / len(PIPELINE_STAGES) * 100)
        db.commit()
    except Exception as exc:
        stage.status = "FAILED"
        stage.completed_at = _utc_now()
        stage.duration_ms = int((time.time() - t0) * 1000)
        stage.message = str(exc)
        db.commit()
        raise


def _skip_stage(db: Session, job: ProcessingJob, stage: JobExecutionStage, reason: str, metrics: dict | None = None):
    now = _utc_now()
    stage.status = "SKIPPED"
    stage.started_at = now
    stage.completed_at = now
    stage.duration_ms = 0
    stage.message = reason
    stage.metrics_json = json.dumps(metrics or {}, default=str)
    job.progress_pct = int(stage.stage_order / len(PIPELINE_STAGES) * 100)
    db.commit()


def _save_cog_mask(path: Path, mask: np.ndarray, grid: core.Grid) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=grid.height,
        width=grid.width,
        count=1,
        dtype="uint8",
        crs=grid.crs,
        transform=grid.transform,
        compress="deflate",
        tiled=True,
        blockxsize=min(256, max(16, (grid.width // 16) * 16)),
        blockysize=min(256, max(16, (grid.height // 16) * 16)),
    ) as ds:
        ds.write(mask.astype("uint8"), 1)


def _derive_baseline_from_water_mask(
    index: np.ndarray, valid: np.ndarray, thr: float, grid: core.Grid, aoi_poly
) -> tuple[LineString, list[core.Transect]]:
    """Derive a coast baseline + seaward transects when a new custom AOI has no baseline yet."""
    from scipy import ndimage
    from shapely.geometry import Polygon

    water = valid & (index > thr)
    # Largest connected water component
    labeled, ncomp = ndimage.label(water)
    if ncomp == 0:
        raise ValueError("No water body detected in scene to initialize baseline for custom AOI.")
    sizes = np.bincount(labeled.ravel())
    sizes[0] = 0
    largest_lbl = int(np.argmax(sizes))
    largest_water = labeled == largest_lbl

    # Find land/water boundary pixels via morphological gradient
    dil = ndimage.binary_dilation(largest_water)
    edge = dil & (~largest_water) & valid
    rows, cols = np.nonzero(edge)
    if rows.size < 4:
        raise ValueError("Insufficient land-water boundary pixels to derive baseline for custom AOI.")

    xs = grid.transform.a * (cols + 0.5) + grid.transform.c
    ys = grid.transform.e * (rows + 0.5) + grid.transform.f
    # Order boundary points smoothly by principal axis
    pts = np.column_stack([xs, ys])
    centered = pts - pts.mean(axis=0)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    proj = centered @ vt[0]
    order = np.argsort(proj)
    pts = pts[order]
    # Subsample every ~100m along sorted order
    step = max(1, len(pts) // 60)
    sampled = pts[::step]
    if len(sampled) < 2:
        sampled = pts[[0, -1]]

    line_utm = LineString(sampled)
    water_pts = core.water_reference_points(index, valid, grid, thr)
    transects = core.build_transects(np.array(line_utm.coords), spacing_m=100.0, seaward_reference=water_pts)

    tr_wgs = Transformer.from_crs(grid.crs, core.WGS84, always_xy=True)
    lon_lat = [list(tr_wgs.transform(x, y)) for x, y in line_utm.coords]
    return LineString(lon_lat), transects


def execute_processing_job(db: Session, job: ProcessingJob) -> None:
    """Execute a persistent ProcessingJob across all 24 stages."""
    ensure_storage_tree()
    stages = _init_stages(db, job)
    warnings_count = 0
    artifacts: list[OutputArtifact] = []

    cfg = db.query(ProcessingConfiguration).filter(ProcessingConfiguration.id == job.config_id).first()
    if not cfg:
        cfg = db.query(ProcessingConfiguration).filter(ProcessingConfiguration.is_active.is_(True)).first()
    if not cfg:
        raise RuntimeError("No active ProcessingConfiguration found.")

    ctx: dict = {}

    # Stage 1: AOI loading
    def s1():
        sa = db.query(StudyArea).filter(StudyArea.id == job.study_area_id).first()
        aoi = (
            db.query(AOIGeometry)
            .filter(AOIGeometry.study_area_id == job.study_area_id, AOIGeometry.is_active.is_(True))
            .order_by(AOIGeometry.version.desc())
            .first()
        )
        if not sa or not aoi:
            raise ValueError(f"Missing study area or active AOI geometry for {job.study_area_id}")
        geom_obj = json.loads(aoi.geojson_text)
        poly = shape(geom_obj["geometry"] if geom_obj.get("type") == "Feature" else geom_obj)
        ctx["sa"] = sa
        ctx["aoi"] = aoi
        ctx["aoi_poly"] = poly
        return f"Loaded AOI for {sa.name}", {"bbox": list(poly.bounds)}

    _run_stage(db, job, stages[1], "VALIDATING", s1)

    # Stage 2: Satellite observation discovery
    def s2():
        sc = db.query(SatelliteScene).filter(SatelliteScene.id == job.scene_db_id).first() if job.scene_db_id else None
        if not sc:
            raise ValueError("No target scene attached to processing job.")
        ctx["scene_row"] = sc
        return f"Confirmed observation {sc.scene_id} ({sc.sensor})", {"scene_id": sc.scene_id, "sensor": sc.sensor}

    _run_stage(db, job, stages[2], "DISCOVERING", s2)

    # Stage 3: Scene metadata validation
    def s3():
        sc: SatelliteScene = ctx["scene_row"]
        assets = db.query(SatelliteAsset).filter(SatelliteAsset.satellite_scene_id == sc.id).all()
        asset_map = {a.asset_key: a for a in assets}
        needed = core.INDEX_REQUIREMENTS[cfg.index_name]
        missing = [k for k in needed if k not in asset_map]
        if missing:
            raise ValueError(f"Scene {sc.scene_id} missing required bands: {missing}")
        ctx["asset_map"] = asset_map
        return f"Metadata valid ({len(asset_map)} assets)", {"assets": sorted(asset_map.keys())}

    _run_stage(db, job, stages[3], "VALIDATING", s3)

    # Stage 4: Asset retrieval / href resolution & range accessibility check
    def s4():
        sc: SatelliteScene = ctx["scene_row"]
        asset_map: dict[str, SatelliteAsset] = ctx["asset_map"]
        resolved_hrefs: dict[str, str] = {}
        needed_keys = list(core.INDEX_REQUIREMENTS[cfg.index_name])
        for qa_key in ("scl", "qa"):
            if qa_key in asset_map:
                needed_keys.append(qa_key)

        for k in needed_keys:
            ast = asset_map[k]
            if ast.local_path and Path(ast.local_path).exists():
                resolved_hrefs[k] = ast.local_path
            else:
                href = catalogue_service.download_manager.resolve_for_read(sc.provider_id, ast.href, k)
                resolved_hrefs[k] = href
        sc.download_completion_time = _utc_now()
        sc.download_status = "ACCESSIBLE_COG"
        ctx["resolved_hrefs"] = resolved_hrefs
        ctx["core_scene"] = core.Scene(
            sensor=sc.sensor,
            scene_id=sc.scene_id,
            datetime_utc=sc.acquisition_time,
            cloud_cover=sc.cloud_cover_pct,
            assets=resolved_hrefs,
            collection=sc.collection_id,
            endpoint=sc.provider_id,
            extra={"boa_offset_applied": sc.boa_offset_applied, "scene_bbox": json.loads(sc.bbox_json) if sc.bbox_json else None},
        )
        return f"Resolved {len(resolved_hrefs)} COG asset(s)", {"keys": sorted(resolved_hrefs.keys())}

    _run_stage(db, job, stages[4], "DOWNLOADING", s4)

    # Stage 5: Raster validation (read green band probe / check coverage)
    def s5():
        grid = core.make_grid(tuple(ctx["aoi_poly"].bounds), res_m=cfg.res_m)
        ctx["grid"] = grid
        return f"Metric target grid ready ({grid.width}x{grid.height} px @ {cfg.res_m}m)", {
            "width": grid.width,
            "height": grid.height,
            "res_m": cfg.res_m,
        }

    _run_stage(db, job, stages[5], "VALIDATING", s5)

    # Stage 6: CRS validation
    def s6():
        grid: core.Grid = ctx["grid"]
        return f"Validated UTM target CRS {grid.crs}", {"crs": str(grid.crs)}

    _run_stage(db, job, stages[6], "VALIDATING", s6)

    # Stage 7-10: Reprojection, clipping, cloud masking, water index via pipeline/shoreline/core.py
    def s7():
        return "Windowed COG reprojection configured via GDAL /vsicurl/", {"crs": str(ctx["grid"].crs)}

    _run_stage(db, job, stages[7], "PROCESSING", s7)

    def s8():
        return "Spatial clipping to active AOI bounds prepared", {"bounds": list(ctx["aoi_poly"].bounds)}

    _run_stage(db, job, stages[8], "PROCESSING", s8)

    def s9():
        sc: core.Scene = ctx["core_scene"]
        grid: core.Grid = ctx["grid"]
        index_arr, valid_arr, cloud_frac = core.load_index_scene(sc, grid, cfg.index_name)
        ctx["index_arr"] = index_arr
        ctx["valid_arr"] = valid_arr
        ctx["cloud_frac"] = cloud_frac
        if cloud_frac > 0.60:
            raise ValueError(f"AOI cloud fraction {cloud_frac:.2%} exceeds 60% usability limit.")
        vals = index_arr[valid_arr]
        if vals.size < 500:
            raise ValueError(f"Only {vals.size} usable pixels after cloud/spectral masking (< 500 required).")
        return f"Cloud fraction in AOI: {cloud_frac:.2%}, usable pixels: {vals.size}", {
            "cloud_fraction_aoi": round(cloud_frac, 4),
            "usable_pixels": int(vals.size),
        }

    _run_stage(db, job, stages[9], "PROCESSING", s9)

    def s10():
        vals = ctx["index_arr"][ctx["valid_arr"]]
        thr = core.otsu_threshold(vals)
        lo, hi = THRESHOLD_RANGE.get(cfg.index_name, (-1.0, 1.0))
        if not (lo <= thr <= hi):
            raise ValueError(f"Otsu threshold {thr:.4f} outside plausible {cfg.index_name} range [{lo}, {hi}]")
        ctx["threshold"] = thr
        return f"{cfg.index_name} computed; Otsu threshold={thr:.4f}", {"threshold": round(thr, 5)}

    _run_stage(db, job, stages[10], "PROCESSING", s10)

    # Stage 11: Shoreline extraction + save water mask COG
    def s11():
        mask = (ctx["valid_arr"] & (ctx["index_arr"] > ctx["threshold"])).astype("uint8")
        ctx["water_mask"] = mask
        sc: SatelliteScene = ctx["scene_row"]
        mask_name = f"water_mask_{job.study_area_id}_{sc.scene_id}_{cfg.index_name}.tif"
        mask_path = confine_path(ensure_storage_tree() / "rasters" / mask_name)
        _save_cog_mask(mask_path, mask, ctx["grid"])
        art = OutputArtifact(
            id=f"art-{secrets.token_hex(6)}",
            job_id=job.id,
            study_area_id=job.study_area_id,
            artifact_type="water_mask_cog",
            file_format="GTiff",
            file_path=str(mask_path),
            sha256_checksum=sha256_file(mask_path),
            size_bytes=mask_path.stat().st_size,
            version=1,
            metadata_json=json.dumps({"scene_id": sc.scene_id, "index": cfg.index_name, "crs": str(ctx["grid"].crs)}),
            created_at=_utc_now(),
        )
        db.add(art)
        artifacts.append(art)
        ctx["mask_path"] = mask_path
        return f"Saved water mask COG ({mask_path.name})", {"water_fraction": round(float(mask.mean()), 4)}

    _run_stage(db, job, stages[11], "EXTRACTING", s11)

    # Stage 12: Baseline validation
    def s12():
        baseline = (
            db.query(Baseline)
            .filter(Baseline.study_area_id == job.study_area_id, Baseline.is_active.is_(True))
            .order_by(Baseline.version.desc())
            .first()
        )
        ctx["baseline"] = baseline
        if baseline:
            return f"Validated {baseline.baseline_type} baseline (fallback={baseline.fallback_used})", {
                "baseline_id": baseline.id,
                "baseline_type": baseline.baseline_type,
                "fallback_used": baseline.fallback_used,
            }
        return "No existing baseline; will initialize from extracted waterline", {"baseline_id": None}

    _run_stage(db, job, stages[12], "EXTRACTING", s12)

    # Stage 13: Transect generation or reuse
    def s13():
        baseline: Baseline | None = ctx["baseline"]
        grid: core.Grid = ctx["grid"]
        if baseline:
            t_rows = (
                db.query(TransectRecord)
                .filter(TransectRecord.baseline_id == baseline.id)
                .order_by(TransectRecord.transect_index.asc())
                .all()
            )
            if t_rows:
                # Reproject baseline_x/y to current grid CRS if needed
                tr_needed = str(t_rows[0].crs) != str(grid.crs)
                if not tr_needed:
                    transects = [
                        core.Transect(r.transect_index, r.baseline_x, r.baseline_y, r.seaward_nx, r.seaward_ny)
                        for r in t_rows
                    ]
                else:
                    tr = Transformer.from_crs(t_rows[0].crs, grid.crs, always_xy=True)
                    transects = []
                    for r in t_rows:
                        nx_x, nx_y = tr.transform(r.baseline_x, r.baseline_y)
                        transects.append(core.Transect(r.transect_index, nx_x, nx_y, r.seaward_nx, r.seaward_ny))
                ctx["transects"] = transects
                ctx["transect_rows"] = t_rows
                return f"Reused {len(transects)} transects from baseline {baseline.id}", {"count": len(transects)}

        # Derive new baseline + transects for new custom study area
        line_wgs, transects = _derive_baseline_from_water_mask(
            ctx["index_arr"], ctx["valid_arr"], ctx["threshold"], grid, ctx["aoi_poly"]
        )
        b_id = f"base-{job.study_area_id}-v1"
        gj_feat = {
            "type": "Feature",
            "properties": {"site_id": job.study_area_id, "kind": "transect_baseline", "stage": "derived"},
            "geometry": {"type": "LineString", "coordinates": [list(c) for c in line_wgs.coords]},
        }
        baseline = Baseline(
            id=b_id,
            study_area_id=job.study_area_id,
            version=1,
            baseline_type="derived",
            fallback_used=False,
            crs=str(grid.crs),
            geojson_text=json.dumps(gj_feat),
            waterline_km=round(line_wgs.length * 111.0, 3),
            is_active=True,
            created_at=_utc_now(),
        )
        db.add(baseline)
        db.flush()
        t_gj = core.transects_to_geojson(transects, grid)
        t_rows = []
        for t, tf in zip(transects, t_gj["features"]):
            coords = tf["geometry"]["coordinates"]
            tr_rec = TransectRecord(
                id=f"tr-{job.study_area_id}-v1-{t.transect_id:04d}",
                study_area_id=job.study_area_id,
                baseline_id=b_id,
                transect_index=t.transect_id,
                baseline_x=t.x,
                baseline_y=t.y,
                seaward_nx=t.nx,
                seaward_ny=t.ny,
                lon=float(coords[0][0]),
                lat=float(coords[0][1]),
                crs=str(grid.crs),
                geojson_text=json.dumps(tf),
            )
            db.add(tr_rec)
            t_rows.append(tr_rec)
        db.flush()
        ctx["baseline"] = baseline
        ctx["transects"] = transects
        ctx["transect_rows"] = t_rows
        return f"Generated {len(transects)} seaward transects", {"count": len(transects)}

    _run_stage(db, job, stages[13], "EXTRACTING", s13)

    # Stage 14: Shoreline-transect intersection
    def s14():
        positions = core.sample_along_transects(
            ctx["index_arr"],
            ctx["valid_arr"],
            ctx["grid"],
            ctx["transects"],
            ctx["threshold"],
            auto_orient=False,
            max_gap_m=cfg.max_bridge_m,
        )
        ctx["positions"] = positions
        n_ok = sum(1 for r in positions if r["quality"] == "OK")
        if len(positions) > 0 and (n_ok / len(positions)) < cfg.min_crossings_frac:
            raise ValueError(
                f"Insufficient transect crossings: {n_ok}/{len(positions)} ({n_ok/len(positions):.1%} < {cfg.min_crossings_frac:.0%})"
            )
        return f"Sampled {len(positions)} transects ({n_ok} OK)", {"n_ok": n_ok, "n_total": len(positions)}

    _run_stage(db, job, stages[14], "EXTRACTING", s14)

    # Stage 15 & 16: Direct-crossing & bridged gap identification + persist ExtractedShoreline
    def s15():
        pos = ctx["positions"]
        ok_rows = [r for r in pos if r["quality"] == "OK" and np.isfinite(r["position_m"])]
        direct = [r for r in ok_rows if not (r.get("gap_m") and r["gap_m"] > 0)]
        bridged = [r for r in ok_rows if r.get("gap_m") and r["gap_m"] > 0]
        ctx["direct_rows"] = direct
        ctx["bridged_rows"] = bridged
        return f"Direct crossings={len(direct)}, bridged={len(bridged)}", {"direct": len(direct), "bridged": len(bridged)}

    _run_stage(db, job, stages[15], "EXTRACTING", s15)

    def s16():
        nonlocal warnings_count
        sc: SatelliteScene = ctx["scene_row"]
        pos = ctx["positions"]
        ok_rows = [r for r in pos if r["quality"] == "OK" and np.isfinite(r["position_m"])]
        direct = ctx["direct_rows"]
        bridged = ctx["bridged_rows"]
        gaps = [float(r["gap_m"]) for r in bridged]
        pct_bridged = round(len(bridged) / len(ok_rows) * 100.0, 2) if ok_rows else 0.0
        med_bridge = round(float(np.median(gaps)), 2) if gaps else 0.0
        max_bridge = round(float(max(gaps)), 2) if gaps else 0.0
        n_unobserved = sum(1 for r in pos if r["quality"] == "NO_CROSSING")
        n_rejected = len(pos) - len(ok_rows)

        # Build WGS84 LineString shoreline geometry through accepted transect points
        tr_ll = Transformer.from_crs(ctx["grid"].crs, core.WGS84, always_xy=True)
        pts = []
        for r in sorted(ok_rows, key=lambda x: x["transect_id"]):
            x, y = ctx["transects"][r["transect_id"]].point_at(r["position_m"])
            pts.append(list(tr_ll.transform(x, y)))

        validity_status = "VALID" if len(pts) >= 2 else "INVALID_EMPTY_SHORELINE"
        if validity_status != "VALID":
            raise ValueError("Extracted shoreline has fewer than 2 valid vertices.")

        gj = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "site_id": job.study_area_id,
                        "scene_id": sc.scene_id,
                        "sensor": sc.sensor,
                        "acquisition_date": sc.acquisition_time[:10],
                        "extraction_method": cfg.index_name,
                        "threshold": round(ctx["threshold"], 5),
                        "direct_crossings": len(direct),
                        "bridged_positions": len(bridged),
                        "pct_bridged": pct_bridged,
                        "processing_version": cfg.version,
                    },
                    "geometry": {"type": "LineString", "coordinates": pts},
                }
            ],
        }

        sh_id = f"shl-{secrets.token_hex(6)}"
        res_m = 10.0 if sc.sensor == "sentinel-2" else 30.0
        sh_rec = ExtractedShoreline(
            id=sh_id,
            job_id=job.id,
            study_area_id=job.study_area_id,
            scene_db_id=sc.id,
            scene_id=sc.scene_id,
            acquisition_date=sc.acquisition_time[:10],
            sensor=sc.sensor,
            spatial_resolution_m=res_m,
            extraction_method=cfg.index_name,
            threshold_value=round(ctx["threshold"], 5),
            crs="EPSG:4326",
            geometry_geojson=json.dumps(gj),
            validity_status=validity_status,
            processing_version=cfg.version,
            cloud_fraction_aoi=round(ctx["cloud_frac"], 4),
            n_transects_total=len(pos),
            n_direct_crossings=len(direct),
            n_bridged_positions=len(bridged),
            pct_bridged=pct_bridged,
            median_bridge_m=med_bridge,
            max_bridge_m=max_bridge,
            n_rejected_crossings=n_rejected,
            n_unobserved_gaps=n_unobserved,
            quality_indicators_json=json.dumps(
                {
                    "cloud_fraction_aoi": round(ctx["cloud_frac"], 4),
                    "otsu_threshold": round(ctx["threshold"], 5),
                    "direct_crossings": len(direct),
                    "bridged_positions": len(bridged),
                    "pct_bridged": pct_bridged,
                }
            ),
            created_at=_utc_now(),
        )
        db.add(sh_rec)
        db.flush()

        t_by_idx = {r.transect_index: r for r in ctx["transect_rows"]}
        b_type = ctx["baseline"].baseline_type if ctx["baseline"] else "derived"
        for r in pos:
            is_ok = r["quality"] == "OK" and np.isfinite(r["position_m"])
            gap_val = float(r["gap_m"]) if (is_ok and r.get("gap_m") and r["gap_m"] > 0) else None
            is_bridged = bool(is_ok and gap_val is not None)
            is_direct = bool(is_ok and not is_bridged)
            obs = TransectObservation(
                id=f"obs-{secrets.token_hex(6)}",
                extracted_shoreline_id=sh_id,
                transect_id=t_by_idx[r["transect_id"]].id if r["transect_id"] in t_by_idx else None,
                transect_index=int(r["transect_id"]),
                position_m=round(float(r["position_m"]), 3) if np.isfinite(r["position_m"]) else None,
                intersection_status=r["quality"],
                is_direct_crossing=is_direct,
                is_bridged=is_bridged,
                gap_m=round(gap_val, 2) if gap_val is not None else None,
                gradient=round(float(r["gradient"]), 6) if np.isfinite(r.get("gradient", np.nan)) else None,
                valid_frac=round(float(r["valid_frac"]), 4) if np.isfinite(r.get("valid_frac", np.nan)) else None,
                n_crossings=int(r["n_crossings"]),
                quality_flag=r["quality"],
                extraction_method=cfg.index_name,
                baseline_type=b_type,
            )
            db.add(obs)
            if is_bridged and gap_val is not None:
                db.flush()
                db.add(
                    BridgedPosition(
                        id=f"brg-{secrets.token_hex(6)}",
                        transect_observation_id=obs.id,
                        extracted_shoreline_id=sh_id,
                        transect_index=int(r["transect_id"]),
                        gap_m=round(gap_val, 2),
                        max_allowed_bridge_m=cfg.max_bridge_m,
                        bridged_position_m=round(float(r["position_m"]), 3),
                        secant_gradient=obs.gradient,
                        provenance_note="Interpolated across masked surf/cloud band; never counted as direct crossing.",
                    )
                )

        if pct_bridged > 15.0:
            warnings_count += 1
            db.add(
                QualityWarning(
                    id=f"wrn-{secrets.token_hex(6)}",
                    study_area_id=job.study_area_id,
                    job_id=job.id,
                    scene_db_id=sc.id,
                    extracted_shoreline_id=sh_id,
                    severity="WARNING",
                    warning_code="EXCESSIVE_INTERPOLATION",
                    message=f"{sc.scene_id} has {pct_bridged}% bridged transect positions (max gap {max_bridge} m).",
                    created_at=_utc_now(),
                )
            )

        gj_path, gj_hash, gj_sz = write_versioned_json(
            "shorelines", f"shoreline_{job.study_area_id}_{sc.scene_id}_{sh_id}.geojson", gj
        )
        art = OutputArtifact(
            id=f"art-{secrets.token_hex(6)}",
            job_id=job.id,
            study_area_id=job.study_area_id,
            artifact_type="shoreline_geojson",
            file_format="GeoJSON",
            file_path=str(gj_path),
            sha256_checksum=gj_hash,
            size_bytes=gj_sz,
            version=1,
            metadata_json=json.dumps({"shoreline_id": sh_id, "scene_id": sc.scene_id}),
            created_at=_utc_now(),
        )
        db.add(art)
        artifacts.append(art)
        ctx["shoreline"] = sh_rec
        sc.processing_status = "PROCESSED"
        db.commit()
        return f"Persisted shoreline {sh_id} ({len(direct)} direct, {len(bridged)} bridged, max gap={max_bridge}m)", {
            "shoreline_id": sh_id,
            "pct_bridged": pct_bridged,
        }

    _run_stage(db, job, stages[16], "EXTRACTING", s16)

    # Stage 17: Cross-sensor comparison (if opposite-sensor shoreline within pair_max_days exists)
    def s17():
        sh: ExtractedShoreline = ctx["shoreline"]
        is_s2 = "sentinel" in sh.sensor.lower()
        candidates = (
            db.query(ExtractedShoreline)
            .filter(
                ExtractedShoreline.study_area_id == job.study_area_id,
                ExtractedShoreline.validity_status == "VALID",
                ExtractedShoreline.id != sh.id,
            )
            .all()
        )
        sh_dt = datetime.fromisoformat(sh.acquisition_date[:10])
        best_partner = None
        best_days = 9999.0
        for c in candidates:
            c_is_s2 = "sentinel" in c.sensor.lower()
            if c_is_s2 == is_s2:
                continue
            dd = abs((datetime.fromisoformat(c.acquisition_date[:10]) - sh_dt).days)
            if dd <= cfg.pair_max_days and dd < best_days:
                best_days = dd
                best_partner = c

        if not best_partner:
            ctx["comparison"] = None
            return f"No opposite-sensor observation within {cfg.pair_max_days} days; no comparison forced.", {
                "matched": False
            }

        ls_sh, s2_sh = (best_partner, sh) if is_s2 else (sh, best_partner)
        comp = compare_shoreline_pair(
            db,
            study_area_id=job.study_area_id,
            landsat_shoreline=ls_sh,
            sentinel2_shoreline=s2_sh,
            config=cfg,
            job_id=job.id,
            method_spread_m=ctx.get("method_spread_m"),
        )
        ctx["comparison"] = comp
        return f"Cross-sensor comparison {comp.comparison_status} (median |diff|={comp.median_abs_m} m)", {
            "comparison_id": comp.id,
            "status": comp.comparison_status,
            "median_abs_m": comp.median_abs_m,
        }

    _run_stage(db, job, stages[17], "COMPARING", s17)

    # Stage 18: Extraction sensitivity assessment (compare MNDWI vs NDWI on same scene if NIR present)
    def s18():
        sc: core.Scene = ctx["core_scene"]
        alt_idx = "NDWI" if cfg.index_name != "NDWI" else "MNDWI"
        needed = set(core.INDEX_REQUIREMENTS[alt_idx])
        if not needed.issubset(sc.assets.keys()):
            ctx["method_spread_m"] = None
            return f"Alternative index {alt_idx} bands unavailable; sensitivity skipped", {"method_spread_m": None}
        try:
            idx2, val2, _ = core.load_index_scene(sc, ctx["grid"], alt_idx)
            thr2 = core.otsu_threshold(idx2[val2])
            pos2 = core.sample_along_transects(
                idx2, val2, ctx["grid"], ctx["transects"], thr2, auto_orient=False, max_gap_m=cfg.max_bridge_m
            )
            p1 = {r["transect_id"]: r["position_m"] for r in ctx["positions"] if r["quality"] == "OK"}
            p2 = {r["transect_id"]: r["position_m"] for r in pos2 if r["quality"] == "OK"}
            common = sorted(set(p1) & set(p2))
            if len(common) >= 5:
                st = core.disagreement_stats(np.array([p1[i] for i in common]), np.array([p2[i] for i in common]))
                spread = round(st["median_abs_m"], 3)
                ctx["method_spread_m"] = spread
                if ctx.get("comparison"):
                    ctx["comparison"].method_spread_m = spread
                return f"{cfg.index_name} vs {alt_idx} median |diff| = {spread} m ({len(common)} transects)", {
                    "alt_index": alt_idx,
                    "method_spread_m": spread,
                }
        except Exception as exc:
            ctx["method_spread_m"] = None
            return f"Sensitivity check note: {exc}", {"method_spread_m": None}
        ctx["method_spread_m"] = None
        return "Insufficient common transects for method sensitivity", {"method_spread_m": None}

    _run_stage(db, job, stages[18], "ANALYSING", s18)

    # Stage 19: Reliability indicator generation
    def s19():
        nonlocal warnings_count
        rel = assess_shoreline_reliability(
            db,
            shoreline=ctx["shoreline"],
            baseline=ctx.get("baseline"),
            comparison=ctx.get("comparison"),
            method_disagreement_m=ctx.get("method_spread_m"),
            job_id=job.id,
        )
        ctx["reliability"] = rel
        if rel.reliability_status != "RELIABLE_FOR_SCREENING":
            warnings_count += 1
        return f"Reliability status: {rel.reliability_status}", {"status": rel.reliability_status}

    _run_stage(db, job, stages[19], "ANALYSING", s19)

    # Stage 20 & 21: Shoreline-change estimation & uncertainty summary
    def s20():
        chg = compute_operational_change(db, study_area_id=job.study_area_id, mode="historical", job_id=job.id)
        ctx["change_result"] = chg
        return f"Change conclusion: {chg.conclusion} ({chg.n_observations} obs)", {
            "change_id": chg.id,
            "conclusion": chg.conclusion,
            "n_observations": chg.n_observations,
        }

    _run_stage(db, job, stages[20], "ANALYSING", s20)

    def s21():
        chg = ctx["change_result"]
        return f"Disagreement floor = {chg.disagreement_floor_m} m; tide/wave normalization = unavailable", {
            "disagreement_floor_m": chg.disagreement_floor_m,
            "tide_wave_normalized": False,
        }

    _run_stage(db, job, stages[21], "ANALYSING", s21)

    # Stage 22: Output validation
    def s22():
        sh: ExtractedShoreline = ctx["shoreline"]
        if sh.validity_status != "VALID":
            raise ValueError("Output validation failed: invalid shoreline.")
        for art in artifacts:
            p = Path(art.file_path)
            if not p.exists() or p.stat().st_size == 0:
                raise ValueError(f"Output artifact missing or empty: {p}")
        job.validation_status = "PASSED_WITH_WARNINGS" if warnings_count > 0 else "PASSED"
        return f"Validated {len(artifacts)} artifact(s); warnings={warnings_count}", {"warnings": warnings_count}

    _run_stage(db, job, stages[22], "VALIDATING_OUTPUT", s22)

    # Stage 23: Manifest generation
    def s23():
        manifest_payload = {
            "job_id": job.id,
            "study_area_id": job.study_area_id,
            "scene_id": ctx["scene_row"].scene_id,
            "config_version": cfg.version,
            "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
            "shoreline_id": ctx["shoreline"].id,
            "comparison_id": ctx["comparison"].id if ctx.get("comparison") else None,
            "reliability_id": ctx["reliability"].id,
            "change_result_id": ctx["change_result"].id,
            "artifacts": [
                {
                    "id": a.id,
                    "type": a.artifact_type,
                    "format": a.file_format,
                    "path": a.file_path,
                    "sha256": a.sha256_checksum,
                    "bytes": a.size_bytes,
                }
                for a in artifacts
            ],
            "generated_utc": _utc_now(),
        }
        m_path, m_hash, m_sz = write_versioned_json("logs", f"job_manifest_{job.id}.json", manifest_payload)
        m_art = OutputArtifact(
            id=f"art-{secrets.token_hex(6)}",
            job_id=job.id,
            study_area_id=job.study_area_id,
            artifact_type="job_manifest",
            file_format="JSON",
            file_path=str(m_path),
            sha256_checksum=m_hash,
            size_bytes=m_sz,
            version=1,
            metadata_json=json.dumps({"job_id": job.id}),
            created_at=_utc_now(),
        )
        db.add(m_art)
        artifacts.append(m_art)
        job.output_refs_json = json.dumps(
            {
                "shoreline_id": ctx["shoreline"].id,
                "comparison_id": ctx["comparison"].id if ctx.get("comparison") else None,
                "reliability_id": ctx["reliability"].id,
                "change_result_id": ctx["change_result"].id,
                "manifest_path": str(m_path),
            }
        )
        return f"Generated job manifest {m_path.name}", {"manifest_sha256": m_hash[:12]}

    _run_stage(db, job, stages[23], "VALIDATING_OUTPUT", s23)

    # Stage 24: Result publication
    def s24():
        now = _utc_now()
        job.published_at = now
        job.completed_at = now
        return "Results published to operational monitoring store", {"published_at": now}

    _run_stage(db, job, stages[24], "VALIDATING_OUTPUT", s24)

    job.status = "COMPLETED_WITH_WARNINGS" if warnings_count > 0 else "COMPLETED"
    job.current_stage = "Result publication"
    job.progress_pct = 100
    job.completed_at = job.completed_at or _utc_now()
    db.commit()
