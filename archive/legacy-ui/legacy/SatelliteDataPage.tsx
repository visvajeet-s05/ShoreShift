import { useEffect, useState, type FormEvent } from 'react';
import { Trash2, UploadCloud, Info } from 'lucide-react';
import { api } from '../api/client';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { SatelliteImage, SatelliteSource, StudyArea } from '../types/shoreshift';

interface SatelliteDataPageProps {
  studyAreas: StudyArea[];
  images: SatelliteImage[];
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

export function SatelliteDataPage({
  studyAreas,
  images,
  selectedLocationId,
  onNotify,
  onRefresh,
}: SatelliteDataPageProps) {
  const defaultArea =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';

  const [studyAreaId, setStudyAreaId] = useState(defaultArea);
  const [satelliteSource, setSatelliteSource] = useState<SatelliteSource>('Sentinel-2');
  const [acquisitionDate, setAcquisitionDate] = useState('');
  const [greenBand, setGreenBand] = useState('3');
  const [nirBand, setNirBand] = useState('8');
  const [swir1Band, setSwir1Band] = useState('11');
  const [qaBand, setQaBand] = useState('');
  const [crs, setCrs] = useState('EPSG:32644');
  const [pixelResolution, setPixelResolution] = useState('10');
  const [cloudPct, setCloudPct] = useState('');
  const [tideLevel, setTideLevel] = useState('');
  const [qualityNotes, setQualityNotes] = useState('');
  const [files, setFiles] = useState<FileList | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setStudyAreaId(selectedLocationId);
    }
  }, [selectedLocationId, studyAreas]);

  const filteredImages =
    selectedLocationId === 'all'
      ? images
      : images.filter((i) => i.study_area_id === selectedLocationId);

  const handleSatelliteChange = (src: SatelliteSource) => {
    setSatelliteSource(src);
    if (src === 'Sentinel-2') {
      setGreenBand('3');
      setNirBand('8');
      setSwir1Band('11');
      setQaBand('');
      setPixelResolution('10');
    } else {
      setGreenBand('3');
      setNirBand('5');
      setSwir1Band('6');
      setQaBand('');
      setPixelResolution('30');
    }
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!files || files.length === 0) {
      onNotify({
        type: 'warning',
        title: 'No Files Selected',
        message: 'Select at least one GeoTIFF (.tif/.tiff), GeoJSON, Shapefile ZIP, or CSV file.',
      });
      return;
    }
    setUploading(true);

    try {
      const fd = new FormData();
      Array.from(files).forEach((f) => fd.append('files', f));
      fd.append('study_area_id', studyAreaId || studyAreas[0]?.id || '');
      fd.append('satellite_source', satelliteSource);
      fd.append('acquisition_date', acquisitionDate);
      fd.append('green_band', greenBand);
      fd.append('nir_band', nirBand);
      fd.append('swir1_band', swir1Band);
      if (qaBand) fd.append('qa_band', qaBand);
      if (crs) fd.append('crs', crs);
      if (pixelResolution) fd.append('pixel_resolution_m', pixelResolution);
      if (cloudPct !== '') fd.append('cloud_percentage', cloudPct);
      if (tideLevel !== '') fd.append('tide_level_m', tideLevel);
      if (qualityNotes) fd.append('quality_notes', qualityNotes);

      const res = await api.uploadImages(fd);
      onNotify({
        type: 'success',
        title: 'Satellite Imagery Uploaded',
        message: `Registered ${res.images.length} file(s) with spectral band mapping.`,
      });
      if (res.warnings && res.warnings.length > 0) {
        onNotify({
          type: 'warning',
          title: 'Upload Structural Note',
          message: res.warnings.join(' '),
        });
      }
      setFiles(null);
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Upload Validation Failed', message: err.message });
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string, name: string) => {
    try {
      await api.deleteImage(id);
      onNotify({ type: 'info', title: 'Scene Removed', message: `Deleted "${name}" from inventory.` });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Delete Failed', message: err.message });
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">Satellite Data Management &amp; Upload</h1>
        <p className="text-sm text-slate-600 mt-1">
          Upload multi-temporal Landsat 8, Landsat 9, or Sentinel-2 imagery (.tif, .tiff, .geojson, .zip shapefile, .csv metadata). No synthetic or mock satellite scenes are generated.
        </p>
        <div className="mt-3 p-3 bg-slate-50 border border-slate-200 rounded text-xs text-slate-700 flex items-start gap-2">
          <Info className="w-4 h-4 text-sky-700 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Spatial Resolution &amp; Band Convention:</span>{' '}
            Landsat 8/9 uses Band 3 (Green, 30m), Band 5 (NIR, 30m), Band 6 (SWIR1, 30m) + QA_PIXEL.
            Sentinel-2 uses Band 3 (Green, 10m), Band 8 (NIR, 10m), Band 11 (SWIR1, 20m) + SCL. R <span className="font-mono">terra::resample</span> aligns 20m SWIR1 to 10m Green during MNDWI computation.
          </div>
        </div>
      </div>

      <form onSubmit={handleUpload} className="bg-white border border-slate-200 rounded p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Upload Satellite Scene(s)</h2>

        <ProcessingProgress
          active={uploading}
          label="Uploading & Validating Satellite Imagery"
          sublabel="Checking file formats, spectral band mapping, and storing metadata on server..."
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Study Area</span>
            <select
              required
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
            <span className="text-slate-700 font-medium">Satellite Source</span>
            <select
              value={satelliteSource}
              onChange={(e) => handleSatelliteChange(e.target.value as SatelliteSource)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded bg-white text-xs"
            >
              <option value="Sentinel-2">Sentinel-2 (10m Green/NIR, 20m SWIR1)</option>
              <option value="Landsat 8">Landsat 8 OLI (30m)</option>
              <option value="Landsat 9">Landsat 9 OLI-2 (30m)</option>
            </select>
          </label>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Acquisition Date</span>
            <input
              required
              type="date"
              value={acquisitionDate}
              onChange={(e) => setAcquisitionDate(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-3">
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">Green Band</span>
            <input
              type="number"
              min={1}
              value={greenBand}
              onChange={(e) => setGreenBand(e.target.value)}
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">NIR Band</span>
            <input
              type="number"
              min={1}
              value={nirBand}
              onChange={(e) => setNirBand(e.target.value)}
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">SWIR1 Band</span>
            <input
              type="number"
              min={1}
              value={swir1Band}
              onChange={(e) => setSwir1Band(e.target.value)}
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">QA / SCL Band</span>
            <input
              type="number"
              min={1}
              value={qaBand}
              onChange={(e) => setQaBand(e.target.value)}
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">CRS</span>
            <input
              type="text"
              value={crs}
              onChange={(e) => setCrs(e.target.value)}
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">Cloud (%)</span>
            <input
              type="number"
              step="0.1"
              min={0}
              max={100}
              value={cloudPct}
              onChange={(e) => setCloudPct(e.target.value)}
              placeholder="Optional"
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-600 font-medium">Tide Level (m)</span>
            <input
              type="number"
              step="0.01"
              value={tideLevel}
              onChange={(e) => setTideLevel(e.target.value)}
              placeholder="Optional"
              className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-end">
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Select Satellite Files (multiple supported)</span>
            <input
              type="file"
              multiple
              accept=".tif,.tiff,.geojson,.json,.zip,.csv"
              onChange={(e) => setFiles(e.target.files)}
              className="mt-1 block w-full text-xs text-slate-600 file:mr-3 file:py-2 file:px-3 file:rounded file:border file:border-slate-300 file:text-xs file:font-medium file:bg-slate-50 hover:file:bg-slate-100"
            />
          </label>
          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Image Quality Notes</span>
            <input
              type="text"
              value={qualityNotes}
              onChange={(e) => setQualityNotes(e.target.value)}
              placeholder="e.g., Clear sky over Marina littoral cell; tidal gauge Chennai Port"
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs"
            />
          </label>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center gap-2 px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
          >
            <UploadCloud className="w-4 h-4" />
            {uploading ? 'Uploading & Validating...' : 'Upload Satellite Imagery'}
          </button>
        </div>
      </form>

      <div className="bg-white border border-slate-200 rounded p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">
          Uploaded Satellite Imagery Inventory ({filteredImages.length})
        </h2>
        {filteredImages.length === 0 ? (
          <div className="py-10 text-center border border-dashed border-slate-200 rounded text-xs text-slate-500">
            No satellite imagery uploaded for the selected location yet. Use the upload form above to add Landsat 8/9 or Sentinel-2 scenes.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 font-medium">
                  <th className="py-2.5 pr-3">Image Name</th>
                  <th className="py-2.5 pr-3">Study Area</th>
                  <th className="py-2.5 pr-3">Source</th>
                  <th className="py-2.5 pr-3">Date &amp; Season</th>
                  <th className="py-2.5 pr-3">Bands (G/N/S1)</th>
                  <th className="py-2.5 pr-3">Res (G/S1)</th>
                  <th className="py-2.5 pr-3">Cloud %</th>
                  <th className="py-2.5 pr-3">Status</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredImages.map((img) => (
                  <tr key={img.id} className="hover:bg-slate-50">
                    <td className="py-2.5 pr-3 font-medium text-slate-900">{img.image_name}</td>
                    <td className="py-2.5 pr-3 text-slate-600">{img.study_area_name}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-700">{img.satellite_source}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-600">
                      {img.acquisition_date} · {img.season}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-700">
                      B{img.green_band}/B{img.nir_band}/B{img.swir1_band}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-600">
                      {img.pixel_resolution_m ?? '?'}m / {img.swir_resolution_m ?? '?'}m
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-600">
                      {img.cloud_percentage !== null ? `${img.cloud_percentage}%` : 'N/A'}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-700">{img.preprocessing_status}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleDelete(img.id, img.image_name)}
                        className="p-1.5 text-slate-500 hover:text-rose-700 rounded"
                        title="Delete uploaded image"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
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
