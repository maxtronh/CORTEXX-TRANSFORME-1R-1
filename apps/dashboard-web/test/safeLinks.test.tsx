import assert from 'node:assert/strict';
import { test } from 'node:test';
import { renderToString } from 'react-dom/server';

import { DatasetRegister } from '../src/components/DatasetRegister';
import { ProjectRegister } from '../src/components/ProjectRegister';
import {
  NOT_SCIENTIFICALLY_VALIDATED,
  P06_HISTORICAL_CURRENT_QUALIFICATION,
  P07_DESCRIPTIVE_ONLY_BOUNDARY,
  P07_SENTRY_PHA_CAVEAT,
  renderQualification,
  renderVerbatim,
} from '../src/lib/statusLabels';
import { makeDataset, makeProject } from './fixtures';

const maliciousSources = [
  'C',
  'c',
  'javascript:alert(1)',
  'JavaScript:alert(1)',
  'data:text/html,x',
  'file:///etc/passwd',
  'vbscript:msgbox(1)',
  '../secret',
  '/etc/passwd',
  'C:\\Windows\\win.ini',
  'C:/Windows/win.ini',
  'http://example.com',
  'https://example.com',
  'a//b',
  './README.md',
];

test('ProjectRegister renders unsafe evidence sources as text, safe repo-relative sources as links', () => {
  const html = renderToString(
    <ProjectRegister
      projects={[
        makeProject({
          evidence_reference: [...maliciousSources, 'docs/PROJECT_REGISTER.csv'].join('; '),
        }),
      ]}
    />,
  );
  for (const source of maliciousSources) {
    assert.doesNotMatch(html, new RegExp(`href="${source.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/&/g, '&amp;')}`));
  }
  assert.doesNotMatch(html, /href="javascript:/i);
  assert.doesNotMatch(html, /href="data:/i);
  assert.doesNotMatch(html, /href="file:/i);
  assert.doesNotMatch(html, /href="vbscript:/i);
  assert.doesNotMatch(html, /href="C:/i);
  assert.doesNotMatch(html, /href="C"/);
  assert.doesNotMatch(html, /href="c"/);
  assert.match(html, /href="docs\/PROJECT_REGISTER\.csv"/);
});

test('DatasetRegister restricts official URLs to http/https and provenance to safe repo-relative files', () => {
  const unsafe = renderToString(<DatasetRegister datasets={[makeDataset({ official_url: 'javascript:alert(1)' })]} />);
  assert.doesNotMatch(unsafe, /href="javascript:/i);
  assert.doesNotMatch(unsafe, /href="data:/i);
  assert.doesNotMatch(unsafe, /href="file:/i);

  const safe = renderToString(
    <DatasetRegister
      datasets={[
        makeDataset({
          official_url: 'https://ssd-api.jpl.nasa.gov/doc/sbdb.html',
          provenance_reference: 'submissions/manthan-neo/DATA_AUDIT.md; ../secret; javascript:alert(1)',
        }),
      ]}
    />,
  );
  assert.match(safe, /href="https:\/\/ssd-api\.jpl\.nasa\.gov\/doc\/sbdb\.html"/);
  assert.match(safe, /href="submissions\/manthan-neo\/DATA_AUDIT\.md"/);
  assert.doesNotMatch(safe, /href="\.\.\//);
  assert.doesNotMatch(safe, /href="javascript:/i);
});

test('DatasetRegister rejects bare C in provenance references', () => {
  const html = renderToString(
    <DatasetRegister datasets={[makeDataset({ provenance_reference: 'C; c; docs/PROJECT_REGISTER.csv' })]} />,
  );
  assert.doesNotMatch(html, /href="C"/);
  assert.doesNotMatch(html, /href="c"/);
  assert.match(html, /href="docs\/PROJECT_REGISTER\.csv"/);
});

test('field context preserves exact enum cells and fails closed without context (P02-C10..C14)', () => {
  const withContext = renderVerbatim('REVIEWED', { field: 'review_status', kind: 'enum' });
  assert.equal(withContext, 'REVIEWED');

  const bare = renderVerbatim('REVIEWED');
  assert.match(bare, /Qualification warning:/);

  const wrongField = renderVerbatim('REVIEWED', { field: 'docs_status', kind: 'enum' });
  assert.match(wrongField, /Qualification warning:/);

  const html = renderToString(
    <ProjectRegister projects={[makeProject({ review_status: 'REVIEWED' })]} />,
  );
  assert.match(html, /<td>REVIEWED<\/td>/);
  assert.match(html, /none implies scientific validation\./);
  assert.doesNotMatch(html, /Qualification warning: unsupported scientific-validation label REVIEWED/);
});

test('qualification path preserves fixed authored copy and keeps register values guarded (P03-F01..F07)', () => {
  for (const constant of [
    P07_DESCRIPTIVE_ONLY_BOUNDARY,
    P07_SENTRY_PHA_CAVEAT,
    P06_HISTORICAL_CURRENT_QUALIFICATION,
    NOT_SCIENTIFICALLY_VALIDATED,
  ]) {
    assert.equal(renderQualification(constant), constant);
  }

  const copy = renderQualification(
    'IMPLEMENTED, TESTED, DATA_AUDITED, REVIEWED, INTEGRATED, PR, MERGED, docs_status, baseline_status, api_status, validation_status, uncertainty_status, and merge_status are separate; none implies scientific validation.',
  );
  assert.equal(copy.includes('REVIEWED'), true);
  assert.equal(copy.includes('INTEGRATED'), true);
  assert.doesNotMatch(copy, /Qualification warning:/);

  const html = renderToString(
    <ProjectRegister projects={[makeProject()] } />,
  );
  assert.match(html, /none implies scientific validation\./);
  assert.match(html, /P07 NEO is descriptive-only:/);

  const hostile = renderToString(
    <ProjectRegister projects={[makeProject({ current_blocker: 'SCIENTIFICALLY_VALIDATED' })]} />,
  );
  assert.match(hostile, /Qualification warning: unsupported scientific-validation label SCIENTIFICALLY_VALIDATED/);
});
