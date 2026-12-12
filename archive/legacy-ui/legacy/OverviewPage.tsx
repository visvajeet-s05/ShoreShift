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
import { UploadCloud, ArrowRight, FlaskConical } from 'lucide-react';
import { LeafletMap } from '../components/LeafletMap';
import type { DemoDataset, NavSectionId, OverviewData, StudyArea } from '../types/shoreshift';

interface OverviewPageProps {
  overview: OverviewData | null;
  studyAreas: StudyArea[];
  selectedLocationId: string;
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNavigate: (tab: NavSectionId) => void;
  onSelectLocation: (id: string) => void;
  onToggleDemo: () => void;
}

export function OverviewPage({
  overview,
  studyAreas,
  selectedLocationId,
  demoMode,
  demoData,
  onNavigate,
  onSelectLocation,
  onToggleDemo,
}: OverviewPageProps) {
  const counts = overview?.counts;
  const hasRealResults =
    (counts?.imagesUploaded ?? 0) > 0 ||
    (counts?.extractedShorelines ?? 0) > 0 ||
    (counts?.detectableErosion ?? 0) + (counts?.detectableAccretion ?? 0) + (counts?.uncertainChange ?? 0) > 0;

  const activeAreas = demoMode && demoData ? demoData.studyAreas : studyAreas;
  const focusArea =
    selectedLocationId === 'all'
      ? null
      : activeAreas.find((a) => a.id === selectedLocationId || a.name.toLowerCase().includes(selectedLocationId.toLowerCase())) || null;

  const kpiCards = demoMode && demoData
    ? [
        { label: 'Study Locations (DEMO)', value: demoData.studyAreas.length, unit: 'sites' },
        { label: 'Satellite Images (DEMO)', value: demoData.imagesSummary.uploaded, unit: 'scenes' },
        { label: 'Processed Images (DEMO)', value: demoData.imagesSummary.processed, unit: 'scenes' },
        { label: 'Extracted Shorelines (DEMO)', value: demoData.imagesSummary.extractedShorelines, unit: 'vectors' },
        { label: 'Validated Shorelines (DEMO)', value: demoData.imagesSummary.validatedShorelines, unit: 'refs' },
        {
          label: 'Detectable Erosion (DEMO)',
          value: demoData.transects.filter((t) => t.classification === 'Detectable erosion').length,
          unit: 'transects',
        },
        {
          label: 'Detectable Accretion (DEMO)',
          value: demoData.transects.filter((t) => t.classification === 'Detectable accretion').length,
          unit: 'transects',
        },
        {
          label: 'Uncertain Change (DEMO)',
          value: demoData.transects.filter((t) => t.classification === 'Uncertain change').length,
          unit: 'transects',
        },
      ]
    : [
        { label: 'Study Locations', value: counts?.studyLocations ?? studyAreas.length, unit: 'sites' },
        { label: 'Satellite Images Uploaded', value: counts?.imagesUploaded ?? 0, unit: 'scenes' },
        { label: 'Processed Images', value: counts?.processedImages ?? 0, unit: 'scenes' },
        { label: 'Extracted Shorelines', value: counts?.extractedShorelines ?? 0, unit: 'vectors' },
        { label: 'Validated Shorelines', value: counts?.validatedShorelines ?? 0, unit: 'refs' },
        { label: 'Detectable Erosion Sections', value: counts?.detectableErosion ?? 0, unit: 'transects' },
        { label: 'Detectable Accretion Sections', value: counts?.detectableAccretion ?? 0, unit: 'transects' },
        { label: 'Uncertain Change Sections', value: counts?.uncertainChange ?? 0, unit: 'transects' },
      ];

  const distributionData = demoMode && demoData
    ? [
        {
          category: 'Detectable erosion',
          count: demoData.transects.filter((t) => t.classification === 'Detectable erosion').length,
          color: '#dc2626',
        },
        {
          category: 'Detectable accretion',
          count: demoData.transects.filter((t) => t.classification === 'Detectable accretion').length,
          color: '#0d9488',
        },
        {
          category: 'Uncertain change',
          count: demoData.transects.filter((t) => t.classification === 'Uncertain change').length,
          color: '#d97706',
        },
        {
          category: 'Insufficient data',
          count: demoData.transects.filter((t) => t.classification === 'Insufficient data').length,
          color: '#64748b',
        },
      ]
    : [
        { category: 'Detectable erosion', count: counts?.detectableErosion ?? 0, color: '#dc2626' },
        { category: 'Detectable accretion', count: counts?.detectableAccretion ?? 0, color: '#0d9488' },
        { category: 'Uncertain change', count: counts?.uncertainChange ?? 0, color: '#d97706' },
        { category: 'Insufficient data', count: counts?.insufficientData ?? 0, color: '#64748b' },
      ];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <p className="text-xs font-mono text-teal-700 font-medium">
              Tamil Nadu Coastal Remote Sensing Framework {demoMode ? '· DEMO DATASET ACTIVE' : '· Live Research Workspace'}
              {focusArea ? ` · Focus: ${focusArea.name}` : ''}
            </p>
            <h1 className="text-xl sm:text-2xl font-semibold text-slate-900 mt-1">
              ShoreShift: Site-Adaptive, Uncertainty-Aware Shoreline Change Detection
            </h1>
            <p className="text-sm text-slate-600 mt-2 leading-relaxed">
              Processes multi-temporal Landsat 8/9 and Sentinel-2 imagery through an R Plumber scientific engine
              (<span className="font-mono">terra</span>, <span className="font-mono">sf</span>, <span className="font-mono">trend</span>),
              evaluates extraction accuracy per coastal regime, propagates tidal/slope/registration uncertainty, and tests statistical detectability.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => onNavigate('satellite-data')}
              className="inline-flex items-center gap-2 px-4 py-2 text-xs font-semibold bg-teal-700 text-white rounded hover:bg-teal-800 transition-colors whitespace-nowrap"
            >
              <UploadCloud className="w-4 h-4" />
              Upload Imagery
            </button>
            <button
              type="button"
              onClick={onToggleDemo}
              className={`inline-flex items-center gap-2 px-4 py-2 text-xs font-medium rounded border transition-colors whitespace-nowrap ${
                demoMode
                  ? 'bg-amber-50 border-amber-300 text-amber-950 hover:bg-amber-100'
                  : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <FlaskConical className="w-3.5 h-3.5" />
              {demoMode ? 'Exit DEMO Dataset' : 'View Isolated DEMO Dataset'}
            </button>
          </div>
        </div>
      </div>

      {!demoMode && !hasRealResults && (
        <div className="bg-white border border-slate-200 rounded p-6 flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-2xl">
            <h2 className="text-base font-semibold text-slate-900">No Satellite Imagery or Analysis Results Yet</h2>
            <p className="text-sm text-slate-600 mt-1">
              All dashboard counts reflect verified SQLite records only. Confirm a Tamil Nadu study boundary and upload Landsat 8/9 or Sentinel-2 GeoTIFF scenes, or toggle the clearly labelled DEMO dataset to inspect charts and GIS layers.
            </p>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              onClick={() => onNavigate('study-areas')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium border border-slate-300 text-slate-800 rounded hover:bg-slate-50 whitespace-nowrap"
            >
              Review Study Areas
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onNavigate('satellite-data')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-slate-900 text-white rounded hover:bg-slate-800 whitespace-nowrap"
            >
              Upload Satellite Data
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {kpiCards.map((k) => (
          <div key={k.label} className="bg-white border border-slate-200 rounded p-4">
            <p className="text-xs text-slate-500 truncate">{k.label}</p>
            <div className="mt-2 flex items-baseline gap-1.5">
              <span className="text-2xl font-mono font-semibold text-slate-900 tabular-nums">{k.value}</span>
              <span className="text-xs font-mono text-slate-400">{k.unit}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded p-5">
          <div className="flex items-center justify-between gap-4 mb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Tamil Nadu Coastal Study Locations {demoMode ? '(DEMO)' : ''}
              </h2>
              <p className="text-xs text-slate-500">
                Click any marker to focus the workspace location · Teal = Confirmed · Blue = Unconfirmed
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('study-areas')}
              className="text-xs font-medium text-teal-700 hover:underline whitespace-nowrap shrink-0"
            >
              Manage Locations
            </button>
          </div>
          <LeafletMap
            center={focusArea ? [focusArea.latitude, focusArea.longitude] : [12.84, 80.24]}
            zoom={focusArea ? 12 : 9}
            heightClass="h-80"
            markers={activeAreas.map((a) => ({
              id: a.id,
              name: a.name,
              lat: a.latitude,
              lon: a.longitude,
              subtitle: `${a.environment_type} · ${a.suitability_confirmed ? 'Confirmed' : 'Unconfirmed'}`,
              confirmed: Boolean(a.suitability_confirmed),
              selected: focusArea?.id === a.id,
            }))}
            onSelectMarker={(id) => onSelectLocation(id)}
            emptyOverlayTitle={!demoMode && !hasRealResults ? 'Awaiting Satellite & Shoreline Layers' : undefined}
            emptyOverlayText={!demoMode && !hasRealResults ? 'Study locations are plotted; upload scenes and run R extraction to render shorelines.' : undefined}
          />
        </div>

        <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5 flex flex-col">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Detectability Classification Distribution {demoMode ? '(DEMO)' : ''}
            </h2>
            <p className="text-xs text-slate-500">
              Transect counts separated by 95% combined uncertainty &amp; seasonal threshold
            </p>
          </div>
          <div className="flex-1 min-h-72">
            {distributionData.every((d) => d.count === 0) ? (
              <div className="h-full flex flex-col items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500 p-6 text-center gap-3">
                <p>No completed detectability classifications yet. Run Statistical Reliability in R to populate this distribution.</p>
                <button
                  type="button"
                  onClick={() => onNavigate('statistical-reliability')}
                  className="px-3 py-1.5 border border-slate-300 rounded text-slate-700 hover:bg-slate-50 font-medium"
                >
                  Open Statistical Reliability
                </button>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height={290}>
                <BarChart data={distributionData} margin={{ top: 10, right: 16, left: -10, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Transects" radius={[3, 3, 0, 0]}>
                    {distributionData.map((entry) => (
                      <Cell key={entry.category} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded p-5">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Shoreline Position Trend by Year {demoMode ? '(DEMO)' : ''}
            </h2>
            <p className="text-xs text-slate-500">
              Cross-shore baseline distance (m) across study sites
            </p>
          </div>
          {demoMode && demoData ? (
            <ResponsiveContainer width="100%" height={270}>
              <LineChart data={demoData.yearlyPositions} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                <YAxis unit=" m" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="marina_m" name="Marina Beach (DEMO)" stroke="#0d9488" strokeWidth={2} />
                <Line type="monotone" dataKey="mahabalipuram_m" name="Mahabalipuram (DEMO)" stroke="#dc2626" strokeWidth={2} />
                <Line type="monotone" dataKey="adyar_m" name="Adyar Mouth (DEMO)" stroke="#0284c7" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex flex-col items-center justify-center border border-dashed border-slate-200 rounded text-xs text-slate-500 p-6 text-center gap-3">
              <p>Shoreline position trends appear here once multi-temporal change-rate calculations complete via the R Plumber API.</p>
              <button
                type="button"
                onClick={() => onNavigate('shoreline-change')}
                className="px-3 py-1.5 border border-slate-300 rounded text-slate-700 hover:bg-slate-50 font-medium"
              >
                Open Shoreline Change
              </button>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 bg-white border border-slate-200 rounded p-5">
          <h2 className="text-sm font-semibold text-slate-900">Satellite Image Timeline &amp; Recent Analyses</h2>
          <p className="text-xs text-slate-500 mb-3">Verified uploaded scenes and R engine execution history</p>

          <div className="space-y-4">
            <div>
              <h3 className="text-xs font-semibold text-slate-700 mb-2">Uploaded Imagery ({overview?.timeline.length ?? 0})</h3>
              {overview && overview.timeline.length > 0 ? (
                <div className="divide-y divide-slate-100 border border-slate-200 rounded max-h-36 overflow-y-auto">
                  {overview.timeline.map((img) => (
                    <div key={img.id} className="px-3 py-2 flex items-center justify-between text-xs gap-2">
                      <span className="font-medium text-slate-800 truncate">{img.image_name}</span>
                      <span className="font-mono text-slate-500 whitespace-nowrap shrink-0">
                        {img.acquisition_date} · {img.satellite_source} · {img.preprocessing_status}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 py-2">No satellite scenes uploaded yet.</p>
              )}
            </div>

            <div>
              <h3 className="text-xs font-semibold text-slate-700 mb-2">
                Recent Analysis History ({overview?.recentAnalyses.length ?? 0})
              </h3>
              {overview && overview.recentAnalyses.length > 0 ? (
                <div className="divide-y divide-slate-100 border border-slate-200 rounded max-h-36 overflow-y-auto">
                  {overview.recentAnalyses.slice(0, 6).map((anl) => (
                    <div key={anl.id} className="px-3 py-2 flex items-center justify-between text-xs gap-2">
                      <span className="text-slate-800 truncate">{anl.title}</span>
                      <span
                        className={`font-mono whitespace-nowrap shrink-0 ${
                          anl.status === 'completed' ? 'text-teal-700' : 'text-rose-700'
                        }`}
                      >
                        {anl.status}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 py-2">No R processing runs recorded yet.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
