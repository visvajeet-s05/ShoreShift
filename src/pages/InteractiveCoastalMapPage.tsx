import { useEffect, useMemo, useState } from 'react';
import { Layers, MapPin, Search } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap, type MapGeoJsonLayer, type MapMarker, type MapPolylineFeature } from '../components/LeafletMap';
import type { ExtractedShorelineItem, SceneItem, StudyAreaItem } from '../types/shoreshift';

interface InteractiveCoastalMapPageProps {
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onSelectLocation: (id: string) => void;
}

const LAYER_ROWS: Array<{
  key: string;
  label: string;
  swatch: string;
  hint: string;
}> = [
  { key: 'aois', label: 'AOI corridors', swatch: 'bg-sky-600', hint: 'monitoring polygons' },
  { key: 'baselines', label: 'Baselines', swatch: 'bg-slate-900', hint: 'coarse / fine' },
  { key: 'transects', label: 'Transects', swatch: 'bg-teal-600', hint: 'change decision' },
  { key: 'archive', label: 'Archive shorelines', swatch: 'bg-cyan-500', hint: 'Path C, read-only' },
  { key: 'operational', label: 'Operational shorelines', swatch: 'bg-emerald-500', hint: 'event-driven' },
  { key: 'footprints', label: 'Scene footprints', swatch: 'bg-slate-400', hint: 'swath bounds' },
];

export function InteractiveCoastalMapPage({
  studyAreas,
  selectedLocationId,
  onSelectLocation,
}: InteractiveCoastalMapPageProps) {
  const [siteId, setSiteId] = useState<string>(selectedLocationId === 'all' ? 'S1' : selectedLocationId);
  const [basemap, setBasemap] = useState<'satellite' | 'osm'>('satellite');
  const [showAois, setShowAois] = useState(true);
  const [showFootprints, setShowFootprints] = useState(false);
  const [showBaselines, setShowBaselines] = useState(true);
  const [showTransects, setShowTransects] = useState(true);
  const [showArchiveShorelines, setShowArchiveShorelines] = useState(true);
  const [showOperationalShorelines, setShowOperationalShorelines] = useState(true);
  const [sensorFilter, setSensorFilter] = useState<string>('all');
  const [dateFilter, setDateFilter] = useState<string>('');

  const [archiveDetail, setArchiveDetail] = useState<any>(null);
  const [archiveAois, setArchiveAois] = useState<any>(null);
  const [baselinesData, setBaselinesData] = useState<any>(null);
  const [opShorelines, setOpShorelines] = useState<ExtractedShorelineItem[]>([]);
  const [scenes, setScenes] = useState<SceneItem[]>([]);
  const [inspectedFeature, setInspectedFeature] = useState<any>(null);

  useEffect(() => {
    if (selectedLocationId !== 'all') setSiteId(selectedLocationId);
  }, [selectedLocationId]);

  useEffect(() => {
    api.getArchiveAoisGeoJson().then(setArchiveAois).catch(() => {});
  }, []);

  useEffect(() => {
    const target = siteId || 'S1';
    api.getBaselinesAndTransects(target).then(setBaselinesData).catch(() => setBaselinesData(null));
    api.getShorelines(target, true).then((r) => setOpShorelines(r.shorelines)).catch(() => setOpShorelines([]));
    api.getScenes({ study_area_id: target, limit: 25 }).then((r) => setScenes(r.scenes)).catch(() => setScenes([]));
    if (['S1', 'S2', 'S3', 'S4'].includes(target)) {
      api.getArchiveSiteDetail(target).then(setArchiveDetail).catch(() => setArchiveDetail(null));
    } else {
      setArchiveDetail(null);
    }
  }, [siteId]);

  const activeArea = studyAreas.find((s) => s.id === siteId) || studyAreas[0];
  const center: [number, number] = activeArea ? [activeArea.latitude, activeArea.longitude] : [13.21, 80.32];

  const geoJsonLayers = useMemo(() => {
    const layers: MapGeoJsonLayer[] = [];

    if (showAois) {
      studyAreas
        .filter((s) => s.boundary_geojson && (siteId === 'all' || s.id === siteId))
        .forEach((s) => {
          try {
            layers.push({
              id: `aoi-${s.id}`,
              data: JSON.parse(s.boundary_geojson!),
              color: '#0284c7',
              weight: 2,
              fillOpacity: 0.08,
              label: `${s.id}: ${s.name} AOI`,
              onFeatureClick: (feat) => setInspectedFeature({ layer: 'AOI Boundary', site: s.name, ...feat.properties }),
            });
          } catch {
            // Skip a boundary that cannot be parsed; the rest of the map still renders.
          }
        });
    }

    if (showFootprints) {
      scenes
        .filter((sc) => sc.footprint_geojson)
        .slice(0, 8)
        .forEach((sc) => {
          layers.push({
            id: `fp-${sc.id}`,
            data: {
              type: 'Feature',
              properties: { scene_id: sc.scene_id, sensor: sc.sensor, date: sc.acquisition_time },
              geometry: sc.footprint_geojson,
            },
            color: '#64748b',
            weight: 1,
            dashArray: '4 4',
            fillOpacity: 0.03,
            label: `Footprint: ${sc.scene_id} (${sc.sensor})`,
            onFeatureClick: (feat) => setInspectedFeature({ layer: 'Satellite Footprint', ...feat.properties }),
          });
        });
    }

    if (showBaselines) {
      if (baselinesData?.baseline?.geojson) {
        layers.push({
          id: `base-${siteId}`,
          data: baselinesData.baseline.geojson,
          color: baselinesData.baseline.fallback_used ? '#d97706' : '#0f172a',
          weight: 3,
          dashArray: baselinesData.baseline.fallback_used ? '6 4' : undefined,
          label: `Baseline (${baselinesData.baseline.baseline_type})`,
          onFeatureClick: (feat) =>
            setInspectedFeature({ layer: 'Baseline', ...baselinesData.baseline, ...feat.properties }),
        });
      } else if (archiveAois) {
        const baseFeats = (archiveAois.features || []).filter(
          (f: any) => f.properties?.site_id === siteId && f.properties?.kind === 'transect_baseline'
        );
        if (baseFeats.length > 0) {
          layers.push({
            id: `arch-base-${siteId}`,
            data: { type: 'FeatureCollection', features: baseFeats },
            color: '#0f172a',
            weight: 3,
            label: `${siteId} Path C Baseline`,
          });
        }
      }
    }

    if (showTransects && baselinesData?.transects_geojson?.features?.length) {
      const changeMap: Record<number, any> = {};
      if (archiveDetail?.change_rates) {
        archiveDetail.change_rates.forEach((cr: any) => {
          changeMap[Number(cr.transect_id)] = cr;
        });
      }
      baselinesData.transects_geojson.features.forEach((tf: any) => {
        const tid = Number(tf.properties?.transect_id);
        const cr = changeMap[tid];
        let color = '#94a3b8';
        if (cr?.decision === 'DETECTABLE_EROSION') color = '#dc2626';
        else if (cr?.decision === 'DETECTABLE_ACCRETION') color = '#0d9488';
        else if (cr?.decision === 'INCONCLUSIVE') color = '#d97706';
        layers.push({
          id: `tr-${siteId}-${tid}`,
          data: tf,
          color,
          weight: 2,
          label: `Transect #${tid}${cr ? ` · ${cr.decision} (${cr.lrr_m_per_yr ?? '—'} m/yr)` : ''}`,
          onFeatureClick: () => setInspectedFeature({ layer: 'Transect', transect_id: tid, ...(cr || tf.properties) }),
        });
      });
    }

    const filterMatch = (sensor: string, dateStr: string) => {
      if (sensorFilter !== 'all' && !sensor.toLowerCase().includes(sensorFilter)) return false;
      if (dateFilter && !dateStr.startsWith(dateFilter)) return false;
      return true;
    };

    if (showArchiveShorelines && archiveDetail?.shorelines) {
      archiveDetail.shorelines.forEach((item: any, idx: number) => {
        const props = item.geojson?.features?.[0]?.properties || {};
        if (!filterMatch(props.sensor || '', props.date || '')) return;
        layers.push({
          id: `arch-shl-${idx}`,
          data: item.geojson,
          color: props.sensor === 'sentinel-2' ? '#06b6d4' : '#3b82f6',
          weight: 2.5,
          label: `Archive Shoreline: ${props.scene_id} (${props.date})`,
          onFeatureClick: (f) => setInspectedFeature({ layer: 'Path C Archive Shoreline', ...f.properties }),
        });
      });
    }

    if (showOperationalShorelines) {
      opShorelines.forEach((sh) => {
        if (!sh.geojson || !filterMatch(sh.sensor, sh.acquisition_date)) return;
        layers.push({
          id: `op-shl-${sh.id}`,
          data: sh.geojson,
          color: '#10b981',
          weight: 3,
          label: `Operational Shoreline: ${sh.scene_id} (${sh.acquisition_date}) · ${sh.n_direct_crossings} direct / ${sh.n_bridged_positions} bridged`,
          onFeatureClick: (f) =>
            setInspectedFeature({
              layer: 'Operational Extracted Shoreline',
              id: sh.id,
              direct_crossings: sh.n_direct_crossings,
              bridged_positions: sh.n_bridged_positions,
              pct_bridged: sh.pct_bridged,
              ...f.properties,
            }),
        });
      });
    }

    return layers;
  }, [studyAreas, siteId, showAois, showFootprints, scenes, showBaselines, baselinesData, archiveAois,
    showTransects, archiveDetail, sensorFilter, dateFilter, showArchiveShorelines, showOperationalShorelines, opShorelines]);

  const markers = useMemo<MapMarker[]>(() => studyAreas.map((s) => ({
    id: s.id,
    name: `${s.id} · ${s.name}`,
    lat: s.latitude,
    lon: s.longitude,
    subtitle: s.environment_type,
    selected: s.id === siteId,
    confirmed: Boolean(s.suitability_confirmed),
  })), [studyAreas, siteId]);

  const layerState: Record<string, [boolean, (v: boolean) => void]> = {
    aois: [showAois, setShowAois],
    baselines: [showBaselines, setShowBaselines],
    transects: [showTransects, setShowTransects],
    archive: [showArchiveShorelines, setShowArchiveShorelines],
    operational: [showOperationalShorelines, setShowOperationalShorelines],
    footprints: [showFootprints, setShowFootprints],
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Geospatial inspection</p>
          <h2 className="ss-page-title mt-1">Coastal map</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Verified Path C baselines, transects, archive shorelines, operational extractions and scene footprints on one
            canvas. Every feature carries its provenance into the inspector.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Study area"
            value={siteId}
            onChange={(e) => {
              setSiteId(e.target.value);
              onSelectLocation(e.target.value);
            }}
            className="ss-select h-9 w-auto text-[12px]"
          >
            {studyAreas.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} · {s.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Sensor filter"
            value={sensorFilter}
            onChange={(e) => setSensorFilter(e.target.value)}
            className="ss-select h-9 w-auto text-[12px]"
          >
            <option value="all">All sensors</option>
            <option value="sentinel">Sentinel-2</option>
            <option value="landsat">Landsat</option>
          </select>
          <input
            type="text"
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            placeholder="YYYY or YYYY-MM"
            aria-label="Date prefix filter"
            className="ss-input h-9 w-36 font-mono text-[12px]"
          />
          <button
            type="button"
            onClick={() => setBasemap((b) => (b === 'satellite' ? 'osm' : 'satellite'))}
            className="ss-btn ss-btn-secondary h-9"
          >
            <MapPin className="h-3.5 w-3.5" />
            {basemap === 'satellite' ? 'Satellite' : 'OSM'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-9">
          <div className="ss-card overflow-hidden p-1.5">
            <LeafletMap
              center={center}
              zoom={12}
              heightClass="h-[clamp(260px,50dvh,420px)] md:h-[520px] xl:h-[600px]"
              basemap={basemap}
              markers={markers}
              geoJsonLayers={geoJsonLayers}
              onSelectMarker={(id) => {
                setSiteId(id);
                onSelectLocation(id);
              }}
            />
          </div>
        </div>

        <div className="space-y-4 xl:col-span-3">
          <section className="ss-card p-4">
            <h3 className="ss-section-title flex items-center gap-2">
              <Layers className="h-4 w-4 text-[var(--sea)]" />
              Map layers
            </h3>
            <div className="mt-3 space-y-2.5">
              {LAYER_ROWS.map((l) => {
                const [state, set] = layerState[l.key];
                return (
                  <label key={l.key} className="flex cursor-pointer items-center justify-between gap-2">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className={`h-2.5 w-2.5 shrink-0 rounded-sm ${l.swatch}`} aria-hidden="true" />
                      <span className="min-w-0">
                        <span className="block truncate text-[12px] text-[var(--text)]">{l.label}</span>
                        <span className="block text-[10px] text-[var(--faint)]">{l.hint}</span>
                      </span>
                    </span>
                    <input
                      type="checkbox"
                      checked={state}
                      onChange={(e) => set(e.target.checked)}
                      className="h-4 w-4 accent-[var(--sea)]"
                    />
                  </label>
                );
              })}
            </div>
          </section>

          <section className="ss-card p-4">
            <p className="ss-eyebrow mb-2">Transect legend</p>
            <div className="space-y-1.5 text-[11px] text-[var(--muted)]">
              {[
                ['bg-rose-600', 'Detectable erosion'],
                ['bg-teal-600', 'Detectable accretion'],
                ['bg-amber-600', 'Inconclusive / coarse baseline'],
                ['bg-slate-400', 'No detectable change'],
              ].map(([swatch, label]) => (
                <p key={label} className="flex items-center gap-2">
                  <span className={`inline-block h-2 w-2 rounded-full ${swatch}`} aria-hidden="true" />
                  {label}
                </p>
              ))}
            </div>
          </section>

          <section className="ss-card p-4">
            <h3 className="ss-section-title mb-2 flex items-center gap-2">
              <Search className="h-3.5 w-3.5 text-[var(--sea)]" />
              Feature inspector
            </h3>
            {!inspectedFeature ? (
              <p className="text-[11.5px] leading-relaxed text-[var(--muted)]">
                Click any AOI, baseline, transect or shoreline on the map to inspect its provenance.
              </p>
            ) : (
              <pre className="max-h-64 overflow-x-auto whitespace-pre-wrap rounded-[10px] border border-[var(--line)] bg-[#f8fafc] p-2.5 font-mono text-[10.5px] leading-relaxed text-[var(--text)]">
                {JSON.stringify(inspectedFeature, null, 2)}
              </pre>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
