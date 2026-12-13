import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { CalendarRange, CheckCircle2, Cloud, Play, Search, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';
import type { ToastNotification } from '../components/NotificationStack';
import type { NavSectionId, SceneItem, StudyAreaItem } from '../types/shoreshift';

interface SatelliteCataloguePageProps {
  canSearch: boolean;
  canProcess: boolean;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onNavigate: (tab: NavSectionId) => void;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

export function SatelliteCataloguePage({ canSearch, canProcess,
  studyAreas,
  selectedLocationId,
  onNavigate,
  onNotify,
}: SatelliteCataloguePageProps) {
  const [siteId, setSiteId] = useState(selectedLocationId === 'all' ? '' : selectedLocationId);
  const [startDate, setStartDate] = useState('2025-10-01');
  const [endDate, setEndDate] = useState('2025-12-31');
  const [maxCloud, setMaxCloud] = useState('30');
  const [sensorS2, setSensorS2] = useState(true);
  const [sensorL8, setSensorL8] = useState(true);
  const [sensorL9, setSensorL9] = useState(true);
  const [searching, setSearching] = useState(false);
  const searchSite = studyAreas.find((area) => area.id === siteId)?.id ?? studyAreas[0]?.id ?? '';
  const searchIssue = !canSearch ? 'Your account can browse scenes. Live search requires discovery permission.'
    : !searchSite ? 'Register a study area before searching live catalogues.'
    : !startDate || !endDate || startDate > endDate ? 'Choose a valid date range.'
    : !sensorS2 && !sensorL8 && !sensorL9 ? 'Select at least one sensor.'
    : '';

  const [scenes, setScenes] = useState<SceneItem[]>([]);
  const [total, setTotal] = useState(0);
  const [filterSensor, setFilterSensor] = useState('all');
  const [filterEligibility, setFilterEligibility] = useState('all');

  useEffect(() => {
    if (selectedLocationId !== 'all') setSiteId(selectedLocationId);
  }, [selectedLocationId]);

  const loadScenes = async () => {
    try {
      const res = await api.getScenes({
        study_area_id: siteId,
        sensor: filterSensor === 'all' ? undefined : filterSensor,
        eligibility_status: filterEligibility === 'all' ? undefined : filterEligibility,
        limit: 100,
      });
      setScenes(res.scenes);
      setTotal(res.total);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Failed to load catalogue', message: err.message });
    }
  };

  useEffect(() => {
    loadScenes();
  }, [siteId, filterSensor, filterEligibility]);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (searchIssue || searching) return;
    const sensors: string[] = [];
    if (sensorS2) sensors.push('sentinel-2');
    if (sensorL8) sensors.push('landsat-8');
    if (sensorL9) sensors.push('landsat-9');
    setSearching(true);
    try {
      const res = await api.searchCatalogue({
        study_area_id: searchSite,
        start_date: startDate,
        end_date: endDate,
        sensors,
        max_cloud_pct: Number(maxCloud),
      });
      onNotify({
        type: res.eligible_scenes > 0 ? 'success' : 'warning',
        title: 'STAC search complete',
        message: res.message,
      });
      loadScenes();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'STAC discovery failed', message: err.message });
    } finally {
      setSearching(false);
    }
  };

  const handleVerifyAssets = async (sceneDbId: string) => {
    try {
      const res = await api.verifySceneAssets(sceneDbId);
      const okCount = Object.values(res.checks).filter((c: any) => c.available).length;
      onNotify({
        type: 'info',
        title: 'Asset availability verified',
        message: `${res.scene_id}: ${okCount}/${Object.keys(res.checks).length} COG assets accessible via range GET.`,
      });
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Asset check failed', message: err.message });
    }
  };

  const handleProcessScene = async (sc: SceneItem) => {
    try {
      const res = await api.startJob({ study_area_id: sc.study_area_id, scene_db_id: sc.id });
      onNotify({
        type: 'success',
        title: res.created ? 'Processing job queued' : 'Existing job linked',
        message: `Job ${res.job.id} (${res.job.status}) for ${sc.scene_id}.`,
      });
      loadScenes();
      onNavigate('jobs');
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Cannot queue job', message: err.message });
    }
  };

  const counts = useMemo(
    () => ({
      eligible: scenes.filter((s) => s.eligibility_status === 'ELIGIBLE').length,
      rejected: scenes.filter((s) => s.eligibility_status !== 'ELIGIBLE').length,
    }),
    [scenes]
  );

  const sensorToggle = (checked: boolean, onChange: (v: boolean) => void, label: string) => (
    <label
      className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-[11.5px] font-medium transition ${
        checked
          ? 'border-[var(--sea)]/30 bg-[var(--sea-tint)] text-[var(--sea-dark)]'
          : 'border-[var(--line)] bg-white text-[var(--muted)]'
      }`}
    >
      <input type="checkbox" className="sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span
        className={`flex h-3.5 w-3.5 items-center justify-center rounded-[4px] border ${
          checked ? 'border-[var(--sea)] bg-[var(--sea)]' : 'border-[var(--line-strong)] bg-white'
        }`}
      >
        {checked && (
          <svg viewBox="0 0 10 10" className="h-2.5 w-2.5" aria-hidden="true">
            <path d="M1.5 5.2 4 7.5 8.5 2.6" fill="none" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </span>
      {label}
    </label>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">STAC discovery</p>
          <h2 className="ss-page-title mt-1">Satellite catalogue</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Live queries against Copernicus CDSE / Earth Search (Sentinel-2 L2A) and USGS LandsatLook / Planetary
            Computer (Landsat C2 L2). Acquisition, publication and asset-availability times are preserved as reported.
          </p>
        </div>
      </div>

      <form onSubmit={handleSearch} className="ss-card p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="stac-site" className="ss-label">
              Study area
            </label>
            <select id="stac-site" value={searchSite} disabled={!studyAreas.length} onChange={(e) => setSiteId(e.target.value)} className="ss-select">
              {!studyAreas.length && <option value="">No study areas</option>}
              {studyAreas.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} · {s.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="stac-start" className="ss-label">
              Start date
            </label>
            <input
              id="stac-start"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="ss-input font-mono text-[12px]"
            />
          </div>
          <div>
            <label htmlFor="stac-end" className="ss-label">
              End date
            </label>
            <input
              id="stac-end"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="ss-input font-mono text-[12px]"
            />
          </div>
          <div>
            <label htmlFor="stac-cloud" className="ss-label">
              Max cloud cover %
            </label>
            <div className="relative">
              <Cloud className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--faint)]" />
              <input
                id="stac-cloud"
                type="number"
                min={0}
                max={100}
                value={maxCloud}
                onChange={(e) => setMaxCloud(e.target.value)}
                className="ss-input pl-8 font-mono text-[12px]"
              />
            </div>
          </div>
          <div className="flex items-end">
            <button type="submit" disabled={searching || !!searchIssue} aria-describedby={searchIssue ? "stac-search-prerequisite" : undefined} className="ss-btn ss-btn-primary h-9 w-full">
              <Search className="h-3.5 w-3.5" />
              {searching ? 'Querying STAC…' : 'Search live STAC'}
            </button>
          </div>
        </div>

        {searchIssue && <p id="stac-search-prerequisite" className="mt-3 text-xs text-[var(--muted)]">{searchIssue}</p>}
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-[var(--line)] pt-3">
          <span className="mr-1 inline-flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-[var(--faint)]">
            <CalendarRange className="h-3.5 w-3.5" />
            Sensors
          </span>
          {sensorToggle(sensorS2, setSensorS2, 'Sentinel-2 L2A')}
          {sensorToggle(sensorL8, setSensorL8, 'Landsat 8 C2 L2')}
          {sensorToggle(sensorL9, setSensorL9, 'Landsat 9 C2 L2')}
        </div>
      </form>

      <section className="ss-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <h3 className="ss-section-title">Discovered observations</h3>
            <span className="ss-chip">{total} total</span>
            <span className="ss-chip ss-chip-ok">{counts.eligible} eligible</span>
            <span className="ss-chip">{counts.rejected} rejected</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by sensor"
              value={filterSensor}
              onChange={(e) => setFilterSensor(e.target.value)}
              className="ss-select h-8 w-auto text-[11.5px]"
            >
              <option value="all">All sensors</option>
              <option value="sentinel-2">Sentinel-2</option>
              <option value="landsat">Landsat</option>
            </select>
            <select
              aria-label="Filter by eligibility"
              value={filterEligibility}
              onChange={(e) => setFilterEligibility(e.target.value)}
              className="ss-select h-8 w-auto text-[11.5px]"
            >
              <option value="all">All eligibility</option>
              <option value="ELIGIBLE">Eligible</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>
        </div>

        {scenes.length === 0 ? (
          <div className="ss-empty mt-3">
            <Cloud className="mx-auto h-6 w-6 text-[var(--faint)]" />
            <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No new suitable observation available</p>
            <p className="mx-auto mt-1 max-w-md text-[11.5px] leading-relaxed text-[var(--muted)]">
              No scene matches the current filter. Run a live STAC search above, or widen the date range and cloud
              threshold. Availability follows the 5–16 day revisit cycle.
            </p>
          </div>
        ) : (
          <div className="ss-table-wrap mt-3 max-h-[560px]">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Scene ID</th>
                  <th>Sensor</th>
                  <th>Acquired (UTC)</th>
                  <th>Published</th>
                  <th className="num">Cloud</th>
                  <th className="num">AOI cov</th>
                  <th>Eligibility</th>
                  <th>Processing</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {scenes.map((sc) => (
                  <tr key={sc.id}>
                    <td className="max-w-[240px] truncate font-mono text-[10.5px] font-medium" title={sc.scene_id}>
                      {sc.scene_id}
                    </td>
                    <td className="whitespace-nowrap text-[11px]">{sc.sensor}</td>
                    <td className="whitespace-nowrap font-mono text-[10.5px]">
                      {sc.acquisition_time.slice(0, 16).replace('T', ' ')}
                    </td>
                    <td className="font-mono text-[10.5px] text-[var(--faint)]">
                      {sc.catalogue_publication_time ? sc.catalogue_publication_time.slice(0, 10) : '—'}
                    </td>
                    <td className="num">{sc.cloud_cover_pct !== null ? `${sc.cloud_cover_pct.toFixed(1)}%` : '—'}</td>
                    <td className="num">
                      {sc.aoi_coverage_frac !== null ? `${(sc.aoi_coverage_frac * 100).toFixed(0)}%` : '—'}
                    </td>
                    <td>
                      <span
                        title={sc.rejection_reason || 'Eligible'}
                        className={sc.eligibility_status === 'ELIGIBLE' ? 'ss-chip ss-chip-ok' : 'ss-chip'}
                      >
                        {sc.eligibility_status}
                      </span>
                    </td>
                    <td className="whitespace-nowrap text-[11px] text-[var(--muted)]">{sc.processing_status}</td>
                    <td>
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleVerifyAssets(sc.id)}
                          disabled={!canSearch}
                          title="Check COG availability"
                          className="ss-icon-btn !h-7 !w-7"
                        >
                          <ShieldCheck className="h-3.5 w-3.5 text-sky-700" />
                        </button>
                        {sc.eligibility_status === 'ELIGIBLE' && (
                          <button
                            type="button"
                            onClick={() => handleProcessScene(sc)}
                            disabled={!canProcess}
                            className="ss-btn ss-btn-primary ss-btn-sm !h-7"
                          >
                            {sc.processing_status === 'PROCESSED' ? (
                              <>
                                <CheckCircle2 className="h-3 w-3" />
                                Re-run
                              </>
                            ) : (
                              <>
                                <Play className="h-3 w-3" />
                                Process
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
