import { useState } from 'react';
import { CheckCircle2, Play } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap } from '../components/LeafletMap';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { NavSectionId, SatelliteImage, StudyArea } from '../types/shoreshift';

interface PreprocessingPageProps {
  images: SatelliteImage[];
  studyAreas: StudyArea[];
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onNavigate: (tab: NavSectionId) => void;
  onRefresh: () => void;
}

export function PreprocessingPage({
  images,
  studyAreas,
  selectedLocationId,
  onNotify,
  onNavigate,
  onRefresh,
}: PreprocessingPageProps) {
  const filteredImages =
    selectedLocationId === 'all'
      ? images
      : images.filter((i) => i.study_area_id === selectedLocationId);

  const [selectedImageId, setSelectedImageId] = useState(filteredImages[0]?.id || '');
  const [refImageId, setRefImageId] = useState('');
  const [cloudThreshold, setCloudThreshold] = useState('20');
  const [running, setRunning] = useState(false);
  const [lastResult, setLastResult] = useState<any>(null);

  const activeImage =
    filteredImages.find((i) => i.id === selectedImageId) || filteredImages[0] || null;
  const activeArea =
    studyAreas.find((s) => s.id === (activeImage?.study_area_id || selectedLocationId)) ||
    studyAreas[0] ||
    null;
  const parsedPreproc =
    lastResult ||
    (activeImage?.preprocessing_result_json
      ? JSON.parse(activeImage.preprocessing_result_json)
      : null);

  const handleRunValidation = async () => {
    if (!activeImage) return;
    setRunning(true);
    try {
      const res = await api.validateImage({
        image_id: activeImage.id,
        reference_image_id: refImageId || undefined,
        cloud_threshold_pct: Number(cloudThreshold) || 20,
      });
      setLastResult(res.result);
      onNotify({
        type: 'success',
        title: 'Preprocessing Complete',
        message: `Validated ${activeImage.image_name} via R terra/sf pipeline.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Preprocessing Failed', message: err.message });
    } finally {
      setRunning(false);
    }
  };

  const handleConfirmCoreg = async (img: SatelliteImage) => {
    try {
      await api.confirmCoregistration(img.id, !img.coregistration_confirmed);
      onNotify({
        type: 'success',
        title: 'Co-registration Updated',
        message: !img.coregistration_confirmed
          ? `Confirmed alignment for ${img.image_name}.`
          : `Revoked alignment confirmation for ${img.image_name}.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Update Failed', message: err.message });
    }
  };

  const aoiLayer = activeArea?.boundary_geojson
    ? [{ id: activeArea.id, data: JSON.parse(activeArea.boundary_geojson), color: '#0d9488', fillOpacity: 0.15 }]
    : [];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">Image Preprocessing &amp; Quality Diagnostics</h1>
        <p className="text-sm text-slate-600 mt-1">
          Executes raster validation, Landsat Collection 2 QA_PIXEL / Sentinel-2 SCL cloud masking, No-data audit, AOI cropping, CRS checks, and cross-correlation co-registration diagnostics in R (<span className="font-mono">terra</span> / <span className="font-mono">sf</span>).
        </p>
      </div>

      <ProcessingProgress
        active={running}
        label="Running R Raster Validation & Cloud Masking"
        sublabel="Checking CRS, spectral layers, QA_PIXEL/SCL masks, AOI crop, and co-registration offset..."
      />

      {filteredImages.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded p-6 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">No Satellite Imagery Available for Preprocessing</h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              Upload a GeoTIFF scene for {activeArea?.name || 'your study area'} first so R can validate CRS, mask clouds, and compute co-registration diagnostics.
            </p>
            <button
              type="button"
              onClick={() => onNavigate('satellite-data')}
              className="px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800"
            >
              Go to Satellite Data Upload
            </button>
          </div>
          <div className="lg:col-span-7">
            <LeafletMap
              center={activeArea ? [activeArea.latitude, activeArea.longitude] : [13.05, 80.28]}
              zoom={12}
              heightClass="h-72"
              basemap="satellite"
              geoJsonLayers={aoiLayer}
              emptyOverlayTitle="AOI Boundary Preview (No Raster Uploaded)"
              emptyOverlayText="Upload a GeoTIFF scene to inspect cloud masks and cropped raster extents."
            />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Preprocessing Pipeline Controls</h2>

            <label className="block text-xs">
              <span className="text-slate-700 font-medium">Target Satellite Image</span>
              <select
                value={activeImage?.id || ''}
                onChange={(e) => {
                  setSelectedImageId(e.target.value);
                  setLastResult(null);
                }}
                className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
              >
                {filteredImages.map((img) => (
                  <option key={img.id} value={img.id}>
                    {img.image_name} ({img.satellite_source} · {img.acquisition_date})
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-xs">
              <span className="text-slate-700 font-medium">Co-registration Reference Scene (Optional)</span>
              <select
                value={refImageId}
                onChange={(e) => setRefImageId(e.target.value)}
                className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
              >
                <option value="">None (Skip cross-correlation offset check)</option>
                {filteredImages
                  .filter((i) => i.id !== activeImage?.id)
                  .map((img) => (
                    <option key={img.id} value={img.id}>
                      {img.image_name} ({img.acquisition_date})
                    </option>
                  ))}
              </select>
            </label>

            <label className="block text-xs">
              <span className="text-slate-700 font-medium">Cloud Cover Acceptance Threshold (%)</span>
              <input
                type="number"
                min={0}
                max={100}
                value={cloudThreshold}
                onChange={(e) => setCloudThreshold(e.target.value)}
                className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
              />
            </label>

            <button
              type="button"
              onClick={handleRunValidation}
              disabled={running || !activeImage}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" />
              {running ? 'Running R Raster Validation...' : 'Run R Preprocessing & Validation'}
            </button>

            {activeImage && (
              <div className="pt-3 border-t border-slate-100 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Preprocessing Status</span>
                  <span className="font-mono font-medium text-slate-900">{activeImage.preprocessing_status}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Assigned Season</span>
                  <span className="font-mono text-slate-800">{activeImage.season || 'Unknown'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Tide Level Observation</span>
                  <span className="font-mono text-slate-800">
                    {activeImage.tide_level_m !== null ? `${activeImage.tide_level_m} m` : 'Not recorded'}
                  </span>
                </div>
                <div className="flex items-center justify-between pt-2">
                  <span className="text-slate-600">Co-registration Alignment</span>
                  <button
                    type="button"
                    onClick={() => handleConfirmCoreg(activeImage)}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium border ${
                      activeImage.coregistration_confirmed
                        ? 'bg-teal-50 border-teal-300 text-teal-800'
                        : 'bg-amber-50 border-amber-300 text-amber-900'
                    }`}
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {activeImage.coregistration_confirmed ? 'Confirmed Acceptable' : 'Confirm Alignment'}
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-7 space-y-6">
            <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
              <h2 className="text-sm font-semibold text-slate-900">Original vs. Preprocessed &amp; Mask Diagnostics</h2>
              {activeImage && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="border border-slate-200 rounded p-4 space-y-2 bg-slate-50">
                    <h3 className="font-semibold text-slate-900">Original Scene Metadata</h3>
                    <p className="text-slate-600">File: <span className="font-mono text-slate-900">{activeImage.image_name}</span></p>
                    <p className="text-slate-600">Sensor: <span className="font-mono text-slate-900">{activeImage.satellite_source}</span></p>
                    <p className="text-slate-600">Study AOI: <span className="text-slate-900">{activeArea?.name}</span></p>
                    <p className="text-slate-600">Declared CRS: <span className="font-mono text-slate-900">{activeImage.crs || 'Pending raster header read'}</span></p>
                    <p className="text-slate-600">Bands: <span className="font-mono text-slate-900">G=B{activeImage.green_band}, NIR=B{activeImage.nir_band}, SWIR1=B{activeImage.swir1_band}</span></p>
                    <p className="text-slate-600">Native Res: <span className="font-mono text-slate-900">{activeImage.pixel_resolution_m}m (SWIR1 {activeImage.swir_resolution_m}m)</span></p>
                  </div>

                  <div className="border border-slate-200 rounded p-4 space-y-2">
                    <h3 className="font-semibold text-slate-900">R Preprocessed Output &amp; Masks</h3>
                    {!parsedPreproc ? (
                      <p className="text-slate-500 py-4">
                        Run R Preprocessing &amp; Validation to inspect raster CRS verification, QA_PIXEL/SCL cloud mask percentage, AOI cropping, and co-registration shift diagnostics.
                      </p>
                    ) : (
                      <div className="space-y-1.5">
                        <p className="text-slate-600">
                          Valid Raster: <span className="font-mono font-semibold text-slate-900">{String(parsedPreproc.valid_raster)}</span>
                        </p>
                        <p className="text-slate-600">
                          Dimensions: <span className="font-mono text-slate-900">{parsedPreproc.dimensions?.rows} × {parsedPreproc.dimensions?.cols} × {parsedPreproc.dimensions?.bands}</span>
                        </p>
                        <p className="text-slate-600">
                          No-data Fraction: <span className="font-mono text-slate-900">{parsedPreproc.nodata_pct}%</span>
                        </p>
                        <p className="text-slate-600">
                          Cloud Mask ({parsedPreproc.cloud_mask?.qa_scheme}):{' '}
                          <span className="font-mono text-slate-900">
                            {parsedPreproc.cloud_mask?.applied ? `${parsedPreproc.cloud_mask.cloud_pct}% masked` : 'Not applied'}
                          </span>
                        </p>
                        <p className="text-slate-600">
                          AOI Cropped: <span className="font-mono text-slate-900">{String(parsedPreproc.cropped_to_aoi)}</span>
                        </p>
                        <p className="text-slate-600">
                          Co-registration Radial Offset:{' '}
                          <span className="font-mono text-slate-900">
                            {parsedPreproc.coregistration?.checked ? `${parsedPreproc.coregistration.radial_offset_m} m (r=${parsedPreproc.coregistration.peak_correlation})` : 'Not checked'}
                          </span>
                        </p>
                        {parsedPreproc.resolution?.resolution_warning && (
                          <p className="text-amber-800 bg-amber-50 p-2 rounded border border-amber-200 mt-2">
                            {parsedPreproc.resolution.resolution_warning}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="bg-white border border-slate-200 rounded p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Study Area AOI &amp; Crop Footprint</h3>
              <LeafletMap
                center={activeArea ? [activeArea.latitude, activeArea.longitude] : [13.05, 80.28]}
                zoom={12}
                heightClass="h-64"
                basemap="satellite"
                geoJsonLayers={aoiLayer}
                emptyOverlayTitle={!parsedPreproc ? 'Pending R AOI Crop' : undefined}
                emptyOverlayText={!parsedPreproc ? 'Displaying target AOI polygon; execute preprocessing to verify scene overlap.' : undefined}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
