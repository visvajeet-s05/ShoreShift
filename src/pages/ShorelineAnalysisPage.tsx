import { useEffect, useState } from 'react';
import { Waves, ShieldCheck, SplitSquareHorizontal, CircleSlash } from 'lucide-react';
import { api } from '../api/client';
import type { ArchiveSummary, ExtractedShorelineItem } from '../types/shoreshift';

interface ShorelineAnalysisPageProps {
  archive: ArchiveSummary | null;
  selectedLocationId: string;
}

export function ShorelineAnalysisPage({ archive, selectedLocationId }: ShorelineAnalysisPageProps) {
  const [shorelines, setShorelines] = useState<ExtractedShorelineItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [transects, setTransects] = useState<any[]>([]);
  const [bridgedOnly, setBridgedOnly] = useState(false);

  const fmt = (v: number | null | undefined, digits = 3) =>
    v === null || v === undefined ? '—' : Number(v).toFixed(digits);
  const fmtGap = (v: number | null | undefined) =>
    v === null || v === undefined ? '—' : Number(v).toFixed(1);

  useEffect(() => {
    api
      .getShorelines(selectedLocationId)
      .then((res) => {
        setShorelines(res.shorelines);
        if (res.shorelines.length > 0) setSelectedId(res.shorelines[0].id);
      })
      .catch(() => {});
  }, [selectedLocationId]);

  useEffect(() => {
    if (!selectedId) {
      setTransects([]);
      return;
    }
    api
      .getShorelineTransects(selectedId, bridgedOnly)
      .then((res) => setTransects(res.observations))
      .catch(() => setTransects([]));
  }, [selectedId, bridgedOnly]);

  const active = shorelines.find((s) => s.id === selectedId) || null;

  return (
    <div className="space-y-5">
      <div>
        <p className="ss-eyebrow">Extraction provenance</p>
        <h2 className="ss-page-title mt-1">Shorelines</h2>
        <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
          Direct transect crossings (no gap) and surf-gap bridged crossings (positive{' '}
          <span className="font-mono">gap_m</span> up to 30 m) are strictly separated in every count and export. Bridged
          positions are never folded into direct counts.
        </p>
      </div>

      <div className="ss-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title flex items-center gap-2">
            <Waves className="h-4 w-4 text-[var(--sea)]" />
            Operational extracted shorelines
          </h3>
          <span className="ss-chip">{shorelines.length}</span>
        </div>

        {shorelines.length === 0 ? (
          <div className="ss-empty m-4">
            <CircleSlash className="mx-auto h-6 w-6 text-[var(--faint)]" />
            <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No operational shorelines extracted yet</p>
            <p className="mx-auto mt-1 max-w-md text-[11.5px] leading-relaxed text-[var(--muted)]">
              Queue an eligible scene in the Satellite Catalogue to populate operational records. Extraction only runs on
              scenes that pass screening.
            </p>
          </div>
        ) : (
          <div className="ss-table-wrap !rounded-none !border-0">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Site</th>
                  <th>Scene</th>
                  <th>Date</th>
                  <th>Sensor</th>
                  <th>Method / thr</th>
                  <th className="num">Direct</th>
                  <th className="num">Bridged (%)</th>
                  <th className="num">Max gap</th>
                  <th>Validity</th>
                </tr>
              </thead>
              <tbody>
                {shorelines.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => setSelectedId(s.id)}
                    className={`cursor-pointer ${selectedId === s.id ? '!bg-[var(--sea-tint)]/70' : ''}`}
                  >
                    <td className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{s.study_area_id}</td>
                    <td className="max-w-[220px] truncate font-mono text-[10.5px]" title={s.scene_id}>
                      {s.scene_id}
                    </td>
                    <td className="whitespace-nowrap font-mono text-[10.5px]">{s.acquisition_date}</td>
                    <td className="whitespace-nowrap text-[11px]">{s.sensor}</td>
                    <td className="whitespace-nowrap text-[10.5px] text-[var(--muted)]">
                      {s.extraction_method} ({s.threshold_value?.toFixed(3)})
                    </td>
                    <td className="num font-semibold text-[var(--sea-dark)]">{s.n_direct_crossings}</td>
                    <td className="num text-[var(--warn)]">
                      {s.n_bridged_positions} ({s.pct_bridged}%)
                    </td>
                    <td className="num">{s.max_bridge_m ?? 0} m</td>
                    <td>
                      <span className={s.validity_status === 'VALID' ? 'ss-chip ss-chip-ok' : 'ss-chip ss-chip-warn'}>
                        {s.validity_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {active && (
        <div className="ss-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
            <div className="min-w-0">
              <h3 className="ss-section-title flex items-center gap-2">
                <SplitSquareHorizontal className="h-4 w-4 text-[var(--sea)]" />
                Transect crossings
              </h3>
              <p className="mt-0.5 truncate font-mono text-[10.5px] text-[var(--faint)]">{active.scene_id}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="ss-chip">{active.n_direct_crossings} direct</span>
              <span className="ss-chip ss-chip-warn">{active.n_bridged_positions} bridged</span>
              <span className="ss-chip">{active.n_rejected_crossings} rejected</span>
              <label className="flex cursor-pointer items-center gap-2 text-[11.5px] text-[var(--muted)]">
                <input
                  type="checkbox"
                  checked={bridgedOnly}
                  onChange={(e) => setBridgedOnly(e.target.checked)}
                  className="h-3.5 w-3.5 accent-[var(--sea)]"
                />
                Bridged only (gap_m &gt; 0)
              </label>
            </div>
          </div>
          <div className="ss-table-wrap !rounded-none !border-0 max-h-[360px]">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Transect</th>
                  <th className="num">Position (m)</th>
                  <th>Type</th>
                  <th className="num">gap_m</th>
                  <th className="num">Gradient</th>
                  <th className="num">Valid frac</th>
                  <th>Baseline</th>
                </tr>
              </thead>
              <tbody>
                {transects.map((t) => (
                  <tr key={t.id}>
                    <td className="font-mono text-[11px]">#{t.transect_index}</td>
                    <td className="num">{fmt(t.position_m)}</td>
                    <td>
                      {t.is_bridged ? (
                        <span className="ss-chip ss-chip-warn">BRIDGED</span>
                      ) : t.is_direct_crossing ? (
                        <span className="ss-chip ss-chip-ok">DIRECT</span>
                      ) : (
                        <span className="text-[10.5px] text-[var(--muted)]">{t.intersection_status}</span>
                      )}
                    </td>
                    <td className="num">{fmtGap(t.gap_m)}</td>
                    <td className="num">{fmt(t.gradient, 4)}</td>
                    <td className="num">{fmt(t.valid_frac, 3)}</td>
                    <td className="font-mono text-[10.5px] text-[var(--muted)]">{t.baseline_type}</td>
                  </tr>
                ))}
                {transects.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-[11.5px] text-[var(--muted)]">
                      No transect observations match this filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {archive && (
        <div className="ss-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-sky-700" />
              Path C archive — crossing &amp; fallback provenance
            </h3>
            <span className="ss-chip ss-chip-info">READ-ONLY</span>
          </div>
          {archive.availability !== 'available' && (
            <p role="status" className="px-4 py-3 text-sm text-[var(--muted)]">
              {archive.sites.length ? 'The Path C archive is incomplete. Available provenance is shown below.'
                : 'Path C crossing and baseline provenance is unavailable.'}
            </p>
          )}
          {archive.sites.length > 0 && (
          <div className="ss-table-wrap !rounded-none !border-0">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Site</th>
                  <th>Baseline stage</th>
                  <th className="num">Observations</th>
                  <th className="num">OK</th>
                  <th className="num">Bridged</th>
                  <th className="num">Max bridge</th>
                  <th className="num">Rejected</th>
                </tr>
              </thead>
              <tbody>
                {archive.sites.map((s) => (
                  <tr key={s.site_id}>
                    <td>
                      <span className="font-mono text-[11px] font-semibold text-[var(--sea-dark)]">{s.site_id}</span>
                      <span className="ml-1.5 text-[11.5px] text-[var(--muted)]">{s.site_name}</span>
                    </td>
                    <td className="font-mono text-[10.5px]">{s.baseline_stage}</td>
                    <td className="num">{s.transect_observations ?? '—'}</td>
                    <td className="num text-[var(--sea-dark)]">{s.transects_ok ?? '—'}</td>
                    <td className="num text-[var(--warn)]">{s.transects_bridged ?? '—'}</td>
                    <td className="num">{s.max_bridge_m == null ? '—' : `${s.max_bridge_m} m`}</td>
                    <td className="num text-[var(--muted)]">{s.transects_rejected ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          )}
        </div>
      )}
    </div>
  );
}
