import { useState } from 'react';
import type { AskResult } from '../api';

interface ResultCardProps {
  result: AskResult | null;
}

export function ResultCard({ result }: ResultCardProps) {
  const [showRaw, setShowRaw] = useState(false);

  if (!result) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/40 p-4 text-center text-xs text-slate-500">
        Click <strong className="text-slate-300">Ask Model</strong> above to run inference (or replay) and inspect grounded scoring &amp; failure modes.
      </div>
    );
  }

  if (result.format_failure) {
    return (
      <div
        data-testid="result-card"
        className="rounded-2xl border border-slate-700 bg-slate-800/80 p-4 text-slate-200 shadow-lg shadow-black/20"
      >
        <div className="flex items-center justify-between">
          <span className="font-semibold text-amber-200">⚠ Format Failure</span>
          <span className="rounded-md bg-slate-700 px-2 py-0.5 text-xs">{result.source}</span>
        </div>
        <button
          type="button"
          onClick={() => setShowRaw((v) => !v)}
          className="mt-2 text-xs text-sky-300 underline focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          {showRaw ? 'Hide raw output' : 'Show raw output'}
        </button>
        {showRaw && (
          <pre className="mt-2 max-h-40 overflow-auto rounded-lg bg-slate-950 p-2.5 text-xs text-slate-300">
            {JSON.stringify(result.parsed ?? {}, null, 2)}
          </pre>
        )}
      </div>
    );
  }

  return (
    <div
      data-testid="result-card"
      className={`rounded-2xl border p-4 shadow-lg shadow-black/20 ${
        result.correct
          ? 'border-emerald-500/45 bg-emerald-950/35 text-emerald-100'
          : 'border-rose-500/45 bg-rose-950/35 text-rose-100'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-bold">
          <span
            aria-hidden="true"
            className={`flex h-6 w-6 items-center justify-center rounded-full text-xs ${
              result.correct ? 'bg-emerald-500/25 text-emerald-200' : 'bg-rose-500/25 text-rose-200'
            }`}
          >
            {result.correct ? '✓' : '✗'}
          </span>
          <span>{result.correct ? 'Grounded Match — Correct' : 'Grounded Mismatch — Incorrect'}</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {result.severity && (
            <span
              className={`rounded-md px-2 py-0.5 font-semibold uppercase ${
                result.severity === 'critical'
                  ? 'bg-rose-700 text-white'
                  : 'bg-amber-700 text-white'
              }`}
            >
              {result.severity}
            </span>
          )}
          <span className="rounded-md bg-slate-900/80 px-2 py-0.5 text-slate-200">
            {result.source}
          </span>
          <span className="rounded-md bg-slate-900/80 px-2 py-0.5 font-mono tabular-nums text-slate-300">
            {result.latency_ms} ms
          </span>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-2.5">
          <div className="text-[11px] text-slate-400">Model Predicted</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-white">
            {String(result.parsed?.answer ?? '—')}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-2.5">
          <div className="text-[11px] text-slate-400">Dual-Oracle Gold</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-300">
            {String(result.gold)}
          </div>
        </div>
      </div>

      {result.failure_modes.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-slate-400">Failure modes:</span>
          {result.failure_modes.map((fm) => (
            <span
              key={fm}
              className="rounded-md border border-rose-400/40 bg-rose-900/50 px-2 py-0.5 font-mono text-xs text-rose-200"
            >
              {fm}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
