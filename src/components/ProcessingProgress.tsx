import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';

interface ProcessingProgressProps {
  active: boolean;
  label: string;
  sublabel?: string;
}

export function ProcessingProgress({ active, label, sublabel }: ProcessingProgressProps) {
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    if (!active) {
      setElapsedSec(0);
      return;
    }
    const timer = setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [active]);

  if (!active) return null;

  return (
    <div className="bg-slate-900 text-white rounded px-4 py-3 text-xs space-y-2">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 min-w-0">
          <Loader2 className="w-4 h-4 text-teal-400 animate-spin shrink-0" />
          <span className="font-semibold truncate">{label}</span>
        </div>
        <span className="font-mono text-slate-300 whitespace-nowrap shrink-0">
          {elapsedSec}s elapsed
        </span>
      </div>
      {sublabel && <p className="text-slate-300">{sublabel}</p>}
      <div className="w-full h-1.5 bg-slate-800 rounded overflow-hidden">
        <div className="h-full bg-teal-500 w-2/3 animate-pulse rounded" />
      </div>
    </div>
  );
}
