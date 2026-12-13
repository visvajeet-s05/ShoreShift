import { useMemo } from 'react';
import {
  AlertTriangle,
  Archive,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  CloudSun,
  Compass,
  Play,
  Radio,
  RefreshCw,
  Satellite,
  Server,
  ShieldCheck,
  Waves,
} from 'lucide-react';
import type { ArchiveSummary, DashboardData, NavSectionId, StudyAreaItem } from '../types/shoreshift';

interface OperationalDashboardPageProps {
  dashboard: DashboardData | null;
  archive: ArchiveSummary | null;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onNavigate: (tab: NavSectionId) => void;
  onTriggerDiscovery?: () => void;
  onRefresh: () => void;
}

function chipClass(status: string) {
  if (status === 'AVAILABLE' || status === 'COMPLETED' || status === 'OK') return 'ss-chip ss-chip-ok';
  if (status === 'DEGRADED' || status === 'REQUIRES_REVIEW') return 'ss-chip ss-chip-warn';
  if (status === 'UNAVAILABLE' || status === 'FAILED') return 'ss-chip ss-chip-danger';
  return 'ss-chip';
}

function fmtTime(value: string | null | undefined) {
  if (!value) return '—';
  return value.slice(0, 19).replace('T', ' ') + 'Z';
}

export function OperationalDashboardPage({
  dashboard,
  archive,
  studyAreas,
  selectedLocationId,
  onNavigate,
  onTriggerDiscovery,
  onRefresh,
}: OperationalDashboardPageProps) {
  const noNewObs = dashboard?.observation_status === 'NO NEW SUITABLE OBSERVATION AVAILABLE';
  const latestObs = dashboard?.latest_usable_observation;
  const counts = dashboard?.counts;
  const locationLabel =
    selectedLocationId === 'all'
      ? 'all Tamil Nadu sites'
      : studyAreas.find((s) => s.id === selectedLocationId)?.name || selectedLocationId;

  // The API returns the five most recent assessment rows; repeated site/mode/period
  // conclusions are collapsed so the card shows distinct outcomes, not copies.
  const recentChanges = useMemo(() => {
    const seen = new Set<string>();
    return (dashboard?.recent_changes || []).filter((c) => {
      const key = `${c.study_area_id}|${c.start_date || ''}|${c.end_date || ''}|${c.conclusion}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [dashboard]);

  const kpis = [
    {
      label: 'Active study areas',
      value: counts?.active_study_areas ?? studyAreas.length,
      sub: 'S1–S4 + operator sites',
      icon: Compass,
    },
    {
      label: 'Discovered scenes',
      value: counts?.discovered_scenes ?? 0,
      sub: `${counts?.eligible_scenes ?? 0} eligible after screening`,
      icon: Satellite,
    },
    {
      label: 'Extracted shorelines',
      value: counts?.extracted_shorelines ?? 0,
      sub: 'validated operational runs',
      icon: Waves,
    },
    {
      label: 'Completed jobs',
      value: counts?.completed_jobs ?? 0,
      sub: `${counts?.pending_jobs ?? 0} pending · ${counts?.failed_jobs ?? 0} failed`,
      icon: Server,
    },
  ];

  return (
    <div className="space-y-5">
      {/* Page header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-2xl">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="ss-chip ss-chip-teal">
              <Radio className="h-3 w-3" />
              EVENT-DRIVEN MONITORING
            </span>
            <span className="ss-chip">RESEARCH {archive?.research_status || 'IMPLEMENTED_WITH_LIMITATIONS'}</span>
          </div>
          <h2 className="ss-page-title mt-2.5">Operational overview</h2>
          <p className="mt-1 text-[12.5px] leading-relaxed text-[var(--muted)]">
            Real STAC discovery over <span className="font-medium text-[var(--text)]">{locationLabel}</span>, pipeline
            execution, and reliability-aware review. Research archive figures are frozen and read-only.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {onTriggerDiscovery && <button type="button" onClick={onTriggerDiscovery} className="ss-btn ss-btn-primary">
            <Play className="h-3.5 w-3.5" />
            Discover new scenes
          </button>}
          <button type="button" onClick={onRefresh} className="ss-btn ss-btn-secondary">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* Latest observation */}
      {noNewObs || !latestObs ? (
        <section className="ss-card relative overflow-hidden p-5">
          <div className="absolute inset-y-0 left-0 w-1 bg-amber-400" aria-hidden="true" />
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3.5">
              <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--warn-tint)] text-[var(--warn)]">
                <Clock3 className="h-5 w-5" />
              </span>
              <div className="min-w-0">
                <p className="ss-eyebrow">Observation availability</p>
                <p className="mt-1 font-display text-[15px] font-bold text-[var(--ink)]">
                  No new suitable observation available
                </p>
                <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
                  No eligible cloud-screened Landsat or Sentinel-2 scene is currently registered for{' '}
                  <span className="font-medium text-[var(--text)]">{locationLabel}</span>. Availability is governed by
                  the 5–16 day revisit cycle and cloud cover — this is an expected state, not a failure.
                </p>
              </div>
            </div>
            <button type="button" onClick={() => onNavigate('catalogue')} className="ss-btn ss-btn-secondary">
              Search catalogue
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </section>
      ) : (
        <section className="ss-card-raised overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--line)] bg-gradient-to-r from-[#f3faf8] to-white px-5 py-3">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-teal-500 opacity-60" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-teal-600" />
              </span>
              <p className="ss-eyebrow !text-[var(--sea-dark)]">Latest eligible observation</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('catalogue')}
              className="inline-flex items-center gap-1 text-[11.5px] font-semibold text-[var(--sea-dark)] hover:underline"
            >
              View in catalogue <ArrowUpRight className="h-3 w-3" />
            </button>
          </div>
          <div className="grid gap-4 p-5 lg:grid-cols-[1.4fr_1fr]">
            <div className="min-w-0">
              <p className="truncate font-mono text-[13px] font-semibold text-[var(--ink)]">{latestObs.scene_id}</p>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span className="ss-chip ss-chip-teal">{latestObs.sensor}</span>
                <span className="ss-chip">{latestObs.study_area_id}</span>
                <span className={chipClass(latestObs.processing_status)}>{latestObs.processing_status}</span>
              </div>
              <p className="mt-3 text-[11.5px] leading-relaxed text-[var(--muted)]">
                This is the most recently acquired scene that passed eligibility screening. Its processing status is shown
                as recorded; a single observation is not a trend. Change assessment requires two or more usable scenes for
                the same site and abstains otherwise.
              </p>
            </div>
            <dl className="grid grid-cols-2 gap-2.5 self-center">
              {[
                { label: 'Acquired', value: fmtTime(latestObs.acquisition_time) },
                { label: 'Age', value: latestObs.age_hours !== null ? `${latestObs.age_hours} h` : '—' },
                {
                  label: 'Cloud cover',
                  value: latestObs.cloud_cover_pct !== null ? `${latestObs.cloud_cover_pct}%` : '—',
                },
                { label: 'Scene status', value: latestObs.processing_status },
              ].map((m) => (
                <div key={m.label} className="ss-inset px-3 py-2">
                  <dt className="text-[10px] uppercase tracking-[0.08em] text-[var(--faint)]">{m.label}</dt>
                  <dd className="mt-0.5 truncate font-mono text-[12px] font-medium text-[var(--text)]">{m.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
      )}

      {/* KPI grid */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="ss-card p-4">
              <div className="flex items-start justify-between">
                <p className="text-[11.5px] font-medium text-[var(--muted)]">{k.label}</p>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--sea-tint)] text-[var(--sea-dark)]">
                  <Icon className="h-3.5 w-3.5" />
                </span>
              </div>
              <p className="mt-2 font-mono text-[26px] font-semibold leading-none tracking-tight text-[var(--ink)]">
                {k.value}
              </p>
              <p className="mt-2 text-[10.5px] leading-snug text-[var(--faint)]">{k.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Providers + archive */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <section className="ss-card flex flex-col p-5 xl:col-span-5">
          <div className="flex items-center justify-between">
            <h3 className="ss-section-title flex items-center gap-2">
              <Satellite className="h-[15px] w-[15px] text-[var(--sea)]" />
              Catalogue providers
            </h3>
            <button
              type="button"
              onClick={() => onNavigate('admin')}
              className="text-[11.5px] font-semibold text-[var(--sea-dark)] hover:underline"
            >
              Diagnostics
            </button>
          </div>

          <div className="mt-3 space-y-2">
            {(dashboard?.providers || []).map((p) => (
              <div
                key={p.id}
                className="flex items-start justify-between gap-3 rounded-[10px] border border-[var(--line)] px-3 py-2.5"
              >
                <div className="min-w-0">
                  <p className="truncate text-[12px] font-semibold text-[var(--text)]">{p.name}</p>
                  <p className="mt-0.5 truncate font-mono text-[10.5px] text-[var(--faint)]">
                    {p.last_checked_at ? `checked ${fmtTime(p.last_checked_at)}` : 'not checked yet'}
                  </p>
                  {p.last_error && <p className="mt-1 truncate text-[10.5px] text-[var(--danger)]">{p.last_error}</p>}
                </div>
                <span className={`${chipClass(p.status)} shrink-0`}>{p.status}</span>
              </div>
            ))}
            {(dashboard?.providers || []).length === 0 && (
              <p className="text-[12px] text-[var(--muted)]">No providers registered.</p>
            )}
          </div>

          <div className="mt-4 border-t border-[var(--line)] pt-3.5">
            <p className="ss-eyebrow mb-2">Reliability screening</p>
            <div className="grid grid-cols-2 gap-2">
              {Object.entries(dashboard?.reliability_summary || {}).map(([k, v]) => (
                <div key={k} className="ss-inset px-2.5 py-2 text-center">
                  <p className="font-mono text-[15px] font-semibold leading-none text-[var(--ink)]">{v}</p>
                  <p className="mt-1 text-[9.5px] uppercase leading-tight tracking-[0.04em] text-[var(--faint)]" title={k}>
                    {k.replace(/_/g, ' ')}
                  </p>
                </div>
              ))}
              {Object.keys(dashboard?.reliability_summary || {}).length === 0 && (
                <p className="col-span-full text-[11.5px] text-[var(--muted)]">No reliability assessments yet.</p>
              )}
            </div>
          </div>
        </section>

        <section className="ss-card p-5 xl:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="ss-section-title flex items-center gap-2">
              <Archive className="h-[15px] w-[15px] text-sky-700" />
              Immutable Path C archive
            </h3>
            <span className="ss-chip ss-chip-info">
              <ShieldCheck className="h-3 w-3" />
              READ-ONLY
            </span>
          </div>

          {archive && archive.availability !== 'available' && (
            <div role="status" className="ss-inset mt-3 px-4 py-3 text-sm">
              <p className="font-semibold">
                {archive.availability === 'unavailable' ? 'Path C research archive unavailable'
                  : archive.availability === 'invalid' ? 'Some Path C files could not be read'
                    : 'Path C archive partially available'}
              </p>
              <p className="mt-1 text-[var(--muted)]">
                Historical results are shown only where the corresponding archive files are readable.
              </p>
            </div>
          )}
          {archive && archive.availability !== 'unavailable' ? (
            <>
              <div className="mt-3 grid grid-cols-3 gap-2.5">
                {[
                  { label: 'Candidate pairs', value: archive.totals.candidate_pairs, tone: '' },
                  { label: 'Successful pairs', value: archive.totals.successful_comparisons, tone: 'text-[var(--sea-dark)]' },
                  {
                    label: 'Skipped / thin',
                    value: archive.totals.skipped_cloudy === null || archive.totals.too_few_common_transects === null
                      ? null : archive.totals.skipped_cloudy + archive.totals.too_few_common_transects,
                    tone: 'text-[var(--warn)]',
                  },
                ].map((s) => (
                  <div key={s.label} className="ss-inset px-3 py-2.5">
                    <p className="text-[10px] uppercase tracking-[0.06em] text-[var(--faint)]">{s.label}</p>
                    <p className={`mt-0.5 font-mono text-[18px] font-semibold leading-none ${s.tone}`}>{s.value ?? '—'}</p>
                  </div>
                ))}
              </div>

              <div className="ss-table-wrap mt-3">
                <table className="ss-table">
                  <thead>
                    <tr>
                      <th>Site</th>
                      <th>Baseline</th>
                      <th className="num">Pairs OK</th>
                      <th className="num">Pooled |Δ|</th>
                      <th className="num">Bridged</th>
                    </tr>
                  </thead>
                  <tbody>
                    {archive.sites.map((s) => (
                      <tr key={s.site_id}>
                        <td>
                          <span className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{s.site_id}</span>
                          <span className="ml-1.5 text-[11.5px] text-[var(--muted)]">{s.site_name}</span>
                        </td>
                        <td className="font-mono text-[11px]">{s.baseline_stage}</td>
                        <td className="num">
                          {s.pairs_ok ?? '—'}/{s.pairs_attempted ?? '—'}
                        </td>
                        <td className="num">{s.pooled_median_abs_m == null ? '—' : `${s.pooled_median_abs_m} m`}</td>
                        <td className="num">{s.transects_bridged ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <p className="mt-2.5 text-[10.5px] leading-relaxed text-[var(--faint)]">
                {archive.totals.manifest_entries ?? '—'} manifest entries · validation {archive.validation_report.n_pass ?? '—'} PASS /{' '}
                {archive.validation_report.n_fail ?? '—'} FAIL / {archive.validation_report.n_warn ?? '—'} WARN. Inter-sensor
                consistency only — not absolute accuracy.
              </p>
            </>
          ) : !archive && (
            <div className="mt-3 space-y-2">
              <div className="ss-skeleton h-16 w-full" />
              <div className="ss-skeleton h-24 w-full" />
            </div>
          )}
        </section>
      </div>

      {/* Recent changes + warnings */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="ss-card p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="ss-section-title">Recent change assessments</h3>
            <button
              type="button"
              onClick={() => onNavigate('changes')}
              className="text-[11.5px] font-semibold text-[var(--sea-dark)] hover:underline"
            >
              Open history
            </button>
          </div>
          {recentChanges.length === 0 ? (
            <div className="ss-empty">
              <Waves className="mx-auto h-6 w-6 text-[var(--faint)]" />
              <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No defensible change run yet</p>
              <p className="mx-auto mt-1 max-w-sm text-[11.5px] leading-relaxed text-[var(--muted)]">
                Process two or more usable scenes for a site to evaluate change. With a single observation the system
                abstains by design.
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              {recentChanges.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between gap-3 rounded-[10px] border border-[var(--line)] px-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[12px] font-semibold text-[var(--text)]">
                      {c.study_area_id} · {c.conclusion}
                    </p>
                    <p className="mt-0.5 font-mono text-[10.5px] text-[var(--faint)]">
                      {c.start_date} → {c.end_date} · median Δ {c.median_displacement_m ?? '—'} m
                    </p>
                  </div>
                  <span className="ss-chip shrink-0" title={c.reliability_status}>
                    {c.reliability_status.replace(/_/g, ' ').toLowerCase()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="ss-card p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="ss-section-title">Data-quality warnings</h3>
            <button
              type="button"
              onClick={() => onNavigate('reliability')}
              className="text-[11.5px] font-semibold text-[var(--sea-dark)] hover:underline"
            >
              Reliability console
            </button>
          </div>
          {(dashboard?.recent_warnings || []).length === 0 ? (
            <div className="flex items-center gap-2.5 rounded-[10px] border border-teal-100 bg-[var(--sea-tint)] px-3.5 py-3">
              <CheckCircle2 className="h-4 w-4 text-[var(--sea)]" />
              <span className="text-[12px] text-[var(--sea-dark)]">No active operational quality warnings recorded.</span>
            </div>
          ) : (
            <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
              {dashboard!.recent_warnings.map((w) => (
                <div
                  key={w.id}
                  className="flex items-start gap-2.5 rounded-[10px] border border-amber-200 bg-[var(--warn-tint)]/60 px-3 py-2.5"
                >
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--warn)]" />
                  <div className="min-w-0">
                    <p className="font-mono text-[10.5px] font-semibold text-[var(--text)]">
                      [{w.severity}] {w.warning_code} · {w.study_area_id || 'global'}
                    </p>
                    <p className="mt-0.5 break-words text-[11.5px] leading-relaxed text-[var(--muted)]">{w.message}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
          <div className="mt-4 flex items-center gap-4 border-t border-[var(--line)] pt-3 text-[10.5px] text-[var(--faint)]">
            <span className="inline-flex items-center gap-1.5">
              <CloudSun className="h-3.5 w-3.5" /> Revisit 5–16 days
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5" /> Descriptive reliability, not probability
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}
