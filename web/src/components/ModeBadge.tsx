interface ModeBadgeProps {
  mode: 'live' | 'replay' | 'static';
  replayedFallback?: boolean;
}

export function ModeBadge({ mode, replayedFallback }: ModeBadgeProps) {
  const effective = replayedFallback ? 'replay' : mode;
  const styles =
    effective === 'live'
      ? 'bg-emerald-900/70 text-emerald-200 border-emerald-500/60'
      : effective === 'static'
        ? 'bg-indigo-900/70 text-indigo-200 border-indigo-500/60'
        : 'bg-amber-900/70 text-amber-200 border-amber-500/60';

  const label =
    effective === 'live'
      ? 'LIVE'
      : effective === 'static'
        ? 'STATIC REPLAY'
        : replayedFallback
          ? 'Replayed'
          : 'REPLAY';

  return (
    <span
      data-testid="mode-badge"
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${styles}`}
    >
      <span aria-hidden="true">{effective === 'live' ? '●' : '◆'}</span>
      <span>{label}</span>
    </span>
  );
}
