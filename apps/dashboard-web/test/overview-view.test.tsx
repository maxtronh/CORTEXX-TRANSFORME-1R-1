import assert from 'node:assert/strict';
import { test } from 'node:test';
import { renderToString } from 'react-dom/server';

import { ApiError } from '../src/lib/api';
import { DatasetRegister } from '../src/components/DatasetRegister';
import { ProjectRegister } from '../src/components/ProjectRegister';
import { OverviewView } from '../src/pages/OverviewView';
import { renderScientificValidationGuard } from '../src/lib/statusLabels';
import { makeDataset, makeProject, sampleP06Project, sampleP07Dataset, sampleP07Project, validOverviewResponse } from './fixtures';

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
  assert.match(html, /conditional/);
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

test('ProjectRegister renders all 20 records, separate statuses, evidence, P01/P02/P06/P07, P06 split, P07 boundary, other 16', () => {
  const special = new Map([
    ['01', makeProject({ project_id: '01', project_name: 'Wildfire Intelligence', implementation_status: 'IMPLEMENTED', test_status: 'TESTED', dataset_audit_status: 'DATA_AUDITED' })],
    ['02', makeProject({ project_id: '02', project_name: 'Agricultural Intelligence', implementation_status: 'NOT_STARTED', test_status: 'NOT_STARTED', dataset_audit_status: 'DATA_AUDITED' })],
    ['06', sampleP06Project],
    ['07', sampleP07Project],
  ]);
  const ids = Array.from({ length: 20 }, (_, index) => String(index + 1).padStart(2, '0'));
  const complete = ids.map((project_id) =>
    special.get(project_id) ??
      makeProject({
        project_id,
        project_name: `Project ${project_id}`,
        implementation_status: 'NOT_STARTED',
        test_status: 'NOT_STARTED',
        dataset_audit_status: 'DATA_AUDIT_PENDING',
        docs_status: 'MINIMAL',
      }),
  );
  const html = renderToString(<ProjectRegister projects={complete} />);

  assert.equal(html.match(/<th scope="row">\d{2}<\/th>/g)?.length, 20);
  for (const project_id of ids) assert.match(html, new RegExp(project_id));
  assert.match(html, /Canonical project register/);
  assert.match(html, /implementation=IMPLEMENTED/);
  assert.match(html, /tested=TESTED/);
  assert.match(html, /dataset_audit=DATA_AUDITED/);
  assert.match(html, /review=NOT_STARTED/);
  assert.match(html, /integration=NOT_STARTED/);
  assert.match(html, /PR=NONE/);
  assert.match(html, /merge=NOT_MERGED/);
  assert.match(html, /Not scientifically validated/);
  assert.match(html, /historical attribution, not current assignment/);
  assert.match(html, /P01 conditional scope/);
  assert.match(html, /P02 conditional scope/);
  assert.match(html, /P06 historical Delhi NO-GO/);
  assert.match(html, /Historical Delhi NO-GO \(2026-11-28\)/);
  assert.match(html, /Current assessment CONDITIONAL/);
  assert.match(html, /current CONDITIONAL \(2026-12-07\)/);
  assert.match(html, /no pilot selected/i);
  assert.match(html, /submissions\/air-quality-intelligence\.md/);
  assert.match(html, /submissions\/manoj-air-quality\/DATA_AUDIT\.md/);
  assert.match(html, /P07 NEO is descriptive-only/);
  assert.match(html, /it retrieves and reports SBDB\/CAD fields and computed close approaches/);
  assert.match(html, /it makes no impact-probability, warning, predictive, or operational claim/);
  assert.match(html, /Sentry, PHA, Potentially Hazardous/);
  assert.match(html, /JPL-source data only; no P07 impact-probability, warning, predictive, or operational claim/);
  assert.match(html, /Other 16 documentation-only projects/);
  assert.doesNotMatch(html, /SCIENTIFICALLY_VALIDATED/);
});

test('ProjectRegister renderScientificValidationGuard turns attempted relabel into warning, not scientific validation', () => {
  const output = renderScientificValidationGuard('SCIENTIFICALLY_VALIDATED');
  assert.match(output, /Qualification warning/);
  assert.doesNotMatch(output, /^SCIENTIFICALLY_VALIDATED$/);
});

test('DatasetRegister renders canonical fields, conditional/unknown/no, provenance, P07 Sentry/PHA caveat, no scientific inference', () => {
  const html = renderToString(<DatasetRegister datasets={[sampleP07Dataset]} />);
  assert.match(html, /Canonical dataset register/);
  assert.match(html, /conditional/);
  assert.match(html, /unknown/);
  assert.match(html, /no does not prove absence/);
  assert.match(html, /P07-SBDB-01/);
  assert.match(html, /JPL SSD\/CNEOS/);
  assert.match(html, /Small-Body Database API/);
  assert.match(html, /Public HTTPS GET/);
  assert.match(html, /submissions\/manthan-neo\/DATA_AUDIT\.md/);
  assert.match(html, /license=unknown/);
  assert.match(html, /ground_truth_available=unknown/);
  assert.match(html, /license_verified=no or/);
  assert.match(html, /unknown/);
  assert.match(html, /no license_verified=yes/);
  assert.match(html, /P07 Sentry \/ PHA scope/);
  assert.match(html, /JPL-source data only/);
  assert.match(html, /no P07 impact-probability/);
  assert.match(html, /no warning/);
  assert.match(html, /not scientifically validated/i);
  assert.doesNotMatch(html, /SCIENTIFICALLY_VALIDATED/);
});

const EXPECTED_PROJECT_HEADERS = [
  'project_id',
  'project_name',
  'scientific_domain',
  'objective',
  'scope',
  'historical_attribution',
  'wave',
  'owner_execution_mode',
  'implementation_status',
  'dataset_audit_status',
  'baseline_status',
  'validation_status',
  'uncertainty_status',
  'test_status',
  'api_status',
  'dashboard_status',
  'docs_status',
  'review_status',
  'pr_status',
  'merge_status',
  'current_blocker',
  'next_task',
  'evidence_reference',
  'last_verified',
];

const EXPECTED_DATASET_HEADERS = [
  'dataset_id',
  'project_id',
  'historical_attribution',
  'provider',
  'dataset_product',
  'version_collection',
  'official_url',
  'access_method',
  'access_status',
  'spatial_resolution',
  'temporal_resolution',
  'coverage',
  'variables_units',
  'format',
  'ground_truth_source',
  'ground_truth_available',
  'usage_terms_citation',
  'license',
  'access_verified',
  'sample_verified',
  'license_verified',
  'date_accessed',
  'last_verified',
  'provenance_reference',
  'notes',
  'status',
];

function decodeRenderedEntities(value: string): string {
  const namedEntities: Record<string, string> = {
    amp: '&',
    lt: '<',
    gt: '>',
    quot: '"',
    apos: "'",
  };
  return value.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (whole, entity: string) => {
    if (entity.toLowerCase().startsWith('#x')) return String.fromCodePoint(Number.parseInt(entity.slice(2), 16));
    if (entity.startsWith('#')) return String.fromCodePoint(Number.parseInt(entity.slice(1), 10));
    return namedEntities[entity.toLowerCase()] ?? whole;
  });
}

function renderedText(html: string): string {
  return decodeRenderedEntities(html.replace(/<!--[\s\S]*?-->/g, '').replace(/<[^>]*>/g, ''));
}

function renderedTable(html: string): { headers: string[]; rows: string[][] } {
  const table = html.match(/<table\b[\s\S]*?<\/table>/)?.[0] ?? '';
  const headerBlock = table.match(/<thead>([\s\S]*?)<\/thead>/)?.[1] ?? '';
  const bodyBlock = table.match(/<tbody>([\s\S]*?)<\/tbody>/)?.[1] ?? '';
  const headers = [...headerBlock.matchAll(/<th\b[^>]*scope="col"[^>]*>([\s\S]*?)<\/th>/g)].map((match) =>
    renderedText(match[1]),
  );
  const rows = [...bodyBlock.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/g)].map((rowMatch) =>
    [...rowMatch[1].matchAll(/<(th|td)\b[^>]*>([\s\S]*?)<\/\1>/g)].map((cellMatch) => renderedText(cellMatch[2])),
  );
  return { headers, rows };
}

function renderedSourceList(value: string): string[] {
  return value
    .split(';')
    .map((source) => source.trim())
    .filter(Boolean);
}

function renderedValueMatches(column: string, renderedCell: string, original: unknown): boolean {
  if (original === null || original === undefined || original === '') return renderedCell === 'unknown';
  if (typeof original === 'number' || typeof original === 'boolean') return renderedCell === String(original);
  const value = String(original);
  if (column === 'evidence_reference' || column === 'provenance_reference') {
    const sources = renderedSourceList(value);
    return sources.length === 0 ? renderedCell.includes('unknown') : sources.every((source) => renderedCell.includes(source));
  }
  return renderedCell === value;
}

test('S2C42-T06 ProjectRegister rendered table pins 24 headers exact order per-column values ordered IDs', () => {
  const ids = Array.from({ length: 20 }, (_, index) => String(index + 1).padStart(2, '0'));
  const projects = ids
    .map((project_id) => makeProject({ project_id, project_name: `Project ${project_id}` }))
    .reverse();
  const html = renderToString(<ProjectRegister projects={projects} />);
  const rendered = renderedTable(html);
  const originals = new Map<string, Record<string, unknown>>(
    projects.map((project) => [project.project_id, project as unknown as Record<string, unknown>]),
  );

  assert.equal(rendered.headers.length, 24);
  assert.deepEqual(rendered.headers, EXPECTED_PROJECT_HEADERS);
  assert.equal(rendered.headers.at(-1), 'last_verified');
  assert.equal(rendered.headers.includes('status'), false);
  assert.equal(rendered.rows.length, 20);
  assert.ok(rendered.rows.every((row) => row.length === rendered.headers.length));

  assert.deepEqual(
    rendered.rows.map((row) => row[0]),
    [...ids].sort(),
  );

  for (const row of rendered.rows) {
    const source = originals.get(row[0]);
    assert.ok(source);
    for (let columnIndex = 0; columnIndex < rendered.headers.length; columnIndex += 1) {
      const column = rendered.headers[columnIndex];
      assert.ok(
        renderedValueMatches(column, row[columnIndex], source[column]),
        `${row[0]}.${column}: rendered=${JSON.stringify(row[columnIndex])}; source=${JSON.stringify(source[column])}`,
      );
    }
  }
});

test('S2C42-T06 DatasetRegister rendered table pins 26 headers exact order status-last per-column values ordered IDs', () => {
  const ids = [
    'P01-FIRMS-01',
    'P02-MODIS-01',
    'P02-POWER-01',
    'P02-SMAP-01',
    'P06-MODIS-01',
    'P06-OMI-01',
    'P07-CAD-01',
    'P07-SBDB-01',
  ];
  const datasets = ids
    .map((dataset_id) => makeDataset({ dataset_id, notes: 'Conditional descriptive data only.' }))
    .reverse();
  const html = renderToString(<DatasetRegister datasets={datasets} />);
  const rendered = renderedTable(html);
  const originals = new Map<string, Record<string, unknown>>(
    datasets.map((dataset) => [dataset.dataset_id, dataset as unknown as Record<string, unknown>]),
  );

  assert.equal(rendered.headers.length, 26);
  assert.deepEqual(rendered.headers, EXPECTED_DATASET_HEADERS);
  assert.equal(rendered.headers.at(-1), 'status');
  assert.equal(rendered.rows.length, 8);
  assert.ok(rendered.rows.every((row) => row.length === rendered.headers.length));

  assert.deepEqual(
    rendered.rows.map((row) => row[0]),
    [...ids].sort(),
  );

  for (const row of rendered.rows) {
    const source = originals.get(row[0]);
    assert.ok(source);
    for (let columnIndex = 0; columnIndex < rendered.headers.length; columnIndex += 1) {
      const column = rendered.headers[columnIndex];
      assert.ok(
        renderedValueMatches(column, row[columnIndex], source[column]),
        `${row[0]}.${column}: rendered=${JSON.stringify(row[columnIndex])}; source=${JSON.stringify(source[column])}`,
      );
    }
  }
});

test('S2C42-T06 rendered output contains no Qualification warning on canonical data', () => {
  const projectHtml = renderToString(<ProjectRegister projects={[sampleP07Project, sampleP06Project]} />);
  const datasetHtml = renderToString(<DatasetRegister datasets={[sampleP07Dataset]} />);

  assert.doesNotMatch(projectHtml, /Qualification warning:/);
  assert.doesNotMatch(datasetHtml, /Qualification warning:/);
  assert.doesNotMatch(renderedText(projectHtml), /Qualification warning:/);
  assert.doesNotMatch(renderedText(datasetHtml), /Qualification warning:/);
  assert.equal(sampleP07Project.scientific_validation, false);
  assert.equal(sampleP06Project.scientific_validation, false);
});
