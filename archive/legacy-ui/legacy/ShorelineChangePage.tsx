import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Play } from 'lucide-react';
import { api } from '../api/client';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, StudyArea } from '../types/shoreshift';

interface ShorelineChangePageProps {
  studyAreas: StudyArea[];
  analyses: AnalysisRecord[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

export function ShorelineChangePage({
  studyAreas,
  analyses,
  selectedLocationId,
  demoMode,
  demoData,
  onNotify,
  onRefresh,
}: ShorelineChangePageProps) {
  const defaultArea =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';

  const [studyAreaId, setStudyAreaId] = useState(defaultArea);
  const [csvText, setCsvText] = useState(
    'transect_id,study_area,date,position_m,uncertainty_m,satellite_source\n'
  );
  const [running, setRunning] = useState(false);
  const [changeResults, setChangeResults] = useState<any[] | null>(null);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setStudyAreaId(selectedLocationId);
    }
  }, [selectedLocationId, studyAreas]);

  const savedRuns = analyses.filter((a) => a.module === 'change-rates' && a.status === 'completed');

  const parseCsvObservations = (raw: string) => {
    const lines = raw
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);
    if (lines.length < 2) return [];
    const headers = lines[0].split(',').map((h) => h.trim());
    return lines.slice(1).map((line) => {
      const cols = line.split(',').map((c) => c.trim());
      const obj: any = {};
      headers.forEach((h, idx) => {
        const val = cols[idx];
        if (h === 'position_m' || h === 'uncertainty_m') {
          obj[h] = val !== undefined && val !== '' ? Number(val) : null;
        } else {
          obj[h] = val;
        }
      });
      return obj;
    });
  };

  const handleCsvFile = async (file: File | null) => {
    if (!file) return;
    const text = await file.text();
    setCsvText(text);
    onNotify({ type: 'info', title: 'CSV Loaded', message: `Loaded transect observations from "${file.name}".` });
  };

  const handleRunChangeRates = async () => {
    const obs = parseCsvObservations(csvText);
    if (obs.length < 2) {
      onNotify({
        type: 'warning',
        title: 'Insufficient Observations',
        message: 'Provide at least 2 valid transect observation rows (CSV header + rows) before running R change-rate analysis.',
      });
      return;
    }
    setRunning(true);
    try {
      const res = await api.computeChangeRates({
        study_area_id: studyAreaId,
        observations: obs,
      });
      setChangeResults(res.result);
      onNotify({
        type: 'success',
        title: 'Change Rates Computed',
        message: `Calculated NSM, EPR, LRR, and seasonal metrics across ${res.result.length} transect(s).`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Change-Rate Calculation Failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  const activeTransects =
    changeResults ||
    (demoMode && demoData ? demoData.transects : savedRuns[0]?.output?.result || []);

  const rateChartData = activeTransects
    .filter((t: any) => t.epr_m_yr !== null && t.epr_m_yr !== undefined)
    .map((t: any) => ({
      transect: t.transect_id,
      epr: t.epr_m_yr,
      lrr: t.lrr_m_yr,
      nsm: t.nsm_m,
    }));

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Shoreline Change Analysis (NSM, EPR, LRR &amp; Seasonal Variability) {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Calculates Net Shoreline Movement (NSM), End Point Rate (EPR), and Linear Regression Rate (LRR ± 95% CI, Sen&apos;s slope) along cross-shore transects in R, and groups observations by Tamil Nadu monsoon seasons (Post-monsoon Jan–Feb, Pre-monsoon Mar–May, Monsoon SW+NE Jun–Dec).
        </p>
        <p className="text-xs font-mono text-slate-500 mt-2">
          Sign Convention: Positive (+) = Seaward Accretion (m or m/yr) · Negative (−) = Landward Erosion (m or m/yr)
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label="Computing NSM, EPR, LRR & Seasonal Breakdown in R"
        sublabel="Fitting OLS linear regression, 95% confidence intervals, Sen's slope, and monsoon grouping..."
      />

      <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-slate-900">Cross-Shore Transect Observation Series (CSV)</h2>
          <div className="flex items-center gap-3">
            <select
              value={studyAreaId}
              onChange={(e) => setStudyAreaId(e.target.value)}
              className="px-3 py-1.5 border border-slate-300 rounded bg-white text-xs"
            >
              {studyAreas.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <label className="px-3 py-1.5 border border-slate-300 rounded text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer">
              Import CSV
              <input type="file" accept=".csv" className="hidden" onChange={(e) => handleCsvFile(e.target.files?.[0] || null)} />
            </label>
          </div>
        </div>

        <textarea
          rows={5}
          value={csvText}
          onChange={(e) => setCsvText(e.target.value)}
          className="w-full p-3 border border-slate-300 rounded font-mono text-xs"
          placeholder="transect_id,study_area,date,position_m,uncertainty_m,satellite_source"
        />

        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleRunChangeRates}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Computing NSM, EPR & LRR in R...' : 'Calculate Shoreline Change Rates in R'}
          </button>
        </div>
      </div>

      {/* Research charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-2">
            EPR Comparison &amp; LRR Trend by Transect (m/yr) {demoMode ? '(DEMO)' : ''}
          </h2>
          {rateChartData.length === 0 ? (
            <div className="h-60 flex items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
              No change-rate outputs calculated yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={rateChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="transect" tick={{ fontSize: 11 }} />
                <YAxis unit=" m/yr" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="epr" name="EPR (m/yr)" fill="#0284c7" />
                <Bar dataKey="lrr" name="LRR (m/yr)" fill="#0d9488" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-2">
            Net Shoreline Movement (NSM) Distribution (m) {demoMode ? '(DEMO)' : ''}
          </h2>
          {rateChartData.length === 0 ? (
            <div className="h-60 flex items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
              No NSM values calculated yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={rateChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="transect" tick={{ fontSize: 11 }} />
                <YAxis unit=" m" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="nsm" name="NSM (m)">
                  {rateChartData.map((entry: any) => (
                    <Cell key={entry.transect} fill={entry.nsm < 0 ? '#dc2626' : '#0d9488'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-2">
          Seasonal Shoreline Variability (Pre-monsoon / Monsoon / Post-monsoon) {demoMode ? '(DEMO)' : ''}
        </h2>
        {demoMode && demoData ? (
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={demoData.seasonalVariability}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="season" tick={{ fontSize: 11 }} />
              <YAxis unit=" m" tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="marina_m" name="Marina Beach (DEMO)" stroke="#0d9488" strokeWidth={2} />
              <Line type="monotone" dataKey="mahabalipuram_m" name="Mahabalipuram (DEMO)" stroke="#dc2626" strokeWidth={2} />
              <Line type="monotone" dataKey="adyar_m" name="Adyar Mouth (DEMO)" stroke="#0284c7" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-44 flex items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500 p-4 text-center">
            Seasonal pre-monsoon, monsoon, and post-monsoon amplitudes appear once multi-season observations are processed in R.
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">
          Transect Change-Rate Table {demoMode ? '(DEMO)' : ''}
        </h2>
        {activeTransects.length === 0 ? (
          <p className="text-xs text-slate-500">No transect records calculated yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Transect ID</th>
                  <th className="py-2 pr-3">Study Area</th>
                  <th className="py-2 pr-3 text-right">Obs (n)</th>
                  <th className="py-2 pr-3 text-right">NSM (m)</th>
                  <th className="py-2 pr-3 text-right">EPR (m/yr)</th>
                  <th className="py-2 pr-3 text-right">LRR (m/yr)</th>
                  <th className="py-2 pr-3 text-right">SE (m/yr)</th>
                  <th className="py-2 text-right">95% CI (m/yr)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {activeTransects.map((t: any) => (
                  <tr key={t.transect_id} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-mono font-semibold text-slate-900">{t.transect_id}</td>
                    <td className="py-2 pr-3 text-slate-600">{t.study_area || '—'}</td>
                    <td className="py-2 pr-3 text-right font-mono">{t.n_observations}</td>
                    <td className="py-2 pr-3 text-right font-mono">{t.nsm_m ?? 'N/A'}</td>
                    <td className="py-2 pr-3 text-right font-mono">{t.epr_m_yr ?? 'N/A'}</td>
                    <td className="py-2 pr-3 text-right font-mono">{t.lrr_m_yr ?? 'N/A'}</td>
                    <td className="py-2 pr-3 text-right font-mono">{t.lrr_se_m_yr ?? 'N/A'}</td>
                    <td className="py-2 text-right font-mono">
                      {t.ci95_low !== null && t.ci95_low !== undefined
                        ? `[${t.ci95_low}, ${t.ci95_high}]`
                        : t.lrr_ci95_low_m_yr !== null && t.lrr_ci95_low_m_yr !== undefined
                          ? `[${t.lrr_ci95_low_m_yr}, ${t.lrr_ci95_high_m_yr}]`
                          : 'N/A'}
                    </td>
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
