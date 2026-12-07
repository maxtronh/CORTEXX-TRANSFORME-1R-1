import { useOverview } from '../hooks/useOverview';
import { normalizeBaseUrl } from '../lib/api';
import { OverviewView } from './OverviewView';

const API_BASE_URL = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL);

export function Overview(): JSX.Element {
  const { state, retry } = useOverview(API_BASE_URL);
  return <OverviewView state={state} onRetry={retry} />;
}
