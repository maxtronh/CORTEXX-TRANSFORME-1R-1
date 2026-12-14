import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  parseOverviewResponse,
  type DatasetRegisterEntry,
  type ProjectRegisterEntry,
} from '../src/lib/contracts';
import { makeDataset, makeProject } from './fixtures';

function payload(project: ProjectRegisterEntry, dataset: DatasetRegisterEntry): unknown {
  return {
    generated_at: '2026-12-12T00:00:00Z',
    api: { status: 'ok', version: 'test', environment: 'test', offline: true },
    warnings: [
      { code: 'git_unavailable', source: 'git', message: 'git is unavailable in the test fixture.' },
      {
        code: 'task_graph_missing',
        source: 'PROJECT_MEMORY/TASK_GRAPH.json',
        message: 'memory is unavailable in the test fixture.',
      },
      {
        code: 'governance_unavailable',
        source: 'PROJECT_MEMORY/AGENT_STATE.json',
        message: 'governance is unavailable in the test fixture.',
      },
    ],
    repository: null,
    memory: null,
    governance: null,
    projects: { source: 'docs/PROJECT_REGISTER.csv', total: 1, projects: [project] },
    datasets: {
      source: 'data_registry/DATASET_REGISTER.csv',
      total: 1,
      by_status: { [dataset.status]: 1 },
      records: [dataset],
    },
    engine: { state: 'not_connected', queries_enabled: false },
  };
}

function accepted(project: ProjectRegisterEntry, dataset: DatasetRegisterEntry): boolean {
  return parseOverviewResponse(payload(project, dataset)).ok;
}

test('T04FE-D01 dataset status conditional accepted', () => {
  assert.equal(accepted(makeProject(), makeDataset({ status: 'conditional' })), true);
});

test('T04FE-D02 dataset status candidate accepted', () => {
  assert.equal(accepted(makeProject(), makeDataset({ status: 'candidate' })), true);
});

test('T04FE-D03 dataset status no_go accepted', () => {
  assert.equal(accepted(makeProject(), makeDataset({ status: 'no_go' })), true);
});

test('T04FE-D04 dataset status blocked accepted', () => {
  assert.equal(accepted(makeProject(), makeDataset({ status: 'blocked' })), true);
});

test('T04FE-D05 dataset status retired accepted', () => {
  assert.equal(accepted(makeProject(), makeDataset({ status: 'retired' })), true);
});

test('T04FE-D06 dataset status go rejected at parse time', () => {
  const result = parseOverviewResponse(payload(makeProject(), makeDataset({ status: 'go' as never })));
  assert.equal(result.ok, false);
});

test('T04FE-P01 validation_status VALIDATED rejected at parse time', () => {
  const result = parseOverviewResponse(
    payload(makeProject({ validation_status: 'VALIDATED' as never }), makeDataset()),
  );
  assert.equal(result.ok, false);
});

test('T04FE-P02 uncertainty_status QUANTIFIED rejected at parse time', () => {
  const result = parseOverviewResponse(
    payload(makeProject({ uncertainty_status: 'QUANTIFIED' as never }), makeDataset()),
  );
  assert.equal(result.ok, false);
});

test('T04FE-P03 review_status REVIEWED accepted in exact enum cell', () => {
  assert.equal(accepted(makeProject({ review_status: 'REVIEWED' }), makeDataset()), true);
});

test('T04FE-P04 dashboard_status INTEGRATED accepted in exact enum cell', () => {
  assert.equal(accepted(makeProject({ dashboard_status: 'INTEGRATED' }), makeDataset()), true);
});

test('T04FE-P05 merge_status MERGED_TO_MAIN accepted in exact enum cell', () => {
  assert.equal(accepted(makeProject({ merge_status: 'MERGED_TO_MAIN' }), makeDataset()), true);
});

test('T04FE-P06 qualified workflow-only statuses accepted', () => {
  assert.equal(
    accepted(
      makeProject({
        baseline_status: 'REPRODUCIBLE',
        api_status: 'VERIFIED',
        dashboard_status: 'VERIFIED',
        test_status: 'TESTED',
        implementation_status: 'IMPLEMENTED',
        dataset_audit_status: 'DATA_AUDITED',
        docs_status: 'COMPLETE',
        pr_status: 'MERGED',
        merge_status: 'NOT_MERGED',
      }),
      makeDataset(),
    ),
    true,
  );
});

test('T04FE-P07 malformed missing blank and wrong-type payloads rejected', () => {
  assert.equal(parseOverviewResponse(null).ok, false);
  assert.equal(parseOverviewResponse({}).ok, false);
  const bad = payload(makeProject(), makeDataset()) as { projects: { projects: unknown[] } };
  bad.projects.projects[0] = { ...makeProject(), validation_status: '' };
  assert.equal(parseOverviewResponse(bad).ok, false);
  const wrongType = payload(makeProject(), makeDataset()) as { projects: { projects: unknown[] } };
  wrongType.projects.projects[0] = { ...makeProject(), wave: '1' };
  assert.equal(parseOverviewResponse(wrongType).ok, false);
});

test('T04FE-P08 rejected and preserved status sets remain behaviorally consistent', () => {
  // The authoritative literal-to-decision-to-test trace is recorded in the
  // T04-FE implementation report; this test verifies the behavioral outcome.
  const rejectedDataset = parseOverviewResponse(payload(makeProject(), makeDataset({ status: 'go' as never })));
  const rejectedValidation = parseOverviewResponse(
    payload(makeProject({ validation_status: 'VALIDATED' as never }), makeDataset()),
  );
  const rejectedUncertainty = parseOverviewResponse(
    payload(makeProject({ uncertainty_status: 'QUANTIFIED' as never }), makeDataset()),
  );
  assert.equal(rejectedDataset.ok, false);
  assert.equal(rejectedValidation.ok, false);
  assert.equal(rejectedUncertainty.ok, false);
  for (const status of ['conditional', 'candidate', 'no_go', 'blocked', 'retired'] as const) {
    assert.equal(accepted(makeProject(), makeDataset({ status })), true);
  }
});
