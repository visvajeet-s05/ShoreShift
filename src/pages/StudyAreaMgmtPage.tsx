import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { CheckCircle2, MapPin, PenTool, Plus, Save, Upload } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap } from '../components/LeafletMap';
import type { ToastNotification } from '../components/NotificationStack';
import type { StudyAreaItem } from '../types/shoreshift';

interface StudyAreaMgmtPageProps {
  canEdit: boolean;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onSelectLocation: (id: string) => void;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

function Toggle({
  checked,
  onChange,
  label,
  hint,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  hint: string;
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-[10px] border border-[var(--line)] px-3 py-2.5">
      <span>
        <span className="block text-[11.5px] font-semibold text-[var(--text)]">{label}</span>
        <span className="block text-[10px] text-[var(--faint)]">{hint}</span>
      </span>
      <span className="relative inline-flex">
        <input type="checkbox" className="peer sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        <span className="h-5 w-9 rounded-full bg-[#d5dee7] transition peer-checked:bg-[var(--sea)]" />
        <span className="absolute left-0.5 top-0.5 h-4 w-4 rounded-full bg-white shadow-sm transition peer-checked:translate-x-4" />
      </span>
    </label>
  );
}

export function StudyAreaMgmtPage({ canEdit,
  studyAreas,
  selectedLocationId,
  onSelectLocation,
  onNotify,
  onRefresh,
}: StudyAreaMgmtPageProps) {
  const [selectedId, setSelectedId] = useState<string>(
    selectedLocationId !== 'all' ? selectedLocationId : studyAreas[0]?.id || ''
  );
  const selected = studyAreas.find((s) => s.id === selectedId) || studyAreas[0] || null;

  const [newName, setNewName] = useState('');
  const [newEnv, setNewEnv] = useState('Sandy coastline');
  const [newLat, setNewLat] = useState('12.78');
  const [newLon, setNewLon] = useState('80.25');
  const [drawMode, setDrawMode] = useState(false);
  const [drawnVertices, setDrawnVertices] = useState<[number, number][]>([]);
  const [creating, setCreating] = useState(false);

  const [monEnabled, setMonEnabled] = useState(true);
  const [autoProcess, setAutoProcess] = useState(false);
  const [maxCloud, setMaxCloud] = useState('30');
  const [minCov, setMinCov] = useState('0.95');
  const [minCross, setMinCross] = useState('0.50');
  const [maxBridge, setMaxBridge] = useState('30');
  const [schedMins, setSchedMins] = useState('360');
  const [priority, setPriority] = useState('5');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (selectedLocationId !== 'all') setSelectedId(selectedLocationId);
  }, [selectedLocationId]);

  useEffect(() => {
    if (selected?.aoi) {
      setMonEnabled(selected.aoi.monitoring_enabled);
      setAutoProcess(selected.aoi.auto_process);
      setMaxCloud(String(selected.aoi.max_cloud_pct));
      setMinCov(String(selected.aoi.min_aoi_coverage));
      setMinCross(String(selected.aoi.min_crossings_frac));
      setMaxBridge(String(selected.aoi.max_bridge_m));
      setSchedMins(String(selected.aoi.schedule_interval_minutes));
      setPriority(String(selected.aoi.processing_priority));
    }
  }, [selected?.id]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      let boundaryGeojson: any = undefined;
      if (drawnVertices.length >= 3) {
        const ring = [...drawnVertices, drawnVertices[0]].map(([lat, lon]) => [lon, lat]);
        boundaryGeojson = {
          type: 'Feature',
          properties: { name: newName.trim() },
          geometry: { type: 'Polygon', coordinates: [ring] },
        };
      }
      const res = await api.createStudyArea({
        name: newName,
        environment_type: newEnv,
        latitude: Number(newLat),
        longitude: Number(newLon),
        boundary_geojson: boundaryGeojson,
      });
      setNewName('');
      setDrawnVertices([]);
      setDrawMode(false);
      onNotify({ type: 'success', title: 'Study area created', message: `Registered ${res.study_area.name}.` });
      onRefresh();
      setSelectedId(res.study_area.id);
      onSelectLocation(res.study_area.id);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'AOI creation failed', message: err.message });
    } finally {
      setCreating(false);
    }
  };

  const handleSaveMonitoring = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      await api.updateStudyArea(selected.id, {
        monitoring_enabled: monEnabled,
        auto_process: autoProcess,
        max_cloud_pct: Number(maxCloud),
        min_aoi_coverage: Number(minCov),
        min_crossings_frac: Number(minCross),
        max_bridge_m: Number(maxBridge),
        schedule_interval_minutes: Number(schedMins),
        processing_priority: Number(priority),
      });
      onNotify({ type: 'success', title: 'Monitoring config saved', message: `Updated ${selected.name} monitoring policy.` });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Update failed', message: err.message });
    } finally {
      setSaving(false);
    }
  };

  const handleValidate = async () => {
    if (!selected) return;
    try {
      const res = await api.validateAoi(selected.id);
      if (res.valid) {
        onNotify({
          type: 'success',
          title: 'AOI topology valid',
          message: `Valid polygon (~${res.approx_area_km2} km²) in EPSG:4326.`,
        });
      } else {
        onNotify({ type: 'error', title: 'AOI validation failed', message: (res.errors || []).join('; ') });
      }
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Validation error', message: err.message });
    }
  };

  const handleUpload = async (file: File | null) => {
    if (!file || !selected) return;
    try {
      await api.uploadAoiBoundary(selected.id, file);
      onNotify({ type: 'success', title: 'AOI boundary updated', message: `Loaded ${file.name} into ${selected.name}.` });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Boundary upload rejected', message: err.message });
    }
  };

  const geoJsonLayers = useMemo(() => studyAreas
    .filter((a) => a.boundary_geojson)
    .map((a) => {
      try {
        return {
          id: a.id,
          data: JSON.parse(a.boundary_geojson!),
          color: a.id === selected?.id ? '#0d9488' : '#0284c7',
          fillOpacity: a.id === selected?.id ? 0.2 : 0.08,
        };
      } catch {
        return null;
      }
    })
    .filter((layer) => layer !== null), [studyAreas, selected?.id]);

  const field = (label: string, value: string, set: (v: string) => void, step?: string) => (
    <label className="block">
      <span className="ss-label">{label}</span>
      <input
        type="number"
        step={step}
        value={value}
        onChange={(e) => set(e.target.value)}
        className="ss-input h-8 font-mono text-[12px]"
      />
    </label>
  );

  return (
    <div className="space-y-5">
      <div>
        <p className="ss-eyebrow">Configuration</p>
        <h2 className="ss-page-title mt-1">Study areas &amp; AOI policies</h2>
        <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[var(--muted)]">
          Manage the frozen S1–S4 Path C sites and operator-created coastal corridors, upload GeoJSON / GeoPackage
          boundaries or draw them on the map, and set the discovery and processing policy for each site.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="space-y-4 xl:col-span-5">
          <section className="ss-card p-4">
            <div className="mb-2.5 flex items-center justify-between">
              <h3 className="ss-section-title">Registered sites</h3>
              <span className="ss-chip">{studyAreas.length}</span>
            </div>
            <div className="max-h-64 divide-y divide-[#eef2f6] overflow-y-auto rounded-[10px] border border-[var(--line)]">
              {studyAreas.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    setSelectedId(s.id);
                    onSelectLocation(s.id);
                  }}
                  className={`w-full px-3 py-2.5 text-left transition-colors ${
                    selected?.id === s.id ? 'bg-[var(--sea-tint)]/70' : 'hover:bg-[#f9fbfc]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[12px] font-semibold text-[var(--text)]">
                      <span className="font-mono text-[10.5px] text-[var(--sea-dark)]">{s.id}</span>
                      <span className="mx-1.5 text-[var(--faint)]">·</span>
                      {s.name}
                    </span>
                    <span className={s.aoi?.monitoring_enabled ? 'ss-chip ss-chip-ok shrink-0' : 'ss-chip shrink-0'}>
                      {s.aoi?.monitoring_enabled ? 'ACTIVE' : 'PAUSED'}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[10.5px] text-[var(--faint)]">
                    {s.environment_type} · {s.aoi?.baseline_stage ? `baseline ${s.aoi.baseline_stage}` : 'custom AOI'}
                  </p>
                </button>
              ))}
            </div>
          </section>

          {selected && (
            <section className="ss-card p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="ss-section-title truncate">{selected.name}</h3>
                  <p className="mt-0.5 font-mono text-[10px] text-[var(--faint)]">
                    {selected.latitude.toFixed(4)}°N, {selected.longitude.toFixed(4)}°E · baseline{' '}
                    {selected.baseline?.baseline_type || 'pending'}
                    {selected.baseline?.fallback_used ? ' · COARSE FALLBACK' : ''}
                  </p>
                </div>
                <button type="button" onClick={handleValidate} className="ss-btn ss-btn-secondary ss-btn-sm shrink-0">
                  <CheckCircle2 className="h-3 w-3 text-[var(--sea)]" />
                  Validate
                </button>
              </div>

              {selected.baseline?.fallback_reason && (
                <p className="mt-2.5 rounded-[10px] border border-amber-200 bg-[var(--warn-tint)] px-3 py-2 text-[11px] leading-relaxed text-[#7c4405]">
                  Fallback provenance: {selected.baseline.fallback_reason}
                </p>
              )}

              <fieldset disabled={!canEdit}>
              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                <Toggle checked={monEnabled} onChange={setMonEnabled} label="Monitoring active" hint="scheduler includes this AOI" />
                <Toggle checked={autoProcess} onChange={setAutoProcess} label="Auto-process new" hint="queue eligible new scenes" />
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2.5">
                {field('Max cloud %', maxCloud, setMaxCloud)}
                {field('Min AOI coverage', minCov, setMinCov, '0.05')}
                {field('Min crossings frac', minCross, setMinCross, '0.05')}
                {field('Max bridge (m)', maxBridge, setMaxBridge)}
                {field('Schedule (min)', schedMins, setSchedMins)}
                {field('Priority (1 = high)', priority, setPriority)}
              </div>

              <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-3">
                <label className="ss-btn ss-btn-secondary cursor-pointer">
                  <Upload className="h-3.5 w-3.5" />
                  Upload GeoJSON / .gpkg
                  <input
                    type="file"
                    accept=".geojson,.json,.gpkg"
                    className="sr-only"
                    onChange={(e) => handleUpload(e.target.files?.[0] || null)}
                  />
                </label>
                <button type="button" disabled={saving} onClick={handleSaveMonitoring} className="ss-btn ss-btn-primary">
                  <Save className="h-3.5 w-3.5" />
                  {saving ? 'Saving…' : 'Save monitoring config'}
                </button>
              </div>
              </fieldset>
            </section>
          )}

          {!studyAreas.length && <p role="status" className="ss-inset p-3 text-sm">The Path C sites (S1–S4) will appear after the original archive and study-area records are restored.</p>}
          {!canEdit && <p role="status" className="ss-inset p-3 text-sm">Your account has read-only access to study areas.</p>}
          {canEdit && <form onSubmit={handleCreate} className="ss-card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="ss-section-title">Create coastal AOI</h3>
              <button
                type="button"
                onClick={() => {
                  setDrawMode((d) => !d);
                  setDrawnVertices([]);
                }}
                className={`ss-btn ss-btn-sm ${drawMode ? 'ss-btn-danger' : 'ss-btn-secondary'}`}
              >
                <PenTool className="h-3 w-3" />
                {drawMode ? `Drawing (${drawnVertices.length} pts)` : 'Draw on map'}
              </button>
            </div>
            {drawMode && <p role="status" className="mb-3 text-xs text-[var(--muted)]">Select at least three points on the map to create a boundary.</p>}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="col-span-2">
                <label htmlFor="aoi-name" className="ss-label">
                  Site name
                </label>
                <input
                  id="aoi-name"
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Nagapattinam North"
                  className="ss-input h-8"
                />
              </div>
              <div className="col-span-2">
                <label htmlFor="aoi-env" className="ss-label">
                  Environment type
                </label>
                <select id="aoi-env" value={newEnv} onChange={(e) => setNewEnv(e.target.value)} className="ss-select h-8">
                  <option value="Sandy coastline">Sandy coastline</option>
                  <option value="Urban or engineered coastline">Urban or engineered coastline</option>
                  <option value="River-mouth coastline">River-mouth coastline</option>
                  <option value="deltaic/estuarine">Deltaic / estuarine</option>
                  <option value="mixed/low-energy">Mixed / low-energy</option>
                </select>
              </div>
              <div>
                <label htmlFor="aoi-lat" className="ss-label">
                  Latitude
                </label>
                <input
                  id="aoi-lat"
                  type="number" min={-90} max={90} required
                  step="0.0001"
                  value={newLat}
                  onChange={(e) => setNewLat(e.target.value)}
                  className="ss-input h-8 font-mono text-[12px]"
                />
              </div>
              <div>
                <label htmlFor="aoi-lon" className="ss-label">
                  Longitude
                </label>
                <input
                  id="aoi-lon"
                  type="number" min={-180} max={180} required
                  step="0.0001"
                  value={newLon}
                  onChange={(e) => setNewLon(e.target.value)}
                  className="ss-input h-8 font-mono text-[12px]"
                />
              </div>
            </div>
            <button type="submit" disabled={creating} className="ss-btn ss-btn-primary mt-3 w-full">
              <Plus className="h-3.5 w-3.5" />
              {creating ? 'Registering…' : drawnVertices.length >= 3 ? 'Save drawn polygon AOI' : 'Create study area'}
            </button>
          </form>}
        </div>

        <div className="xl:col-span-7">
          <div className="ss-card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-4 py-2.5">
              <span className="ss-section-title inline-flex items-center gap-1.5">
                <MapPin className="h-4 w-4 text-[var(--sea)]" />
                AOI footprint &amp; drawing canvas
              </span>
              {drawMode ? (
                <span className="ss-chip ss-chip-warn">click map to add vertices · {drawnVertices.length} added</span>
              ) : (
                <span className="ss-chip">EPSG:4326</span>
              )}
            </div>
            <div className="p-2">
              <LeafletMap
                center={selected ? [selected.latitude, selected.longitude] : [10.8, 79.4]}
                zoom={selected ? 11 : 7}
                heightClass="h-[580px]"
                geoJsonLayers={geoJsonLayers}
                drawPolygonCoords={drawnVertices}
                markers={studyAreas.map((s) => ({
                  id: s.id,
                  name: `${s.id} · ${s.name}`,
                  lat: s.latitude,
                  lon: s.longitude,
                  selected: s.id === selected?.id,
                  confirmed: Boolean(s.suitability_confirmed),
                }))}
                onSelectMarker={(id) => {
                  if (!drawMode) {
                    setSelectedId(id);
                    onSelectLocation(id);
                  }
                }}
                onMapClick={(lat, lon) => {
                  if (drawMode) {
                    setDrawnVertices((prev) => [...prev, [lat, lon]]);
                  } else {
                    setNewLat(String(lat));
                    setNewLon(String(lon));
                  }
                }}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
