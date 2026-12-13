export type NavSectionId =
  | 'dashboard'
  | 'map'
  | 'study-areas'
  | 'catalogue'
  | 'jobs'
  | 'shorelines'
  | 'comparisons'
  | 'reliability'
  | 'changes'
  | 'reports'
  | 'admin';

export interface AuthUser {
  id: string;
  username: string;
  email: string | null;
  full_name: string;
  role: string;
  permissions?: string[];
  last_login_at?: string | null;
}

export interface StudyAreaItem {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  environment_type: string;
  boundary_geojson: string | null;
  beach_slope_deg: number | null;
  slope_uncertainty_deg: number | null;
  suitability_confirmed: number;
  researcher_notes: string | null;
  created_at: string;
  is_path_c_site?: boolean;
  aoi?: {
    id: string;
    version: number;
    bbox: [number, number, number, number];
    baseline_stage: string | null;
    baseline_reason: string | null;
    waterline_km: number | null;
    alignment_deg: number | null;
    monitoring_enabled: boolean;
    sensors: string[];
    date_start: string | null;
    date_end: string | null;
    max_cloud_pct: number;
    min_aoi_coverage: number;
    min_crossings_frac: number;
    max_bridge_m: number;
    schedule_interval_minutes: number;
    processing_priority: number;
    auto_process: boolean;
    last_discovery_at: string | null;
  } | null;
  baseline?: {
    id: string;
    baseline_type: string;
    fallback_used: boolean;
    fallback_reason: string | null;
    waterline_km: number | null;
    alignment_deg: number | null;
  } | null;
  latest_usable_scene?: {
    scene_id: string;
    sensor: string;
    acquisition_time: string;
    processing_status: string;
  } | null;
}

export interface ProviderItem {
  id: string;
  name: string;
  provider_type?: string;
  stac_url?: string;
  auth_required?: boolean;
  auth_configured?: boolean;
  status: string;
  last_checked_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface SceneItem {
  id: string;
  provider_id: string;
  collection_id: string;
  study_area_id: string;
  scene_id: string;
  sensor: string;
  acquisition_time: string;
  catalogue_publication_time: string | null;
  data_availability_time: string | null;
  download_completion_time: string | null;
  age_hours: number | null;
  cloud_cover_pct: number | null;
  aoi_coverage_frac: number | null;
  bbox: number[] | null;
  footprint_geojson: any;
  crs: string | null;
  eligibility_status: string;
  rejection_reason: string | null;
  download_status: string;
  processing_status: string;
}

export interface JobItem {
  id: string;
  study_area_id: string;
  scene_db_id: string | null;
  scene_ids: string[];
  sensor: string | null;
  job_type: string;
  config_id: string;
  config_version: string;
  status: string;
  current_stage: string;
  progress_pct: number;
  priority: number;
  worker_id: string | null;
  retry_count: number;
  max_retries: number;
  queued_at: string;
  started_at: string | null;
  completed_at: string | null;
  published_at: string | null;
  duration_seconds: number | null;
  error_code: string | null;
  error_message: string | null;
  validation_status: string;
  output_refs: Record<string, any>;
  triggered_by: string;
}

export interface JobStageItem {
  stage_order: number;
  stage_name: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  message: string | null;
  metrics: Record<string, any>;
}

export interface ExtractedShorelineItem {
  id: string;
  job_id: string;
  study_area_id: string;
  scene_db_id: string | null;
  scene_id: string;
  acquisition_date: string;
  sensor: string;
  spatial_resolution_m: number;
  extraction_method: string;
  threshold_value: number | null;
  crs: string;
  validity_status: string;
  processing_version: string;
  cloud_fraction_aoi: number | null;
  n_transects_total: number;
  n_direct_crossings: number;
  n_bridged_positions: number;
  pct_bridged: number;
  median_bridge_m: number | null;
  max_bridge_m: number | null;
  n_rejected_crossings: number;
  n_unobserved_gaps: number;
  quality_indicators: Record<string, any>;
  geojson?: any;
  created_at: string;
}

export interface ComparisonItem {
  id: string;
  job_id: string | null;
  study_area_id: string;
  landsat_scene_id: string;
  sentinel2_scene_id: string;
  landsat_date: string;
  sentinel2_date: string;
  date_separation_days: number;
  extraction_method: string;
  read_status: string;
  comparison_status: string;
  failure_reason: string | null;
  common_transects: number;
  excluded_transects: number;
  median_abs_m: number | null;
  pooled_median_m: number | null;
  median_signed_m: number | null;
  mean_signed_m: number | null;
  rmse_m: number | null;
  sd_m: number | null;
  p05_m: number | null;
  p95_m: number | null;
  method_spread_m: number | null;
  bootstrap_ci_low_m: number | null;
  bootstrap_ci_high_m: number | null;
  config_version: string;
  created_at: string;
}

export interface ReliabilityItem {
  id: string;
  job_id: string | null;
  study_area_id: string;
  extracted_shoreline_id: string | null;
  comparison_id: string | null;
  reliability_status: string;
  cloud_contamination: number | null;
  valid_image_coverage: number | null;
  valid_transect_coverage: number | null;
  direct_crossing_pct: number | null;
  bridged_crossing_pct: number | null;
  max_bridge_m: number | null;
  method_disagreement_m: number | null;
  cross_sensor_disagreement_m: number | null;
  baseline_fallback_used: boolean;
  explanation_codes: string[];
  evidence: Record<string, any>;
  provenance: Record<string, any>;
  created_at: string;
}

export interface ChangeResultItem {
  id: string;
  job_id: string | null;
  study_area_id: string;
  analysis_mode: string;
  start_date: string | null;
  end_date: string | null;
  observation_interval_days: number | null;
  n_observations: number;
  n_transects_evaluated: number;
  n_erosion: number;
  n_accretion: number;
  n_no_detectable_change: number;
  n_inconclusive: number;
  median_displacement_m: number | null;
  median_lrr_m_yr: number | null;
  disagreement_floor_m: number | null;
  reliability_status: string;
  data_sufficiency_status: string;
  conclusion: string;
  transects?: any[];
  uncertainty_summary: Record<string, any>;
  created_at: string;
}

export interface DashboardData {
  monitoring_paradigm: string;
  observation_status: string;
  latest_usable_observation: {
    id: string;
    study_area_id: string;
    scene_id: string;
    sensor: string;
    acquisition_time: string;
    catalogue_publication_time: string | null;
    data_availability_time: string | null;
    age_hours: number | null;
    cloud_cover_pct: number | null;
    processing_status: string;
  } | null;
  latest_successful_job: {
    id: string;
    study_area_id: string;
    status: string;
    completed_at: string | null;
    published_at: string | null;
  } | null;
  counts: {
    active_study_areas: number;
    discovered_scenes: number;
    eligible_scenes: number;
    extracted_shorelines: number;
    pending_jobs: number;
    failed_jobs: number;
    completed_jobs: number;
    operational_comparisons_ok: number;
    operational_comparisons_total: number;
  };
  providers: ProviderItem[];
  reliability_summary: Record<string, number>;
  recent_changes: any[];
  recent_warnings: any[];
  research_archive: {
    research_status: string;
    totals: Record<string, any>;
  };
}

export interface ArchiveSummary {
  environment: string;
  availability: 'unavailable' | 'partial' | 'available' | 'invalid';
  summary_files: Record<string, 'missing' | 'readable' | 'invalid'>;
  research_status: string;
  title: string;
  limitations: string[];
  totals: {
    sites: number | null;
    candidate_pairs: number | null;
    successful_comparisons: number | null;
    skipped_cloudy: number | null;
    too_few_common_transects: number | null;
    manifest_entries: number | null;
    manifest_generated_utc: string | null;
  };
  validation_report: Record<string, any>;
  sites: any[];
  pairs: any[];
  s1_fallback_validation: any[];
}
