import { StatusChip } from '../components/StatusChip';

export function TopBar(): JSX.Element {
  return (
    <header className="topbar">
      <h1 className="topbar__title">CORTEXX-TRANSFORMERS</h1>
      <div className="topbar__meta">
        <StatusChip kind="info" label="Offline mode" />
        <StatusChip kind="unknown" label="Sprint 2A" />
      </div>
    </header>
  );
}
