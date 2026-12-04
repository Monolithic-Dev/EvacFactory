import { useEffect, useState } from 'react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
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
      <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200">
        {error}
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 text-sm text-slate-400">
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

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-bold text-slate-100">Results & Skill-Band Heatmap</h1>
        <span className="text-xs text-slate-400">Models: {summary.models.length}</span>
      </div>

      <Heatmap rows={summary.by_skill_band} />

      {gvsData.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-200">
            Grounded Validity Score (GVS)
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gvsData}>
                <XAxis dataKey="model" stroke="#94a3b8" fontSize={12} />
                <YAxis domain={[0, 1]} stroke="#94a3b8" fontSize={12} />
                <Tooltip />
                <Bar dataKey="gvs" fill="#38bdf8" name="GVS" />
                <Bar dataKey="flip_rate" fill="#34d399" name="Flip Rate" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
