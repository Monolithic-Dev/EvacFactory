import { useEffect, useState } from 'react';
import type { ModelInfo } from '../api';

interface ModelSelectProps {
  models: ModelInfo[];
  selectedModel: string;
  promptVariant: 'p1' | 'p2' | 'p3';
  asking: boolean;
  onModelChange: (id: string) => void;
  onPromptChange: (pv: 'p1' | 'p2' | 'p3') => void;
  onAsk: () => void;
  onCancel: () => void;
}

export function ModelSelect({
  models,
  selectedModel,
  promptVariant,
  asking,
  onModelChange,
  onPromptChange,
  onAsk,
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
    <div className="flex flex-wrap items-end gap-2 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
      <label className="flex flex-1 flex-col gap-1 text-xs text-slate-300">
        <span>Model</span>
        <select
          data-testid="model-select"
          value={selectedModel}
          onChange={(e) => onModelChange(e.target.value)}
          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400"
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
        <span>Prompt</span>
        <select
          value={promptVariant}
          onChange={(e) => onPromptChange(e.target.value as 'p1' | 'p2' | 'p3')}
          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          <option value="p1">p1 (Direct)</option>
          <option value="p2">p2 (CoT)</option>
          <option value="p3">p3 (Strict JSON)</option>
        </select>
      </label>

      {asking ? (
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md border border-rose-500/60 bg-rose-950/70 px-3 py-1.5 text-sm font-semibold text-rose-200 hover:bg-rose-900/70 focus:outline-none focus:ring-2 focus:ring-rose-400"
        >
          Cancel ({elapsed}s)
        </button>
      ) : (
        <button
          type="button"
          data-testid="ask-model-btn"
          onClick={onAsk}
          className="rounded-md bg-emerald-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-400"
        >
          Ask Model
        </button>
      )}
    </div>
  );
}
