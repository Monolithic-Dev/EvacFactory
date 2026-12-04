interface ControlsProps {
  seed: number;
  skillId: string;
  persona: 'default' | 'wheelchair';
  band: 'easy' | 'medium' | 'hard';
  style: 'cad' | 'blueprint' | 'sketch';
  loading: boolean;
  onSeedChange: (v: number) => void;
  onSkillChange: (v: string) => void;
  onPersonaChange: (v: 'default' | 'wheelchair') => void;
  onBandChange: (v: 'easy' | 'medium' | 'hard') => void;
  onStyleChange: (v: 'cad' | 'blueprint' | 'sketch') => void;
  onGenerate: () => void;
}

const SKILLS = [
  { id: 'sk01_reachability', label: 'SK01 Reachability' },
  { id: 'sk02_nearest_exit', label: 'SK02 Nearest Exit' },
  { id: 'sk03_distance', label: 'SK03 Distance' },
  { id: 'sk04_cutoff_set', label: 'SK04 Cut-off Set' },
  { id: 'sk05_bottleneck', label: 'SK05 Bottleneck' },
  { id: 'sk06_persona_route', label: 'SK06 Persona Route' },
  { id: 'sk07_hazard_route', label: 'SK07 Hazard Route' },
  { id: 'sk08_orientation', label: 'SK08 Orientation' },
  { id: 'sk09_legend_count', label: 'SK09 Legend Count' },
  { id: 'sk10_counterfactual', label: 'SK10 Counterfactual' },
  { id: 'sk11_second_nearest', label: 'SK11 2nd Nearest' },
  { id: 'sk12_route_verify', label: 'SK12 Route Verify' },
];

export function Controls(props: ControlsProps) {
  return (
    <section
      aria-label="Scene controls"
      className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3"
    >
      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span>Seed</span>
        <input
          type="number"
          value={props.seed}
          onChange={(e) => props.onSeedChange(Number(e.target.value) || 7)}
          className="w-24 rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        />
      </label>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span>Skill</span>
        <select
          value={props.skillId}
          onChange={(e) => props.onSkillChange(e.target.value)}
          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        >
          {SKILLS.map((s) => (
            <option key={s.id} value={s.id}>
              {s.label}
            </option>
          ))}
        </select>
      </label>

      <div className="flex flex-col gap-1 text-xs text-slate-300">
        <span>Persona</span>
        <div className="flex overflow-hidden rounded-md border border-slate-700">
          {(['default', 'wheelchair'] as const).map((p) => (
            <button
              key={p}
              type="button"
              data-testid={`persona-${p}`}
              aria-pressed={props.persona === p}
              onClick={() => props.onPersonaChange(p)}
              className={`px-3 py-1.5 text-xs font-medium capitalize focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                props.persona === p
                  ? 'bg-sky-600 text-white'
                  : 'bg-slate-950 text-slate-300 hover:bg-slate-800'
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span>Band</span>
        <select
          value={props.band}
          onChange={(e) => props.onBandChange(e.target.value as 'easy' | 'medium' | 'hard')}
          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        >
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
      </label>

      <label className="flex flex-col gap-1 text-xs text-slate-300">
        <span>Style</span>
        <select
          value={props.style}
          onChange={(e) => props.onStyleChange(e.target.value as 'cad' | 'blueprint' | 'sketch')}
          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50"
        >
          <option value="cad">CAD</option>
          <option value="blueprint">Blueprint</option>
          <option value="sketch">Sketch</option>
        </select>
      </label>

      <button
        type="button"
        onClick={props.onGenerate}
        disabled={props.loading}
        className="ml-auto rounded-md bg-sky-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-400"
      >
        {props.loading ? 'Generating…' : 'Generate'}
      </button>
    </section>
  );
}
