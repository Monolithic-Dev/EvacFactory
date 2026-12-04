interface ControlsProps {
  seed: number;
  skillId: string;
  persona: 'default' | 'wheelchair';
  band: 'easy' | 'medium' | 'hard';
  style: 'cad' | 'blueprint' | 'sketch';
  loading: boolean;
  sampleIndex?: number;
  totalSamples?: number;
  onPrevSample?: () => void;
  onNextSample?: () => void;
  onSeedChange: (v: number) => void;
  onSkillChange: (v: string) => void;
  onPersonaChange: (v: 'default' | 'wheelchair') => void;
  onBandChange: (v: 'easy' | 'medium' | 'hard') => void;
  onStyleChange: (v: 'cad' | 'blueprint' | 'sketch') => void;
  onGenerate: () => void;
}

const SKILLS = [
  { id: 'sk01_reachability', label: 'SK01 · Reachability' },
  { id: 'sk02_nearest_exit', label: 'SK02 · Nearest Exit' },
  { id: 'sk03_distance', label: 'SK03 · Distance' },
  { id: 'sk04_cutoff_set', label: 'SK04 · Cut-off Set' },
  { id: 'sk05_bottleneck', label: 'SK05 · Bottleneck' },
  { id: 'sk06_persona_route', label: 'SK06 · Persona Route' },
  { id: 'sk07_hazard_route', label: 'SK07 · Hazard Route' },
  { id: 'sk08_orientation', label: 'SK08 · Orientation' },
  { id: 'sk09_legend_count', label: 'SK09 · Legend Count' },
  { id: 'sk10_counterfactual', label: 'SK10 · Counterfactual' },
  { id: 'sk11_second_nearest', label: 'SK11 · 2nd Nearest' },
  { id: 'sk12_route_verify', label: 'SK12 · Route Verify' },
];

export function Controls(props: ControlsProps) {
  const hasSamples = (props.totalSamples ?? 0) > 1;

  return (
    <section
      aria-label="Scene controls"
      className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-3.5 shadow-lg shadow-black/20 backdrop-blur"
    >
      <div className="flex flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Seed</span>
        <div className="flex items-center">
          <input
            type="number"
            aria-label="Seed"
            value={props.seed}
            onChange={(e) => props.onSeedChange(Number(e.target.value) || 7)}
            className="w-20 rounded-l-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm tabular-nums text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/40"
          />
          <button
            type="button"
            title="Randomize seed"
            aria-label="Randomize seed"
            onClick={() => props.onSeedChange(Math.floor(Math.random() * 900) + 1)}
            className="rounded-r-lg border border-l-0 border-slate-700 bg-slate-800/80 px-2 py-1.5 text-sm text-slate-300 transition hover:bg-slate-700 hover:text-white focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            🎲
          </button>
        </div>
      </div>

      <label className="flex min-w-[170px] flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Reasoning Skill</span>
        <select
          value={props.skillId}
          onChange={(e) => props.onSkillChange(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/40"
        >
          {SKILLS.map((s) => (
            <option key={s.id} value={s.id}>
              {s.label}
            </option>
          ))}
        </select>
      </label>

      <div className="flex flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Evacuee Persona</span>
        <div className="flex overflow-hidden rounded-lg border border-slate-700 bg-slate-950 p-0.5">
          {(['default', 'wheelchair'] as const).map((p) => (
            <button
              key={p}
              type="button"
              data-testid={`persona-${p}`}
              aria-pressed={props.persona === p}
              onClick={() => props.onPersonaChange(p)}
              className={`rounded-md px-3 py-1 text-xs font-semibold capitalize transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                props.persona === p
                  ? 'bg-sky-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`}
            >
              {p === 'wheelchair' ? '♿ Wheelchair' : '🚶 Default'}
            </button>
          ))}
        </div>
      </div>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Difficulty</span>
        <select
          value={props.band}
          onChange={(e) => props.onBandChange(e.target.value as 'easy' | 'medium' | 'hard')}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/40"
        >
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
      </label>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span className="font-medium text-slate-400">Render Style</span>
        <select
          value={props.style}
          onChange={(e) => props.onStyleChange(e.target.value as 'cad' | 'blueprint' | 'sketch')}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/40"
        >
          <option value="cad">CAD</option>
          <option value="blueprint">Blueprint</option>
          <option value="sketch">Sketch</option>
        </select>
      </label>

      <div className="ml-auto flex flex-wrap items-center gap-2">
        {hasSamples && props.onPrevSample && props.onNextSample && (
          <div className="flex items-center gap-1 rounded-lg border border-slate-700/80 bg-slate-950/90 px-1.5 py-1">
            <button
              type="button"
              onClick={props.onPrevSample}
              aria-label="Previous built item"
              className="rounded px-2 py-0.5 text-xs font-semibold text-slate-300 hover:bg-slate-800 hover:text-white focus:outline-none focus:ring-2 focus:ring-sky-400"
            >
              ←
            </button>
            <span className="px-1.5 font-mono text-[11px] tabular-nums text-slate-400">
              {(props.sampleIndex ?? 0) + 1}/{props.totalSamples}
            </span>
            <button
              type="button"
              onClick={props.onNextSample}
              aria-label="Next built item"
              className="rounded px-2 py-0.5 text-xs font-semibold text-slate-300 hover:bg-slate-800 hover:text-white focus:outline-none focus:ring-2 focus:ring-sky-400"
            >
              →
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={props.onGenerate}
          disabled={props.loading}
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-sky-600 to-cyan-600 px-4 py-1.5 text-sm font-semibold text-white shadow-md shadow-sky-900/40 transition hover:from-sky-500 hover:to-cyan-500 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          {props.loading ? (
            <>
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
              <span>Generating…</span>
            </>
          ) : (
            <span>Load / Generate</span>
          )}
        </button>
      </div>
    </section>
  );
}
