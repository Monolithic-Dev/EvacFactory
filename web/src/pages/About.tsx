export function About() {
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-6">
      <h1 className="text-lg font-bold text-slate-100">About EvacFactory</h1>
      <p className="text-sm text-slate-300">
        EvacFactory is a seeded visual task factory for hazard-aware evacuation floor plans and
        multimodal model evaluation. Every item is verified by dual independent oracles (Oracle 1
        graph solver + Oracle 2 geometric pixel/ID-buffer solver), 12 quality gates (G01–G12),
        and metamorphic twins (orig, flip, dist, abl, abl_ctrl).
      </p>
      <div className="rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-300">
        SceneSpec (seeded) → Dual Oracles (O1 == O2) → Renderer (CAD/Blueprint/Sketch) → Gates
        G01–G12 → Eval Harness &amp; GVS
      </div>
      <div className="text-xs text-slate-400">
        <strong className="text-slate-200">Limitations:</strong> Single-floor synthetic grid plans
        with deterministic symbols; replay mode serves precomputed responses and door flips.
      </div>
    </div>
  );
}
