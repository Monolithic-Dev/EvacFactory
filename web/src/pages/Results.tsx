import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, type ResultsSummary } from '../api';
import { Heatmap } from '../components/Heatmap';

export function Results() {
  const [summary, setSummary] = useState<ResultsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getResults()
      .then(setSummary)
      .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load results'));
  }, []);

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200">
        {error}
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 text-sm text-slate-400">
        Loading evaluation summary…
      </div>
    );
  }

  if (summary.models.length === 0 && summary.by_skill_band.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 text-sm text-slate-300">
        No scored benchmark runs are available.
      </div>
    );
  }

  const gvsData = Object.entries(summary.gvs).map(([model, vals]) => ({
    model,
    gvs: Number((vals as { gvs?: number }).gvs ?? 0),
    flip_rate: Number((vals as { flip_rate?: number }).flip_rate ?? 0),
    dist_stab: Number((vals as { dist_stab?: number }).dist_stab ?? 0),
    abl_abst: Number((vals as { abl_abst?: number }).abl_abst ?? 0),
  }));

  const bestGvs = gvsData.length > 0 ? Math.max(...gvsData.map((d) => d.gvs)) : 0;
  const meanFlip =
    gvsData.length > 0 ? gvsData.reduce((acc, d) => acc + d.flip_rate, 0) / gvsData.length : 0;

  const safetyEntries = Object.entries(summary.safety).map(([model, vals]) => ({
    model,
    criticalRate: Number((vals as { critical_rate?: number }).critical_rate ?? 0),
  }));
  const meanCriticalRate =
    safetyEntries.length > 0
      ? safetyEntries.reduce((acc, s) => acc + s.criticalRate, 0) / safetyEntries.length
      : 0;

  const sortedCells = [...summary.by_skill_band].sort((a, b) => a.acc - b.acc);
  const weakest = sortedCells.slice(0, 3);
  const strongest = [...sortedCells].reverse().slice(0, 3);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Evaluation Results &amp; Diagnostics</h1>
          <p className="text-xs text-slate-400">
            Grounded Validity Score (GVS) reveals where multimodal models reason visually versus rely on shortcuts.
          </p>
        </div>
        <span className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-medium text-slate-300">
          {summary.models.length} Model{summary.models.length === 1 ? '' : 's'} · {summary.by_skill_band.length} Skill-Band Cells
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: 'Models Evaluated', value: String(summary.models.length), accent: 'text-sky-300' },
          { label: 'Peak GVS', value: `${(bestGvs * 100).toFixed(1)}%`, accent: 'text-emerald-300' },
          { label: 'Mean Flip Rate', value: `${(meanFlip * 100).toFixed(1)}%`, accent: 'text-cyan-300' },
          {
            label: 'Critical Error Rate',
            value: `${(meanCriticalRate * 100).toFixed(1)}%`,
            accent: meanCriticalRate > 0.05 ? 'text-rose-300' : 'text-emerald-300',
          },
        ].map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20"
          >
            <div className="text-xs text-slate-400">{kpi.label}</div>
            <div className={`mt-1 text-2xl font-bold tabular-nums ${kpi.accent}`}>{kpi.value}</div>
          </div>
        ))}
      </div>

      <Heatmap rows={summary.by_skill_band} />

      {sortedCells.length > 0 && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-emerald-500/30 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
            <h2 className="text-sm font-semibold text-emerald-300">Where Multimodal AI Succeeds</h2>
            <p className="mb-3 text-xs text-slate-400">Highest accuracy skill-band slices (95% Wilson CI).</p>
            <div className="flex flex-col gap-2">
              {strongest.map((c) => (
                <div
                  key={`${c.model_id}-${c.skill_id}-${c.band}`}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-white">{c.skill_id}</span>
                    <span className="ml-2 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                      {c.band}
                    </span>
                  </div>
                  <span className="font-mono font-bold tabular-nums text-emerald-300">
                    {(c.acc * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-rose-500/30 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
            <h2 className="text-sm font-semibold text-rose-300">Where Multimodal AI Struggles</h2>
            <p className="mb-3 text-xs text-slate-400">Lowest accuracy skill-band slices revealing spatial bottlenecks.</p>
            <div className="flex flex-col gap-2">
              {weakest.map((c) => (
                <div
                  key={`${c.model_id}-${c.skill_id}-${c.band}`}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-white">{c.skill_id}</span>
                    <span className="ml-2 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                      {c.band}
                    </span>
                  </div>
                  <span className="font-mono font-bold tabular-nums text-rose-300">
                    {(c.acc * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {gvsData.length > 0 ? (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur">
          <h2 className="mb-3 text-sm font-semibold text-white">
            Grounded Validity, Flip Sensitivity, Distractor Stability &amp; Ablation Abstention
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gvsData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="model" stroke="#94a3b8" fontSize={12} />
                <YAxis domain={[0, 1]} stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="gvs" fill="#38bdf8" name="GVS" radius={[4, 4, 0, 0]} />
                <Bar dataKey="flip_rate" fill="#34d399" name="Flip Rate" radius={[4, 4, 0, 0]} />
                <Bar dataKey="dist_stab" fill="#a78bfa" name="Distractor Stability" radius={[4, 4, 0, 0]} />
                <Bar dataKey="abl_abst" fill="#fbbf24" name="Ablation Abstention" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : summary.models.length > 0 ? (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur">
          <h2 className="mb-3 text-sm font-semibold text-white">
            Model Overall Accuracy &amp; Critical Safety Error Rate
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={summary.models.map((m) => {
                  const cells = summary.by_skill_band.filter((c) => c.model_id === m);
                  const totalN = cells.reduce((s, c) => s + c.n, 0);
                  const weightedAcc =
                    totalN > 0 ? cells.reduce((s, c) => s + c.acc * c.n, 0) / totalN : 0;
                  const crit = Number(
                    (summary.safety[m] as { critical_rate?: number } | undefined)?.critical_rate ?? 0
                  );
                  return {
                    model: m,
                    accuracy: Number(weightedAcc.toFixed(3)),
                    critical_rate: Number(crit.toFixed(3)),
                  };
                })}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="model" stroke="#94a3b8" fontSize={12} />
                <YAxis domain={[0, 1]} stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="accuracy" fill="#38bdf8" name="Accuracy" radius={[4, 4, 0, 0]} />
                <Bar dataKey="critical_rate" fill="#fb7185" name="Critical Error Rate" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : null}
    </div>
  );
}
