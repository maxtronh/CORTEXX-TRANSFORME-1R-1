import { useCallback, useEffect, useState } from 'react';

import { ApiError, getOverview } from '../lib/api';
import type { OverviewResponse } from '../lib/contracts';

export type OverviewState =
  | { status: 'loading' }
  | { status: 'success'; data: OverviewResponse }
  | { status: 'error'; error: ApiError };

export interface UseOverviewResult {
  state: OverviewState;
  retry: () => void;
}

/**
 * One request per load. The effect aborts on unmount and never polls.
 */
export function useOverview(baseUrl: string): UseOverviewResult {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<OverviewState>({ status: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    setState({ status: 'loading' });

    getOverview({ baseUrl, signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setState({ status: 'success', data });
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError =
          error instanceof ApiError
            ? error
            : new ApiError('network', 'Unexpected dashboard client failure.');
        setState({ status: 'error', error: apiError });
      });

    return () => controller.abort();
  }, [attempt, baseUrl]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  return { state, retry };
}
