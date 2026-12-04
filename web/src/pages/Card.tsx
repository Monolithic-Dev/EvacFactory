import { useEffect, useState } from 'react';
import { api } from '../api';

interface ValidityCardData {
  build_dir?: string;
  yield_funnel?: { n_scenes?: number; n_items?: number; n_rejections?: number };
  oracle2?: { n_items?: number; n_agree?: number; agreement_rate?: number };
  human_audit?: { n?: number; defects?: number; upper_bound_95?: number; fleiss_kappa?: number | null };
  variation?: { n_orig?: number; n_items?: number };
  quartets?: { n_quartets?: number; n_triples?: number };
  second_family?: {
    family?: string;
    conformance?: boolean | string;
    n_items?: number;
    oracle2_status?: string;
  };
  findings?: string[];
  commands?: string[] | Record<string, string>;
}

export function Card() {
  const [card, setCard] = useState<ValidityCardData | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [showRaw, setShowRaw] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  useEffect(() => {
    api
      .getCard()
      .then((data) => setCard(data as ValidityCardData))
      .catch((e) => setErr(e instanceof Error ? e.message : 'Validity Card not generated yet'));
  }, []);

  const copyCommand = async (cmd: string, key: string) => {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  if (err) {
    return (
      <div className="rounded-2xl border border-amber-500/40 bg-amber-950/40 p-4 text-sm text-amber-200">
        {err}
      </div>
    );
  }

  if (!card) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 text-sm text-slate-400">
        Loading Validity Card…
      </div>
    );
  }

  const o2Rate = Number(card.oracle2?.agreement_rate ?? 0);
  const ub95 = Number(card.human_audit?.upper_bound_95 ?? 0);
  const commandEntries: Array<[string, string]> = Array.isArray(card.commands)
    ? card.commands.map((c, i) => [`cmd-${i}`, c])
    : Object.entries(card.commands ?? {});
  const conformanceLabel =
    typeof card.second_family?.conformance === 'boolean'
      ? card.second_family.conformance
        ? 'PASS'
        : 'FAIL'
      : String(card.second_family?.conformance ?? 'PASS');

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Benchmark Validity Card</h1>
          <p className="text-xs text-slate-400">
            Statistical audit, dual-oracle verification rate, metamorphic coverage, and second-family conformance.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowRaw((v) => !v)}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          {showRaw ? 'Hide Raw JSON' : 'Inspect Raw JSON'}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Variation &amp; Funnel</div>
          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-slate-950/70 p-2">
              <div className="text-lg font-bold tabular-nums text-white">{card.variation?.n_orig ?? card.yield_funnel?.n_scenes ?? 0}</div>
              <div className="text-[11px] text-slate-400">Orig/Scenes</div>
            </div>
            <div className="rounded-xl bg-slate-950/70 p-2">
              <div className="text-lg font-bold tabular-nums text-sky-300">{card.variation?.n_items ?? card.yield_funnel?.n_items ?? 0}</div>
              <div className="text-[11px] text-slate-400">Items</div>
            </div>
            <div className="rounded-xl bg-slate-950/70 p-2">
              <div className="text-lg font-bold tabular-nums text-amber-300">{card.yield_funnel?.n_rejections ?? 0}</div>
              <div className="text-[11px] text-slate-400">Rejected</div>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">Oracle 2 Pixel-Agreement</span>
            <span className="rounded-full bg-emerald-950/70 px-2 py-0.5 font-mono text-xs font-bold text-emerald-300">
              {(o2Rate * 100).toFixed(1)}%
            </span>
          </div>
          <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-400"
              style={{ width: `${Math.round(o2Rate * 100)}%` }}
            />
          </div>
          <p className="mt-2 font-mono text-xs text-slate-400">
            {card.oracle2?.n_agree ?? 0} / {card.oracle2?.n_items ?? 0} items verified by pixel ID-buffer
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Human Audit &amp; 95% Bound</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tabular-nums text-white">
              {(ub95 * 100).toFixed(2)}%
            </span>
            <span className="text-xs text-slate-400">Clopper-Pearson UB</span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            n={card.human_audit?.n ?? 0} audited · {card.human_audit?.defects ?? 0} defects · κ={card.human_audit?.fleiss_kappa ?? 'N/A'}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
          <h2 className="text-sm font-semibold text-white">Metamorphic &amp; Plugin Conformance</h2>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            <span className="rounded-lg border border-sky-500/30 bg-sky-950/50 px-3 py-1.5 text-sky-200">
              Quartets: <strong>{card.quartets?.n_quartets ?? 0}</strong>
            </span>
            <span className="rounded-lg border border-sky-500/30 bg-sky-950/50 px-3 py-1.5 text-sky-200">
              Triples: <strong>{card.quartets?.n_triples ?? 0}</strong>
            </span>
            {card.second_family && (
              <span className="rounded-lg border border-emerald-500/40 bg-emerald-950/50 px-3 py-1.5 text-emerald-200">
                2nd Family ({card.second_family.family}): <strong>{conformanceLabel}</strong> ({card.second_family.oracle2_status ?? 'ok'})
              </span>
            )}
          </div>
          {card.findings && card.findings.length > 0 ? (
            <ul className="mt-3 list-disc space-y-1 pl-4 text-xs text-slate-300">
              {card.findings.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-xs text-slate-400">
              Run <code className="font-mono text-sky-300">evacfactory analyze</code> + <code className="font-mono text-sky-300">evacfactory card</code> with model runs to populate empirical findings.
            </p>
          )}
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20">
          <h2 className="text-sm font-semibold text-white">Reproducibility Commands</h2>
          <div className="mt-3 flex flex-col gap-2">
            {commandEntries.map(([label, cmd]) => (
              <div
                key={label}
                className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-200"
              >
                <div className="min-w-0 truncate">
                  <span className="mr-2 text-[10px] uppercase text-sky-400">{label}</span>
                  <span>{cmd}</span>
                </div>
                <button
                  type="button"
                  onClick={() => void copyCommand(cmd, label)}
                  className="shrink-0 rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300 hover:bg-slate-700"
                >
                  {copiedKey === label ? 'Copied!' : 'Copy'}
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {showRaw && (
        <pre className="overflow-auto rounded-2xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-300">
          {JSON.stringify(card, null, 2)}
        </pre>
      )}
    </div>
  );
}
