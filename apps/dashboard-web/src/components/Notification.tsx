import type { ReactNode } from 'react';

export type NotificationKind = 'info' | 'ok' | 'warn' | 'danger';

export function Notification({
  kind = 'info',
  title,
  children,
  live = false,
}: {
  kind?: NotificationKind;
  title?: string;
  children?: ReactNode;
  /** Use only for an asynchronous message; static notices use role="note". */
  live?: boolean;
}): JSX.Element {
  const role = live ? (kind === 'danger' ? 'alert' : 'status') : 'note';
  const ariaLive = live ? (kind === 'danger' ? 'assertive' : 'polite') : undefined;
  return (
    <div className={`notification notification--${kind}`} role={role} aria-live={ariaLive}>
      {title ? <p className="notification__title">{title}</p> : null}
      <div className="notification__body">{children}</div>
    </div>
  );
}
