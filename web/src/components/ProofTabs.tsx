import type { ProofResponse } from '../api';

interface ProofTabsProps {
  proof: ProofResponse | null;
}

const ALL_GATES: ReadonlyArray<{ key: string; short: string; label: string }> = [
  { key: 'G01_schema', short: 'G01', label: 'Schema' },
  { key: 'G02_connectivity', short: 'G02', label: 'Connectivity' },
  { key: 'G03_margin', short: 'G03', label: 'Margin' },
  { key: 'G04_visibility', short: 'G04', label: 'Visibility' },
  { key: 'G05_ocr', short: 'G05', label: 'OCR Legible' },
  { key: 'G06_oracle_agree', short: 'G06', label: 'O1 == O2' },
  { key: 'G07_min_stroke', short: 'G07', label: 'Min Stroke' },
  { key: 'G08_clutter_overlap', short: 'G08', label: 'No Clutter' },
  { key: 'G09_dedup', short: 'G09', label: 'Dedup' },
  { key: 'G10_lexical_leak', short: 'G10', label: 'No Leak' },
  { key: 'G11_twin_validity', short: 'G11', label: 'Twin Valid' },
  { key: 'G12_determinism', short: 'G12', label: 'Determinism' },
];

export function ProofTabs({ proof }: ProofTabsProps) {
  if (!proof) {
    return (
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-sm text-slate-400">
        Loading proof metadata…
      </div>
    );
  }

  return (
    <div
      data-testid="proof-panel"
      className="flex flex-col gap-4 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`rounded-lg border px-2.5 py-1 text-xs font-semibold ${
              proof.oracle.agree
                ? 'border-emerald-500/50 bg-emerald-950/60 text-emerald-200'
                : 'border-rose-500/50 bg-rose-950/60 text-rose-200'
            }`}
          >
            {proof.oracle.agree ? 'Oracle 1 = Oracle 2 ✓' : 'Oracle 1 ≠ Oracle 2 ✗'}
          </span>
          <span className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-[11px] text-slate-300">
            O1: {String(proof.oracle.o1_answer)}
          </span>
        </div>
        <span className="rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs text-slate-300">
          Human Audit: {proof.audit.in_sample ? 'In Sample' : 'Holdout'}
        </span>
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
          12 Verification Gates (G01–G12)
        </h3>
        <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
          {ALL_GATES.map((g) => {
            const entry = proof.gates[g.key];
            const passed = entry ? entry.passed : true;
            return (
              <div
                key={g.key}
                title={entry?.reason_code ?? g.label}
                className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 font-mono text-xs ${
                  entry
                    ? passed
                      ? 'border-emerald-600/40 bg-emerald-950/50 text-emerald-200'
                      : 'border-rose-600/40 bg-rose-950/50 text-rose-200'
                    : 'border-slate-700/80 bg-slate-800/50 text-slate-400'
                }`}
              >
                <span className="truncate">
                  <strong className="mr-1">{g.short}</strong>
                  <span className="font-sans text-[11px] opacity-85">{g.label}</span>
                </span>
                <span>{entry ? (passed ? '✓' : '✗') : '—'}</span>
              </div>
            );
          })}
        </div>
      </div>

      {Object.keys(proof.baselines).length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Shortcut Baselines (Anti-Gaming Check)
          </h3>
          <div className="flex flex-col gap-2">
            {Object.entries(proof.baselines).map(([name, val]) => {
              const acc = Number((val as { acc?: number }).acc ?? 0);
              const pct = Math.round(acc * 100);
              return (
                <div key={name} className="flex items-center gap-2.5 text-xs">
                  <span className="w-36 truncate font-mono text-slate-300">{name}</span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-sky-500 to-cyan-400"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="w-10 text-right font-mono tabular-nums text-slate-300">
                    {pct}%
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
