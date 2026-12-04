export interface ToastMessage {
  id: number;
  kind: 'info' | 'warning' | 'error';
  text: string;
}

interface ToastsProps {
  toasts: ToastMessage[];
  onDismiss: (id: number) => void;
}

export function Toasts({ toasts, onDismiss }: ToastsProps) {
  if (toasts.length === 0) return null;
  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex max-w-sm flex-col gap-2"
    >
      {toasts.map((t) => {
        const cls =
          t.kind === 'error'
            ? 'border-rose-500/70 bg-rose-950/95 text-rose-100'
            : t.kind === 'warning'
              ? 'border-amber-500/70 bg-amber-950/95 text-amber-100'
              : 'border-sky-500/70 bg-slate-900/95 text-slate-100';
        return (
          <div
            key={t.id}
            role="status"
            className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 text-sm shadow-lg ${cls}`}
          >
            <span>{t.text}</span>
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              aria-label="Dismiss notification"
              className="rounded px-1 text-xs opacity-80 hover:opacity-100 focus:outline-none focus:ring-2 focus:ring-sky-400"
            >
              ✕
            </button>
          </div>
        );
      })}
    </div>
  );
}
