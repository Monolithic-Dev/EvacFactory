import { useEffect, useState } from 'react';
import { api, type GaugeSample } from '../api';

const PIPELINE_STAGES = [
  {
    step: '01',
    title: 'Seeded SceneSpec',
    detail: 'Procedural multi-room grid floor plans with deterministic doors, hazards, stairs, and persona rules.',
  },
  {
    step: '02',
    title: 'Dual Oracles (O1 == O2)',
    detail: 'Graph shortest-path solver (O1) cross-checked against pixel-level ID-buffer & BFS solver (O2).',
  },
  {
    step: '03',
    title: 'Multi-Style Renderer',
    detail: 'CAD, Blueprint, and Sketch renderings with paired semantic ID-buffers and path overlays.',
  },
  {
    step: '04',
    title: '12 Quality Gates (G01–G12)',
    detail: 'Enforces visibility, OCR legibility, anti-clutter, deduplication, no lexical leaks, and determinism.',
  },
  {
    step: '05',
    title: 'Metamorphic Eval & GVS',
    detail: 'Tests orig, flip, dist, abl, and abl_ctrl twins to detect visual shortcuts vs genuine spatial reasoning.',
  },
];

export function About() {
  const [gaugeSeed, setGaugeSeed] = useState(7);
  const [gauge, setGauge] = useState<GaugeSample | null>(null);
  const [gaugeLoading, setGaugeLoading] = useState(false);
  const [gaugeErr, setGaugeErr] = useState<string | null>(null);

  const loadGauge = async (s: number) => {
    setGaugeLoading(true);
    setGaugeErr(null);
    try {
      const sample = await api.getGaugeSample(s);
      setGauge(sample);
    } catch (err) {
      setGaugeErr(err instanceof Error ? err.message : 'Unable to generate gauge sample');
    } finally {
      setGaugeLoading(false);
    }
  };

  useEffect(() => {
    void loadGauge(7);
  }, []);

  return (
    <div className="flex flex-col gap-5">
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-6 shadow-lg shadow-black/20 backdrop-blur">
        <div className="inline-flex items-center gap-2 rounded-full border border-sky-500/30 bg-sky-950/60 px-3 py-1 text-xs font-semibold text-sky-300">
          EvacFactory Architecture
        </div>
        <h1 className="mt-3 text-xl font-bold tracking-tight text-white">
          Why Dual-Oracle Visual Task Factories Matter
        </h1>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-300">
          Static VQA benchmarks suffer from dataset contamination, unverified labels, and text/layout shortcuts.
          EvacFactory generates fresh, seeded hazard-aware evacuation floor plans where every answer is proven
          by two independent solvers and stress-tested with counterfactual door flips and visual distractors.
        </p>

        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {PIPELINE_STAGES.map((st) => (
            <div
              key={st.step}
              className="flex flex-col gap-1.5 rounded-xl border border-slate-800 bg-slate-950/80 p-3.5"
            >
              <span className="font-mono text-xs font-bold text-sky-400">STAGE {st.step}</span>
              <h2 className="text-sm font-semibold text-white">{st.title}</h2>
              <p className="text-xs leading-relaxed text-slate-400">{st.detail}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-sky-500/30 bg-slate-900/80 p-5 shadow-lg shadow-black/20">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full border border-emerald-500/40 bg-emerald-950/60 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
              Live Plugin Conformance Demo
            </span>
            <h2 className="mt-1.5 text-base font-bold text-white">
              Second Independent Task Family: Industrial Gauge Panels (<code className="font-mono text-sky-300">gauge</code>)
            </h2>
            <p className="text-xs text-slate-400">
              Proves the <code className="font-mono text-slate-300">TaskFactory</code> protocol generalizes beyond evacuation floor plans using an independent SVD needle-angle Oracle 2.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              aria-label="Gauge seed"
              value={gaugeSeed}
              onChange={(e) => setGaugeSeed(Number(e.target.value) || 7)}
              className="w-20 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs tabular-nums text-slate-100 focus:border-sky-400 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => {
                const next = gaugeSeed + 1;
                setGaugeSeed(next);
                void loadGauge(next);
              }}
              disabled={gaugeLoading}
              className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-sky-500 disabled:opacity-50"
            >
              {gaugeLoading ? 'Generating…' : 'Generate Gauge Task'}
            </button>
          </div>
        </div>

        {gaugeErr ? (
          <p className="mt-3 text-xs text-amber-300">{gaugeErr}</p>
        ) : gauge ? (
          <div className="mt-4 grid grid-cols-1 items-center gap-4 md:grid-cols-12">
            <div className="overflow-hidden rounded-xl border border-slate-800 bg-white p-2 md:col-span-5">
              <img
                src={gauge.image_data_url}
                alt={`Generated gauge dial panel (${gauge.skill_id})`}
                className="mx-auto block h-auto max-h-56 w-auto rounded"
              />
            </div>
            <div className="flex flex-col gap-2.5 md:col-span-7">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-sky-300">
                  {gauge.skill_id}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-300">
                  {gauge.scene_id}
                </span>
                <span
                  className={`rounded border px-2 py-0.5 font-semibold ${
                    gauge.agree === null
                      ? 'border-slate-700 bg-slate-900 text-slate-300'
                      : gauge.agree
                      ? 'border-emerald-500/40 bg-emerald-950/60 text-emerald-300'
                      : 'border-rose-500/40 bg-rose-950/60 text-rose-300'
                  }`}
                >
                  {gauge.agree === null
                    ? 'Oracle 2 answer unavailable'
                    : gauge.agree ? 'Oracles agree' : 'Oracle mismatch'}
                </span>
              </div>
              <p className="text-sm font-medium text-white">{gauge.question_text}</p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-2.5">
                  <div className="text-[11px] text-slate-400">Oracle 1 (Exact Dial State)</div>
                  <div className="mt-0.5 font-mono font-bold text-emerald-300">
                    {String(gauge.o1_answer)}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-2.5">
                  <div className="text-[11px] text-slate-400">Oracle 2 (Pixel/SVD Geometry)</div>
                  <div className="mt-0.5 font-mono font-bold text-sky-300">
                    {gauge.o2_answer !== null && gauge.o2_answer !== undefined
                      ? String(gauge.o2_answer)
                      : 'SVD Angle Estimator Ready'}
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : null}
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-lg shadow-black/20">
          <h2 className="text-sm font-semibold text-white">Metamorphic Twin Families</h2>
          <ul className="mt-3 space-y-2 text-xs text-slate-300">
            <li><strong className="font-mono text-sky-300">orig</strong> — Baseline verified scene &amp; question.</li>
            <li><strong className="font-mono text-amber-300">flip</strong> — Counterfactual door toggle that alters the optimal evacuation answer.</li>
            <li><strong className="font-mono text-violet-300">dist</strong> — Visual distractor clutter added while preserving the exact gold answer.</li>
            <li><strong className="font-mono text-rose-300">abl</strong> — Critical visual cue ablated to measure model hallucination vs abstention.</li>
            <li><strong className="font-mono text-emerald-300">abl_ctrl</strong> — Non-critical element removed to verify sensitivity specificity.</li>
          </ul>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-lg shadow-black/20">
          <h2 className="text-sm font-semibold text-white">Honest Scope &amp; Limitations</h2>
          <ul className="mt-3 space-y-2 text-xs text-slate-300">
            <li>Single-floor synthetic grid plans with deterministic architectural symbols.</li>
            <li>Replay mode serves precomputed model responses and pre-indexed door flips when no live API key is configured.</li>
            <li>Extensible TaskFactory plugin architecture proven with a second independent domain family (<code className="font-mono text-sky-300">gauge</code>).</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
