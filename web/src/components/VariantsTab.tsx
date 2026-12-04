import type { PublicItem } from '../api';

interface VariantsTabProps {
  items: PublicItem[];
  activeItemId: string;
  imageUrl: (sha: string) => string;
  onSelect: (item: PublicItem) => void;
}

const VARIANT_ORDER = ['orig', 'flip', 'dist', 'abl', 'abl_ctrl'] as const;

export function VariantsTab({ items, activeItemId, imageUrl, onSelect }: VariantsTabProps) {
  const byVar = new Map(items.map((it) => [it.variant, it]));

  return (
    <div data-testid="variants-panel" className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Metamorphic Group Variants
        </h3>
        <span className="rounded-full border border-sky-500/40 bg-sky-950/60 px-2.5 py-0.5 text-xs font-semibold text-sky-200">
          GVS: {items.length}/5 variants
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {VARIANT_ORDER.map((v) => {
          const it = byVar.get(v);
          if (!it) {
            return (
              <div
                key={v}
                className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-700 bg-slate-950/40 p-2 text-xs text-slate-500"
              >
                <span className="font-mono uppercase">{v}</span>
                <span>N/A</span>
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
              className={`flex flex-col gap-1 rounded-lg border p-1.5 text-left transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                isActive
                  ? 'border-sky-400 bg-sky-950/60'
                  : 'border-slate-700 bg-slate-950 hover:border-slate-500'
              }`}
            >
              <img
                src={imageUrl(it.image_sha256)}
                alt={`${v} variant plan`}
                className="aspect-square w-full rounded bg-white object-contain"
              />
              <span className="font-mono text-xs font-semibold uppercase text-slate-200">
                {v}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
