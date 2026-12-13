import { useCallback, useEffect, useState } from 'react';
import { Download, FileText, FolderOpen, RefreshCw, ShieldCheck } from 'lucide-react';
import { api, getStoredToken } from '../api/client';
import type { StudyAreaItem } from '../types/shoreshift';
import type { ToastNotification } from '../components/NotificationStack';

interface ExportsPageProps {
  canExport: boolean;
  studyAreas: StudyAreaItem[];
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

const FORMATS: Array<{ id: string; label: string; hint: string; ext: string }> = [
  { id: 'geojson', label: 'Shoreline GeoJSON', hint: 'Vector shorelines as a FeatureCollection', ext: '.geojson' },
  { id: 'gpkg', label: 'Shoreline GeoPackage', hint: 'OGC GeoPackage with WGS84 geometry', ext: '.gpkg' },
  { id: 'transect_csv', label: 'Transect CSV', hint: 'Per-transect crossings, gaps and flags', ext: '.csv' },
  { id: 'comparison_csv', label: 'Comparison CSV', hint: 'Cross-sensor pairs and statistics', ext: '.csv' },
  { id: 'change_csv', label: 'Change CSV', hint: 'Displacement by transect', ext: '.csv' },
  { id: 'processing_json', label: 'Processing JSON', hint: 'Job and stage execution record', ext: '.json' },
  { id: 'qc_report', label: 'Quality-control report', hint: 'Warnings and reliability outcomes', ext: '.json' },
  { id: 'site_summary', label: 'Site summary report', hint: 'Aggregated site statistics', ext: '.json' },
];

const fmtBytes = (n: number | null | undefined) =>
  n === null || n === undefined
    ? '—'
    : n > 1024 * 1024
      ? `${(n / 1024 / 1024).toFixed(1)} MB`
      : `${(n / 1024).toFixed(1)} KB`;

export function ExportsPage({ canExport, studyAreas, selectedLocationId, onNotify }: ExportsPageProps) {
  const [exports, setExports] = useState<any[]>([]);
  const [artifacts, setArtifacts] = useState<any[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [site, setSite] = useState(selectedLocationId === 'all' ? '' : selectedLocationId);

  const load = useCallback(async () => {
    try {
      const r = await api.getExports();
      setExports(r.exports);
      setArtifacts(r.artifacts);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Export list failed', message: err.message });
    }
  }, [onNotify]);

  useEffect(() => {
    load();
  }, [load]);

  const generate = async (format: string) => {
    setBusy(format);
    try {
      const r = await api.generateExport({
        export_format: format,
        study_area_id: site || undefined,
        include_archive: true,
      });
      onNotify({ type: 'success', title: 'Export generated', message: r.export?.filename || format });
      await load();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Export failed', message: err.message });
    } finally {
      setBusy(null);
    }
  };

  const download = async (url: string, filename: string) => {
    try {
      const token = getStoredToken();
      const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const href = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = href;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(href);
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Download failed', message: err.message });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Outputs</p>
          <h2 className="ss-page-title mt-1">Reports &amp; exports</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Generated from stored results only. Every completed file carries a SHA-256 checksum and remains
            downloadable from history.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Export scope"
            value={site}
            onChange={(e) => setSite(e.target.value)}
            className="ss-select h-9 w-auto text-[12px]"
          >
            <option value="">All sites</option>
            {studyAreas.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} — {s.name}
              </option>
            ))}
          </select>
          <button type="button" onClick={load} className="ss-btn ss-btn-secondary">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>
      {!canExport && <p role="status" className="ss-inset p-3 text-sm">Your account can download existing exports. Generating files requires export permission.</p>}

      <section>
        <div className="mb-2.5 flex items-center justify-between">
          <h3 className="ss-section-title">Generate a format</h3>
          <span className="ss-chip">
            <ShieldCheck className="h-3 w-3" />
            checksum verified
          </span>
        </div>
        <p className="mb-3 text-xs text-[var(--muted)]">
          Exports include the records available for the selected scope. Shoreline and transect files draw from
          extractions, comparison and change CSVs draw from their respective analyses, and Processing JSON draws
          from jobs. Quality and site reports summarize records available at generation time.
        </p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {FORMATS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => generate(f.id)}
              disabled={!canExport || busy !== null}
              className="ss-card-interactive group p-3.5 text-left disabled:cursor-wait disabled:opacity-60"
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-[12.5px] font-semibold text-[var(--ink)]">{f.label}</p>
                <span className="rounded-md border border-[var(--line)] bg-[#f7fafb] px-1.5 py-0.5 font-mono text-[9.5px] text-[var(--faint)]">
                  {f.ext}
                </span>
              </div>
              <p className="mt-1 text-[11px] leading-snug text-[var(--muted)]">{f.hint}</p>
              <p className="mt-2.5 inline-flex items-center gap-1 font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[var(--sea-dark)]">
                <Download className="h-3 w-3" />
                {busy === f.id ? 'generating…' : 'generate'}
              </p>
            </button>
          ))}
        </div>
      </section>

      <section className="ss-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title inline-flex items-center gap-2">
            <FileText className="h-4 w-4 text-[var(--sea)]" />
            Export history
          </h3>
          <span className="ss-chip">{exports.length} files</span>
        </div>
        <div className="ss-table-wrap !rounded-none !border-0 max-h-[420px]">
          <table className="ss-table">
            <thead>
              <tr>
                <th>Created (UTC)</th>
                <th>Format</th>
                <th>Scope</th>
                <th>Status</th>
                <th>File</th>
                <th className="num">Size</th>
                <th>SHA-256</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {exports.map((e) => (
                <tr key={e.id}>
                  <td className="whitespace-nowrap font-mono text-[10.5px]">
                    {String(e.created_at || '').slice(0, 19).replace('T', ' ')}
                  </td>
                  <td className="whitespace-nowrap font-mono text-[10.5px]">{e.export_format}</td>
                  <td className="font-mono text-[10.5px]">{e.study_area_id || 'ALL'}</td>
                  <td>
                    <span className={e.status === 'COMPLETED' ? 'ss-chip ss-chip-ok' : 'ss-chip'}>{e.status}</span>
                  </td>
                  <td className="max-w-[220px] truncate font-mono text-[10.5px] text-[var(--muted)]" title={e.filename}>
                    {e.filename || '—'}
                  </td>
                  <td className="num">{fmtBytes(e.size_bytes)}</td>
                  <td className="font-mono text-[9.5px] text-[var(--faint)]">{(e.sha256_checksum || '').slice(0, 12) || '—'}</td>
                  <td className="text-right">
                    {e.status === 'COMPLETED' ? (
                      <button
                        type="button"
                        onClick={() => download(`/api/v1/exports/${e.id}/download`, e.filename || 'export')}
                        className="ss-btn ss-btn-secondary ss-btn-sm"
                      >
                        <Download className="h-3 w-3" />
                        Download
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
              {exports.length === 0 && (
                <tr>
                  <td colSpan={8}>
                    <div className="ss-empty !border-0 !bg-transparent">
                      <FileText className="mx-auto h-6 w-6 text-[var(--faint)]" />
                      <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No exports generated yet</p>
                      <p className="mt-1 text-[11.5px] text-[var(--muted)]">
                        Choose a format above; the file appears here with its checksum.
                      </p>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="ss-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
          <h3 className="ss-section-title inline-flex items-center gap-2">
            <FolderOpen className="h-4 w-4 text-[var(--sea)]" />
            Processing artifacts
          </h3>
          <span className="ss-chip">{artifacts.length} files</span>
        </div>
        <ul className="max-h-80 divide-y divide-[#eef2f6] overflow-y-auto">
          {artifacts.map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-[#f9fbfc]">
              <div className="min-w-0">
                <p className="truncate font-mono text-[11px] text-[var(--text)]">{a.filename}</p>
                <p className="mt-0.5 text-[10.5px] text-[var(--faint)]">
                  {a.artifact_type} · {a.file_format} · {a.study_area_id || '—'} · {fmtBytes(a.size_bytes)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => download(`/api/v1/exports/artifacts/${a.id}/download`, a.filename)}
                className="ss-btn ss-btn-secondary ss-btn-sm shrink-0"
              >
                <Download className="h-3 w-3" />
                Download
              </button>
            </li>
          ))}
          {artifacts.length === 0 && (
            <li className="px-4 py-8 text-center text-[11.5px] text-[var(--muted)]">No artifacts yet.</li>
          )}
        </ul>
      </section>
    </div>
  );
}
