// Shared navigation contract + items. Extracted to break the
// router.tsx <-> SideNav.tsx circular dependency. No scientific data; static.
export interface NavItem {
  path: string;
  label: string;
  /** True when the page is functional in M1. */
  ready: boolean;
}

// Reserved future sections. Only Overview + NotFound are functional in M1;
// everything else renders a clearly-labelled placeholder (no fabricated data).
export const navItems: NavItem[] = [
  { path: '/', label: 'Overview', ready: true },
  { path: '/brain', label: 'Scientific Brain', ready: false },
  { path: '/evidence', label: 'Evidence Explorer', ready: false },
  { path: '/claims', label: 'Claims', ready: false },
  { path: '/nasa', label: 'NASA Data Center', ready: false },
  { path: '/neo', label: 'NEO Analytics', ready: false },
  { path: '/benchmark', label: 'Benchmark Lab', ready: false },
  { path: '/agents', label: 'Agent Control', ready: false },
  { path: '/settings', label: 'Settings', ready: false },
];
