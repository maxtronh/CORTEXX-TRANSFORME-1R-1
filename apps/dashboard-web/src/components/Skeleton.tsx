export function Skeleton({ lines = 3 }: { lines?: number }): JSX.Element {
  const rows = Array.from({ length: Math.max(1, lines) }, (_, i) => i);
  // Visual placeholder only; does NOT announce. Use LoadingState for the
  // single accessible "Loading…" announcement to avoid duplicate live regions.
  return (
    <div className="skeleton" aria-hidden="true" role="presentation">
      {rows.map((i) => (
        <span key={i} className="skeleton__line" />
      ))}
    </div>
  );
}
