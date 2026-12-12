import { useEffect, useState } from 'react';
import { Download, Layers, Play } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap, type MapPolylineFeature } from '../components/LeafletMap';
import { ProcessingProgress } from '../components/ProcessingProgress';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, StudyArea } from '../types/shoreshift';

interface CoastalGisMapPageProps {
  studyAreas: StudyArea[];
  analyses: AnalysisRecord[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onSelectLocation: (id: string) => void;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

const CLASS_COLORS: Record<string, string> = {
  'Detectable erosion': '#dc2626',
  'Detectable accretion': '#0d9488',
  'Uncertain change': '#d97706',
  'Insufficient data': '#64748b',
};

export function CoastalGisMapPage({
  studyAreas,
  analyses,
  selectedLocationId,
  demoMode,
  demoData,
  onSelectLocation,
  onNotify,
  onRefresh,
}: CoastalGisMapPageProps) {
  const [basemap, setBasemap] = useState<'osm' | 'satellite'>('satellite');
  const [showBoundaries, setShowBoundaries] = useState(true);
  const [showTransects, setShowTransects] = useState(true);
  const [showShorelines, setShowShorelines] = useState(true);
  const [showUncertainty, setShowUncertainty] = useState(true);
  const [selectedSiteId, setSelectedSiteId] = useState<string>(selectedLocationId);
  const [selectedTransect, setSelectedTransect] = useState<any>(null);
  const [synthesizing, setSynthesizing] = useState(false);

  useEffect(() => {
    setSelectedSiteId(selectedLocationId);
  }, [selectedLocationId]);

  const activeAreas = demoMode && demoData ? demoData.studyAreas : studyAreas;
  const focusArea =
    selectedSiteId === 'all'
      ? activeAreas[0]
      : activeAreas.find((a) => a.id === selectedSiteId || a.name.toLowerCase().includes(selectedSiteId.toLowerCase())) ||
        activeAreas[0];

  const extractedLayers = analyses
    .filter((a) => a.module === 'shoreline-extraction' && a.status === 'completed' && a.output?.result?.shoreline_geojson_object)
    .map((a) => ({
      id: a.id,
      data: a.output.result.shoreline_geojson_object,
      color: '#06b6d4',
      weight: 3,
    }));

  const savedReliabilityLayers = analyses
    .filter((a) => a.module === 'reliability-map' && a.status === 'completed' && a.output?.result?.geojson)
    .map((a) => ({
      id: a.id,
      data: a.output.result.geojson,
      color: '#0d9488',
      weight: 4,
    }));

  const boundaryLayers = showBoundaries
    ? studyAreas
        .filter((a) => a.boundary_geojson)
        .map((a) => {
          try {
            return {
              id: a.id,
              data: JSON.parse(a.boundary_geojson!),
              color: '#0284c7',
              weight: 1.5,
              fillOpacity: 0.08,
            };
          } catch {
            return null;
          }
        })
        .filter(Boolean) as any[]
    : [];

  const latestChangeRun = analyses.find((a) => a.module === 'change-rates' && a.status === 'completed');
  const latestDetectRun = analyses.find((a) => a.module === 'detectability' && a.status === 'completed');

  const realTransectsWithCoords = (() => {
    const changeRows = Array.isArray(latestChangeRun?.output?.result) ? latestChangeRun.output.result : [];
    const detectRows = Array.isArray(latestDetectRun?.output?.result) ? latestDetectRun.output.result : [];
    if (detectRows.length === 0) return [];
    return detectRows
      .map((d: any) => {
        const ch = changeRows.find((c: any) => c.transect_id === d.transect_id) || {};
        return {
          transect_id: d.transect_id,
          study_area: ch.study_area || focusArea?.name || 'Study Area',
          classification: d.classification,
          nsm_m: ch.nsm_m ?? d.observed_movement_m ?? null,
          epr_m_yr: ch.epr_m_yr ?? null,
          lrr_m_yr: ch.lrr_m_yr ?? null,
          combined_uncertainty_m: d.combined_uncertainty_m ?? null,
          coordinates: ch.coordinates || d.coordinates || null,
        };
      })
      .filter((t: any) => Array.isArray(t.coordinates) && t.coordinates.length >= 2);
  })();

  const transectsSource = demoMode && demoData ? demoData.transects : realTransectsWithCoords;
  const transectPolylines: MapPolylineFeature[] = showTransects
    ? transectsSource
        .filter(
          (t: any) =>
            selectedSiteId === 'all' ||
            String(t.study_area || '')
              .toLowerCase()
              .includes(focusArea?.name.split(',')[0].toLowerCase() || '')
        )
        .map((t: any) => ({
          id: t.transect_id,
          coordinates: t.coordinates.map(([lon, lat]: [number, number]) => [lat, lon] as [number, number]),
          color: CLASS_COLORS[t.classification] || '#64748b',
          weight: selectedTransect?.transect_id === t.transect_id ? 7 : 5,
          dashArray: showUncertainty && t.classification === 'Uncertain change' ? '6 4' : undefined,
          label: `${t.transect_id} · ${t.classification} (NSM: ${t.nsm_m ?? 'N/A'} m)`,
          onClick: () => setSelectedTransect(t),
        }))
    : [];

  const handleBuildReliabilityMap = async () => {
    if (transectsSource.length === 0) {
      onNotify({
        type: 'warning',
        title: 'Georeferenced Transects Required',
        message:
          'No transects with spatial [lon, lat] coordinates are available from completed R change/detectability runs. Run Shoreline Change + Detectability with transect coordinates or enable DEMO mode.',
      });
      return;
    }
    setSynthesizing(true);
    try {
      const res = await api.buildReliabilityMap({
        study_area_id: selectedSiteId !== 'all' ? selectedSiteId : focusArea?.id || null,
        transects: transectsSource,
      });
      onNotify({
        type: 'success',
        title: 'Reliability Map Synthesized in R',
        message: `Generated GeoJSON layer with ${res.result?.geojson?.features?.length ?? transectsSource.length} classified transect(s).`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'R Reliability Map Failed', message: err.message });
    } finally {
      setSynthesizing(false);
    }
  };

  const handleExportGeoJson = () => {
    const fc = {
      type: 'FeatureCollection',
      features: transectsSource.map((t: any) => ({
        type: 'Feature',
        properties: {
          transect_id: t.transect_id,
          study_area: t.study_area,
          classification: t.classification,
          nsm_m: t.nsm_m,
          epr_m_yr: t.epr_m_yr,
          lrr_m_yr: t.lrr_m_yr,
          combined_uncertainty_m: t.combined_uncertainty_m,
        },
        geometry: {
          type: 'LineString',
          coordinates: t.coordinates,
        },
      })),
    };
    const blob = new Blob([JSON.stringify(fc, null, 2)], { type: 'application/geo+json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = demoMode ? 'shoreshift_reliability_map_DEMO.geojson' : 'shoreshift_reliability_map.geojson';
    a.click();
    URL.revokeObjectURL(url);
    onNotify({
      type: 'success',
      title: 'GeoJSON Exported',
      message: `Downloaded ${fc.features.length} transect feature(s) as GeoJSON.`,
    });
  };

  return (
    <div className="space-y-4">
      <div className="bg-white border border-slate-200 rounded p-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">
            Coastal Reliability GIS Map {demoMode ? '(DEMO)' : ''}
          </h1>
          <p className="text-xs text-slate-500">
            Select any transect to inspect shoreline change rates, combined uncertainty, and statistical reliability.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={selectedSiteId}
            onChange={(e) => {
              setSelectedSiteId(e.target.value);
              onSelectLocation(e.target.value);
            }}
            className="px-3 py-1.5 border border-slate-300 rounded bg-white"
          >
            <option value="all">All Tamil Nadu Sites</option>
            {activeAreas.map((a) => (
              <option key={a.id} value={a.id}>{a.name}</option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => setBasemap(basemap === 'satellite' ? 'osm' : 'satellite')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 rounded bg-white hover:bg-slate-50"
          >
            <Layers className="w-3.5 h-3.5" />
            Basemap: {basemap === 'satellite' ? 'Satellite' : 'OSM'}
          </button>

          <button
            type="button"
            onClick={handleBuildReliabilityMap}
            disabled={synthesizing}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-700 text-white font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {synthesizing ? 'Synthesizing in R...' : 'Generate Reliability Map in R'}
          </button>

          <button
            type="button"
            onClick={handleExportGeoJson}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-900 text-white rounded hover:bg-slate-800"
          >
            <Download className="w-3.5 h-3.5" />
            Export Reliability GeoJSON
          </button>
        </div>
      </div>

      <ProcessingProgress
        active={synthesizing}
        label="Synthesizing Coastal Reliability GeoJSON in R"
        sublabel="Building classified transect vector features with NSM, EPR, LRR, and uncertainty attributes..."
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 bg-white border border-slate-200 rounded p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-4">
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={showBoundaries} onChange={(e) => setShowBoundaries(e.target.checked)} />
                AOI Boundaries
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={showShorelines} onChange={(e) => setShowShorelines(e.target.checked)} />
                Extracted Shorelines ({extractedLayers.length})
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={showTransects} onChange={(e) => setShowTransects(e.target.checked)} />
                Reliability Transects ({transectPolylines.length})
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={showUncertainty} onChange={(e) => setShowUncertainty(e.target.checked)} />
                Dashed Uncertainty Styling
              </label>
            </div>
            <div className="flex flex-wrap items-center gap-3 font-medium">
              <span className="text-rose-700">■ Erosion</span>
              <span className="text-teal-700">■ Accretion</span>
              <span className="text-amber-700">■ Uncertain</span>
              <span className="text-slate-600">■ Insufficient</span>
            </div>
          </div>

          <LeafletMap
            center={focusArea ? [focusArea.latitude, focusArea.longitude] : [12.84, 80.24]}
            zoom={selectedSiteId === 'all' ? 9 : 14}
            heightClass="h-[520px]"
            basemap={basemap}
            geoJsonLayers={[
              ...boundaryLayers,
              ...(showShorelines ? extractedLayers : []),
              ...(showTransects ? savedReliabilityLayers : []),
            ]}
            polylines={transectPolylines}
            markers={activeAreas.map((a) => ({
              id: a.id,
              name: a.name,
              lat: a.latitude,
              lon: a.longitude,
              subtitle: a.environment_type,
              confirmed: Boolean(a.suitability_confirmed),
            }))}
            emptyOverlayTitle={
              transectPolylines.length === 0 && extractedLayers.length === 0 && savedReliabilityLayers.length === 0
                ? 'No Derived Shoreline or Transect Layers Yet'
                : undefined
            }
            emptyOverlayText={
              transectPolylines.length === 0 && extractedLayers.length === 0 && savedReliabilityLayers.length === 0
                ? 'Study area AOIs are visible. Run Shoreline Extraction and Detectability in R, or load DEMO mode to inspect reliability layers.'
                : undefined
            }
          />
        </div>

        <div className="lg:col-span-4 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Transect Inspector</h2>
          {selectedTransect ? (
            <div className="space-y-3 text-xs">
              <div className="pb-2 border-b border-slate-100">
                <p className="font-mono text-base font-semibold text-slate-900">{selectedTransect.transect_id}</p>
                <p className="text-slate-600">{selectedTransect.study_area}</p>
                <p className="mt-1 font-semibold" style={{ color: CLASS_COLORS[selectedTransect.classification] }}>
                  {selectedTransect.classification}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <span className="text-slate-500">NSM</span>
                  <p className="font-mono font-semibold text-slate-900">{selectedTransect.nsm_m ?? 'N/A'} m</p>
                </div>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <span className="text-slate-500">EPR</span>
                  <p className="font-mono font-semibold text-slate-900">{selectedTransect.epr_m_yr ?? 'N/A'} m/yr</p>
                </div>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <span className="text-slate-500">LRR</span>
                  <p className="font-mono font-semibold text-slate-900">{selectedTransect.lrr_m_yr ?? 'N/A'} m/yr</p>
                </div>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <span className="text-slate-500">Combined Unc</span>
                  <p className="font-mono font-semibold text-slate-900">{selectedTransect.combined_uncertainty_m ?? 'N/A'} m</p>
                </div>
              </div>
              <p className="text-slate-600">
                Observation Years:{' '}
                <span className="font-mono">{selectedTransect.observation_years?.join(', ')}</span>
              </p>
            </div>
          ) : (
            <div className="space-y-3 text-xs text-slate-500">
              <p>Click any colored transect on the map to inspect its statistics here.</p>
              {transectsSource.length > 0 && (
                <div className="pt-2 border-t border-slate-100 space-y-1.5">
                  <p className="font-medium text-slate-700">Available Transects:</p>
                  {transectsSource.map((t: any) => (
                    <button
                      key={t.transect_id}
                      type="button"
                      onClick={() => setSelectedTransect(t)}
                      className="w-full text-left px-2.5 py-1.5 border border-slate-200 rounded hover:bg-slate-50 flex items-center justify-between"
                    >
                      <span className="font-mono text-slate-800">{t.transect_id}</span>
                      <span style={{ color: CLASS_COLORS[t.classification] }}>{t.classification}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
