import { useEffect, useState } from 'react';
import type { ModelInfo } from '../api';

interface ModelSelectProps {
  models: ModelInfo[];
  selectedModel: string;
  promptVariant: 'p1' | 'p2' | 'p3';
  asking: boolean;
  comparing?: boolean;
  disabled?: boolean;
  onModelChange: (id: string) => void;
  onPromptChange: (pv: 'p1' | 'p2' | 'p3') => void;
  onAsk: () => void;
  onCompare?: () => void;
  onCancel: () => void;
}

export function ModelSelect({
  models,
  selectedModel,
  promptVariant,
  asking,
  comparing,
  disabled,
  onModelChange,
  onPromptChange,
  onAsk,
  onCompare,
  onCancel,
}: ModelSelectProps) {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!asking) {
      setElapsed(0);
      return;
    }
    const t0 = Date.now();
    const id = window.setInterval(() => {
      setElapsed(Math.floor((Date.now() - t0) / 1000));
    }, 250);
    return () => window.clearInterval(id);
  }, [asking]);

  return (
    <div className="flex flex-wrap items-end gap-2.5 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-3.5 shadow-lg shadow-black/20 backdrop-blur">
      <label className="flex min-w-[180px] flex-1 flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Model Under Test</span>
        <select
          data-testid="model-select"
          value={selectedModel}
          onChange={(e) => onModelChange(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        >
          {models.length === 0 && <option value="sample-replay-model">sample-replay-model</option>}
          {models.map((m) => (
            <option key={m.model_id} value={m.model_id}>
              {m.model_id} ({m.live ? 'live' : `${m.replay_items} replay`})
            </option>
          ))}
        </select>
      </label>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Prompt Strategy</span>
        <select
          value={promptVariant}
          onChange={(e) => onPromptChange(e.target.value as 'p1' | 'p2' | 'p3')}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        >
          <option value="p1">p1 · Direct</option>
          <option value="p2">p2 · Chain-of-Thought</option>
          <option value="p3">p3 · Strict JSON</option>
        </select>
      </label>

      {asking ? (
        <button
          type="button"
          onClick={onCancel}
          className="inline-flex items-center gap-2 rounded-lg border border-rose-500/60 bg-rose-950/70 px-3.5 py-1.5 text-sm font-semibold text-rose-200 transition hover:bg-rose-900/70 focus:outline-none focus:ring-2 focus:ring-rose-400"
        >
          <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-rose-200/30 border-t-rose-200" />
          <span>Cancel ({elapsed}s)</span>
        </button>
      ) : (
        <div className="flex items-center gap-2">
          <button
            type="button"
            data-testid="ask-model-btn"
            onClick={onAsk}
            disabled={comparing || disabled}
            className="rounded-lg bg-gradient-to-r from-emerald-600 to-teal-600 px-4 py-1.5 text-sm font-semibold text-white shadow-md shadow-emerald-950/40 transition hover:from-emerald-500 hover:to-teal-500 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-emerald-400"
          >
            Ask Model
          </button>
          {onCompare && (
            <button
              type="button"
              onClick={onCompare}
              disabled={comparing || disabled}
              title="Compare all available models on active item and its counterfactual flip twin"
              className="rounded-lg border border-sky-500/50 bg-sky-950/60 px-3 py-1.5 text-xs font-semibold text-sky-200 transition hover:bg-sky-900/60 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-400"
            >
              {comparing ? 'Comparing…' : 'Compare All'}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
