import type { ReactNode } from 'react';
import { SideNav } from './SideNav';
import { TopBar } from './TopBar';

export function Shell({ children }: { children: ReactNode }): JSX.Element {
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <SideNav />
      <div className="shell__body">
        <TopBar />
        <main id="main" className="content" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}
