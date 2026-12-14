import type { ReactNode } from 'react';

import { Notification } from './Notification';

export function Qualification({
  title,
  children,
  kind = 'warn',
}: {
  title: string;
  children: ReactNode;
  kind?: 'info' | 'ok' | 'warn' | 'danger';
}): JSX.Element {
  return (
    <Notification kind={kind} title={title}>
      {children}
    </Notification>
  );
}
