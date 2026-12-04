import { useEffect, useState } from 'react';
import type { PublicItem } from '../api';

interface QuestionPanelProps {
  item: PublicItem | null;
  persona: 'default' | 'wheelchair';
  goldBanner: string | null;
  onScoreManual: (answer: string) => void;
}

const VARIANT_LABELS: Record<PublicItem['variant'], string> = {
  orig: 'Original',
  flip: 'Counterfactual Flip',
  dist: 'Visual Distractor',
  abl: 'Ablation',
  abl_ctrl: 'Ablation Control',
};

export function QuestionPanel({ item, persona, goldBanner, onScoreManual }: QuestionPanelProps) {
  const [selected, setSelected] = useState('');

  useEffect(() => {
    setSelected('');
  }, [item?.item_id]);

  if (!item) {
    return (
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
        <div className="h-5 w-2/3 animate-pulse rounded bg-slate-800" />
      </div>
    );
  }

  return (
    <section
      aria-label="Question panel"
      className="flex flex-col gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded-md border border-sky-500/30 bg-sky-950/60 px-2 py-0.5 font-mono text-xs font-semibold text-sky-300">
            {item.skill_id}
          </span>
          <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-xs font-medium text-slate-200">
            {VARIANT_LABELS[item.variant] ?? item.variant}
          </span>
          <span className="rounded-md border border-slate-700/80 bg-slate-950 px-2 py-0.5 text-[11px] capitalize text-slate-400">
            {item.difficulty.band} ({item.difficulty.score.toFixed(2)})
          </span>
        </div>
        <span
          data-testid="persona-rules-banner"
          className={`rounded-md border px-2 py-0.5 text-xs font-medium ${
            persona === 'wheelchair'
              ? 'border-violet-500/40 bg-violet-950/50 text-violet-200'
              : 'border-slate-700 bg-slate-800/70 text-slate-300'
          }`}
        >
          {persona === 'wheelchair'
            ? 'Wheelchair rules: step-free exits & double doors only'
            : 'Default persona: all open doors & exits'}
        </span>
      </div>

      <p className="text-base font-medium leading-relaxed text-white">{item.question_text}</p>

      {goldBanner && (
        <div
          data-testid="gold-banner"
          className="flex items-center justify-between rounded-xl border border-emerald-500/40 bg-emerald-950/50 px-3.5 py-2 text-sm text-emerald-200"
        >
          <span>Verified Dual-Oracle Gold Answer</span>
          <strong className="rounded bg-emerald-900/70 px-2 py-0.5 font-mono text-emerald-100">
            {goldBanner}
          </strong>
        </div>
      )}

      {item.options && item.options.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {item.options.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => {
                setSelected(opt);
                onScoreManual(opt);
              }}
              className={`rounded-lg border px-3.5 py-1.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                selected === opt
                  ? 'border-sky-400 bg-sky-900/70 text-white shadow-sm shadow-sky-900/40'
                  : 'border-slate-700 bg-slate-950 text-slate-200 hover:border-slate-500 hover:bg-slate-800'
              }`}
            >
              {opt}
            </button>
          ))}
        </div>
      ) : (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (selected.trim()) onScoreManual(selected.trim());
          }}
        >
          <input
            type="text"
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
            placeholder="Type your answer to test against Dual-Oracle gold…"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
          />
          <button
            type="submit"
            className="rounded-lg border border-slate-600 bg-slate-800 px-3.5 py-1.5 text-xs font-semibold text-slate-100 transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            Check Answer
          </button>
        </form>
      )}
    </section>
  );
}
