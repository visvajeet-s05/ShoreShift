import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Play } from 'lucide-react';
import { api } from '../api/client';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, StudyArea } from '../types/shoreshift';

interface UncertaintyPageProps {
  studyAreas: StudyArea[];
  analyses: AnalysisRecord[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

const COMP_COLORS = ['#0284c7', '#0d9488', '#d97706', '#64748b'];

export function UncertaintyPage({
  studyAreas,
  analyses,
  selectedLocationId,
  demoMode,
  demoData,
  onNotify,
  onRefresh,
}: UncertaintyPageProps) {
  const defaultArea =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';

  const [studyAreaId, setStudyAreaId] = useState(defaultArea);
  const [deltaH, setDeltaH] = useState('');
  const [slopeDeg, setSlopeDeg] = useState('');
  const [slopeUncDeg, setSlopeUncDeg] = useState('');
  const [uReg, setUReg] = useState('');
  const [uExt, setUExt] = useState('');
  const [mcN, setMcN] = useState('5000');
  const [running, setRunning] = useState(false);
  const [uncResult, setUncResult] = useState<any>(null);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setStudyAreaId(selectedLocationId);
      const area = studyAreas.find((s) => s.id === selectedLocationId);
      if (area?.beach_slope_deg !== null && area?.beach_slope_deg !== undefined) {
        setSlopeDeg(String(area.beach_slope_deg));
      }
      if (area?.slope_uncertainty_deg !== null && area?.slope_uncertainty_deg !== undefined) {
        setSlopeUncDeg(String(area.slope_uncertainty_deg));
      }
    }
  }, [selectedLocationId, studyAreas]);

  const selectedArea = studyAreas.find((s) => s.id === studyAreaId) || studyAreas[0] || null;
  const savedUncertainties = analyses.filter((a) => a.module === 'uncertainty' && a.status === 'completed');

  const handleRunUncertainty = async () => {
    setRunning(true);
    try {
      const res = await api.computeUncertainty({
        study_area_id: selectedArea?.id,
        study_area_name: selectedArea?.name,
        delta_h_m: deltaH !== '' ? Number(deltaH) : null,
        beach_slope_deg: slopeDeg !== '' ? Number(slopeDeg) : null,
        slope_uncertainty_deg: slopeUncDeg !== '' ? Number(slopeUncDeg) : null,
        u_registration_m: uReg !== '' ? Number(uReg) : null,
        u_extraction_m: uExt !== '' ? Number(uExt) : null,
        monte_carlo_n: Number(mcN) || 5000,
      });
      setUncResult(res.result);
      if (res.result?.status === 'incomplete') {
        onNotify({
          type: 'warning',
          title: 'Incomplete Uncertainty Inputs',
          message: res.result.warning,
        });
      } else {
        onNotify({
          type: 'success',
          title: 'Uncertainty Propagation Complete',
          message: `Combined RSS U_total = ${res.result.u_total_independent_m} m.`,
        });
      }
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Uncertainty Analysis Failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  const activeData =
    uncResult ||
    (demoMode && demoData
      ? {
          status: 'complete',
          components_m: {
            u_tide: demoData.uncertaintyBreakdown.u_tide,
            u_slope: demoData.uncertaintyBreakdown.u_slope,
            u_registration: demoData.uncertaintyBreakdown.u_registration,
            u_extraction: demoData.uncertaintyBreakdown.u_extraction,
          },
          variance_contributions_pct: {
            u_tide: 46.5,
            u_slope: 2.2,
            u_registration: 17.0,
            u_extraction: 34.3,
          },
          u_total_independent_m: demoData.uncertaintyBreakdown.u_total_independent,
          monte_carlo: {
            iterations: 5000,
            sd_m: demoData.uncertaintyBreakdown.monte_carlo_sd,
            ci95_lower_m: demoData.uncertaintyBreakdown.ci95_lower,
            ci95_upper_m: demoData.uncertaintyBreakdown.ci95_upper,
          },
          independence_assumption: 'DEMO illustration: independent quadratic combination + 5,000 Monte Carlo draws.',
        }
      : savedUncertainties[0]?.output?.result || null);

  const chartData = activeData?.components_m
    ? [
        { component: 'U_tide', meters: activeData.components_m.u_tide ?? 0, pct: activeData.variance_contributions_pct?.u_tide ?? 0 },
        { component: 'U_slope', meters: activeData.components_m.u_slope ?? 0, pct: activeData.variance_contributions_pct?.u_slope ?? 0 },
        { component: 'U_reg', meters: activeData.components_m.u_registration ?? 0, pct: activeData.variance_contributions_pct?.u_registration ?? 0 },
        { component: 'U_ext', meters: activeData.components_m.u_extraction ?? 0, pct: activeData.variance_contributions_pct?.u_extraction ?? 0 },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Positional Uncertainty Analysis {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Propagates tidal displacement (<span className="font-mono">U_tide = Δh / tan(β)</span>), slope uncertainty, image co-registration error, and extraction RMSE in R. Missing measurements are never replaced with zero—incomplete inputs explicitly flag unavailable components.
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label="Running Positional Uncertainty & Monte Carlo Simulation in R"
        sublabel={`Evaluating Taylor slope propagation and ${mcN} Monte Carlo draws...`}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Uncertainty Budget Parameters</h2>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Study Location</span>
            <select
              value={studyAreaId}
              onChange={(e) => {
                setStudyAreaId(e.target.value);
                const area = studyAreas.find((s) => s.id === e.target.value);
                if (area?.beach_slope_deg !== null && area?.beach_slope_deg !== undefined) {
                  setSlopeDeg(String(area.beach_slope_deg));
                }
                if (area?.slope_uncertainty_deg !== null && area?.slope_uncertainty_deg !== undefined) {
                  setSlopeUncDeg(String(area.slope_uncertainty_deg));
                }
              }}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
            >
              {studyAreas.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </label>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <label className="block">
              <span className="text-slate-700 font-medium">Tide Diff Δh (m)</span>
              <input
                type="number"
                step="0.01"
                value={deltaH}
                onChange={(e) => setDeltaH(e.target.value)}
                placeholder="e.g., 0.55"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Beach Slope β (deg)</span>
              <input
                type="number"
                step="0.1"
                value={slopeDeg}
                onChange={(e) => setSlopeDeg(e.target.value)}
                placeholder="e.g., 4.0"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Slope Unc σ_β (deg)</span>
              <input
                type="number"
                step="0.05"
                value={slopeUncDeg}
                onChange={(e) => setSlopeUncDeg(e.target.value)}
                placeholder="e.g., 0.5"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Registration U_reg (m)</span>
              <input
                type="number"
                step="0.1"
                value={uReg}
                onChange={(e) => setUReg(e.target.value)}
                placeholder="e.g., 4.5"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Extraction U_ext (m)</span>
              <input
                type="number"
                step="0.1"
                value={uExt}
                onChange={(e) => setUExt(e.target.value)}
                placeholder="e.g., 6.4"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Monte Carlo N</span>
              <input
                type="number"
                step="500"
                value={mcN}
                onChange={(e) => setMcN(e.target.value)}
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
          </div>

          <button
            type="button"
            onClick={handleRunUncertainty}
            disabled={running}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Propagating Uncertainty in R...' : 'Calculate Uncertainty Budget in R'}
          </button>
        </div>

        <div className="lg:col-span-7 space-y-6">
          <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">
              Combined Uncertainty Model &amp; Component Breakdown {demoMode ? '(DEMO)' : ''}
            </h2>

            {!activeData ? (
              <div className="py-12 text-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
                Enter field tide/slope/registration/extraction inputs and run R propagation, or enable DEMO mode to inspect the breakdown.
              </div>
            ) : (
              <>
                {activeData.status === 'incomplete' && (
                  <div className="p-3 bg-amber-50 border border-amber-300 rounded text-xs text-amber-950 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold">Incomplete Uncertainty Estimation</p>
                      <p className="mt-0.5">{activeData.warning}</p>
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                    <p className="text-slate-500">U_tide</p>
                    <p className="font-mono font-semibold text-slate-900 mt-1">
                      {activeData.components_m?.u_tide !== null && activeData.components_m?.u_tide !== undefined
                        ? `${activeData.components_m.u_tide} m`
                        : 'Missing'}
                    </p>
                  </div>
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                    <p className="text-slate-500">U_slope</p>
                    <p className="font-mono font-semibold text-slate-900 mt-1">
                      {activeData.components_m?.u_slope !== null && activeData.components_m?.u_slope !== undefined
                        ? `${activeData.components_m.u_slope} m`
                        : 'Missing'}
                    </p>
                  </div>
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                    <p className="text-slate-500">U_reg</p>
                    <p className="font-mono font-semibold text-slate-900 mt-1">
                      {activeData.components_m?.u_registration !== null && activeData.components_m?.u_registration !== undefined
                        ? `${activeData.components_m.u_registration} m`
                        : 'Missing'}
                    </p>
                  </div>
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                    <p className="text-slate-500">U_ext</p>
                    <p className="font-mono font-semibold text-slate-900 mt-1">
                      {activeData.components_m?.u_extraction !== null && activeData.components_m?.u_extraction !== undefined
                        ? `${activeData.components_m.u_extraction} m`
                        : 'Missing'}
                    </p>
                  </div>
                  <div className="p-3 bg-slate-900 text-white rounded">
                    <p className="text-slate-300">U_total (RSS)</p>
                    <p className="font-mono font-semibold mt-1">
                      {activeData.u_total_independent_m !== null && activeData.u_total_independent_m !== undefined
                        ? `${activeData.u_total_independent_m} m`
                        : 'Incomplete'}
                    </p>
                  </div>
                </div>

                {activeData.monte_carlo && (
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded text-xs flex flex-wrap gap-4">
                    <span>
                      Monte Carlo ({activeData.monte_carlo.iterations} draws) SD:{' '}
                      <strong className="font-mono">{activeData.monte_carlo.sd_m} m</strong>
                    </span>
                    <span>
                      95% CI:{' '}
                      <strong className="font-mono">
                        [{activeData.monte_carlo.ci95_lower_m}, {activeData.monte_carlo.ci95_upper_m}] m
                      </strong>
                    </span>
                  </div>
                )}

                <p className="text-xs text-slate-600">{activeData.independence_assumption}</p>

                {chartData.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    <div>
                      <h3 className="text-xs font-semibold text-slate-700 mb-2">Component Magnitude (m)</h3>
                      <ResponsiveContainer width="100%" height={210}>
                        <BarChart data={chartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="component" tick={{ fontSize: 11 }} />
                          <YAxis unit=" m" tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="meters" name="Uncertainty (m)">
                            {chartData.map((c, idx) => (
                              <Cell key={c.component} fill={COMP_COLORS[idx % COMP_COLORS.length]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <div>
                      <h3 className="text-xs font-semibold text-slate-700 mb-2">Variance Contribution (%)</h3>
                      <ResponsiveContainer width="100%" height={210}>
                        <PieChart>
                          <Pie
                            data={chartData.filter((c) => c.pct > 0)}
                            dataKey="pct"
                            nameKey="component"
                            cx="50%"
                            cy="50%"
                            outerRadius={70}
                            label={(entry) => `${entry.name}: ${entry.value}%`}
                          >
                            {chartData.map((c, idx) => (
                              <Cell key={c.component} fill={COMP_COLORS[idx % COMP_COLORS.length]} />
                            ))}
                          </Pie>
                          <Tooltip />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          {demoMode && demoData && (
            <div className="bg-white border border-slate-200 rounded p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Combined Uncertainty by Observation Year (DEMO)</h3>
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={demoData.yearlyPositions}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                  <YAxis unit=" m" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="uncertainty_m" name="U_total (m)" stroke="#d97706" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
