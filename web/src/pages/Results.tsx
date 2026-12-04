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

  const gvsData = Object.entries(summary.gvs).map(([model, vals]) => ({
    model,
    gvs: Number((vals as { gvs?: number }).gvs ?? 0),
    flip_rate: Number((vals as { flip_rate?: number }).flip_rate ?? 0),
    dist_stab: Number((vals as { dist_stab?: number }).dist_stab ?? 0),
  }));

  const bestGvs = gvsData.length > 0 ? Math.max(...gvsData.map((d) => d.gvs)) : 0;
  const meanFlip =
    gvsData.length > 0 ? gvsData.reduce((acc, d) => acc + d.flip_rate, 0) / gvsData.length : 0;
  const criticalTotal = Object.values(summary.safety).reduce((acc, vals) => {
    const c = Number((vals as { critical?: number; n_critical?: number }).critical ?? (vals as { n_critical?: number }).n_critical ?? 0);
    return acc + c;
  }, 0);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Evaluation Results &amp; GVS</h1>
          <p className="text-xs text-slate-400">
            Grounded Validity Score combines counterfactual flip accuracy, distractor stability, and ablation sensitivity.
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
          { label: 'Critical Safety Errors', value: String(criticalTotal), accent: criticalTotal > 0 ? 'text-rose-300' : 'text-emerald-300' },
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

      {gvsData.length > 0 && (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur">
          <h2 className="mb-3 text-sm font-semibold text-white">
            Model Grounded Validity &amp; Counterfactual Sensitivity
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
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
