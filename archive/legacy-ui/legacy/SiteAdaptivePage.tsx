import { useEffect, useState } from 'react';
import { Play, CheckCircle2 } from 'lucide-react';
import { api } from '../api/client';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, StudyArea } from '../types/shoreshift';

interface SiteAdaptivePageProps {
  studyAreas: StudyArea[];
  analyses: AnalysisRecord[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

export function SiteAdaptivePage({
  studyAreas,
  analyses,
  selectedLocationId,
  demoMode,
  demoData,
  onNotify,
  onRefresh,
}: SiteAdaptivePageProps) {
  const defaultArea =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';

  const [studyAreaId, setStudyAreaId] = useState(defaultArea);
  const [tideRange, setTideRange] = useState('');
  const [cloudPct, setCloudPct] = useState('');
  const [running, setRunning] = useState(false);
  const [selectionResult, setSelectionResult] = useState<any>(null);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setStudyAreaId(selectedLocationId);
    }
  }, [selectedLocationId, studyAreas]);

  const selectedArea = studyAreas.find((s) => s.id === studyAreaId) || studyAreas[0] || null;
  const selectionValidations = analyses.filter(
    (a) =>
      a.module === 'reference-validation' &&
      a.status === 'completed' &&
      (!selectedArea || a.study_area_id === selectedArea.id) &&
      a.output?.result?.split_role !== 'final_test_holdout'
  );
  const savedSelections = analyses.filter((a) => a.module === 'site-adaptive-selection' && a.status === 'completed');

  const handleRunSelection = async () => {
    if (!selectedArea) return;
    if (selectionValidations.length === 0) {
      onNotify({
        type: 'warning',
        title: 'Selection Split Required',
        message:
          'No selection-split reference validations exist for this location. Run Reference Shoreline Validation (split_role = selection) first.',
      });
      return;
    }

    setRunning(true);
    try {
      const methodEvaluations = selectionValidations.map((v) => ({
        method:
          v.output?.result?.extraction_method ||
          v.input?.extracted_method ||
          v.title.replace(/^Validation vs /, ''),
        positional_rmse_m: v.output?.result?.metrics?.positional_rmse_m,
        mae_m: v.output?.result?.metrics?.mae_m,
        f1_score: v.output?.result?.metrics?.f1_score,
        ashman_d_separability: v.output?.result?.ashman_d_separability ?? undefined,
        split_role: v.output?.result?.split_role || 'selection',
      }));

      const res = await api.selectMethod({
        study_area_id: selectedArea.id,
        study_area_name: selectedArea.name,
        environment_type: selectedArea.environment_type,
        beach_slope_deg: selectedArea.beach_slope_deg,
        tide_range_m: tideRange !== '' ? Number(tideRange) : null,
        image_cloud_pct: cloudPct !== '' ? Number(cloudPct) : null,
        method_evaluations: methodEvaluations,
      });
      setSelectionResult(res.result);
      onNotify({
        type: 'success',
        title: 'Site-Adaptive Selection Complete',
        message: `Selected ${res.result.selected_method} for ${selectedArea.name}.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Selection Failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Site-Adaptive Extraction Method Selection {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Evaluates extraction methods per coastal regime using selection-split accuracy (RMSE, F1), spectral separability, beach slope, and tidal context. Final holdout validation data is strictly excluded from selection.
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label="Running Site-Adaptive Method Ranking in R"
        sublabel="Evaluating environment priors, selection-split RMSE/F1, and Ashman's D separability..."
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Run Site-Adaptive Selection in R</h2>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Target Study Location</span>
            <select
              value={selectedArea?.id || ''}
              onChange={(e) => setStudyAreaId(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
            >
              {studyAreas.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.environment_type})
                </option>
              ))}
            </select>
          </label>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <label className="block">
              <span className="text-slate-600 font-medium">Tide Range (m)</span>
              <input
                type="number"
                step="0.05"
                value={tideRange}
                onChange={(e) => setTideRange(e.target.value)}
                placeholder="Optional"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block">
              <span className="text-slate-600 font-medium">Mean Cloud (%)</span>
              <input
                type="number"
                step="0.5"
                value={cloudPct}
                onChange={(e) => setCloudPct(e.target.value)}
                placeholder="Optional"
                className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
          </div>

          <div className="p-3 bg-slate-50 border border-slate-200 rounded text-xs text-slate-700">
            Eligible selection-split validations for this site:{' '}
            <span className="font-mono font-semibold">{selectionValidations.length}</span>
          </div>

          <button
            type="button"
            onClick={handleRunSelection}
            disabled={running || !selectedArea}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Evaluating Methods in R...' : 'Select Optimal Method in R'}
          </button>
        </div>

        <div className="lg:col-span-7 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">
            Selection Decision &amp; Rationale {demoMode ? '(DEMO)' : ''}
          </h2>

          {selectionResult ? (
            <div className="space-y-3 text-xs">
              <div className="p-4 bg-teal-50 border border-teal-200 rounded">
                <p className="font-semibold text-teal-950 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-teal-700" />
                  Selected Method: {selectionResult.selected_method}
                </p>
                <p className="text-teal-900 mt-1 leading-relaxed">{selectionResult.explanation}</p>
              </div>
              <p className="text-slate-700">
                <span className="font-semibold">Data Sufficiency:</span> {selectionResult.data_sufficiency}
              </p>
              {Array.isArray(selectionResult.confidence_limitations) && selectionResult.confidence_limitations.length > 0 && (
                <div className="p-3 bg-amber-50 border border-amber-200 rounded text-amber-950">
                  <p className="font-semibold">Confidence Limitations:</p>
                  <ul className="list-disc pl-4 mt-1 space-y-0.5">
                    {selectionResult.confidence_limitations.map((lim: string, i: number) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : demoMode && demoData ? (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3">Location (DEMO)</th>
                    <th className="py-2 pr-3">Environment</th>
                    <th className="py-2 pr-3">Selected Method</th>
                    <th className="py-2 pr-3 text-right">RMSE (m)</th>
                    <th className="py-2 pr-3 text-right">Ashman&apos;s D</th>
                    <th className="py-2 text-right">F1</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {demoData.methodComparison
                    .filter((m) => m.selected)
                    .map((row, idx) => (
                      <tr key={idx}>
                        <td className="py-2.5 pr-3 font-medium text-slate-900">{row.studyArea}</td>
                        <td className="py-2.5 pr-3 text-slate-600">{row.environment}</td>
                        <td className="py-2.5 pr-3 font-mono font-semibold text-teal-700">{row.method}</td>
                        <td className="py-2.5 pr-3 text-right font-mono">{row.rmse_m.toFixed(2)}</td>
                        <td className="py-2.5 pr-3 text-right font-mono">{row.ashman_d.toFixed(2)}</td>
                        <td className="py-2.5 text-right font-mono">{row.f1.toFixed(2)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
              <p className="text-xs text-slate-500 mt-3">
                DEMO rationale: MNDWI + Otsu reduces asphalt/seawall confusion along engineered Marina Beach and turbid Adyar mouth, while 10m NDWI + Otsu preserves sharp swash boundaries along sandy Mahabalipuram.
              </p>
            </div>
          ) : savedSelections.length > 0 ? (
            <div className="space-y-3">
              {savedSelections.slice(0, 3).map((s) => (
                <div key={s.id} className="p-3 border border-slate-200 rounded text-xs">
                  <p className="font-semibold text-slate-900">{s.title}</p>
                  <p className="text-slate-600 mt-1">{s.output?.result?.explanation}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="py-10 text-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
              No site-adaptive selection executed yet. Upload reference shorelines with selection split and run R selection.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
