import type { AskResult } from '../api';

export interface ModelDuelEntry {
  modelId: string;
  activeResult?: AskResult;
  flipResult?: AskResult;
  error?: string;
}

interface ModelComparisonCardProps {
  entries: ModelDuelEntry[];
  onClose: () => void;
}

export function ModelComparisonCard({ entries, onClose }: ModelComparisonCardProps) {
  if (entries.length === 0) return null;

  return (
    <section
      aria-label="Model comparison results"
      className="flex flex-col gap-3 rounded-2xl border border-sky-500/35 bg-slate-900/85 p-4 shadow-lg shadow-black/30 backdrop-blur"
    >
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-sky-300">
            Model Arena &amp; Counterfactual Consistency
          </h3>
          <p className="text-[11px] text-slate-400">
            Compares active item accuracy against its counterfactual flip twin to detect shortcutting.
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-300 hover:bg-slate-700"
        >
          Dismiss
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
              <th className="py-1.5 pr-3">Model</th>
              <th className="py-1.5 pr-3">Active Item</th>
              <th className="py-1.5 pr-3">Flip Twin</th>
              <th className="py-1.5 pr-3">Latency</th>
              <th className="py-1.5">Diagnosis</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {entries.map((e) => {
              const activeOk = e.activeResult?.correct;
              const flipOk = e.flipResult?.correct;
              let diagnosis = 'Evaluated';
              let diagClass = 'text-slate-300';
              if (e.error) {
                diagnosis = e.error;
                diagClass = 'text-amber-300';
              } else if (activeOk && flipOk) {
                diagnosis = 'Grounded Spatial Reasoning';
                diagClass = 'text-emerald-300';
              } else if (activeOk && e.flipResult && !flipOk) {
                diagnosis = 'Counterfactual Collapse (Shortcut)';
                diagClass = 'text-rose-300';
              } else if (!activeOk && e.activeResult) {
                diagnosis = e.activeResult.failure_modes[0] ?? 'Incorrect Prediction';
                diagClass = 'text-rose-300';
              }

              return (
                <tr key={e.modelId}>
                  <td className="py-2 pr-3 font-mono font-semibold text-white">{e.modelId}</td>
                  <td className="py-2 pr-3">
                    {e.activeResult ? (
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[11px] ${
                          activeOk
                            ? 'bg-emerald-950/70 text-emerald-300'
                            : 'bg-rose-950/70 text-rose-300'
                        }`}
                      >
                        {activeOk ? '✓' : '✗'} {String(e.activeResult.parsed?.answer ?? '—')}
                      </span>
                    ) : (
                      <span className="text-slate-500">—</span>
                    )}
                  </td>
                  <td className="py-2 pr-3">
                    {e.flipResult ? (
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[11px] ${
                          flipOk
                            ? 'bg-emerald-950/70 text-emerald-300'
                            : 'bg-rose-950/70 text-rose-300'
                        }`}
                      >
                        {flipOk ? '✓' : '✗'} {String(e.flipResult.parsed?.answer ?? '—')}
                      </span>
                    ) : (
                      <span className="text-slate-500">N/A</span>
                    )}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-slate-300">
                    {e.activeResult ? `${e.activeResult.latency_ms} ms` : '—'}
                  </td>
                  <td className={`py-2 font-medium ${diagClass}`}>{diagnosis}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
