import type { PublicItem } from '../api';

interface VariantsTabProps {
  items: PublicItem[];
  activeItemId: string;
  imageUrl: (sha: string) => string;
  onSelect: (item: PublicItem) => void;
}

const VARIANT_META: ReadonlyArray<{
  key: 'orig' | 'flip' | 'dist' | 'abl' | 'abl_ctrl';
  label: string;
  desc: string;
}> = [
  { key: 'orig', label: 'ORIG', desc: 'Baseline plan' },
  { key: 'flip', label: 'FLIP', desc: 'Door toggled' },
  { key: 'dist', label: 'DIST', desc: 'Visual clutter' },
  { key: 'abl', label: 'ABL', desc: 'Cue ablated' },
  { key: 'abl_ctrl', label: 'CTRL', desc: 'Control twin' },
];

export function VariantsTab({ items, activeItemId, imageUrl, onSelect }: VariantsTabProps) {
  const byVar = new Map(items.map((it) => [it.variant, it]));

  return (
    <div
      data-testid="variants-panel"
      className="flex flex-col gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-300">
            Metamorphic Group Twins
          </h3>
          <p className="text-[11px] text-slate-400">
            Paired counterfactual, distractor, and ablation plans from the same seed.
          </p>
        </div>
        <span className="rounded-full border border-sky-500/40 bg-sky-950/60 px-2.5 py-0.5 text-xs font-semibold tabular-nums text-sky-200">
          GVS: {items.length}/5 variants
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        {VARIANT_META.map(({ key: v, label, desc }) => {
          const it = byVar.get(v);
          if (!it) {
            return (
              <div
                key={v}
                className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700 bg-slate-950/40 p-2.5 text-xs text-slate-500"
              >
                <span className="font-mono font-semibold">{label}</span>
                <span className="text-[10px]">N/A</span>
              </div>
            );
          }
          const isActive = it.item_id === activeItemId;
          return (
            <button
              key={v}
              type="button"
              data-testid={`variant-thumb-${v}`}
              onClick={() => onSelect(it)}
              className={`flex flex-col gap-1.5 rounded-xl border p-2 text-left transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                isActive
                  ? 'border-sky-400 bg-sky-950/60 shadow-md shadow-sky-900/30'
                  : 'border-slate-700/80 bg-slate-950/80 hover:border-slate-500'
              }`}
            >
              <img
                src={imageUrl(it.image_sha256)}
                alt={`${v} variant plan`}
                className="aspect-square w-full rounded-lg bg-white object-contain"
              />
              <div>
                <div className="font-mono text-xs font-bold text-slate-100">{label}</div>
                <div className="truncate text-[10px] text-slate-400">{desc}</div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
