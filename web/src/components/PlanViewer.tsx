import { useEffect, useRef, useState } from 'react';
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
  const [zoom, setZoom] = useState<number>(1);
  const [hoveredDoor, setHoveredDoor] = useState<string | null>(null);

  const updateScale = () => {
    const el = imgRef.current;
    if (!el || !el.naturalWidth || !el.naturalHeight) return;
    setScale({
      x: el.clientWidth / el.naturalWidth,
      y: el.clientHeight / el.naturalHeight,
    });
  };

  useEffect(() => {
    updateScale();
    const onResize = () => updateScale();
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [zoom, imageUrl, showOverlay]);

  const doors = renderMeta?.elements.filter((e) => e.kind === 'door') ?? [];
  const rooms = renderMeta?.elements.filter((e) => e.kind === 'room') ?? [];
  const altText = item
    ? `Evacuation floor plan for ${item.skill_id} (${item.variant}). ${item.question_text}`
    : 'Evacuation floor plan';

  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/20 backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-white">Interactive Floor Plan</h2>
          {item && (
            <span className="rounded-md border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-400">
              {item.scene_id}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex items-center rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-[11px]">
            {[1, 1.25, 1.5].map((z) => (
              <button
                key={z}
                type="button"
                onClick={() => setZoom(z)}
                className={`rounded px-1.5 py-0.5 font-mono transition ${
                  zoom === z ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {Math.round(z * 100)}%
              </button>
            ))}
          </div>

          {doors[0] && (
            <button
              type="button"
              data-testid="flip-first-door-btn"
              onClick={() => onFlipDoor(doors[0].id)}
              className="rounded-lg border border-amber-500/50 bg-amber-950/60 px-2.5 py-1 text-xs font-semibold text-amber-200 transition hover:bg-amber-900/60 focus:outline-none focus:ring-2 focus:ring-amber-400"
            >
              Flip door ({doors[0].id})
            </button>
          )}
          <button
            type="button"
            data-testid="toggle-overlay-btn"
            aria-pressed={showOverlay}
            onClick={onToggleOverlay}
            className={`rounded-lg border px-2.5 py-1 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
              showOverlay
                ? 'border-sky-400/60 bg-sky-900/60 text-sky-100'
                : 'border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700'
            }`}
          >
            {showOverlay ? 'Hide Overlay' : 'Show Overlay'}
          </button>
        </div>
      </div>

      <p className="sr-only">
        {`Evacuation plan with ${rooms.length} rooms and ${doors.length} doors. Press Enter on any door hitbox to toggle blocked state.`}
      </p>

      <div className="bg-grid-pattern relative max-h-[520px] w-full overflow-auto rounded-xl border border-slate-800 bg-slate-950/80 p-2">
        <div
          className="relative mx-auto overflow-hidden rounded-lg bg-white shadow-inner"
          style={{ width: `${Math.round(zoom * 100)}%` }}
        >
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
            const width = Math.max(16, (x1 - x0) * scale.x);
            const height = Math.max(16, (y1 - y0) * scale.y);
            const isHovered = hoveredDoor === d.id;
            return (
              <button
                key={d.id}
                type="button"
                tabIndex={0}
                data-testid={`door-hitbox-${d.id}`}
                aria-label={`Flip door ${d.id}`}
                title={`Click or press Enter to toggle door ${d.id}`}
                onMouseEnter={() => setHoveredDoor(d.id)}
                onMouseLeave={() => setHoveredDoor(null)}
                onClick={() => onFlipDoor(d.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onFlipDoor(d.id);
                  }
                }}
                style={{ left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` }}
                className="group absolute rounded border border-sky-500/60 bg-sky-400/15 transition hover:border-amber-400 hover:bg-amber-400/30 focus:border-amber-400 focus:outline-none focus:ring-2 focus:ring-amber-300"
              >
                {isHovered && (
                  <span className="pointer-events-none absolute -top-6 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-slate-900 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-amber-200 shadow">
                    Flip {d.id}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-sky-400" />
            Click any highlighted door hitbox to test counterfactual flip
          </span>
        </div>
        <div className="flex items-center gap-3 font-mono tabular-nums">
          <span>Rooms: {rooms.length}</span>
          <span>Doors: {doors.length}</span>
          {item && (
            <span>
              Vis ≥ {(item.evidence.min_visibility * 100).toFixed(0)}%
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
