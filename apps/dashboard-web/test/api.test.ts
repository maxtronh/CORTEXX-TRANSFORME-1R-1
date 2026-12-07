import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError, getOverview, normalizeBaseUrl } from '../src/lib/api';
import { parseOverviewResponse } from '../src/lib/contracts';
import { validOverviewResponse } from './fixtures';

function jsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(payload),
  } as unknown as Response;
}

function captureFetch(
  payload: unknown,
  status = 200,
): { fetchImpl: typeof fetch; calls: Array<{ url: string; init?: RequestInit }> } {
  const calls: Array<{ url: string; init?: RequestInit }> = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), init });
    return jsonResponse(payload, status);
  }) as typeof fetch;
  return { fetchImpl, calls };
}

function hangingFetch(): typeof fetch {
  return ((_input: RequestInfo | URL, init?: RequestInit) =>
    new Promise<Response>((_resolve, reject) => {
      const signal = init?.signal;
      if (signal?.aborted) {
        reject(new Error('aborted'));
        return;
      }
      signal?.addEventListener('abort', () => reject(new Error('aborted')), {
        once: true,
      });
    })) as typeof fetch;
}

test('normalizeBaseUrl trims, strips trailing slashes, and defaults', () => {
  assert.equal(normalizeBaseUrl(undefined), 'http://127.0.0.1:8000');
  assert.equal(normalizeBaseUrl('   '), 'http://127.0.0.1:8000');
  assert.equal(normalizeBaseUrl(' http://localhost:9000/// '), 'http://localhost:9000');
});

test('getOverview calls the read-only endpoint and validates the payload', async () => {
  const { fetchImpl, calls } = captureFetch(validOverviewResponse);

  const result = await getOverview({ baseUrl: 'http://api.test/', fetchImpl });

  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'http://api.test/api/v1/overview');
  assert.equal(calls[0].init?.method, 'GET');
  assert.equal(calls[0].init?.credentials, 'omit');
  assert.equal(
    (calls[0].init?.headers as Record<string, string>).Accept,
    'application/json',
  );
  assert.deepEqual(result, validOverviewResponse);
});

test('getOverview classifies HTTP failures', async () => {
  const { fetchImpl } = captureFetch({ error: 'nope' }, 503);

  await assert.rejects(
    getOverview({ baseUrl: 'http://api.test', fetchImpl }),
    (error: unknown) =>
      error instanceof ApiError && error.kind === 'http' && error.status === 503,
  );
});

test('getOverview classifies invalid JSON as a contract failure', async () => {
  const fetchImpl = (async () =>
    ({
      ok: true,
      status: 200,
      text: async () => '<html>not json</html>',
    }) as unknown as Response) as typeof fetch;

  await assert.rejects(
    getOverview({ baseUrl: 'http://api.test', fetchImpl }),
    (error: unknown) => error instanceof ApiError && error.kind === 'contract',
  );
});

test('getOverview rejects a response that violates the contract', async () => {
  const payload = {
    ...validOverviewResponse,
    memory: validOverviewResponse.memory
      ? {
          ...validOverviewResponse.memory,
          counts: { total: 99, by_status: { NOT_STARTED: 1 } },
        }
      : null,
  };
  const { fetchImpl } = captureFetch(payload);

  await assert.rejects(
    getOverview({ baseUrl: 'http://api.test', fetchImpl }),
    (error: unknown) =>
      error instanceof ApiError &&
      error.kind === 'contract' &&
      error.message.includes('memory.counts.total'),
  );
});

test('getOverview times out and reports the timeout kind', async () => {
  await assert.rejects(
    getOverview({ baseUrl: 'http://api.test', fetchImpl: hangingFetch(), timeoutMs: 20 }),
    (error: unknown) => error instanceof ApiError && error.kind === 'timeout',
  );
});

test('getOverview reports caller cancellation as aborted', async () => {
  const controller = new AbortController();
  const request = getOverview({
    baseUrl: 'http://api.test',
    fetchImpl: hangingFetch(),
    signal: controller.signal,
    timeoutMs: 5000,
  });
  controller.abort();

  await assert.rejects(
    request,
    (error: unknown) => error instanceof ApiError && error.kind === 'aborted',
  );
});

test('getOverview classifies network failures', async () => {
  const fetchImpl = (async () => {
    throw new TypeError('fetch failed');
  }) as typeof fetch;

  await assert.rejects(
    getOverview({ baseUrl: 'http://api.test', fetchImpl }),
    (error: unknown) => error instanceof ApiError && error.kind === 'network',
  );
});

const NULL_SOURCE_CASES = [
  ['repository', 'git'],
  ['memory', 'PROJECT_MEMORY/TASK_GRAPH.json'],
  ['governance', 'PROJECT_MEMORY/AGENT_STATE.json'],
  ['datasets', 'data_registry/DATASET_REGISTER.csv'],
] as const;

for (const [field, source] of NULL_SOURCE_CASES) {
  test(`parseOverviewResponse rejects null ${field} without a ${source} warning`, () => {
    const parsed = parseOverviewResponse({
      ...validOverviewResponse,
      [field]: null,
      warnings: [],
    });

    assert.equal(parsed.ok, false);
    if (!parsed.ok) assert.match(parsed.error, /warning/);
  });
}

test('parseOverviewResponse accepts null sources with corresponding warnings', () => {
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    repository: null,
    memory: null,
    governance: null,
    datasets: null,
    warnings: [
      {
        code: 'git_unavailable',
        source: 'git',
        message: 'git unavailable',
      },
      {
        code: 'task_graph_missing',
        source: 'PROJECT_MEMORY/TASK_GRAPH.json',
        message: 'memory unavailable',
      },
      {
        code: 'agent_state_missing',
        source: 'PROJECT_MEMORY/AGENT_STATE.json',
        message: 'governance unavailable',
      },
      {
        code: 'dataset_registry_missing',
        source: 'data_registry/DATASET_REGISTER.csv',
        message: 'datasets unavailable',
      },
    ],
  });

  assert.equal(parsed.ok, true);
});

test('parseOverviewResponse rejects a null source with only an unrelated warning', () => {
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    memory: null,
    warnings: [
      {
        code: 'git_unavailable',
        source: 'git',
        message: 'git unavailable',
      },
    ],
  });

  assert.equal(parsed.ok, false);
  if (!parsed.ok) assert.match(parsed.error, /warning/);
});

test('parseOverviewResponse accepts a null pushed value', () => {
  const memory = validOverviewResponse.memory;
  assert.ok(memory);
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    memory: {
      ...memory,
      milestones: memory.milestones.map((milestone) => ({
        ...milestone,
        pushed: null,
      })),
    },
  });

  assert.equal(parsed.ok, true);
});

test('parseOverviewResponse rejects a non-boolean pushed value', () => {
  const memory = validOverviewResponse.memory;
  assert.ok(memory);
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    memory: {
      ...memory,
      milestones: memory.milestones.map((milestone) => ({
        ...milestone,
        pushed: 'yes',
      })),
    },
  });

  assert.equal(parsed.ok, false);
  if (!parsed.ok) assert.match(parsed.error, /milestone/);
});

test('parseOverviewResponse rejects an unknown freshness state', () => {
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    memory: validOverviewResponse.memory
      ? {
          ...validOverviewResponse.memory,
          freshness: { state: 'ancient', current_head: null },
        }
      : null,
  });

  assert.equal(parsed.ok, false);
  if (!parsed.ok) assert.match(parsed.error, /freshness/);
});

test('parseOverviewResponse rejects a non-boolean lease flag', () => {
  const parsed = parseOverviewResponse({
    ...validOverviewResponse,
    governance: validOverviewResponse.governance
      ? { ...validOverviewResponse.governance, active_lease: 'yes' }
      : null,
  });

  assert.equal(parsed.ok, false);
  if (!parsed.ok) assert.match(parsed.error, /active_lease/);
});
