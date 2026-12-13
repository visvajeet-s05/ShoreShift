import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, GitCompare, Play, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import type { ComparisonItem, ExtractedShorelineItem, StudyAreaItem } from '../types/shoreshift';
import type { ToastNotification } from '../components/NotificationStack';

interface ComparisonPageProps {
  canAnalyse: boolean;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

const statusChip = (status: string) => {
  if (status === 'COMPARISON_SUCCESS') return 'ss-chip ss-chip-ok';
  if (status === 'TOO_FEW_COMMON_TRANSECTS' || status === 'SKIPPED_CLOUDY_AOI') return 'ss-chip ss-chip-warn';
  return 'ss-chip ss-chip-danger';
};

const fmt = (v: number | null | undefined, digits = 2) =>
  v === null || v === undefined ? '—' : Number(v).toFixed(digits);

const human = (s: string) =>
  s
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/^./, (c) => c.toUpperCase());

export function ComparisonPage({ canAnalyse, studyAreas, selectedLocationId, onNotify }: ComparisonPageProps) {
  const [comparisons, setComparisons] = useState<ComparisonItem[]>([]);
  const [shorelines, setShorelines] = useState<ExtractedShorelineItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [landsatId, setLandsatId] = useState('');
  const [sentinelId, setSentinelId] = useState('');
  const [siteId, setSiteId] = useState(selectedLocationId === 'all' ? studyAreas[0]?.id || '' : selectedLocationId);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [c, s] = await Promise.all([
        api.getComparisons(selectedLocationId),
        api.getShorelines(selectedLocationId),
      ]);
      setComparisons(c.comparisons);
      setShorelines(s.shorelines);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Comparison load failed', message: err.message });
    } finally {
      setLoading(false);
    }
  }, [selectedLocationId, onNotify]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    setSiteId(selectedLocationId === 'all' ? studyAreas[0]?.id || '' : selectedLocationId);
  }, [selectedLocationId, studyAreas]);

  const siteShorelines = useMemo(
    () => shorelines.filter((s) => s.study_area_id === siteId),
    [shorelines, siteId]
  );
  const landsatOptions = siteShorelines.filter((s) => s.sensor.startsWith('landsat'));
  const sentinelOptions = siteShorelines.filter((s) => s.sensor.startsWith('sentinel'));
  const canCompare = canAnalyse && !!siteId && landsatOptions.some((s) => s.id === landsatId)
    && sentinelOptions.some((s) => s.id === sentinelId);

  const summary = useMemo(() => {
    const ok = comparisons.filter((c) => c.comparison_status === 'COMPARISON_SUCCESS');
    const med = (vals: number[]) =>
      vals.length ? vals.slice().sort((a, b) => a - b)[Math.floor(vals.length / 2)] : null;
    return {
      attempted: comparisons.length,
      ok: ok.length,
      medianAbs: med(ok.map((c) => Number(c.median_abs_m)).filter((v) => !Number.isNaN(v))),
      medianRmse: med(ok.map((c) => Number(c.rmse_m)).filter((v) => !Number.isNaN(v))),
    };
  }, [comparisons]);

  const create = async () => {
    if (!siteId || !landsatId || !sentinelId) {
      onNotify({
        type: 'warning',
        title: 'Select two shorelines',
        message: 'Choose one Landsat and one Sentinel-2 shoreline from the same study area.',
      });
      return;
    }
    try {
      await api.createComparison({
        study_area_id: siteId,
        landsat_shoreline_id: landsatId,
        sentinel2_shoreline_id: sentinelId,
      });
      onNotify({ type: 'success', title: 'Comparison created', message: 'Cross-sensor comparison stored with its metrics.' });
      await load();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Comparison failed', message: err.message });
    }
  };

  const kpis = [
    { label: 'Pairs attempted', value: summary.attempted },
    { label: 'Comparison success', value: summary.ok },
    { label: 'Median |diff| (m)', value: fmt(summary.medianAbs) },
    { label: 'Median RMSE (m)', value: fmt(summary.medianRmse) },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Cross-sensor agreement</p>
          <h2 className="ss-page-title mt-1">Comparisons</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Landsat–Sentinel-2 agreement for the same site pair. A readable pair is not a successful comparison; failure
            states stay separate from successes.
          </p>
        </div>
        <button type="button" onClick={load} className="ss-btn ss-btn-secondary">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {kpis.map((k) => (
          <div key={k.label} className="ss-card p-4">
            <p className="text-[11.5px] font-medium text-[var(--muted)]">{k.label}</p>
            <p className="mt-1 font-mono text-[24px] font-semibold leading-none text-[var(--ink)]">{k.value}</p>
          </div>
        ))}
      </div>

      <section className="ss-card p-4">
        <h3 className="ss-section-title flex items-center gap-2">
          <GitCompare className="h-4 w-4 text-[var(--sea)]" />
          Create comparison from processed shorelines
        </h3>
        <div className="mt-3 grid grid-cols-1 gap-2.5 md:grid-cols-4">
          <select
            aria-label="Study area"
            value={siteId}
            onChange={(e) => setSiteId(e.target.value)}
            className="ss-select text-[12px]"
          >
            {studyAreas.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} — {s.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Landsat shoreline"
            value={landsatId}
            onChange={(e) => setLandsatId(e.target.value)}
            className="ss-select text-[12px]"
          >
            <option value="">Landsat shoreline…</option>
            {landsatOptions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.scene_id} ({s.acquisition_date})
              </option>
            ))}
          </select>
          <select
            aria-label="Sentinel-2 shoreline"
            value={sentinelId}
            onChange={(e) => setSentinelId(e.target.value)}
            className="ss-select text-[12px]"
          >
            <option value="">Sentinel-2 shoreline…</option>
            {sentinelOptions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.scene_id} ({s.acquisition_date})
              </option>
            ))}
          </select>
          <button type="button" onClick={create} disabled={!canCompare} aria-describedby="comparison-prerequisites" className="ss-btn ss-btn-primary">
            <Play className="h-3.5 w-3.5" />
            Compare
          </button>
        </div>
        <p id="comparison-prerequisites" className="mt-2 text-xs text-[var(--muted)]">
          {canAnalyse ? 'Choose a study area and one processed shoreline from each sensor.' : 'Your account has read-only analysis access.'}
        </p>
        {(landsatOptions.length === 0 || sentinelOptions.length === 0) && (
          <p className="mt-2.5 flex items-start gap-2 rounded-[10px] border border-amber-200 bg-[var(--warn-tint)] px-3 py-2 text-[11.5px] leading-relaxed text-[#7c4405]">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            This study area needs at least one processed Landsat and one processed Sentinel-2 shoreline. Run processing
            jobs first.
          </p>
        )}
      </section>

      <section className="ss-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title">Operational comparisons</h3>
          <span className="ss-chip">{comparisons.length}</span>
        </div>
        <div className="ss-table-wrap !rounded-none !border-0 max-h-[560px]">
          <table className="ss-table">
            <thead>
              <tr>
                <th>Site</th>
                <th>Landsat</th>
                <th>Sentinel-2</th>
                <th className="num hidden xl:table-cell">Δ days</th>
                <th>Read</th>
                <th>Comparison</th>
                <th className="num hidden xl:table-cell">n</th>
                <th className="num">Median</th>
                <th className="num">RMSE</th>
              </tr>
            </thead>
            <tbody>
              {comparisons.map((c) => (
                <tr key={c.id}>
                  <td className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{c.study_area_id}</td>
                  <td className="max-w-[140px] truncate font-mono text-[10.5px]" title={c.landsat_scene_id}>
                    {c.landsat_scene_id}
                  </td>
                  <td className="max-w-[140px] truncate font-mono text-[10.5px]" title={c.sentinel2_scene_id}>
                    {c.sentinel2_scene_id}
                  </td>
                  <td className="num hidden xl:table-cell">{fmt(c.date_separation_days, 3)}</td>
                  <td className="whitespace-nowrap font-mono text-[10.5px] text-[var(--muted)]">{c.read_status}</td>
                  <td>
                    <span className={statusChip(c.comparison_status)} title={c.comparison_status}>
                      {human(c.comparison_status)}
                    </span>
                    {c.failure_reason ? (
                      <p className="mt-0.5 max-w-[210px] text-[10px] leading-snug text-[var(--faint)]">
                        {c.failure_reason}
                      </p>
                    ) : null}
                  </td>
                  <td className="num hidden xl:table-cell">{c.common_transects}</td>
                  <td className="num">{fmt(c.median_abs_m)}</td>
                  <td className="num">{fmt(c.rmse_m)}</td>
                </tr>
              ))}
              {comparisons.length === 0 && (
                <tr>
                  <td colSpan={9}>
                    <div className="px-4 py-10 text-center">
                      <GitCompare className="mx-auto h-6 w-6 text-[var(--faint)]" />
                      <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No operational comparisons yet</p>
                      <p className="mx-auto mt-1 max-w-md text-[11.5px] leading-relaxed text-[var(--muted)]">
                        Archive comparisons remain available in the research archive. Operational pairs appear once both
                        sensors have a processed shoreline for this site.
                      </p>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="border-t border-[var(--line)] px-4 py-2.5 text-[10.5px] leading-relaxed text-[var(--faint)]">
          Inter-sensor agreement is a consistency measure, not absolute positional accuracy. Tide and wave forcing remain
          uncorrected.
        </p>
      </section>
    </div>
  );
}
