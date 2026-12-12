import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export interface ToastNotification {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message: string;
}

interface NotificationStackProps {
  notifications: ToastNotification[];
  onDismiss: (id: string) => void;
}

const TONE: Record<
  ToastNotification['type'],
  { accent: string; icon: typeof Info; iconColor: string }
> = {
  success: { accent: 'var(--ok)', icon: CheckCircle2, iconColor: 'text-[var(--ok)]' },
  error: { accent: 'var(--danger)', icon: AlertTriangle, iconColor: 'text-[var(--danger)]' },
  warning: { accent: 'var(--warn)', icon: AlertTriangle, iconColor: 'text-[var(--warn)]' },
  info: { accent: 'var(--info)', icon: Info, iconColor: 'text-[var(--info)]' },
};

export function NotificationStack({ notifications, onDismiss }: NotificationStackProps) {
  if (notifications.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex w-[calc(100vw-2rem)] max-w-md flex-col gap-2"
    >
      {notifications.map((n) => {
        const tone = TONE[n.type];
        const Icon = tone.icon;
        return (
          <div
            key={n.id}
            role="status"
            className="ss-card-raised relative flex items-start gap-3 overflow-hidden px-4 py-3"
          >
            <span className="absolute inset-y-0 left-0 w-[3px]" style={{ background: tone.accent }} aria-hidden="true" />
            <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${tone.iconColor}`} />
            <div className="min-w-0 flex-1">
              <p className="text-[12px] font-semibold text-[var(--ink)]">{n.title}</p>
              <p className="mt-0.5 text-[11.5px] leading-relaxed text-[var(--muted)]">{n.message}</p>
            </div>
            <button
              type="button"
              onClick={() => onDismiss(n.id)}
              className="shrink-0 rounded-md p-1 text-[var(--faint)] transition hover:bg-black/5 hover:text-[var(--text)]"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
