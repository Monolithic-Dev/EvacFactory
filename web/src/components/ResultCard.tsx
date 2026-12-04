import { useState } from 'react';
import type { AskResult } from '../api';

interface ResultCardProps {
  result: AskResult | null;
}

export function ResultCard({ result }: ResultCardProps) {
  const [showRaw, setShowRaw] = useState(false);

  if (!result) return null;

  if (result.format_failure) {
    return (
      <div
        data-testid="result-card"
        className="rounded-xl border border-slate-700 bg-slate-800/80 p-4 text-slate-200"
      >
        <div className="flex items-center justify-between">
          <span className="font-semibold">⚠ Format Failure</span>
          <span className="rounded bg-slate-700 px-2 py-0.5 text-xs">{result.source}</span>
        </div>
        <button
          type="button"
          onClick={() => setShowRaw((v) => !v)}
          className="mt-2 text-xs text-sky-300 underline focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          {showRaw ? 'Hide raw output' : 'Show raw output'}
        </button>
        {showRaw && (
          <pre className="mt-2 max-h-40 overflow-auto rounded bg-slate-950 p-2 text-xs text-slate-300">
            {JSON.stringify(result.parsed ?? {}, null, 2)}
          </pre>
        )}
      </div>
    );
  }

  return (
    <div
      data-testid="result-card"
      className={`rounded-xl border p-4 ${
        result.correct
          ? 'border-emerald-500/50 bg-emerald-950/40 text-emerald-100'
          : 'border-rose-500/50 bg-rose-950/40 text-rose-100'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold">
          <span aria-hidden="true">{result.correct ? '✓' : '✗'}</span>
          <span>{result.correct ? 'Correct' : 'Incorrect'}</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {result.severity && (
            <span
              className={`rounded px-2 py-0.5 font-semibold uppercase ${
                result.severity === 'critical'
                  ? 'bg-rose-700 text-white'
                  : 'bg-amber-700 text-white'
              }`}
            >
              {result.severity}
            </span>
          )}
          <span className="rounded bg-slate-900/80 px-2 py-0.5 text-slate-200">
            {result.source}
          </span>
          <span className="rounded bg-slate-900/80 px-2 py-0.5 text-slate-300">
            {result.latency_ms} ms
          </span>
        </div>
      </div>

      <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
        <div>
          <span className="text-slate-400">Predicted: </span>
          <span className="font-mono">{String(result.parsed?.answer ?? '—')}</span>
        </div>
        <div>
          <span className="text-slate-400">Gold: </span>
          <span className="font-mono">{String(result.gold)}</span>
        </div>
      </div>

      {result.failure_modes.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {result.failure_modes.map((fm) => (
            <span
              key={fm}
              className="rounded border border-rose-400/40 bg-rose-900/50 px-2 py-0.5 font-mono text-xs text-rose-200"
            >
              {fm}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
