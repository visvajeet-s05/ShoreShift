import { useEffect, useState } from 'react';
import { CheckCircle2, AlertTriangle, RefreshCw, Save } from 'lucide-react';
import { api } from '../api/client';
import type { ToastNotification } from '../components/NotificationStack';
import type { RHealthResult } from '../types/shoreshift';

interface SettingsPageProps {
  rEngine: RHealthResult | null;
  onRefreshHealth: () => void;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

export function SettingsPage({ rEngine, onRefreshHealth, onNotify }: SettingsPageProps) {
  const [cloudThreshold, setCloudThreshold] = useState('20');
  const [zCritical, setZCritical] = useState('1.96');
  const [splitRatio, setSplitRatio] = useState('0.5');
  const [monsoonDef, setMonsoonDef] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getSettings().then((res) => {
      setCloudThreshold(res.settings.cloud_threshold_pct || '20');
      setZCritical(res.settings.z_critical || '1.96');
      setSplitRatio(res.settings.selection_split_ratio || '0.5');
      setMonsoonDef(res.settings.monsoon_definition || '');
    }).catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.updateSettings({
        cloud_threshold_pct: cloudThreshold,
        z_critical: zCritical,
        selection_split_ratio: splitRatio,
        monsoon_definition: monsoonDef,
      });
      onNotify({
        type: 'success',
        title: 'Settings Saved',
        message: 'Scientific threshold parameters persisted to SQLite.',
      });
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Save Failed', message: err.message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">Settings &amp; R Scientific Engine Connection</h1>
        <p className="text-sm text-slate-600 mt-1">
          Configure scientific screening thresholds and verify live connectivity to the R Plumber REST API configured via <span className="font-mono">R_API_BASE_URL</span>.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-white border border-slate-200 rounded p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">R Plumber Connection Status</h2>
            <button
              type="button"
              onClick={() => {
                onRefreshHealth();
                onNotify({ type: 'info', title: 'Checking R Engine', message: 'Queried /api/health for R Plumber availability.' });
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-slate-300 rounded hover:bg-slate-50"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Test /api/health
            </button>
          </div>

          {rEngine?.connected ? (
            <div className="p-4 bg-teal-50 border border-teal-200 rounded text-xs text-teal-950 space-y-1.5">
              <p className="font-semibold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-teal-700" />
                Connected to {rEngine.baseUrlMasked}
              </p>
              <p className="font-mono">{rEngine.rVersion}</p>
            </div>
          ) : (
            <div className="p-4 bg-amber-50 border border-amber-300 rounded text-xs text-amber-950 space-y-2">
              <p className="font-semibold flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-700" />
                Not Connected ({rEngine?.status || 'unknown'})
              </p>
              <p>{rEngine?.message}</p>
            </div>
          )}

          <div className="p-4 bg-slate-50 border border-slate-200 rounded text-xs space-y-2">
            <p className="font-semibold text-slate-900">How to Start the ShoreShift R Plumber Engine</p>
            <ol className="list-decimal pl-4 space-y-1 text-slate-700">
              <li>Open R or RStudio in <span className="font-mono">/r-engine</span> and install dependencies: <span className="font-mono">source(&quot;install_packages.R&quot;)</span></li>
              <li>Start the Plumber API on port 8000: <span className="font-mono">Rscript start_api.R</span></li>
              <li>Set server environment variable <span className="font-mono">R_API_BASE_URL=http://127.0.0.1:8000</span> (and optional <span className="font-mono">R_API_TOKEN</span>) in the Secrets/Env panel.</li>
            </ol>
          </div>

          {rEngine?.packages && (
            <div>
              <h3 className="text-xs font-semibold text-slate-700 mb-2">R Package Provenance</h3>
              <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                {Object.entries(rEngine.packages).map(([pkg, ver]) => (
                  <div key={pkg} className="px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded flex justify-between">
                    <span>{pkg}</span>
                    <span className="text-slate-600">{ver || 'missing'}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="lg:col-span-6 bg-white border border-slate-200 rounded p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Scientific Protocol Parameters</h2>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Default Cloud Acceptance Threshold (%)</span>
            <input
              type="number"
              value={cloudThreshold}
              onChange={(e) => setCloudThreshold(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Critical Z-Score for Detectability (95% = 1.96)</span>
            <input
              type="number"
              step="0.01"
              value={zCritical}
              onChange={(e) => setZCritical(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Selection vs. Validation Split Ratio</span>
            <input
              type="number"
              step="0.05"
              value={splitRatio}
              onChange={(e) => setSplitRatio(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="text-slate-700 font-medium">Tamil Nadu Seasonal Calendar Documentation</span>
            <textarea
              rows={2}
              value={monsoonDef}
              onChange={(e) => setMonsoonDef(e.target.value)}
              className="mt-1 w-full px-3 py-2 border border-slate-300 rounded text-xs"
            />
          </label>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleSave}
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2 bg-slate-900 text-white text-xs font-semibold rounded hover:bg-slate-800 disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              {saving ? 'Saving...' : 'Save Configuration'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
