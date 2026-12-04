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
