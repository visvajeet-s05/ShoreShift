import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, BarChart3, Play, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import type { ChangeResultItem, StudyAreaItem } from '../types/shoreshift';
import type { ToastNotification } from '../components/NotificationStack';

interface ChangePageProps {
  canAnalyse: boolean;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

const num = (v: number | null | undefined, d = 2) =>
  v === null || v === undefined ? '—' : Number(v).toFixed(d);

const human = (s: string) =>
  s
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/^./, (c) => c.toUpperCase());

const statusChip = (status: string) => {
  if (status === 'RELIABLE_FOR_SCREENING') return 'ss-chip ss-chip-ok';
  if (status === 'REQUIRES_REVIEW') return 'ss-chip ss-chip-warn';
  if (status === 'LOW_RELIABILITY') return 'ss-chip ss-chip-danger';
  return 'ss-chip';
};

export function ChangePage({ canAnalyse, studyAreas, selectedLocationId, onNotify }: ChangePageProps) {
  const [changes, setChanges] = useState<ChangeResultItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [siteId, setSiteId] = useState(selectedLocationId === 'all' ? studyAreas[0]?.id || '' : selectedLocationId);
  const [mode, setMode] = useState<'historical' | 'latest_vs_previous'>('historical');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await api.getChanges(selectedLocationId);
      setChanges(r.changes);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Change results failed to load', message: err.message });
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

  // Repeated analyses on an unchanged single observation produce byte-identical
  // abstention records. Show each distinct verdict once; the raw rows stay in the DB.
  const distinctChanges = useMemo(() => {
    const seen = new Set<string>();
    return changes.filter((c) => {
      const key = [
        c.study_area_id,
        c.analysis_mode,
        c.start_date,
        c.end_date,
        c.data_sufficiency_status,
        c.reliability_status,
        c.n_observations,
        c.n_transects_evaluated,
        c.conclusion,
      ].join('|');
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [changes]);

  const run = async () => {
    if (!siteId) {
      onNotify({ type: 'warning', title: 'Select a study area', message: 'Choose the site to analyse.' });
      return;
    }
    setRunning(true);
    try {
      await api.runChangeAnalysis({ study_area_id: siteId, mode });
      onNotify({
        type: 'success',
        title: 'Change analysis complete',
        message: 'Stored with its data-sufficiency and reliability status.',
      });
      await load();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Change analysis failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Trend assessment</p>
          <h2 className="ss-page-title mt-1">Shoreline change</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Transect-level displacement with an explicit abstention path. Insufficient evidence produces no conclusion —
            never a zero-change claim.
          </p>
        </div>
        <button type="button" onClick={load} className="ss-btn ss-btn-secondary">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <section className="ss-card p-4">
        <h3 className="ss-section-title flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-[var(--sea)]" />
          Run change analysis
        </h3>
        <div className="mt-3 grid grid-cols-1 gap-2.5 md:grid-cols-3">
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
            aria-label="Analysis mode"
            value={mode}
            onChange={(e) => setMode(e.target.value as 'historical' | 'latest_vs_previous')}
            className="ss-select text-[12px]"
          >
            <option value="historical">Historical trend (all observations)</option>
            <option value="latest_vs_previous">Latest vs previous observation</option>
          </select>
          <button type="button" onClick={run} disabled={running || !canAnalyse || !studyAreas.some((area) => area.id === siteId)} aria-describedby="change-prerequisites" className="ss-btn ss-btn-primary">
            <Play className="h-3.5 w-3.5" />
            {running ? 'Analysing…' : 'Analyse'}
          </button>
        </div>
        <p id="change-prerequisites" className="mt-2.5 text-xs leading-relaxed text-[var(--muted)]">
          {!canAnalyse && 'Your account has read-only analysis access. '}
          {!studyAreas.length && 'Register a study area before running analysis. '}
          Requires processed shorelines for the site. With fewer than two usable observations the result records an
          abstention rather than a trend.
        </p>
      </section>

      <section className="ss-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title">Change results</h3>
          <span className="ss-chip">{distinctChanges.length}</span>
        </div>
        <div className="ss-table-wrap !rounded-none !border-0 max-h-[560px]">
          <table className="ss-table">
            <thead>
              <tr>
                <th>Site</th>
                <th>Period</th>
                <th className="num">Obs</th>
                <th className="num hidden xl:table-cell">Transects</th>
                <th className="num">Erosion</th>
                <th className="num">Accretion</th>
                <th className="num">Median (m)</th>
                <th className="num hidden xl:table-cell">LRR (m/yr)</th>
                <th>Status</th>
                <th>Conclusion</th>
              </tr>
            </thead>
            <tbody>
              {distinctChanges.map((c) => {
                const noTransects = c.n_transects_evaluated === 0;
                return (
                  <tr key={c.id}>
                    <td className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{c.study_area_id}</td>
                    <td>
                      <span className="block whitespace-nowrap font-mono text-[10.5px]">
                        {c.start_date ? `${c.start_date} → ${c.end_date}` : '—'}
                      </span>
                      <span className="mt-0.5 block font-mono text-[9.5px] text-[var(--faint)]">
                        {c.analysis_mode}
                      </span>
                    </td>
                    <td className="num">{c.n_observations}</td>
                    <td className="num hidden xl:table-cell">{c.n_transects_evaluated}</td>
                    <td className={`num ${noTransects ? 'text-[var(--faint)]' : 'text-[var(--danger)]'}`}>
                      {noTransects ? '—' : c.n_erosion}
                    </td>
                    <td className={`num ${noTransects ? 'text-[var(--faint)]' : 'text-[var(--sea-dark)]'}`}>
                      {noTransects ? '—' : c.n_accretion}
                    </td>
                    <td className="num">{num(c.median_displacement_m)}</td>
                    <td className="num hidden xl:table-cell">{num(c.median_lrr_m_yr, 3)}</td>
                    <td>
                      <span className={statusChip(c.reliability_status)} title={c.reliability_status}>
                        {human(c.reliability_status)}
                      </span>
                      <span
                        className="mt-0.5 block max-w-[150px] truncate font-mono text-[9.5px] text-[var(--faint)]"
                        title={c.data_sufficiency_status}
                      >
                        {c.data_sufficiency_status}
                      </span>
                    </td>
                    <td className="max-w-[230px] text-[11px] leading-relaxed text-[var(--text)]">{c.conclusion}</td>
                  </tr>
                );
              })}
              {distinctChanges.length === 0 && (
                <tr>
                  <td colSpan={10}>
                    <div className="px-4 py-10 text-center">
                      <BarChart3 className="mx-auto h-6 w-6 text-[var(--faint)]" />
                      <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No change results yet</p>
                      <p className="mx-auto mt-1 max-w-md text-[11.5px] leading-relaxed text-[var(--muted)]">
                        Run an analysis after processing at least two observations for a site. With a single observation
                        the system abstains by design.
                      </p>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="flex items-start gap-1.5 border-t border-[var(--line)] px-4 py-2.5 text-[10.5px] leading-relaxed text-[var(--faint)]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--warn)]" />
          Displacements are not corrected for tide, wave setup or beach slope. The disagreement floor is the minimum
          resolvable signal.
        </p>
      </section>
    </div>
  );
}
