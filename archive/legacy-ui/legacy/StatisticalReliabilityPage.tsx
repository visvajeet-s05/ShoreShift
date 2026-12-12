import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Play } from 'lucide-react';
import { api } from '../api/client';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset } from '../types/shoreshift';

interface StatisticalReliabilityPageProps {
  analyses: AnalysisRecord[];
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

export function StatisticalReliabilityPage({
  analyses,
  demoMode,
  demoData,
  onNotify,
  onRefresh,
}: StatisticalReliabilityPageProps) {
  const [zCritical, setZCritical] = useState('1.96');
  const [running, setRunning] = useState(false);
  const [detectResults, setDetectResults] = useState<any[] | null>(null);

  const latestChangeRun = analyses.find((a) => a.module === 'change-rates' && a.status === 'completed');
  const latestUncertaintyRun = analyses.find((a) => a.module === 'uncertainty' && a.status === 'completed');
  const latestDetectRun = analyses.find((a) => a.module === 'detectability' && a.status === 'completed');

  const handleRunDetectability = async () => {
    const changeTransects = latestChangeRun?.output?.result;
    const uTotal = latestUncertaintyRun?.output?.result?.u_total_independent_m;
    if (!Array.isArray(changeTransects) || changeTransects.length === 0) {
      onNotify({
        type: 'warning',
        title: 'Change Rates Required',
        message: 'No completed Shoreline Change Rate analysis found. Run NSM/EPR/LRR in R first.',
      });
      return;
    }
    if (uTotal === null || uTotal === undefined) {
      onNotify({
        type: 'warning',
        title: 'Complete Uncertainty Required',
        message: 'No complete Positional Uncertainty budget found. Missing uncertainty is never replaced with zero.',
      });
      return;
    }

    setRunning(true);
    try {
      const payloadTransects = changeTransects.map((t: any) => ({
        transect_id: t.transect_id,
        n_observations: t.n_observations,
        insufficient_data: t.insufficient_data,
        nsm_m: t.nsm_m,
        u_initial_m: uTotal,
        u_final_m: uTotal,
        seasonal_variability_m: t.seasonal_amplitude_m ? t.seasonal_amplitude_m / 2 : 0,
        lrr_ci95_low_m_yr: t.lrr_ci95_low_m_yr,
        lrr_ci95_high_m_yr: t.lrr_ci95_high_m_yr,
      }));
      const res = await api.computeDetectability({
        z_critical: Number(zCritical) || 1.96,
        transects: payloadTransects,
      });
      setDetectResults(res.result);
      onNotify({
        type: 'success',
        title: 'Statistical Detectability Evaluated',
        message: `Classified ${res.result.length} transect(s) against ${zCritical}σ combined uncertainty.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Detectability Test Failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  const rows =
    detectResults ||
    (demoMode && demoData
      ? demoData.transects.map((t) => ({
          transect_id: t.transect_id,
          classification: t.classification,
          observed_movement_m: t.nsm_m,
          combined_uncertainty_m: t.combined_uncertainty_m,
          threshold_95_m: t.threshold_95_m,
          seasonal_variability_m: t.seasonal_variability_m,
          ci95_m:
            t.nsm_m !== null && t.threshold_95_m !== null
              ? { lower: Number((t.nsm_m - t.threshold_95_m).toFixed(2)), upper: Number((t.nsm_m + t.threshold_95_m).toFixed(2)) }
              : null,
          explanation:
            t.classification === 'Uncertain change'
              ? 'DEMO: Observed movement lies within the 95% combined uncertainty + seasonal envelope; never reported as confirmed erosion/accretion.'
              : t.classification === 'Insufficient data'
                ? 'DEMO: Only 1 observation available; insufficient data for change detection.'
                : `DEMO: Observed movement exceeds 1.96 × combined uncertainty (${t.threshold_95_m} m).`,
        }))
      : latestDetectRun?.output?.result || []);

  const classDistribution = [
    { name: 'Detectable erosion', count: rows.filter((r: any) => r.classification === 'Detectable erosion').length, color: '#dc2626' },
    { name: 'Detectable accretion', count: rows.filter((r: any) => r.classification === 'Detectable accretion').length, color: '#0d9488' },
    { name: 'Uncertain change', count: rows.filter((r: any) => r.classification === 'Uncertain change').length, color: '#d97706' },
    { name: 'Insufficient data', count: rows.filter((r: any) => r.classification === 'Insufficient data').length, color: '#64748b' },
  ];

  const badgeStyle = (cls: string) => {
    if (cls === 'Detectable erosion') return 'text-rose-700 font-semibold';
    if (cls === 'Detectable accretion') return 'text-teal-700 font-semibold';
    if (cls === 'Uncertain change') return 'text-amber-700 font-semibold';
    return 'text-slate-500 font-medium';
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Statistical Reliability &amp; Detectability Engine {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Tests whether observed shoreline displacement (<span className="font-mono">ΔS = S₂ − S₁</span>) exceeds the combined two-date positional uncertainty (<span className="font-mono">U_Δ = √(U₁² + U₂²)</span>) plus seasonal variance at a nominal 95% threshold (<span className="font-mono">|ΔS| &gt; 1.96 · U_eff</span>). Uncertain movements are strictly separated from confirmed erosion or accretion.
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label="Running Statistical Detectability Test in R"
        sublabel={`Comparing transect displacement against ${zCritical} × combined uncertainty & seasonal envelope...`}
      />

      <div className="bg-white border border-slate-200 rounded p-5 flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-4">
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Critical Z Threshold (95% = 1.96)</span>
            <input
              type="number"
              step="0.01"
              value={zCritical}
              onChange={(e) => setZCritical(e.target.value)}
              className="mt-1 w-36 px-3 py-2 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <div className="text-xs text-slate-600 pb-2">
            Source Change Run: <span className="font-mono">{latestChangeRun ? latestChangeRun.id : 'None'}</span> ·
            Uncertainty Budget: <span className="font-mono">{latestUncertaintyRun ? `${latestUncertaintyRun.output?.result?.u_total_independent_m ?? 'Incomplete'} m` : 'None'}</span>
          </div>
        </div>
        <button
          type="button"
          onClick={handleRunDetectability}
          disabled={running}
          className="inline-flex items-center gap-2 px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
        >
          <Play className="w-3.5 h-3.5" />
          {running ? 'Running Detectability Test in R...' : 'Evaluate Statistical Detectability in R'}
        </button>
      </div>

      {rows.length > 0 && (
        <div className="bg-white border border-slate-200 rounded p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">
            Detectability Classification Distribution {demoMode ? '(DEMO)' : ''}
          </h2>
          <ResponsiveContainer width="100%" height={210}>
            <BarChart data={classDistribution}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="count" name="Transects">
                {classDistribution.map((c) => (
                  <Cell key={c.name} fill={c.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">
          Transect Reliability Classifications {demoMode ? '(DEMO)' : ''}
        </h2>
        {rows.length === 0 ? (
          <div className="py-10 text-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
            No detectability evaluations completed yet. Complete Shoreline Change and Uncertainty Analysis in R, or toggle DEMO mode.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Transect</th>
                  <th className="py-2 pr-3">Statistical Decision</th>
                  <th className="py-2 pr-3 text-right">ΔS (m)</th>
                  <th className="py-2 pr-3 text-right">U_eff (m)</th>
                  <th className="py-2 pr-3 text-right">95% Thr (m)</th>
                  <th className="py-2 pr-3 text-right">Seasonal σ (m)</th>
                  <th className="py-2 pr-3 text-right">95% CI (m)</th>
                  <th className="py-2">Scientific Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((r: any) => (
                  <tr key={r.transect_id} className="hover:bg-slate-50 align-top">
                    <td className="py-2.5 pr-3 font-mono font-semibold text-slate-900">{r.transect_id}</td>
                    <td className={`py-2.5 pr-3 whitespace-nowrap ${badgeStyle(r.classification)}`}>
                      {r.classification}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono">{r.observed_movement_m ?? 'N/A'}</td>
                    <td className="py-2.5 pr-3 text-right font-mono">{r.combined_uncertainty_m ?? 'N/A'}</td>
                    <td className="py-2.5 pr-3 text-right font-mono">{r.threshold_95_m ?? 'N/A'}</td>
                    <td className="py-2.5 pr-3 text-right font-mono">{r.seasonal_variability_m ?? 'N/A'}</td>
                    <td className="py-2.5 pr-3 text-right font-mono whitespace-nowrap">
                      {r.ci95_m ? `[${r.ci95_m.lower}, ${r.ci95_m.upper}]` : 'N/A'}
                    </td>
                    <td className="py-2.5 text-slate-600 max-w-sm">{r.explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
