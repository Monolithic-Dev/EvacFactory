import { useState } from 'react';
import type { PublicItem } from '../api';

interface QuestionPanelProps {
  item: PublicItem | null;
  persona: 'default' | 'wheelchair';
  goldBanner: string | null;
  onScoreManual: (answer: string) => void;
}

export function QuestionPanel({ item, persona, goldBanner, onScoreManual }: QuestionPanelProps) {
  const [selected, setSelected] = useState('');

  if (!item) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="h-5 w-2/3 animate-pulse rounded bg-slate-800" />
      </div>
    );
  }

  return (
    <section
      aria-label="Question panel"
      className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-sky-300">
          {item.skill_id} · {item.variant}
        </span>
        <span
          data-testid="persona-rules-banner"
          className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300"
        >
          {persona === 'wheelchair'
            ? 'Wheelchair rules: step-free exits & double doors only'
            : 'Default persona: all open doors & exits'}
        </span>
      </div>

      <p className="text-base font-medium text-slate-100">{item.question_text}</p>

      {goldBanner && (
        <div
          data-testid="gold-banner"
          className="rounded-md border border-emerald-500/40 bg-emerald-950/60 px-3 py-1.5 text-sm text-emerald-200"
        >
          Gold answer: <strong>{goldBanner}</strong>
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
              className={`rounded-md border px-3 py-1.5 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                selected === opt
                  ? 'border-sky-400 bg-sky-900/60 text-white'
                  : 'border-slate-700 bg-slate-950 text-slate-200 hover:bg-slate-800'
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
            placeholder="Enter answer…"
            className="flex-1 rounded-md border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400"
          />
          <button
            type="submit"
            className="rounded-md bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-100 hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            Check
          </button>
        </form>
      )}
    </section>
  );
}
