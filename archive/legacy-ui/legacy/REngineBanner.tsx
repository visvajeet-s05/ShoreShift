import { AlertTriangle, CheckCircle2, Settings } from 'lucide-react';
import type { RHealthResult } from '../types/shoreshift';

interface REngineBannerProps {
  rEngine: RHealthResult | null;
  onOpenSettings: () => void;
  onRefresh: () => void;
}

export function REngineBanner({ rEngine, onOpenSettings, onRefresh }: REngineBannerProps) {
  if (!rEngine) return null;

  if (rEngine.connected) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 bg-white border border-slate-200 rounded text-xs">
        <div className="flex items-center gap-2 text-slate-700">
          <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
          <span className="font-semibold text-slate-900">R Plumber Engine Connected</span>
          <span aria-hidden="true" className="text-slate-300">·</span>
          <span className="font-mono text-slate-600">{rEngine.rVersion || 'R Runtime'}</span>
          {rEngine.baseUrlMasked && (
            <>
              <span aria-hidden="true" className="text-slate-300">·</span>
              <span className="font-mono text-slate-500">{rEngine.baseUrlMasked}</span>
            </>
          )}
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="px-2.5 py-1 text-xs font-medium text-slate-700 border border-slate-200 rounded hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
        >
          Re-verify Connection
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-4 px-4 py-3 bg-amber-50 border border-amber-300 rounded text-xs text-amber-950">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold text-amber-950">
            R Scientific Engine Disconnected ({rEngine.status})
          </p>
          <p className="text-amber-900 mt-0.5 leading-relaxed">
            {rEngine.message} Scientific calculations are strictly routed to R Plumber and will not be fabricated in JavaScript.
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <button
          type="button"
          onClick={onRefresh}
          className="px-3 py-1.5 font-medium bg-white border border-amber-300 rounded text-amber-950 hover:bg-amber-100 transition-colors whitespace-nowrap"
        >
          Retry R Connection
        </button>
        <button
          type="button"
          onClick={onOpenSettings}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 font-medium bg-slate-900 text-white rounded hover:bg-slate-800 transition-colors whitespace-nowrap"
        >
          <Settings className="w-3.5 h-3.5" />
          Setup Guide
        </button>
      </div>
    </div>
  );
}
