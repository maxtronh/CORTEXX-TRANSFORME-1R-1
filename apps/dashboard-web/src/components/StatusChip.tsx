export type StatusKind = 'ok' | 'warn' | 'danger' | 'info' | 'unknown';

export function StatusChip({
  kind = 'info',
  label,
  live = false,
}: {
  kind?: StatusKind;
  label: string;
  /** Use only for a value that changes after mount; static chips do not announce. */
  live?: boolean;
}): JSX.Element {
  return (
    <span
      className={`status-chip status-chip--${kind}`}
      role={live ? 'status' : undefined}
      aria-live={live ? 'polite' : undefined}
    >
      <span className="status-chip__dot" aria-hidden="true" />
      {label}
    </span>
  );
}
