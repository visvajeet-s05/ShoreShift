import { useEffect, useState, type FormEvent } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { UploadCloud, Play } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap } from '../components/LeafletMap';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, ReferenceShoreline, StudyArea } from '../types/shoreshift';

interface MethodComparisonPageProps {
  studyAreas: StudyArea[];
  referenceShorelines: ReferenceShoreline[];
  analyses: AnalysisRecord[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

export function MethodComparisonPage({
  studyAreas,
  referenceShorelines,
  analyses,
  selectedLocationId,
  demoMode,
  demoData,
  onNotify,
  onRefresh,
}: MethodComparisonPageProps) {
  const defaultArea =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';

  const [studyAreaId, setStudyAreaId] = useState(defaultArea);
  const [refName, setRefName] = useState('');
  const [refDate, setRefDate] = useState('');
  const [refUnc, setRefUnc] = useState('2.5');
  const [splitRole, setSplitRole] = useState<'selection' | 'validation'>('validation');
  const [refFile, setRefFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const [extAnalysisId, setExtAnalysisId] = useState('');
  const [selectedRefId, setSelectedRefId] = useState(referenceShorelines[0]?.id || '');
  const [runningVal, setRunningVal] = useState(false);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setStudyAreaId(selectedLocationId);
    }
  }, [selectedLocationId, studyAreas]);

  const completedExtractions = analyses.filter(
    (a) =>
      a.module === 'shoreline-extraction' &&
      a.status === 'completed' &&
      (selectedLocationId === 'all' || a.study_area_id === selectedLocationId)
  );
  const completedValidations = analyses.filter(
    (a) =>
      a.module === 'reference-validation' &&
      a.status === 'completed' &&
      (selectedLocationId === 'all' || a.study_area_id === selectedLocationId)
  );
  const filteredRefs =
    selectedLocationId === 'all'
      ? referenceShorelines
      : referenceShorelines.filter((r) => r.study_area_id === selectedLocationId);

  const handleUploadRef = async (e: FormEvent) => {
    e.preventDefault();
    if (!refFile) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', refFile);
      fd.append('study_area_id', studyAreaId || studyAreas[0]?.id || '');
      fd.append('name', refName || refFile.name);
      fd.append('reference_date', refDate);
      if (refUnc) fd.append('positional_uncertainty_m', refUnc);
      fd.append('split_role', splitRole);
      await api.uploadReferenceShoreline(fd);
      onNotify({
        type: 'success',
        title: 'Reference Shoreline Registered',
        message: `Uploaded "${refName || refFile.name}" (${splitRole} split).`,
      });
      setRefFile(null);
      setRefName('');
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Reference Upload Failed', message: err.message });
    } finally {
      setUploading(false);
    }
  };

  const handleRunValidation = async () => {
    const eId = extAnalysisId || completedExtractions[0]?.id;
    const rId = selectedRefId || filteredRefs[0]?.id;
    if (!eId || !rId) {
      onNotify({
        type: 'warning',
        title: 'Missing Validation Inputs',
        message: 'Select both a completed shoreline extraction and an uploaded reference shoreline.',
      });
      return;
    }
    setRunningVal(true);
    try {
      await api.validateShoreline({ extracted_analysis_id: eId, reference_id: rId });
      onNotify({
        type: 'success',
        title: 'Spatial Validation Completed',
        message: 'Positional RMSE, MAE, Precision, Recall, and F1 computed in R.',
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Validation Failed', message: err.message });
    } finally {
      setRunningVal(false);
    }
  };

  const chartRows = demoMode && demoData
    ? demoData.methodComparison.map((r) => ({
        label: `${r.studyArea.split(',')[0]} · ${r.method}`,
        rmse_m: r.rmse_m,
        mae_m: r.mae_m,
        f1_pct: Math.round(r.f1 * 100),
      }))
    : completedValidations.map((v) => ({
        label: v.title,
        rmse_m: v.output?.result?.metrics?.positional_rmse_m ?? 0,
        mae_m: v.output?.result?.metrics?.mae_m ?? 0,
        f1_pct: Math.round((v.output?.result?.metrics?.f1_score ?? 0) * 100),
      }));

  const refGeoLayers = filteredRefs
    .filter((r) => r.geojson_text)
    .map((r) => {
      try {
        return { id: r.id, data: JSON.parse(r.geojson_text!), color: '#f59e0b', weight: 3 };
      } catch {
        return null;
      }
    })
    .filter(Boolean) as any[];

  const focusArea = studyAreas.find((s) => s.id === studyAreaId) || studyAreas[0];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Reference Shoreline Validation &amp; Method Comparison {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Upload digitized or field-surveyed reference shorelines, explicitly isolate <span className="font-mono">selection</span> vs. <span className="font-mono">validation</span> splits to prevent data leakage, and evaluate Positional RMSE, MAE, Median Distance, Precision, Recall, F1, and IoU in R.
        </p>
      </div>

      <ProcessingProgress
        active={runningVal || uploading}
        label={uploading ? 'Uploading Reference Shoreline' : 'Computing Nearest-Distance & Buffer Accuracy in R'}
        sublabel={uploading ? 'Parsing vector geometry and registering split role...' : 'Running sf::st_distance and 15m tolerance buffer intersection...'}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleUploadRef} className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Upload Reference Shoreline</h2>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Study Area</span>
            <select
              value={studyAreaId}
              onChange={(e) => setStudyAreaId(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
            >
              {studyAreas.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </label>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Reference Label</span>
            <input
              type="text"
              value={refName}
              onChange={(e) => setRefName(e.target.value)}
              placeholder="e.g., Marina DGPS / High-res Orthophoto"
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs"
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-xs">
              <span className="text-slate-700 font-medium">Reference Date</span>
              <input
                required
                type="date"
                value={refDate}
                onChange={(e) => setRefDate(e.target.value)}
                className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
            <label className="block text-xs">
              <span className="text-slate-700 font-medium">Ref Uncertainty (m)</span>
              <input
                type="number"
                step="0.1"
                value={refUnc}
                onChange={(e) => setRefUnc(e.target.value)}
                className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
              />
            </label>
          </div>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Independent Evaluation Split Role</span>
            <select
              value={splitRole}
              onChange={(e) => setSplitRole(e.target.value as 'selection' | 'validation')}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
            >
              <option value="validation">Final Independent Validation Holdout</option>
              <option value="selection">Method-Selection Calibration Split</option>
            </select>
          </label>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">GeoJSON or Shapefile ZIP</span>
            <input
              required
              type="file"
              accept=".geojson,.json,.zip"
              onChange={(e) => setRefFile(e.target.files?.[0] || null)}
              className="mt-1 block w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded file:border file:border-slate-300 file:bg-slate-50"
            />
          </label>
          <button
            type="submit"
            disabled={uploading}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 bg-slate-900 text-white text-xs font-semibold rounded hover:bg-slate-800 disabled:opacity-50"
          >
            <UploadCloud className="w-3.5 h-3.5" />
            {uploading ? 'Uploading...' : 'Register Reference Shoreline'}
          </button>
        </form>

        <div className="lg:col-span-7 space-y-6">
          <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Run R Reference Shoreline Validation</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Extracted Shoreline Result</span>
                <select
                  value={extAnalysisId}
                  onChange={(e) => setExtAnalysisId(e.target.value)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
                >
                  <option value="">Select completed extraction...</option>
                  {completedExtractions.map((a) => (
                    <option key={a.id} value={a.id}>{a.title}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Reference Shoreline</span>
                <select
                  value={selectedRefId}
                  onChange={(e) => setSelectedRefId(e.target.value)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
                >
                  <option value="">Select reference boundary...</option>
                  {filteredRefs.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} ({r.reference_date} · {r.split_role})
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <button
              type="button"
              onClick={handleRunValidation}
              disabled={runningVal}
              className="inline-flex items-center gap-2 px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" />
              {runningVal ? 'Computing Validation Metrics in R...' : 'Run Spatial Validation in R'}
            </button>

            <div className="pt-2">
              <h3 className="text-xs font-semibold text-slate-700 mb-2">
                Method Performance Comparison {demoMode ? '(DEMO)' : ''}
              </h3>
              {chartRows.length === 0 ? (
                <div className="h-52 flex items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500 p-4 text-center">
                  No validation reports generated yet. Run spatial validation in R or toggle DEMO mode to inspect the comparison chart.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart data={chartRows} margin={{ top: 10, right: 16, left: 0, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="rmse_m" name="Positional RMSE (m)" fill="#dc2626" />
                    <Bar dataKey="mae_m" name="MAE (m)" fill="#0284c7" />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">Reference Shoreline Spatial Preview</h3>
            <LeafletMap
              center={focusArea ? [focusArea.latitude, focusArea.longitude] : [13.05, 80.28]}
              zoom={13}
              heightClass="h-56"
              basemap="satellite"
              geoJsonLayers={refGeoLayers}
              emptyOverlayTitle={refGeoLayers.length === 0 ? 'No Reference GeoJSON Uploaded' : undefined}
              emptyOverlayText={refGeoLayers.length === 0 ? 'Upload a GeoJSON reference shoreline to preview it against coastal satellite imagery.' : undefined}
            />
          </div>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">
          Validation Accuracy Metrics {demoMode ? '(DEMO)' : ''}
        </h2>
        {demoMode && demoData ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Study Area</th>
                  <th className="py-2 pr-3">Method</th>
                  <th className="py-2 pr-3 text-right">RMSE (m)</th>
                  <th className="py-2 pr-3 text-right">MAE (m)</th>
                  <th className="py-2 pr-3 text-right">Median (m)</th>
                  <th className="py-2 pr-3 text-right">Precision</th>
                  <th className="py-2 pr-3 text-right">Recall</th>
                  <th className="py-2 pr-3 text-right">F1</th>
                  <th className="py-2 text-right">IoU</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {demoData.methodComparison.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-900">{row.studyArea}</td>
                    <td className="py-2 pr-3 font-mono text-slate-700">{row.method}</td>
                    <td className="py-2 pr-3 text-right font-mono">{row.rmse_m.toFixed(2)}</td>
                    <td className="py-2 pr-3 text-right font-mono">{row.mae_m.toFixed(2)}</td>
                    <td className="py-2 pr-3 text-right font-mono">{row.median_m.toFixed(2)}</td>
                    <td className="py-2 pr-3 text-right font-mono">{row.precision.toFixed(2)}</td>
                    <td className="py-2 pr-3 text-right font-mono">{row.recall.toFixed(2)}</td>
                    <td className="py-2 pr-3 text-right font-mono font-semibold text-teal-700">{row.f1.toFixed(2)}</td>
                    <td className="py-2 text-right font-mono">{row.iou.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : completedValidations.length === 0 ? (
          <p className="text-xs text-slate-500">No completed reference validations stored yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Validation Run</th>
                  <th className="py-2 pr-3">Split Role</th>
                  <th className="py-2 pr-3 text-right">RMSE (m)</th>
                  <th className="py-2 pr-3 text-right">MAE (m)</th>
                  <th className="py-2 pr-3 text-right">Median (m)</th>
                  <th className="py-2 pr-3 text-right">Precision</th>
                  <th className="py-2 pr-3 text-right">Recall</th>
                  <th className="py-2 text-right">F1</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {completedValidations.map((v) => {
                  const m = v.output?.result?.metrics || {};
                  return (
                    <tr key={v.id}>
                      <td className="py-2 pr-3 font-medium text-slate-900">{v.title}</td>
                      <td className="py-2 pr-3 font-mono text-slate-600">{v.output?.result?.split_role}</td>
                      <td className="py-2 pr-3 text-right font-mono">{m.positional_rmse_m}</td>
                      <td className="py-2 pr-3 text-right font-mono">{m.mae_m}</td>
                      <td className="py-2 pr-3 text-right font-mono">{m.median_abs_distance_m}</td>
                      <td className="py-2 pr-3 text-right font-mono">{m.precision}</td>
                      <td className="py-2 pr-3 text-right font-mono">{m.recall}</td>
                      <td className="py-2 text-right font-mono font-semibold text-teal-700">{m.f1_score}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
