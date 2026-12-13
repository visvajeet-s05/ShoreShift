import type {
  ArchiveSummary,
  AuthUser,
  ChangeResultItem,
  ComparisonItem,
  DashboardData,
  ExtractedShorelineItem,
  JobItem,
  JobStageItem,
  ProviderItem,
  ReliabilityItem,
  SceneItem,
  StudyAreaItem,
} from '../types/shoreshift';

const TOKEN_KEY = 'shoreshift_auth_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Ignore storage errors
  }
}

async function requestJson<T>(url: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(url, { ...init, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && !url.endsWith('/auth/login')) {
    // The session expired or was revoked. Tell the shell to return to login.
    window.dispatchEvent(new CustomEvent('shoreshift:unauthorized'));
  }
  if (!res.ok) {
    const msg =
      (typeof data?.detail === 'string' ? data.detail : null) ||
      data?.error?.message ||
      (typeof data?.error === 'string' ? data.error : null) ||
      `Request failed with HTTP ${res.status}`;
    const err = new Error(msg) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return data as T;
}

export const api = {
  // Auth
  login: (username: string, password: string) =>
    requestJson<{ access_token: string; expires_at: string; user: AuthUser }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () => requestJson<{ ok: boolean }>('/api/v1/auth/logout', { method: 'POST' }),
  me: () => requestJson<AuthUser>('/api/v1/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    requestJson<{ ok: boolean }>('/api/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),

  // Dashboard & Archive
  getRuntimeHealth: () =>
    requestJson<{ workers: { running: boolean; mode: string }; scheduler: { running: boolean } }>('/health'),
  getDashboard: (studyAreaId?: string) =>
    requestJson<DashboardData>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/dashboard?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/dashboard'
    ),
  getArchiveSummary: () => requestJson<ArchiveSummary>('/api/v1/archive/summary'),
  getArchiveSiteDetail: (siteId: string) => requestJson<any>(`/api/v1/archive/sites/${encodeURIComponent(siteId)}`),
  getArchiveAoisGeoJson: () => requestJson<any>('/api/v1/archive/aois.geojson'),

  // Study areas
  getStudyAreas: () => requestJson<{ study_areas: StudyAreaItem[] }>('/api/v1/study-areas'),
  createStudyArea: (payload: any) =>
    requestJson<{ study_area: StudyAreaItem }>('/api/v1/study-areas', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateStudyArea: (id: string, payload: any) =>
    requestJson<{ study_area: StudyAreaItem }>(`/api/v1/study-areas/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  validateAoi: (id: string) =>
    requestJson<{ valid: boolean; errors?: string[]; approx_area_km2?: number; bbox_wgs84?: number[] }>(
      `/api/v1/study-areas/${encodeURIComponent(id)}/validate-aoi`,
      { method: 'POST' }
    ),
  uploadAoiBoundary: (id: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return requestJson<{ study_area: StudyAreaItem }>(
      `/api/v1/study-areas/${encodeURIComponent(id)}/upload-boundary`,
      { method: 'POST', body: fd }
    );
  },
  getBaselinesAndTransects: (id: string) =>
    requestJson<{ study_area_id: string; baseline: any; transects_geojson: any }>(
      `/api/v1/study-areas/${encodeURIComponent(id)}/baselines-transects`
    ),

  // Catalogue
  getProviders: () => requestJson<{ providers: ProviderItem[] }>('/api/v1/catalogue/providers'),
  checkProviders: () =>
    requestJson<{ providers: ProviderItem[] }>('/api/v1/catalogue/providers/check', { method: 'POST' }),
  searchCatalogue: (payload: {
    study_area_id: string;
    start_date?: string;
    end_date?: string;
    sensors?: string[];
    max_cloud_pct?: number;
    min_aoi_coverage?: number;
    limit?: number;
  }) =>
    requestJson<any>('/api/v1/catalogue/search', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getScenes: (params: {
    study_area_id?: string;
    sensor?: string;
    eligibility_status?: string;
    processing_status?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    return requestJson<{ total: number; scenes: SceneItem[] }>(`/api/v1/catalogue/scenes?${qs.toString()}`);
  },
  verifySceneAssets: (sceneDbId: string) =>
    requestJson<{ scene_id: string; checks: Record<string, any> }>(
      `/api/v1/catalogue/scenes/${encodeURIComponent(sceneDbId)}/verify-assets`,
      { method: 'POST' }
    ),
  getDiscoveryRuns: (studyAreaId?: string) =>
    requestJson<{ discovery_runs: any[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/catalogue/discovery-runs?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/catalogue/discovery-runs'
    ),

  // Processing Jobs
  startJob: (payload: { study_area_id: string; scene_db_id: string; priority?: number; force?: boolean }) =>
    requestJson<{ created: boolean; job: JobItem }>('/api/v1/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getJobs: (studyAreaId?: string, statusFilter?: string) => {
    const qs = new URLSearchParams();
    if (studyAreaId && studyAreaId !== 'all') qs.set('study_area_id', studyAreaId);
    if (statusFilter) qs.set('status', statusFilter);
    return requestJson<{ total: number; jobs: JobItem[] }>(`/api/v1/jobs?${qs.toString()}`);
  },
  getJobDetail: (jobId: string) =>
    requestJson<{ job: JobItem; stages: JobStageItem[] }>(`/api/v1/jobs/${encodeURIComponent(jobId)}`),
  retryJob: (jobId: string) =>
    requestJson<{ job: JobItem }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/retry`, { method: 'POST' }),
  cancelJob: (jobId: string) =>
    requestJson<{ job: JobItem }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' }),

  // Shorelines
  getShorelines: (studyAreaId?: string, includeGeojson = false) => {
    const qs = new URLSearchParams();
    if (studyAreaId && studyAreaId !== 'all') qs.set('study_area_id', studyAreaId);
    if (includeGeojson) qs.set('include_geojson', 'true');
    return requestJson<{ total: number; shorelines: ExtractedShorelineItem[] }>(
      `/api/v1/shorelines?${qs.toString()}`
    );
  },
  getShorelineDetail: (id: string) =>
    requestJson<{ shoreline: ExtractedShorelineItem; artifacts: any[] }>(
      `/api/v1/shorelines/${encodeURIComponent(id)}`
    ),
  getShorelineTransects: (id: string, bridgedOnly = false) =>
    requestJson<{ total: number; observations: any[]; bridged_positions: any[] }>(
      `/api/v1/shorelines/${encodeURIComponent(id)}/transects?bridged_only=${bridgedOnly}`
    ),

  // Comparisons
  getComparisons: (studyAreaId?: string) =>
    requestJson<{ comparisons: ComparisonItem[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/comparisons?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/comparisons'
    ),
  createComparison: (payload: {
    study_area_id: string;
    landsat_shoreline_id: string;
    sentinel2_shoreline_id: string;
  }) =>
    requestJson<{ comparison: ComparisonItem }>('/api/v1/comparisons', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Reliability
  getReliability: (studyAreaId?: string) =>
    requestJson<{ assessments: ReliabilityItem[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/reliability?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/reliability'
    ),
  getWarnings: (studyAreaId?: string) =>
    requestJson<{ warnings: any[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/reliability/warnings?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/reliability/warnings'
    ),
  getInsufficientEvidence: (studyAreaId?: string) =>
    requestJson<{ decisions: ReliabilityItem[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/reliability/insufficient-evidence?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/reliability/insufficient-evidence'
    ),

  // Change Monitoring
  getChanges: (studyAreaId?: string) =>
    requestJson<{ changes: ChangeResultItem[] }>(
      studyAreaId && studyAreaId !== 'all'
        ? `/api/v1/changes?study_area_id=${encodeURIComponent(studyAreaId)}`
        : '/api/v1/changes'
    ),
  getChangeDetail: (changeId: string) =>
    requestJson<{ change: ChangeResultItem }>(`/api/v1/changes/${encodeURIComponent(changeId)}`),
  runChangeAnalysis: (payload: {
    study_area_id: string;
    mode: 'historical' | 'latest_vs_previous' | 'date_pair';
    shoreline_a_id?: string;
    shoreline_b_id?: string;
  }) =>
    requestJson<{ change: ChangeResultItem }>('/api/v1/changes/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Exports
  getExports: () => requestJson<{ exports: any[]; artifacts: any[] }>('/api/v1/exports'),
  generateExport: (payload: { export_format: string; study_area_id?: string; include_archive?: boolean }) =>
    requestJson<{ export: any }>('/api/v1/exports', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Admin
  getSystemHealth: () => requestJson<any>('/api/v1/admin/health'),
  getConfigs: () => requestJson<{ configs: any[] }>('/api/v1/admin/configs'),
  createConfig: (payload: any) =>
    requestJson<any>('/api/v1/admin/configs', { method: 'POST', body: JSON.stringify(payload) }),
  triggerScheduler: () => requestJson<any>('/api/v1/admin/scheduler/trigger', { method: 'POST' }),
  getUsers: () => requestJson<{ users: any[] }>('/api/v1/admin/users'),
  createUser: (payload: any) =>
    requestJson<any>('/api/v1/admin/users', { method: 'POST', body: JSON.stringify(payload) }),
  getAuditLogs: () => requestJson<{ audit_logs: any[] }>('/api/v1/admin/audit-logs'),
};
