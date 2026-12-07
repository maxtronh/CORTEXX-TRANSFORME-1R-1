import type { OverviewResponse } from '../src/lib/contracts';

export const validOverviewResponse: OverviewResponse = {
  generated_at: '2026-12-07T12:00:00+00:00',
  api: {
    status: 'ok',
    version: '0.1.0-test',
    environment: 'test',
    offline: true,
  },
  repository: {
    source: 'git',
    branch: 'feat/test',
    head: '376249e27dd53e8c38435277a13ba74bc47ab862',
    head_short: '376249e',
  },
  memory: {
    source: 'PROJECT_MEMORY/TASK_GRAPH.json',
    schema_version: '1.0.0',
    updated_at: '2026-12-06T20:57:23+05:30',
    snapshot_head: 'd1a2364924bd377a9ba57c7544da3ba6013f2e92',
    freshness: {
      state: 'stale',
      current_head: '376249e27dd53e8c38435277a13ba74bc47ab862',
    },
    milestones: [
      {
        id: 'M2.4.17',
        title: 'Validator remediation',
        status: 'VERIFIED_COMPLETE',
        verdict: 'PASS',
        pushed: false,
        depends_on: [],
      },
      {
        id: 'M2.4.18',
        title: 'Holdout evaluation',
        status: 'NOT_STARTED',
        verdict: null,
        pushed: null,
        depends_on: ['M2.4.17'],
      },
    ],
    counts: {
      total: 2,
      by_status: { NOT_STARTED: 1, VERIFIED_COMPLETE: 1 },
    },
  },
  governance: {
    source: 'PROJECT_MEMORY/AGENT_STATE.json',
    sequence: ['antigravity', 'opencode', 'cline'],
    parallel_execution_allowed: false,
    active_lease: false,
  },
  datasets: {
    source: 'data_registry/DATASET_REGISTER.csv',
    total: 8,
    by_status: { 'To audit': 8 },
  },
  engine: { state: 'not_connected', queries_enabled: false },
  warnings: [
    {
      code: 'stale_snapshot',
      source: 'PROJECT_MEMORY/TASK_GRAPH.json',
      message: 'Snapshot head d1a2364 differs from repository head 376249e.',
    },
  ],
};
