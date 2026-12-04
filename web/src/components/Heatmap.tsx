import type { SkillBandRow } from '../api';

interface HeatmapProps {
  rows: SkillBandRow[];
}

export function Heatmap({ rows }: HeatmapProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 text-sm text-slate-400">
        No evaluation results available yet.
      </div>
    );
  }

  const skills = Array.from(new Set(rows.map((r) => r.skill_id))).sort();
  const bands = ['easy', 'medium', 'hard'];
  const lookup = new Map(rows.map((r) => [`${r.skill_id}:${r.band}`, r]));

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div
        className="grid gap-1.5 text-xs"
        style={{ gridTemplateColumns: `minmax(150px, 1fr) repeat(${bands.length}, minmax(90px, 1fr))` }}
      >
        <div className="font-semibold text-slate-400">Skill</div>
        {bands.map((b) => (
          <div key={b} className="text-center font-semibold uppercase text-slate-400">
            {b}
          </div>
        ))}

        {skills.map((sk) => (
          <>
            <div key={`${sk}-lbl`} className="flex items-center font-mono text-slate-200">
              {sk}
            </div>
            {bands.map((b) => {
              const cell = lookup.get(`${sk}:${b}`);
              if (!cell) {
                return (
                  <div
                    key={`${sk}-${b}`}
                    className="flex items-center justify-center rounded bg-slate-950/60 py-2 text-slate-600"
                  >
                    —
                  </div>
                );
              }
              const pct = Math.round(cell.acc * 100);
              const bg =
                cell.acc >= 0.75
                  ? 'bg-emerald-900/70 text-emerald-100 border-emerald-600/50'
                  : cell.acc >= 0.5
                    ? 'bg-amber-900/70 text-amber-100 border-amber-600/50'
                    : 'bg-rose-900/70 text-rose-100 border-rose-600/50';
              return (
                <div
                  key={`${sk}-${b}`}
                  tabIndex={0}
                  title={`n=${cell.n}, 95% CI [${(cell.ci[0] * 100).toFixed(1)}%, ${(cell.ci[1] * 100).toFixed(1)}%]`}
                  className={`flex flex-col items-center justify-center rounded border py-1.5 focus:outline-none focus:ring-2 focus:ring-sky-400 ${bg}`}
                >
                  <span className="font-semibold">{pct}%</span>
                  <span className="text-[10px] opacity-80">n={cell.n}</span>
                </div>
              );
            })}
          </>
        ))}
      </div>
    </div>
  );
}
