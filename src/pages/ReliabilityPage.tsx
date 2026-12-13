import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CircleHelp, RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';
import type { ReliabilityItem } from '../types/shoreshift';
import type { ToastNotification } from '../components/NotificationStack';

interface ReliabilityPageProps {
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

const badge = (status: string) => {
  if (status === 'RELIABLE_FOR_SCREENING') return 'ss-chip ss-chip-ok';
  if (status === 'REQUIRES_REVIEW') return 'ss-chip ss-chip-warn';
  if (status === 'LOW_RELIABILITY') return 'ss-chip ss-chip-danger';
  return 'ss-chip';
};

const pct = (v: number | null) => (v === null || v === undefined ? '—' : `${(Number(v) * 100).toFixed(1)}%`);
const pctRaw = (v: number | null) =>
  v === null || v === undefined ? '—' : `${Number(v).toFixed(1)}%`;
const num = (v: number | null, d = 2) => (v === null || v === undefined ? '—' : Number(v).toFixed(d));

export function ReliabilityPage({ selectedLocationId, onNotify }: ReliabilityPageProps) {
  const [assessments, setAssessments] = useState<ReliabilityItem[]>([]);
  const [warnings, setWarnings] = useState<any[]>([]);
  const [decisions, setDecisions] = useState<ReliabilityItem[]>([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [r, w, d] = await Promise.all([
        api.getReliability(selectedLocationId),
        api.getWarnings(selectedLocationId),
        api.getInsufficientEvidence(selectedLocationId),
      ]);
      setAssessments(r.assessments);
      setWarnings(w.warnings);
      setDecisions(d.decisions);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Reliability load failed', message: err.message });
    } finally {
      setLoading(false);
    }
  }, [selectedLocationId, onNotify]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Quality gates</p>
          <h2 className="ss-page-title mt-1">Reliability screening</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Rule-based categories computed from pre-outcome indicators. These are descriptive tiers, not calibrated
            probabilities, and never a substitute for absolute accuracy validation.
          </p>
        </div>
        <button type="button" onClick={load} className="ss-btn ss-btn-secondary">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <section className="ss-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[var(--sea)]" />
            Assessments
          </h3>
          <span className="ss-chip">{assessments.length}</span>
        </div>
        <div className="ss-table-wrap !rounded-none !border-0">
          <table className="ss-table">
            <thead>
              <tr>
                <th>Site</th>
                <th>Status</th>
                <th className="num">Cloud</th>
                <th className="num">Valid img</th>
                <th className="num">Valid tr.</th>
                <th className="num">Direct</th>
                <th className="num">Bridged</th>
                <th className="num">Max bridge</th>
                <th>Codes</th>
              </tr>
            </thead>
            <tbody>
              {assessments.map((a) => (
                <tr key={a.id}>
                  <td className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{a.study_area_id}</td>
                  <td>
                    <span className={badge(a.reliability_status)}>{a.reliability_status}</span>
                  </td>
                  <td className="num">{pct(a.cloud_contamination)}</td>
                  <td className="num">{pct(a.valid_image_coverage)}</td>
                  <td className="num">{pct(a.valid_transect_coverage)}</td>
                  <td className="num">{pctRaw(a.direct_crossing_pct)}</td>
                  <td className="num">{pctRaw(a.bridged_crossing_pct)}</td>
                  <td className="num">{num(a.max_bridge_m, 1)}</td>
                  <td className="font-mono text-[10px] text-[var(--muted)]">
                    {(a.explanation_codes || []).join(', ') || '—'}
                  </td>
                </tr>
              ))}
              {assessments.length === 0 && (
                <tr>
                  <td colSpan={9}>
                    <div className="px-4 py-10 text-center">
                      <ShieldCheck className="mx-auto h-6 w-6 text-[var(--faint)]" />
                      <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No reliability assessments yet</p>
                      <p className="mt-1 text-[11.5px] text-[var(--muted)]">
                        They are produced automatically when a processing job completes.
                      </p>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[var(--warn)]" />
              Quality warnings
            </h3>
            <span className="ss-chip">{warnings.length}</span>
          </div>
          <ul className="max-h-80 divide-y divide-[#eef2f6] overflow-y-auto">
            {warnings.slice(0, 50).map((w) => (
              <li key={w.id} className="px-4 py-2.5">
                <p className="font-mono text-[10.5px] font-semibold text-[var(--text)]">
                  <span className="text-[var(--warn)]">{w.severity}</span> · {w.warning_code}
                </p>
                <p className="mt-0.5 text-[11px] leading-relaxed text-[var(--muted)]">{w.message}</p>
              </li>
            ))}
            {warnings.length === 0 && (
              <li className="px-4 py-8 text-center text-[11.5px] text-[var(--muted)]">No warnings recorded.</li>
            )}
          </ul>
        </section>

        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title flex items-center gap-2">
              <CircleHelp className="h-4 w-4 text-[var(--info)]" />
              Insufficient-evidence decisions
            </h3>
            <span className="ss-chip">{decisions.length}</span>
          </div>
          <ul className="max-h-80 divide-y divide-[#eef2f6] overflow-y-auto">
            {decisions.map((d) => (
              <li key={d.id} className="px-4 py-2.5">
                <p className="font-mono text-[10.5px] font-semibold text-[var(--text)]">
                  {d.study_area_id ?? 'Site unavailable'} · {d.reliability_status || 'Status unavailable'}
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--muted)]">
                  {d.explanation_codes?.join(', ') || 'No explanation codes recorded.'}
                </p>
              </li>
            ))}
            {decisions.length === 0 && (
              <li className="px-4 py-8 text-center text-[11.5px] text-[var(--muted)]">No abstentions recorded.</li>
            )}
          </ul>
        </section>
      </div>
    </div>
  );
}
