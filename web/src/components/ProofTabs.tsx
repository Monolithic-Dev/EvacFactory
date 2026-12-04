import type { ProofResponse } from '../api';

interface ProofTabsProps {
  proof: ProofResponse | null;
}

const ALL_GATES = [
  'G01_schema',
  'G02_connectivity',
  'G03_margin',
  'G04_visibility',
  'G05_ocr',
  'G06_oracle_agree',
  'G07_min_stroke',
  'G08_clutter_overlap',
  'G09_dedup',
  'G10_lexical_leak',
  'G11_twin_validity',
  'G12_determinism',
];

export function ProofTabs({ proof }: ProofTabsProps) {
  if (!proof) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 text-sm text-slate-400">
        Loading proof metadata…
      </div>
    );
  }

  return (
    <div data-testid="proof-panel" className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span
          className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${
            proof.oracle.agree
              ? 'border-emerald-500/50 bg-emerald-950/60 text-emerald-200'
              : 'border-rose-500/50 bg-rose-950/60 text-rose-200'
          }`}
        >
          {proof.oracle.agree ? 'Oracle 1 = Oracle 2 ✓' : 'Oracle 1 ≠ Oracle 2 ✗'}
        </span>
        <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
          Audit sample: {proof.audit.in_sample ? 'Yes' : 'No'}
        </span>
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
          Verification Gates (G01–G12)
        </h3>
        <div className="flex flex-wrap gap-1.5">
          {ALL_GATES.map((g) => {
            const entry = proof.gates[g];
            const passed = entry ? entry.passed : true;
            return (
              <span
                key={g}
                className={`rounded border px-2 py-0.5 font-mono text-xs ${
                  entry
                    ? passed
                      ? 'border-emerald-600/50 bg-emerald-950/60 text-emerald-200'
                      : 'border-rose-600/50 bg-rose-950/60 text-rose-200'
                    : 'border-slate-700 bg-slate-800/60 text-slate-400'
                }`}
              >
                {g.split('_')[0]} {entry ? (passed ? '✓' : '✗') : '—'}
              </span>
            );
          })}
        </div>
      </div>

      {Object.keys(proof.baselines).length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Shortcut Baselines (Skill)
          </h3>
          <div className="flex flex-col gap-1.5">
            {Object.entries(proof.baselines).map(([name, val]) => {
              const acc = Number((val as { acc?: number }).acc ?? 0);
              return (
                <div key={name} className="flex items-center gap-2 text-xs">
                  <span className="w-32 truncate font-mono text-slate-300">{name}</span>
                  <div className="h-2 flex-1 overflow-hidden rounded bg-slate-800">
                    <div
                      className="h-full bg-sky-500"
                      style={{ width: `${Math.round(acc * 100)}%` }}
                    />
                  </div>
                  <span className="w-12 text-right font-mono text-slate-300">
                    {(acc * 100).toFixed(0)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
