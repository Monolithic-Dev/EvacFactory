import { useRef, useState } from 'react';
import type { PublicItem, RenderMeta } from '../api';

interface PlanViewerProps {
  item: PublicItem | null;
  imageUrl: string;
  overlayUrl: string;
  renderMeta: RenderMeta | null;
  showOverlay: boolean;
  onToggleOverlay: () => void;
  onFlipDoor: (doorId: string) => void;
}

export function PlanViewer({
  item,
  imageUrl,
  overlayUrl,
  renderMeta,
  showOverlay,
  onToggleOverlay,
  onFlipDoor,
}: PlanViewerProps) {
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [scale, setScale] = useState<{ x: number; y: number }>({ x: 1, y: 1 });

  const updateScale = () => {
    const el = imgRef.current;
    if (!el || !el.naturalWidth || !el.naturalHeight) return;
    setScale({
      x: el.clientWidth / el.naturalWidth,
      y: el.clientHeight / el.naturalHeight,
    });
  };

  const doors = renderMeta?.elements.filter((e) => e.kind === 'door') ?? [];
  const rooms = renderMeta?.elements.filter((e) => e.kind === 'room') ?? [];
  const altText = item
    ? `Evacuation floor plan for ${item.skill_id} (${item.variant}). ${item.question_text}`
    : 'Evacuation floor plan';

  return (
    <div className="flex flex-col gap-2 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-200">Floor Plan</h2>
        <div className="flex items-center gap-2">
          {doors[0] && (
            <button
              type="button"
              data-testid="flip-first-door-btn"
              onClick={() => onFlipDoor(doors[0].id)}
              className="rounded-md border border-amber-500/50 bg-amber-950/60 px-2.5 py-1 text-xs font-medium text-amber-200 hover:bg-amber-900/60 focus:outline-none focus:ring-2 focus:ring-amber-400"
            >
              Flip door ({doors[0].id})
            </button>
          )}
          <button
            type="button"
            data-testid="toggle-overlay-btn"
            aria-pressed={showOverlay}
            onClick={onToggleOverlay}
            className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            {showOverlay ? 'Hide Overlay' : 'Show Overlay'}
          </button>
        </div>
      </div>

      <p className="sr-only">
        {`Evacuation plan with ${rooms.length} rooms and ${doors.length} doors. Press Enter on any door hitbox to toggle blocked state.`}
      </p>

      <div className="relative w-full overflow-hidden rounded-lg border border-slate-800 bg-white">
        {imageUrl ? (
          <img
            ref={imgRef}
            src={showOverlay && overlayUrl ? overlayUrl : imageUrl}
            alt={altText}
            onLoad={updateScale}
            className="block h-auto w-full select-none"
          />
        ) : (
          <div className="h-80 w-full animate-pulse bg-slate-800" />
        )}

        {doors.map((d) => {
          const [x0, y0, x1, y1] = d.bbox_px;
          const left = x0 * scale.x;
          const top = y0 * scale.y;
          const width = Math.max(14, (x1 - x0) * scale.x);
          const height = Math.max(14, (y1 - y0) * scale.y);
          return (
            <button
              key={d.id}
              type="button"
              tabIndex={0}
              data-testid={`door-hitbox-${d.id}`}
              aria-label={`Flip door ${d.id}`}
              onClick={() => onFlipDoor(d.id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onFlipDoor(d.id);
                }
              }}
              style={{ left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` }}
              className="absolute rounded border border-sky-400/50 bg-sky-400/10 transition hover:border-amber-400 hover:bg-amber-400/25 focus:border-amber-400 focus:outline-none focus:ring-2 focus:ring-amber-300"
            />
          );
        })}
      </div>
    </div>
  );
}
