import { parseOverviewResponse } from './contracts';
import type { OverviewResponse } from './contracts';

export const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000';
export const REQUEST_TIMEOUT_MS = 5000;

export type ApiErrorKind = 'timeout' | 'network' | 'http' | 'contract' | 'aborted';

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
  }
}

export function normalizeBaseUrl(raw: string | undefined): string {
  const value = typeof raw === 'string' ? raw.trim() : '';
  if (!value) return DEFAULT_API_BASE_URL;
  return value.replace(/\/+$/, '');
}

export interface GetOverviewOptions {
  baseUrl: string;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

/**
 * Single typed GET for the read-only Overview. The caller owns unmount/abort;
 * this function owns timeout, HTTP classification, JSON parsing, and validation.
 */
export async function getOverview(options: GetOverviewOptions): Promise<OverviewResponse> {
  const { baseUrl, signal, timeoutMs = REQUEST_TIMEOUT_MS } = options;
  const fetchImpl = options.fetchImpl ?? fetch;
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const onAbort = (): void => controller.abort();

  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener('abort', onAbort, { once: true });
  }

  try {
    const response = await fetchImpl(`${normalizeBaseUrl(baseUrl)}/api/v1/overview`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      credentials: 'omit',
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new ApiError(
        'http',
        `Dashboard API returned HTTP ${response.status}.`,
        response.status,
      );
    }

    const text = await response.text();
    let payload: unknown;
    try {
      payload = JSON.parse(text);
    } catch {
      throw new ApiError('contract', 'Dashboard API returned invalid JSON.');
    }

    const parsed = parseOverviewResponse(payload);
    if (!parsed.ok) {
      throw new ApiError(
        'contract',
        `Dashboard API response failed validation: ${parsed.error}`,
      );
    }
    return parsed.value;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (controller.signal.aborted) {
      if (timedOut) {
        throw new ApiError(
          'timeout',
          `Dashboard API request timed out after ${timeoutMs / 1000} seconds.`,
        );
      }
      throw new ApiError('aborted', 'Dashboard API request was cancelled.');
    }
    throw new ApiError('network', 'Could not reach the Dashboard API.');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', onAbort);
  }
}
