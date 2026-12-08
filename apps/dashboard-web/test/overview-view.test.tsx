import assert from 'node:assert/strict';
import { test } from 'node:test';
import { renderToString } from 'react-dom/server';

import { ApiError } from '../src/lib/api';
import { OverviewView } from '../src/pages/OverviewView';
import { validOverviewResponse } from './fixtures';

const noop = (): void => {};

test('OverviewView renders a single loading announcement and skeletons', () => {
  const html = renderToString(
    <OverviewView state={{ status: 'loading' }} onRetry={noop} />,
  );

  assert.match(html, /aria-busy="true"/);
  assert.match(html, /role="status"/);
  assert.match(html, /Loading dashboard status/);
  assert.match(html, /aria-hidden="true"/);
  assert.doesNotMatch(html, /API connected/);
});

test('OverviewView renders an error with retry and no fabricated data', () => {
  const html = renderToString(
    <OverviewView
      state={{
        status: 'error',
        error: new ApiError('timeout', 'timed out'),
      }}
      onRetry={noop}
    />,
  );

  assert.match(html, /role="alert"/);
  assert.match(html, /did not respond within 5 seconds/);
  assert.match(html, /<button[^>]*>Retry<\/button>/);
  assert.doesNotMatch(html, /To audit/);
  assert.doesNotMatch(html, /VERIFIED_COMPLETE/);
});

test('OverviewView distinguishes HTTP and contract error titles', () => {
  const http = renderToString(
    <OverviewView
      state={{
        status: 'error',
        error: new ApiError('http', 'HTTP 503', 503),
      }}
      onRetry={noop}
    />,
  );
  assert.match(http, /Dashboard API error \(HTTP 503\)/);
  assert.doesNotMatch(http, /Dashboard API unavailable/);

  const contract = renderToString(
    <OverviewView
      state={{
        status: 'error',
        error: new ApiError('contract', 'bad contract'),
      }}
      onRetry={noop}
    />,
  );
  assert.match(contract, /Dashboard API contract error/);
  assert.doesNotMatch(contract, /Dashboard API unavailable/);
});

test('OverviewView renders evidence-backed success data', () => {
  const html = renderToString(
    <OverviewView
      state={{ status: 'success', data: validOverviewResponse }}
      onRetry={noop}
    />,
  );

  assert.match(html, /API connected/);
  assert.match(html, /Degraded · 1 source warning/);
  assert.match(html, /Offline mode/);
  assert.match(html, /0\.1\.0-test/);
  assert.match(html, /feat\/test/);
  assert.match(html, /376249e/);
  assert.match(
    html,
    /Full HEAD: <code>376249e27dd53e8c38435277a13ba74bc47ab862<\/code>/,
  );
  assert.match(html, /Stale snapshot/);
  assert.match(html, /d1a2364/);
  assert.match(html, /8 registered/);
  assert.match(html, /To audit/);
  assert.match(html, /VERIFIED_COMPLETE/);
  assert.match(html, /NOT_STARTED/);
  assert.match(html, /Parallel execution:/);
  assert.match(html, /<code>disabled<\/code>/);
  assert.match(html, /Not connected/);
  assert.match(html, /stale_snapshot/);
  assert.match(html, /role="status"/);
  assert.match(html, /Dataset registry counts by exact source status/);
  assert.match(html, /Milestones from the memory snapshot/);
  assert.match(html, /No recent activity or event stream/);
});

test('OverviewView renders Yes, No, and Unknown pushed values', () => {
  const memory = validOverviewResponse.memory;
  assert.ok(memory);
  const html = renderToString(
    <OverviewView
      state={{
        status: 'success',
        data: {
          ...validOverviewResponse,
          memory: {
            ...memory,
            milestones: [
              {
                id: 'M-pushed-yes',
                title: 'Pushed yes',
                status: 'COMPLETED',
                verdict: null,
                pushed: true,
                depends_on: [],
              },
              {
                id: 'M-pushed-no',
                title: 'Pushed no',
                status: 'COMPLETED',
                verdict: null,
                pushed: false,
                depends_on: [],
              },
              {
                id: 'M-pushed-unknown',
                title: 'Pushed unknown',
                status: 'COMPLETED',
                verdict: null,
                pushed: null,
                depends_on: [],
              },
            ],
            counts: { total: 3, by_status: { COMPLETED: 3 } },
          },
          warnings: [],
        },
      }}
      onRetry={noop}
    />,
  );

  assert.match(
    html,
    /M-pushed-yes<\/th><td>Pushed yes<\/td><td>COMPLETED<\/td><td>Yes<\/td>/,
  );
  assert.match(
    html,
    /M-pushed-no<\/th><td>Pushed no<\/td><td>COMPLETED<\/td><td>No<\/td>/,
  );
  assert.match(
    html,
    /M-pushed-unknown<\/th><td>Pushed unknown<\/td><td>COMPLETED<\/td><td>Unknown<\/td>/,
  );
});

test('OverviewView marks unavailable sources as unavailable', () => {
  const html = renderToString(
    <OverviewView
      state={{
        status: 'success',
        data: {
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
        },
      }}
      onRetry={noop}
    />,
  );

  assert.match(html, /Git state unavailable/);
  assert.match(html, /Snapshot unavailable/);
  assert.match(html, /Governance unavailable/);
  assert.match(html, /Registry unavailable/);
  assert.match(html, /Milestone data unavailable/);
  assert.match(html, /Degraded · 4 source warnings/);
  assert.match(html, /git_unavailable/);
  assert.match(html, /task_graph_missing/);
  assert.match(html, /agent_state_missing/);
  assert.match(html, /dataset_registry_missing/);
  assert.doesNotMatch(html, /8 registered/);
});

test('OverviewView distinguishes disabled offline mode from API connectivity', () => {
  const html = renderToString(
    <OverviewView
      state={{
        status: 'success',
        data: {
          ...validOverviewResponse,
          api: { ...validOverviewResponse.api, offline: false },
        },
      }}
      onRetry={noop}
    />,
  );

  assert.match(html, /API connected/);
  assert.match(html, /Offline mode disabled/);
  assert.doesNotMatch(html, />Offline mode</);
});

test('OverviewView renders current freshness and empty collections honestly', () => {
  const memory = validOverviewResponse.memory;
  const html = renderToString(
    <OverviewView
      state={{
        status: 'success',
        data: {
          ...validOverviewResponse,
          memory: memory
            ? {
                ...memory,
                freshness: { state: 'current', current_head: null },
                milestones: [],
                counts: { total: 0, by_status: {} },
              }
            : null,
          datasets: validOverviewResponse.datasets
            ? { ...validOverviewResponse.datasets, total: 0, by_status: {} }
            : null,
          warnings: [],
        },
      }}
      onRetry={noop}
    />,
  );

  assert.match(html, />Current</);
  assert.doesNotMatch(html, /Stale snapshot/);
  assert.match(html, /No milestones recorded/);
  assert.match(html, /No status values recorded/);
  assert.match(html, /0 registered/);
});

test('OverviewView reports unknown freshness when HEAD comparison is impossible', () => {
  const memory = validOverviewResponse.memory;
  const html = renderToString(
    <OverviewView
      state={{
        status: 'success',
        data: {
          ...validOverviewResponse,
          repository: null,
          memory: memory
            ? {
                ...memory,
                snapshot_head: null,
                freshness: { state: 'unknown', current_head: null },
              }
            : null,
          warnings: [],
        },
      }}
      onRetry={noop}
    />,
  );

  assert.match(html, /Freshness unknown/);
  assert.match(html, /Git state unavailable/);
  assert.doesNotMatch(html, /Stale snapshot/);
  assert.doesNotMatch(html, />Current</);
});
