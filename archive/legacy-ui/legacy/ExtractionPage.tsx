import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Download, Play, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap } from '../components/LeafletMap';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, NavSectionId, RHealthResult, SatelliteImage, StudyArea } from '../types/shoreshift';

interface ExtractionPageProps {
  images: SatelliteImage[];
  studyAreas: StudyArea[];
  analyses: AnalysisRecord[];
  rEngine: RHealthResult | null;
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onNavigate: (tab: NavSectionId) => void;
  onRefresh: () => void;
}

const METHODS = ['NDWI', 'MNDWI', 'Otsu (NDWI)', 'Otsu (MNDWI)', 'U-Net', 'DeepLabV3+', 'CoastSat'];

export function ExtractionPage({
  images,
  studyAreas,
  analyses,
  rEngine,
  selectedLocationId,
  onNotify,
  onNavigate,
  onRefresh,
}: ExtractionPageProps) {
  const filteredImages =
    selectedLocationId === 'all'
      ? images
      : images.filter((i) => i.study_area_id === selectedLocationId);

  const [imageId, setImageId] = useState(filteredImages[0]?.id || '');
  const [method, setMethod] = useState('MNDWI');
  const [manualThreshold, setManualThreshold] = useState('');
  const [weightsPath, setWeightsPath] = useState('');
  const [running, setRunning] = useState(false);
  const [runningTask, setRunningTask] = useState('');
  const [activeResult, setActiveResult] = useState<any>(null);
  const [indexStats, setIndexStats] = useState<any>(null);
  const [otsuStats, setOtsuStats] = useState<any>(null);
  const [selectedIndexAnalysisId, setSelectedIndexAnalysisId] = useState('');

  const selectedImg = filteredImages.find((i) => i.id === imageId) || filteredImages[0] || null;
  const selectedArea =
    studyAreas.find((s) => s.id === (selectedImg?.study_area_id || selectedLocationId)) ||
    studyAreas[0] ||
    null;

  const extractionHistory = analyses.filter(
    (a) =>
      a.module === 'shoreline-extraction' &&
      (selectedLocationId === 'all' || a.study_area_id === selectedLocationId)
  );

  const indexRuns = analyses.filter(
    (a) =>
      (a.module === 'ndwi' || a.module === 'mndwi') &&
      a.status === 'completed' &&
      (selectedLocationId === 'all' || a.study_area_id === selectedLocationId)
  );

  const activeIndexRunId = selectedIndexAnalysisId || indexRuns[0]?.id || '';

  const handleComputeIndex = async (kind: 'ndwi' | 'mndwi') => {
    if (!selectedImg) return;
    setRunning(true);
    setRunningTask(kind === 'ndwi' ? 'NDWI Calculation' : 'MNDWI Calculation');
    try {
      const res = kind === 'ndwi' ? await api.computeNdwi(selectedImg.id) : await api.computeMndwi(selectedImg.id);
      setIndexStats({ kind: kind.toUpperCase(), ...res.result, local_analysis_id: res.local_analysis_id });
      if (res.local_analysis_id) setSelectedIndexAnalysisId(res.local_analysis_id);
      if (res.result?.suggested_otsu) {
        setOtsuStats(res.result.suggested_otsu);
      }
      onNotify({
        type: 'success',
        title: `${kind.toUpperCase()} Computed in R`,
        message: `Range [${res.result?.min}, ${res.result?.max}] · Suggested Otsu threshold: ${res.result?.suggested_otsu?.threshold ?? 'N/A'}.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: `${kind.toUpperCase()} Calculation Failed`, message: err.message });
    } finally {
      setRunning(false);
      setRunningTask('');
    }
  };

  const handleComputeOtsu = async () => {
    if (!activeIndexRunId) {
      onNotify({
        type: 'warning',
        title: 'Water Index Raster Required',
        message: 'Run NDWI or MNDWI in R first so Otsu thresholding has a computed index raster to analyze.',
      });
      return;
    }
    setRunning(true);
    setRunningTask('Otsu Histogram Thresholding');
    try {
      const res = await api.computeOtsu({ index_analysis_id: activeIndexRunId, n_bins: 256 });
      setOtsuStats(res.result);
      if (res.result?.threshold !== undefined) {
        setManualThreshold(String(res.result.threshold));
      }
      onNotify({
        type: 'success',
        title: 'Otsu Threshold Computed in R',
        message: `Optimal threshold ${res.result?.threshold} (Ashman's D = ${res.result?.ashman_d_separability ?? 'N/A'}).`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Otsu Thresholding Failed', message: err.message });
    } finally {
      setRunning(false);
      setRunningTask('');
    }
  };

  const handleExtract = async () => {
    if (!selectedImg) return;
    setRunning(true);
    setRunningTask(`${method} Shoreline Extraction`);
    try {
      const res = await api.extractShoreline({
        image_id: selectedImg.id,
        method,
        manual_threshold: manualThreshold !== '' ? Number(manualThreshold) : null,
        weights_path: weightsPath || undefined,
      });
      setActiveResult({ ...res.result, local_analysis_id: res.local_analysis_id });
      if (res.result?.otsu_diagnostics) {
        setOtsuStats(res.result.otsu_diagnostics);
      }
      onNotify({
        type: 'success',
        title: `${method} Extraction Complete`,
        message: `Extracted ${res.result?.feature_count ?? 0} shoreline feature(s) in ${res.result?.processing_time_sec ?? '?'}s.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: `${method} Extraction Failed`, message: err.message });
    } finally {
      setRunning(false);
      setRunningTask('');
    }
  };

  const histDiag = activeResult?.otsu_diagnostics || otsuStats;
  const histData =
    histDiag?.histogram?.mids?.map((m: number, idx: number) => ({
      bin: m,
      count: histDiag.histogram.counts[idx],
    })) || [];

  const externalStatus = rEngine?.externalPipelines;

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">Shoreline Extraction Engine</h1>
        <p className="text-sm text-slate-600 mt-1">
          Computes NDWI, MNDWI, and histogram-based Otsu thresholds in R (<span className="font-mono">terra</span> / <span className="font-mono">sf</span>) to extract binary water/land masks and vector shoreline contours. Deep learning (U-Net, DeepLabV3+) and CoastSat adapters execute only when real weights/pipelines are supplied.
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label={`Executing ${runningTask || method} in R`}
        sublabel="Evaluating raster water index, Otsu bimodal separability, binary masks, and vector contours..."
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          {
            name: 'U-Net Segmentation',
            info: externalStatus?.unet,
            fallback: 'Modular interface ready. Supply trained weights file (.pt/.onnx) to enable inference.',
          },
          {
            name: 'DeepLabV3+ Segmentation',
            info: externalStatus?.deeplabv3plus,
            fallback: 'Modular interface ready. Supply trained weights file to enable inference.',
          },
          {
            name: 'CoastSat Baseline',
            info: externalStatus?.coastsat,
            fallback: 'Baseline adapter reports status honestly; never claims execution unless CoastSat pipeline runs.',
          },
        ].map((ext) => (
          <div key={ext.name} className="bg-white border border-slate-200 rounded p-4 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">{ext.name}</span>
              <span className={`font-mono ${ext.info?.available ? 'text-teal-700' : 'text-amber-700'}`}>
                {ext.info?.available ? 'Available' : 'Unavailable'}
              </span>
            </div>
            <p className="text-slate-600 mt-1.5 leading-relaxed">{ext.info?.reason || ext.fallback}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Spectral Index, Otsu &amp; Extraction Controls</h2>

          {filteredImages.length === 0 ? (
            <div className="py-4 space-y-3">
              <p className="text-xs text-slate-500">
                No satellite GeoTIFF scenes uploaded for {selectedArea?.name || 'the selected site'} yet.
              </p>
              <button
                type="button"
                onClick={() => onNavigate('satellite-data')}
                className="px-3.5 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800"
              >
                Upload Satellite Imagery
              </button>
            </div>
          ) : (
            <>
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Satellite Scene</span>
                <select
                  value={selectedImg?.id || ''}
                  onChange={(e) => setImageId(e.target.value)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
                >
                  {filteredImages.map((img) => (
                    <option key={img.id} value={img.id}>
                      {img.image_name} ({img.satellite_source} · {img.acquisition_date})
                    </option>
                  ))}
                </select>
              </label>

              <div className="p-3 bg-slate-50 border border-slate-200 rounded space-y-2.5">
                <p className="text-[11px] font-semibold text-slate-700 uppercase tracking-wide">
                  Step 1 · Water Index &amp; Otsu Diagnostics
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => handleComputeIndex('ndwi')}
                    disabled={running || !selectedImg}
                    className="px-3 py-2 border border-slate-300 bg-white text-slate-800 text-xs font-semibold rounded hover:bg-slate-100 disabled:opacity-50"
                  >
                    Compute NDWI
                  </button>
                  <button
                    type="button"
                    onClick={() => handleComputeIndex('mndwi')}
                    disabled={running || !selectedImg}
                    className="px-3 py-2 border border-slate-300 bg-white text-slate-800 text-xs font-semibold rounded hover:bg-slate-100 disabled:opacity-50"
                  >
                    Compute MNDWI
                  </button>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <select
                    aria-label="Computed Water Index Raster"
                    value={activeIndexRunId}
                    onChange={(e) => setSelectedIndexAnalysisId(e.target.value)}
                    className="flex-1 min-w-0 px-2.5 py-1.5 border border-slate-300 rounded bg-white text-[11px]"
                  >
                    {indexRuns.length === 0 ? (
                      <option value="">No computed NDWI/MNDWI raster yet</option>
                    ) : (
                      indexRuns.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.title} ({r.created_at.slice(0, 10)})
                        </option>
                      ))
                    )}
                  </select>
                  <button
                    type="button"
                    onClick={handleComputeOtsu}
                    disabled={running || !activeIndexRunId}
                    className="px-3 py-1.5 bg-slate-800 text-white text-[11px] font-semibold rounded hover:bg-slate-900 disabled:opacity-50 shrink-0"
                  >
                    Run Otsu
                  </button>
                </div>
              </div>

              <div className="space-y-3 pt-1">
                <p className="text-[11px] font-semibold text-slate-700 uppercase tracking-wide">
                  Step 2 · Vector Shoreline Extraction
                </p>
                <label className="block text-xs">
                  <span className="text-slate-700 font-medium">Extraction Method</span>
                  <select
                    value={method}
                    onChange={(e) => setMethod(e.target.value)}
                    className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
                  >
                    {METHODS.map((m) => (
                      <option key={m} value={m}>{m}</option>
                    ))}
                  </select>
                </label>

                <label className="block text-xs">
                  <span className="text-slate-700 font-medium">Manual Threshold Override (Optional for Otsu comparison)</span>
                  <input
                    type="number"
                    step="0.01"
                    value={manualThreshold}
                    onChange={(e) => setManualThreshold(e.target.value)}
                    placeholder="Leave blank to use automatic Otsu or 0.0"
                    className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
                  />
                </label>

                {(method === 'U-Net' || method === 'DeepLabV3+') && (
                  <label className="block text-xs">
                    <span className="text-slate-700 font-medium">Model Weights Path (on R Server)</span>
                    <input
                      type="text"
                      value={weightsPath}
                      onChange={(e) => setWeightsPath(e.target.value)}
                      placeholder="/models/unet_tamilnadu.onnx"
                      className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
                    />
                  </label>
                )}

                <button
                  type="button"
                  onClick={handleExtract}
                  disabled={running || !selectedImg}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" />
                  {running ? 'Running R Engine...' : `Run ${method} Extraction in R`}
                </button>
              </div>
            </>
          )}

          <div className="pt-3 border-t border-slate-100 text-xs text-slate-600 flex items-start gap-2">
            <ShieldAlert className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
            <span>
              Waterline Note: Spectral indices detect the instantaneous land-water boundary at image acquisition time, not a permanent morphological berm or dune line without tidal datum correction.
            </span>
          </div>
        </div>

        <div className="lg:col-span-7 space-y-6">
          {(indexStats || otsuStats) && (
            <div className="bg-white border border-slate-200 rounded p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900">
                Water Index &amp; Otsu Diagnostics {indexStats?.kind ? `(${indexStats.kind})` : ''}
              </h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                {indexStats && (
                  <>
                    <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                      <p className="text-slate-500">Index Min / Max</p>
                      <p className="font-mono font-semibold text-slate-900 mt-1">
                        {indexStats.min} / {indexStats.max}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                      <p className="text-slate-500">Mean ± SD</p>
                      <p className="font-mono font-semibold text-slate-900 mt-1">
                        {indexStats.mean} ± {indexStats.sd}
                      </p>
                    </div>
                  </>
                )}
                {otsuStats && (
                  <>
                    <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                      <p className="text-slate-500">Otsu Threshold</p>
                      <p className="font-mono font-semibold text-slate-900 mt-1">{otsuStats.threshold}</p>
                    </div>
                    <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                      <p className="text-slate-500">Water / Land Share</p>
                      <p className="font-mono font-semibold text-slate-900 mt-1">
                        {otsuStats.water_fraction_pct !== undefined
                          ? `${otsuStats.water_fraction_pct}% water`
                          : `D = ${otsuStats.ashman_d_separability ?? 'N/A'}`}
                      </p>
                    </div>
                  </>
                )}
              </div>
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-slate-900">Shoreline Overlay &amp; Mask Statistics</h2>
              {activeResult?.local_analysis_id && (
                <a
                  href={`/api/results/${encodeURIComponent(activeResult.local_analysis_id)}/download?format=geojson`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-900 text-white text-xs font-medium rounded hover:bg-slate-800"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download GeoJSON
                </a>
              )}
            </div>

            <LeafletMap
              center={selectedArea ? [selectedArea.latitude, selectedArea.longitude] : [13.05, 80.28]}
              zoom={13}
              heightClass="h-72"
              basemap="satellite"
              geoJsonLayers={
                activeResult?.shoreline_geojson_object
                  ? [{ id: 'extracted', data: activeResult.shoreline_geojson_object, color: '#06b6d4', weight: 3 }]
                  : []
              }
              emptyOverlayTitle={!activeResult ? 'No Extracted Shoreline Overlay Yet' : undefined}
              emptyOverlayText={!activeResult ? 'Run NDWI, MNDWI, or Otsu extraction in R to overlay the vector shoreline here.' : undefined}
            />

            {activeResult ? (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-2">
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <p className="text-slate-500">Threshold Used</p>
                  <p className="font-mono font-semibold text-slate-900 mt-1">{activeResult.threshold_used}</p>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <p className="text-slate-500">Ashman&apos;s D</p>
                  <p className="font-mono font-semibold text-slate-900 mt-1">
                    {activeResult.otsu_diagnostics?.ashman_d_separability ?? 'N/A'}
                  </p>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <p className="text-slate-500">Shoreline Length</p>
                  <p className="font-mono font-semibold text-slate-900 mt-1">{activeResult.total_length_m} m</p>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <p className="text-slate-500">R Runtime</p>
                  <p className="font-mono font-semibold text-slate-900 mt-1">{activeResult.processing_time_sec} s</p>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                Execute an extraction run to inspect water/land mask pixel counts, Otsu threshold histogram, and vector shoreline GeoJSON overlay.
              </p>
            )}
          </div>

          {histData.length > 0 && (
            <div className="bg-white border border-slate-200 rounded p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">
                Water Index Histogram &amp; Otsu Threshold ({histDiag?.threshold})
              </h3>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={histData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="bin" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <ReferenceLine x={histDiag?.threshold} stroke="#dc2626" strokeWidth={2} />
                  <Bar dataKey="count" fill="#0284c7" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {extractionHistory.length > 0 && (
            <div className="bg-white border border-slate-200 rounded p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Saved Shoreline Extractions ({extractionHistory.length})</h3>
              <div className="divide-y divide-slate-100 border border-slate-200 rounded text-xs">
                {extractionHistory.slice(0, 6).map((rec) => (
                  <div key={rec.id} className="px-3 py-2 flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-800 truncate">{rec.title}</span>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className={`font-mono ${rec.status === 'completed' ? 'text-teal-700' : 'text-rose-700'}`}>
                        {rec.status}
                      </span>
                      {rec.status === 'completed' && (
                        <a
                          href={`/api/results/${encodeURIComponent(rec.id)}/download?format=geojson`}
                          className="text-sky-700 hover:underline font-medium"
                        >
                          GeoJSON
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
