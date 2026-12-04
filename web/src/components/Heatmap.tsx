import { Fragment } from 'react';
import type { SkillBandRow } from '../api';

interface HeatmapProps {
  rows: SkillBandRow[];
}

export function Heatmap({ rows }: HeatmapProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-6 text-sm text-slate-400">
        No evaluation results available yet. Run <code className="font-mono text-sky-300">evacfactory eval</code> to populate skill-band metrics.
      </div>
    );
  }

  const skills = Array.from(new Set(rows.map((r) => r.skill_id))).sort();
  const bands = ['easy', 'medium', 'hard'];
  const lookup = new Map(rows.map((r) => [`${r.skill_id}:${r.band}`, r]));

  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">Skill × Difficulty Band Accuracy (95% Wilson CI)</h2>
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-emerald-600/80" /> ≥75%
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-amber-600/80" /> 50–74%
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-rose-600/80" /> &lt;50%
          </span>
        </div>
      </div>

      <div className="overflow-x-auto">
        <div
          className="grid gap-1.5 text-xs"
          style={{ gridTemplateColumns: `minmax(160px, 1.3fr) repeat(${bands.length}, minmax(95px, 1fr))` }}
        >
          <div className="px-1 font-semibold text-slate-400">Skill</div>
          {bands.map((b) => (
            <div key={b} className="text-center font-semibold uppercase tracking-wide text-slate-400">
              {b}
            </div>
          ))}

          {skills.map((sk) => (
            <Fragment key={sk}>
              <div className="flex items-center px-1 font-mono text-slate-200">{sk}</div>
              {bands.map((b) => {
                const cell = lookup.get(`${sk}:${b}`);
                if (!cell) {
                  return (
                    <div
                      key={`${sk}-${b}`}
                      className="flex items-center justify-center rounded-lg border border-slate-800/60 bg-slate-950/60 py-2 text-slate-600"
                    >
                      —
                    </div>
                  );
                }
                const pct = Math.round(cell.acc * 100);
                const bg =
                  cell.acc >= 0.75
                    ? 'bg-emerald-900/60 text-emerald-100 border-emerald-600/50'
                    : cell.acc >= 0.5
                      ? 'bg-amber-900/60 text-amber-100 border-amber-600/50'
                      : 'bg-rose-900/60 text-rose-100 border-rose-600/50';
                return (
                  <div
                    key={`${sk}-${b}`}
                    tabIndex={0}
                    title={`n=${cell.n}, 95% CI [${(cell.ci[0] * 100).toFixed(1)}%, ${(cell.ci[1] * 100).toFixed(1)}%]`}
                    className={`flex flex-col items-center justify-center rounded-lg border py-1.5 tabular-nums transition hover:brightness-110 focus:outline-none focus:ring-2 focus:ring-sky-400 ${bg}`}
                  >
                    <span className="font-bold">{pct}%</span>
                    <span className="text-[10px] opacity-80">
                      n={cell.n} · [{Math.round(cell.ci[0] * 100)}–{Math.round(cell.ci[1] * 100)}%]
                    </span>
                  </div>
                );
              })}
            </Fragment>
          ))}
        </div>
      </div>
    </div>
  );
}
