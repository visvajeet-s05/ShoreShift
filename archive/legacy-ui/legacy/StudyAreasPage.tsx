import { useEffect, useState, type FormEvent } from 'react';
import { CheckCircle2, MapPin, Plus, Upload } from 'lucide-react';
import { api } from '../api/client';
import { LeafletMap } from '../components/LeafletMap';
import type { CoastalEnvironment, StudyArea } from '../types/shoreshift';
import type { ToastNotification } from '../components/NotificationStack';

interface StudyAreasPageProps {
  studyAreas: StudyArea[];
  selectedLocationId: string;
  onSelectLocation: (id: string) => void;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  onRefresh: () => void;
}

const ENV_TYPES: CoastalEnvironment[] = [
  'Sandy coastline',
  'Urban or engineered coastline',
  'River-mouth coastline',
];

export function StudyAreasPage({
  studyAreas,
  selectedLocationId,
  onSelectLocation,
  onNotify,
  onRefresh,
}: StudyAreasPageProps) {
  const initialId =
    selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)
      ? selectedLocationId
      : studyAreas[0]?.id || '';
  const [selectedId, setSelectedId] = useState<string>(initialId);

  useEffect(() => {
    if (selectedLocationId !== 'all' && studyAreas.some((s) => s.id === selectedLocationId)) {
      setSelectedId(selectedLocationId);
    }
  }, [selectedLocationId, studyAreas]);

  const selected = studyAreas.find((s) => s.id === selectedId) || studyAreas[0] || null;

  const [newName, setNewName] = useState('');
  const [newLat, setNewLat] = useState('12.9500');
  const [newLon, setNewLon] = useState('80.2600');
  const [newEnv, setNewEnv] = useState<CoastalEnvironment>('Sandy coastline');
  const [newSlope, setNewSlope] = useState('');
  const [newSlopeUnc, setNewSlopeUnc] = useState('');
  const [newNotes, setNewNotes] = useState('');
  const [saving, setSaving] = useState(false);

  const [editSlope, setEditSlope] = useState('');
  const [editSlopeUnc, setEditSlopeUnc] = useState('');
  const [editNotes, setEditNotes] = useState('');

  useEffect(() => {
    if (selected) {
      setEditSlope(selected.beach_slope_deg !== null ? String(selected.beach_slope_deg) : '');
      setEditSlopeUnc(selected.slope_uncertainty_deg !== null ? String(selected.slope_uncertainty_deg) : '');
      setEditNotes(selected.researcher_notes || '');
    }
  }, [selected?.id]);

  const selectArea = (area: StudyArea) => {
    setSelectedId(area.id);
    onSelectLocation(area.id);
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.createStudyArea({
        name: newName,
        latitude: Number(newLat),
        longitude: Number(newLon),
        environment_type: newEnv,
        beach_slope_deg: newSlope ? Number(newSlope) : null,
        slope_uncertainty_deg: newSlopeUnc ? Number(newSlopeUnc) : null,
        researcher_notes: newNotes || null,
      });
      setNewName('');
      setNewNotes('');
      onNotify({
        type: 'success',
        title: 'Study Location Created',
        message: `"${res.studyArea.name}" saved (awaiting researcher suitability confirmation).`,
      });
      onRefresh();
      selectArea(res.studyArea);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Failed to Add Location', message: err.message });
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmToggle = async (area: StudyArea) => {
    try {
      await api.updateStudyArea(area.id, {
        suitability_confirmed: area.suitability_confirmed ? 0 : 1,
        beach_slope_deg: editSlope !== '' ? Number(editSlope) : area.beach_slope_deg,
        slope_uncertainty_deg: editSlopeUnc !== '' ? Number(editSlopeUnc) : area.slope_uncertainty_deg,
        researcher_notes: editNotes || area.researcher_notes,
      });
      onNotify({
        type: 'success',
        title: area.suitability_confirmed ? 'Confirmation Revoked' : 'Suitability Confirmed',
        message: area.suitability_confirmed
          ? `"${area.name}" marked as awaiting confirmation.`
          : `"${area.name}" confirmed for research analysis.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Update Failed', message: err.message });
    }
  };

  const handleBoundaryUpload = async (file: File | null) => {
    if (!file || !selected) return;
    try {
      await api.uploadStudyAreaBoundary(selected.id, file);
      onNotify({
        type: 'success',
        title: 'AOI Boundary Updated',
        message: `Uploaded "${file.name}" for ${selected.name}.`,
      });
      onRefresh();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Boundary Upload Failed', message: err.message });
    }
  };

  const parsedBoundaries = studyAreas
    .filter((a) => a.boundary_geojson)
    .map((a) => {
      try {
        return {
          id: a.id,
          data: JSON.parse(a.boundary_geojson!),
          color: a.id === selected?.id ? '#0d9488' : '#0284c7',
          fillOpacity: a.id === selected?.id ? 0.22 : 0.08,
        };
      } catch {
        return null;
      }
    })
    .filter(Boolean) as any[];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">Study Area Management — Tamil Nadu Coast</h1>
        <p className="text-sm text-slate-600 mt-1">
          Initial suggested sites (Marina Beach, Mahabalipuram, Adyar River Mouth) remain unconfirmed until you review their AOI boundaries, field slope metadata, and confirm coastal suitability.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white border border-slate-200 rounded p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Registered Coastal Sites ({studyAreas.length})</h2>
            <div className="divide-y divide-slate-100 border border-slate-200 rounded">
              {studyAreas.map((area) => (
                <button
                  key={area.id}
                  type="button"
                  onClick={() => selectArea(area)}
                  className={`w-full text-left px-3.5 py-3 transition-colors ${
                    selected?.id === area.id ? 'bg-teal-50/60' : 'hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-900">{area.name}</span>
                    <span
                      className={`text-xs font-mono whitespace-nowrap shrink-0 ${
                        area.suitability_confirmed ? 'text-teal-700' : 'text-amber-700'
                      }`}
                    >
                      {area.suitability_confirmed ? 'Confirmed' : 'Unconfirmed'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {area.environment_type} · <span className="font-mono">{area.latitude.toFixed(4)}°N, {area.longitude.toFixed(4)}°E</span>
                  </p>
                </button>
              ))}
            </div>
          </div>

          {selected && (
            <div className="bg-white border border-slate-200 rounded p-5 space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">{selected.name}</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {selected.environment_type} · {selected.suitability_confirmed ? 'Confirmed by Researcher' : 'Pending Researcher Confirmation'}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleConfirmToggle(selected)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded whitespace-nowrap shrink-0 ${
                    selected.suitability_confirmed
                      ? 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      : 'bg-teal-700 text-white hover:bg-teal-800'
                  }`}
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {selected.suitability_confirmed ? 'Revoke Confirmation' : 'Confirm Suitability'}
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs">
                  <span className="text-slate-600 font-medium">Beach Slope β (deg)</span>
                  <input
                    type="number"
                    step="0.1"
                    value={editSlope}
                    onChange={(e) => setEditSlope(e.target.value)}
                    placeholder="Not measured"
                    className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
                  />
                </label>
                <label className="block text-xs">
                  <span className="text-slate-600 font-medium">Slope Uncertainty σ_β (deg)</span>
                  <input
                    type="number"
                    step="0.05"
                    value={editSlopeUnc}
                    onChange={(e) => setEditSlopeUnc(e.target.value)}
                    placeholder="Not measured"
                    className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded font-mono text-xs"
                  />
                </label>
              </div>

              <label className="block text-xs">
                <span className="text-slate-600 font-medium">Researcher Suitability Notes</span>
                <textarea
                  rows={2}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  placeholder="Document geomorphological context..."
                  className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded text-xs"
                />
              </label>

              <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 rounded text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer">
                  <Upload className="w-3.5 h-3.5" />
                  Upload AOI GeoJSON / Shapefile ZIP
                  <input
                    type="file"
                    accept=".geojson,.json,.zip"
                    className="hidden"
                    onChange={(e) => handleBoundaryUpload(e.target.files?.[0] || null)}
                  />
                </label>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await api.updateStudyArea(selected.id, {
                        beach_slope_deg: editSlope !== '' ? Number(editSlope) : null,
                        slope_uncertainty_deg: editSlopeUnc !== '' ? Number(editSlopeUnc) : null,
                        researcher_notes: editNotes || null,
                      });
                      onNotify({
                        type: 'success',
                        title: 'Site Metadata Saved',
                        message: `Updated slope and notes for ${selected.name}.`,
                      });
                      onRefresh();
                    } catch (err: any) {
                      onNotify({ type: 'error', title: 'Save Failed', message: err.message });
                    }
                  }}
                  className="px-3 py-1.5 bg-slate-900 text-white text-xs font-medium rounded hover:bg-slate-800"
                >
                  Save Site Metadata
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-6">
          <div className="bg-white border border-slate-200 rounded p-5">
            <div className="flex items-center justify-between gap-3 mb-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Study Area Boundaries Map</h2>
                <p className="text-xs text-slate-500">Click anywhere on the map to populate Latitude / Longitude for a new location</p>
              </div>
              <MapPin className="w-4 h-4 text-teal-700" />
            </div>
            <LeafletMap
              center={selected ? [selected.latitude, selected.longitude] : [12.84, 80.24]}
              zoom={selected ? 12 : 9}
              heightClass="h-80"
              geoJsonLayers={parsedBoundaries}
              markers={studyAreas.map((a) => ({
                id: a.id,
                name: a.name,
                lat: a.latitude,
                lon: a.longitude,
                subtitle: a.environment_type,
                confirmed: Boolean(a.suitability_confirmed),
                selected: selected?.id === a.id,
              }))}
              onSelectMarker={(id) => {
                const found = studyAreas.find((s) => s.id === id);
                if (found) selectArea(found);
              }}
              onMapClick={(lat, lon) => {
                setNewLat(String(lat));
                setNewLon(String(lon));
              }}
            />
          </div>

          <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Plus className="w-4 h-4 text-teal-700" />
              Add New Tamil Nadu Study Location
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="block text-xs sm:col-span-2">
                <span className="text-slate-700 font-medium">Location Name</span>
                <input
                  required
                  type="text"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g., Ennore Creek, North Chennai"
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs"
                />
              </label>
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Latitude (°N)</span>
                <input
                  required
                  type="number"
                  step="0.0001"
                  value={newLat}
                  onChange={(e) => setNewLat(e.target.value)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
                />
              </label>
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Longitude (°E)</span>
                <input
                  required
                  type="number"
                  step="0.0001"
                  value={newLon}
                  onChange={(e) => setNewLon(e.target.value)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
                />
              </label>
              <label className="block text-xs">
                <span className="text-slate-700 font-medium">Coastal Environment Type</span>
                <select
                  value={newEnv}
                  onChange={(e) => setNewEnv(e.target.value as CoastalEnvironment)}
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs bg-white"
                >
                  {ENV_TYPES.map((env) => (
                    <option key={env} value={env}>{env}</option>
                  ))}
                </select>
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="block text-xs">
                  <span className="text-slate-700 font-medium">Slope β (deg)</span>
                  <input
                    type="number"
                    step="0.1"
                    value={newSlope}
                    onChange={(e) => setNewSlope(e.target.value)}
                    placeholder="Optional"
                    className="mt-1 w-full px-2.5 py-2 border border-slate-300 rounded font-mono text-xs"
                  />
                </label>
                <label className="block text-xs">
                  <span className="text-slate-700 font-medium">σ_β (deg)</span>
                  <input
                    type="number"
                    step="0.05"
                    value={newSlopeUnc}
                    onChange={(e) => setNewSlopeUnc(e.target.value)}
                    placeholder="Optional"
                    className="mt-1 w-full px-2.5 py-2 border border-slate-300 rounded font-mono text-xs"
                  />
                </label>
              </div>
              <label className="block text-xs sm:col-span-2">
                <span className="text-slate-700 font-medium">Notes</span>
                <input
                  type="text"
                  value={newNotes}
                  onChange={(e) => setNewNotes(e.target.value)}
                  placeholder="Coastal geomorphology or engineering structures..."
                  className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs"
                />
              </label>
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 bg-teal-700 text-white text-xs font-semibold rounded hover:bg-teal-800 disabled:opacity-50"
              >
                {saving ? 'Saving Location...' : 'Add Study Location'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
