"""Relational and geospatial metadata models for ShoreShift."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.session import Base


# ---------------------------------------------------------------------------
# Existing preserved tables (must match existing shoreshift.sqlite columns)
# ---------------------------------------------------------------------------
class StudyArea(Base):
    __tablename__ = "study_areas"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    environment_type: Mapped[str] = mapped_column(String(128), nullable=False)
    boundary_geojson: Mapped[str | None] = mapped_column(Text, nullable=True)
    beach_slope_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    slope_uncertainty_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    suitability_confirmed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    researcher_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class AppSetting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


# ---------------------------------------------------------------------------
# Authentication & RBAC
# ---------------------------------------------------------------------------
class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    permissions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[str] = mapped_column(String(64), ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    last_login_at: Mapped[str | None] = mapped_column(String(64), nullable=True)


# ---------------------------------------------------------------------------
# AOI Geometries & Monitoring Configuration
# ---------------------------------------------------------------------------
class AOIGeometry(Base):
    __tablename__ = "aoi_geometries"
    __table_args__ = (
        Index("ix_aoi_study_area_active", "study_area_id", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    kind: Mapped[str] = mapped_column(String(64), nullable=False, default="aoi")
    geojson_text: Mapped[str] = mapped_column(Text, nullable=False)
    wkt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    bbox_minx: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_miny: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_maxx: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_maxy: Mapped[float] = mapped_column(Float, nullable=False)
    crs: Mapped[str] = mapped_column(String(64), nullable=False, default="EPSG:4326")
    baseline_stage: Mapped[str | None] = mapped_column(String(32), nullable=True)
    baseline_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    waterline_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    alignment_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    monitoring_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sensors_json: Mapped[str] = mapped_column(Text, nullable=False, default='["sentinel-2","landsat-8","landsat-9"]')
    date_start: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    max_cloud_pct: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    min_aoi_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.95)
    min_crossings_frac: Mapped[float] = mapped_column(Float, nullable=False, default=0.50)
    max_bridge_m: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    schedule_interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=360)
    processing_priority: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    auto_process: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_discovery_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


# ---------------------------------------------------------------------------
# Satellite Providers, Collections, Scenes, Assets
# ---------------------------------------------------------------------------
class SatelliteProviderRecord(Base):
    __tablename__ = "satellite_providers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False)
    stac_url: Mapped[str] = mapped_column(String(512), nullable=False)
    auth_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auth_configured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="UNKNOWN")
    last_checked_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_success_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class SatelliteCollectionRecord(Base):
    __tablename__ = "satellite_collections"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("satellite_providers.id", ondelete="CASCADE"), nullable=False
    )
    collection_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sensor_family: Mapped[str] = mapped_column(String(64), nullable=False)
    spatial_resolution_m: Mapped[float] = mapped_column(Float, nullable=False)
    revisit_days: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")


class SatelliteScene(Base):
    __tablename__ = "satellite_scenes"
    __table_args__ = (
        UniqueConstraint("study_area_id", "provider_id", "scene_id", name="uq_scene_site_provider"),
        Index("ix_scene_acq_time", "study_area_id", "acquisition_time"),
        Index("ix_scene_proc_status", "processing_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("satellite_providers.id"), nullable=False
    )
    collection_id: Mapped[str] = mapped_column(String(128), nullable=False)
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    scene_id: Mapped[str] = mapped_column(String(255), nullable=False)
    sensor: Mapped[str] = mapped_column(String(64), nullable=False)
    acquisition_time: Mapped[str] = mapped_column(String(64), nullable=False)
    catalogue_publication_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_availability_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    download_completion_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cloud_cover_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    aoi_coverage_frac: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    footprint_geojson: Mapped[str | None] = mapped_column(Text, nullable=True)
    crs: Mapped[str | None] = mapped_column(String(64), nullable=True)
    boa_offset_applied: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    eligibility_status: Mapped[str] = mapped_column(String(64), nullable=False, default="ELIGIBLE")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    download_status: Mapped[str] = mapped_column(String(64), nullable=False, default="REMOTE_COG")
    processing_status: Mapped[str] = mapped_column(String(64), nullable=False, default="DISCOVERED")
    extra_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


class SatelliteAsset(Base):
    __tablename__ = "satellite_assets"
    __table_args__ = (
        UniqueConstraint("satellite_scene_id", "asset_key", name="uq_scene_asset_key"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    satellite_scene_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("satellite_scenes.id", ondelete="CASCADE"), nullable=False
    )
    asset_key: Mapped[str] = mapped_column(String(64), nullable=False)
    href: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    local_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    downloaded_at: Mapped[str | None] = mapped_column(String(64), nullable=True)


# ---------------------------------------------------------------------------
# Processing Configurations, Jobs, Stages
# ---------------------------------------------------------------------------
class ProcessingConfiguration(Base):
    __tablename__ = "processing_configurations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    index_name: Mapped[str] = mapped_column(String(32), nullable=False, default="MNDWI")
    res_m: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    transect_spacing_m: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    max_cloud_pct: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    min_aoi_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.95)
    min_crossings_frac: Mapped[float] = mapped_column(Float, nullable=False, default=0.50)
    max_bridge_m: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    pair_max_days: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    baseline_fallback_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        Index("ix_job_status_priority", "status", "priority", "queued_at"),
        Index("ix_job_dedup", "dedup_key"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    scene_db_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("satellite_scenes.id", ondelete="SET NULL"), nullable=True
    )
    scene_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    sensor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False, default="FULL_PIPELINE")
    config_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("processing_configurations.id"), nullable=False
    )
    config_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="QUEUED")
    current_stage: Mapped[str] = mapped_column(String(128), nullable=False, default="QUEUED")
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    next_retry_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    queued_at: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(64), nullable=False, default="PENDING")
    output_refs_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    dedup_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    triggered_by: Mapped[str] = mapped_column(String(128), nullable=False, default="manual")


class JobExecutionStage(Base):
    __tablename__ = "job_execution_stages"
    __table_args__ = (
        Index("ix_stage_job_order", "job_id", "stage_order"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False
    )
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="PENDING")
    started_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


# ---------------------------------------------------------------------------
# Baselines, Transects, Shorelines, Observations, Bridged Positions
# ---------------------------------------------------------------------------
class Baseline(Base):
    __tablename__ = "baselines"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    baseline_type: Mapped[str] = mapped_column(String(32), nullable=False)  # coarse | fine | user
    fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    crs: Mapped[str] = mapped_column(String(64), nullable=False, default="EPSG:4326")
    geojson_text: Mapped[str] = mapped_column(Text, nullable=False)
    waterline_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    alignment_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class TransectRecord(Base):
    __tablename__ = "transects"
    __table_args__ = (
        UniqueConstraint("baseline_id", "transect_index", name="uq_baseline_transect_idx"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    baseline_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("baselines.id", ondelete="CASCADE"), nullable=False
    )
    transect_index: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_x: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_y: Mapped[float] = mapped_column(Float, nullable=False)
    seaward_nx: Mapped[float] = mapped_column(Float, nullable=False)
    seaward_ny: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    crs: Mapped[str] = mapped_column(String(64), nullable=False)
    geojson_text: Mapped[str] = mapped_column(Text, nullable=False)


class ExtractedShoreline(Base):
    __tablename__ = "extracted_shorelines"
    __table_args__ = (
        Index("ix_shoreline_site_date", "study_area_id", "acquisition_date"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False
    )
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    scene_db_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("satellite_scenes.id", ondelete="SET NULL"), nullable=True
    )
    scene_id: Mapped[str] = mapped_column(String(255), nullable=False)
    acquisition_date: Mapped[str] = mapped_column(String(64), nullable=False)
    sensor: Mapped[str] = mapped_column(String(64), nullable=False)
    spatial_resolution_m: Mapped[float] = mapped_column(Float, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(64), nullable=False)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    crs: Mapped[str] = mapped_column(String(64), nullable=False, default="EPSG:4326")
    geometry_geojson: Mapped[str] = mapped_column(Text, nullable=False)
    validity_status: Mapped[str] = mapped_column(String(64), nullable=False, default="VALID")
    processing_version: Mapped[str] = mapped_column(String(64), nullable=False)
    cloud_fraction_aoi: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_transects_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_direct_crossings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_bridged_positions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pct_bridged: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    median_bridge_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_bridge_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_rejected_crossings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_unobserved_gaps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_indicators_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class TransectObservation(Base):
    __tablename__ = "transect_observations"
    __table_args__ = (
        Index("ix_tobs_shoreline", "extracted_shoreline_id", "transect_index"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    extracted_shoreline_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("extracted_shorelines.id", ondelete="CASCADE"), nullable=False
    )
    transect_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("transects.id", ondelete="SET NULL"), nullable=True
    )
    transect_index: Mapped[int] = mapped_column(Integer, nullable=False)
    position_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    intersection_status: Mapped[str] = mapped_column(String(64), nullable=False)
    is_direct_crossing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_bridged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    gap_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    gradient: Mapped[float | None] = mapped_column(Float, nullable=True)
    valid_frac: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_crossings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_flag: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(64), nullable=False)
    baseline_type: Mapped[str] = mapped_column(String(32), nullable=False)


class BridgedPosition(Base):
    __tablename__ = "bridged_positions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    transect_observation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("transect_observations.id", ondelete="CASCADE"), nullable=False
    )
    extracted_shoreline_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("extracted_shorelines.id", ondelete="CASCADE"), nullable=False
    )
    transect_index: Mapped[int] = mapped_column(Integer, nullable=False)
    gap_m: Mapped[float] = mapped_column(Float, nullable=False)
    max_allowed_bridge_m: Mapped[float] = mapped_column(Float, nullable=False)
    bridged_position_m: Mapped[float] = mapped_column(Float, nullable=False)
    secant_gradient: Mapped[float | None] = mapped_column(Float, nullable=True)
    provenance_note: Mapped[str] = mapped_column(Text, nullable=False)


# ---------------------------------------------------------------------------
# Cross-Sensor Comparisons, Reliability, Change Monitoring
# ---------------------------------------------------------------------------
class CrossSensorComparison(Base):
    __tablename__ = "cross_sensor_comparisons"
    __table_args__ = (
        Index("ix_comp_site_date", "study_area_id", "landsat_date"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    landsat_scene_id: Mapped[str] = mapped_column(String(255), nullable=False)
    sentinel2_scene_id: Mapped[str] = mapped_column(String(255), nullable=False)
    landsat_date: Mapped[str] = mapped_column(String(64), nullable=False)
    sentinel2_date: Mapped[str] = mapped_column(String(64), nullable=False)
    date_separation_days: Mapped[float] = mapped_column(Float, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(64), nullable=False)
    read_status: Mapped[str] = mapped_column(String(64), nullable=False)
    comparison_status: Mapped[str] = mapped_column(String(64), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    common_transects: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    excluded_transects: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    median_abs_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    pooled_median_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    median_signed_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_signed_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    sd_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    p05_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    p95_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    method_spread_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    bootstrap_ci_low_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    bootstrap_ci_high_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    bootstrap_config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    config_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class ReliabilityAssessment(Base):
    __tablename__ = "reliability_assessments"
    __table_args__ = (
        Index("ix_rel_site_created", "study_area_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    extracted_shoreline_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("extracted_shorelines.id", ondelete="SET NULL"), nullable=True
    )
    comparison_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("cross_sensor_comparisons.id", ondelete="SET NULL"), nullable=True
    )
    reliability_status: Mapped[str] = mapped_column(String(64), nullable=False)
    cloud_contamination: Mapped[float | None] = mapped_column(Float, nullable=True)
    valid_image_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    valid_transect_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    direct_crossing_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    bridged_crossing_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_bridge_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    method_disagreement_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    cross_sensor_disagreement_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    explanation_codes_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    provenance_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class ShorelineChangeResult(Base):
    __tablename__ = "shoreline_change_results"
    __table_args__ = (
        Index("ix_change_site_created", "study_area_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    study_area_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=False
    )
    analysis_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    observation_interval_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n_observations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_transects_evaluated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_erosion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_accretion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_no_detectable_change: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_inconclusive: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    median_displacement_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    median_lrr_m_yr: Mapped[float | None] = mapped_column(Float, nullable=True)
    disagreement_floor_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    reliability_status: Mapped[str] = mapped_column(String(64), nullable=False)
    data_sufficiency_status: Mapped[str] = mapped_column(String(64), nullable=False)
    conclusion: Mapped[str] = mapped_column(String(128), nullable=False)
    transect_results_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    uncertainty_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


# ---------------------------------------------------------------------------
# Quality Warnings, Artifacts, Exports, Discovery Runs, Audit Events
# ---------------------------------------------------------------------------
class QualityWarning(Base):
    __tablename__ = "quality_warnings"
    __table_args__ = (
        Index("ix_warn_site_created", "study_area_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    scene_db_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("satellite_scenes.id", ondelete="SET NULL"), nullable=True
    )
    extracted_shoreline_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("extracted_shorelines.id", ondelete="SET NULL"), nullable=True
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # INFO | WARNING | CRITICAL
    warning_code: Mapped[str] = mapped_column(String(128), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class OutputArtifact(Base):
    __tablename__ = "output_artifacts"
    __table_args__ = (
        Index("ix_art_job", "job_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    study_area_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="CASCADE"), nullable=True
    )
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_format: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class ExportJob(Base):
    __tablename__ = "export_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="SET NULL"), nullable=True
    )
    export_format: Mapped[str] = mapped_column(String(32), nullable=False)
    scope: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study_area_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("study_areas.id", ondelete="SET NULL"), nullable=True
    )
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False)  # scheduled | manual
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    scenes_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_scenes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_scenes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_queued: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider_errors_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    started_at: Mapped[str] = mapped_column(String(64), nullable=False)
    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    username: Mapped[str] = mapped_column(String(128), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUCCESS")
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class SchemaMigration(Base):
    __tablename__ = "schema_migrations"

    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    applied_at: Mapped[str] = mapped_column(String(64), nullable=False)
