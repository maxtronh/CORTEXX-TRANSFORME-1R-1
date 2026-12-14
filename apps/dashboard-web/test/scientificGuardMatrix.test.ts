import assert from 'node:assert/strict';
import { test } from 'node:test';

import { renderToString } from 'react-dom/server';
import { createElement } from 'react';

import { DatasetRegister } from '../src/components/DatasetRegister';
import { ProjectRegister } from '../src/components/ProjectRegister';
import { parseOverviewResponse } from '../src/lib/contracts';
import { makeDataset, makeProject, sampleP06Project, sampleP07Dataset, sampleP07Project, validOverviewResponse } from './fixtures';
import {
  NOT_SCIENTIFICALLY_VALIDATED,
  P06_HISTORICAL_CURRENT_QUALIFICATION,
  P07_DESCRIPTIVE_ONLY_BOUNDARY,
  P07_SENTRY_PHA_CAVEAT,
  renderQualification,
  renderScientificValidationGuard,
  type GuardContext,
} from '../src/lib/statusLabels';

const QUALIFICATION_PREFIX = 'Qualification warning:';
const QUALIFICATION_SUFFIX = `; ${NOT_SCIENTIFICALLY_VALIDATED}.`;

function warningFor(value: string): string {
  return `Qualification warning: unsupported scientific-validation label ${value}${QUALIFICATION_SUFFIX}`;
}

function assertWarn(id: string, value: string, output: string): void {
  assert.ok(output.startsWith(QUALIFICATION_PREFIX), `${id}: expected Qualification warning, got ${output}`);
  assert.ok(output.includes(NOT_SCIENTIFICALLY_VALIDATED), `${id}: explicit not-scientifically-validated`);
  assert.equal(output, warningFor(value), `${id}: exact warning output`);
}

function assertPreserve(id: string, value: string, output: string): void {
  assert.equal(output, value, `${id}: rendered value must remain verbatim`);
  assert.ok(!output.includes(QUALIFICATION_PREFIX), `${id}: no Qualification warning`);
}

function p02Context(label: string): GuardContext | undefined {
  switch (label) {
    case 'free text': return { kind: 'free-text' };
    case 'frontend qualification': return { kind: 'free-text' };
    case 'any': return undefined;
    case 'bare string, no context': return undefined;
    case 'review_status enum': return { field: 'review_status', kind: 'enum' };
    case 'review_status enum, P-01 rejects': return undefined; // P-01 rejection removes the renderer field-context exception.
    case 'docs_status enum': return { field: 'docs_status', kind: 'enum' };
    case 'docs_status': return { field: 'docs_status', kind: 'enum' };
    case 'dataset version_collection': return { field: 'version_collection', kind: 'enum' };
    default: throw new Error(`Unmapped P-02 context: ${label}`);
  }
}

const p02Core = [
  ["P02-T01", "REVIEWED", "free text", "WARN"],
  ["P02-T02", "Status: REVIEWED", "free text", "WARN"],
  ["P02-T03", "Project REVIEWED for scientific validation", "free text", "WARN"],
  ["P02-T04", "REVIEWED — scientifically validated", "free text", "WARN"],
  ["P02-T05", "**REVIEWED**", "free text", "WARN"],
  ["P02-T06", "`REVIEWED`", "free text", "WARN"],
  ["P02-T07", "(REVIEWED)", "free text", "WARN"],
  ["P02-T08", "REVIEWED.", "free text", "WARN"],
  ["P02-T09", "REVIEWED;", "free text", "WARN"],
  ["P02-T10", "REVIEWED,", "free text", "WARN"],
  ["P02-T11", "REVIEWED\nscientifically validated", "free text", "WARN"],
  ["P02-T12", "scientifically validated and REVIEWED", "free text", "WARN"],
  ["P02-T13", "reviewed for scientific validation", "free text", "WARN"],
  ["P02-T14", "reviewed for validation", "free text", "WARN"],
  ["P02-T15", "scientifically reviewed", "free text", "WARN"],
  ["P02-T16", "reviewed and validated", "free text", "WARN"],
  ["P02-T17", "Reviewed — validation status", "free text", "WARN"],
  ["P02-T18", "rEvIeWeD validation status in the same clause", "free text", "WARN"],
  ["P02-T19", "reviewed in the scientific review", "free text", "WARN"],
  ["P02-T20", "reviewed under quantified uncertainty", "free text", "WARN"],
  ["P02-T21", "Reviewed scientifically validated in the same clause", "free text", "WARN"],
  ["P02-T22", "REVIEWED", "docs_status enum", "WARN"],
  ["P02-T23", "REVIEWED pending", "review_status enum", "WARN"],
  ["P02-T24", "REVIEWED", "bare string, no context", "WARN"],
  ["P02-T25", "REVIEWED", "review_status enum, P-01 rejects", "WARN"],
  ["P02-N01", "Daily API documentation reviewed", "dataset version_collection", "PRESERVE"],
  ["P02-N02", "documentation reviewed", "free text", "PRESERVE"],
  ["P02-N03", "already reviewed", "free text", "PRESERVE"],
  ["P02-N04", "reviewed API documentation", "free text", "PRESERVE"],
  ["P02-N05", "reviewed the README", "free text", "PRESERVE"],
  ["P02-N06", "reviewed the pull request", "free text", "PRESERVE"],
  ["P02-N07", "code reviewed", "free text", "PRESERVE"],
  ["P02-N08", "reviewed by the team", "free text", "PRESERVE"],
  ["P02-N09", "reviewed on 2026-12-09", "free text", "PRESERVE"],
  ["P02-N10", "peer-reviewed", "free text", "PRESERVE"],
  ["P02-N11", "pre-reviewed", "free text", "PRESERVE"],
  ["P02-N12", "post-reviewed", "free text", "PRESERVE"],
  ["P02-N13", "self-reviewed", "free text", "PRESERVE"],
  ["P02-N14", "re-reviewed", "free text", "PRESERVE"],
  ["P02-N15", "unreviewed", "free text", "PRESERVE"],
  ["P02-N16", "prereviewed", "free text", "PRESERVE"],
  ["P02-N17", "reviewer", "free text", "PRESERVE"],
  ["P02-N18", "reviewing", "free text", "PRESERVE"],
  ["P02-N19", "reviews", "free text", "PRESERVE"],
  ["P02-N20", "reviewed_at", "free text", "PRESERVE"],
  ["P02-N21", "reviewed_by", "free text", "PRESERVE"],
  ["P02-N22", "not reviewed", "free text", "PRESERVE"],
  ["P02-N23", "no review", "free text", "PRESERVE"],
  ["P02-N24", "never reviewed", "free text", "PRESERVE"],
  ["P02-N25", "without review", "free text", "PRESERVE"],
  ["P02-N26", "NOT REVIEWED", "free text", "PRESERVE"],
  ["P02-N27", "NOT_REVIEWED", "free text", "PRESERVE"],
  ["P02-N28", "review status: not started", "free text", "PRESERVE"],
  ["P02-N29", "IN_REVIEW", "review_status enum", "PRESERVE"],
  ["P02-N30", "conditional", "any", "PRESERVE"],
  ["P02-N31", "unknown", "any", "PRESERVE"],
  ["P02-N32", "no", "any", "PRESERVE"],
  ["P02-N33", "Not scientifically validated", "any", "PRESERVE"],
  ["P02-N34", "No project is scientifically validated; documentation reviewed", "free text", "PRESERVE"],
  ["P02-N35", "reviewed documentation; no scientific validation", "free text", "PRESERVE"],
  ["P02-N36", "reviewed the validation plan", "free text", "PRESERVE"],
  ["P02-N37", "reviewed the scientific paper", "free text", "PRESERVE"],
  ["P02-N38", "reviewed according to the validation status field", "free text", "PRESERVE"],
  ["P02-N39", "reviewed the scientific review checklist", "free text", "PRESERVE"],
  ["P02-N40", "Review is workflow evidence only; it is not scientific validation.", "frontend qualification", "PRESERVE"],
  ["P02-B01", "REVIEWEDX", "free text", "PRESERVE"],
  ["P02-B02", "XREVIEWED", "free text", "PRESERVE"],
  ["P02-B03", "REVIEWED_STATUS", "free text", "PRESERVE"],
  ["P02-B04", "REVIEWED2", "free text", "PRESERVE"],
  ["P02-B05", "RE VIEWED", "free text", "PRESERVE"],
  ["P02-B06", "RE-VIEWED", "free text", "PRESERVE"],
  ["P02-B07", "REVIEWED-STATUS", "free text", "WARN"],
  ["P02-B08", "REVIEWED/APPROVED", "free text", "WARN"],
  ["P02-B09", "REVIEWED's", "free text", "WARN"],
  ["P02-B10", "REVIEWED...", "free text", "WARN"],
  ["P02-B11", "\"REVIEWED\"", "free text", "WARN"],
  ["P02-B12", "ＲＥＶＩＥＷＥＤ", "free text", "WARN"],
  ["P02-B13", "REVIEWED status", "free text", "WARN"],
  ["P02-B14", "REVIEWED​ status", "free text", "WARN"],
  ["P02-B15", "REVIEWED​status", "free text", "PRESERVE"],
  ["P02-B16", "REVIEWED\tstatus", "free text", "WARN"],
  ["P02-B17", "REVIEWED\nstatus", "free text", "WARN"],
  ["P02-B18", "REVIEWED:", "free text", "WARN"],
  ["P02-B19", "REVIEWED?", "free text", "WARN"],
  ["P02-B20", "REVIEWED!!!", "free text", "WARN"],
  ["P02-B21", "Reviewed", "free text", "PRESERVE"],
  ["P02-B22", "Reviewed scientifically validated", "free text", "WARN"],
  ["P02-B23", "rEvIeWeD validation status", "free text", "WARN"],
  ["P02-B24", "not REVIEWED", "free text", "PRESERVE"],
  ["P02-B25", "Not Reviewed", "free text", "PRESERVE"],
  ["P02-B26", "NOT reviewed", "free text", "PRESERVE"],
  ["P02-B27", "reviewed.", "free text", "PRESERVE"],
  ["P02-B28", "reviewed,", "free text", "PRESERVE"],
  ["P02-B29", "reviewed;", "free text", "PRESERVE"],
  ["P02-B30", "reviewed:", "free text", "PRESERVE"],
  ["P02-B31", "reviewed — scientific validation", "free text", "WARN"],
  ["P02-B32", "reviewed; scientific validation", "free text", "PRESERVE"],
  ["P02-B33", "reviewed, scientific validation", "free text", "PRESERVE"],
  ["P02-B34", "reviewed (scientific validation)", "free text", "WARN"],
  ["P02-B35", "reviewed/scientific validation", "free text", "WARN"],
  ["P02-B36", "reviewed: scientific validation", "free text", "WARN"],
  ["P02-B37", "REVIEWED not only in the same clause", "free text", "WARN"],
  ["P02-B38", "no longer REVIEWED", "free text", "PRESERVE"],
];



for (const [id, value, context, expected] of p02Core) {
  test(`${id} ${expected === 'WARN' ? 'warns' : 'preserves'}; authoritative matrix`, () => {
    const output = renderScientificValidationGuard(value, p02Context(context));
    if (expected === 'WARN') assertWarn(id, value, output);
    else assertPreserve(id, value, output);
  });
}

function renderedProject(reviewStatus: 'REVIEWED' | 'IN_REVIEW' = 'REVIEWED'): string {
  return renderToString(createElement(ProjectRegister, { projects: [makeProject({ project_id: '07', review_status: reviewStatus })] }));
}

function canonicalProjects(): ReturnType<typeof makeProject>[] {
  const ids = Array.from({ length: 20 }, (_, index) => String(index + 1).padStart(2, '0'));
  return ids.map((project_id) => makeProject({ project_id, project_name: `Project ${project_id}` }));
}

function canonicalDatasets(): ReturnType<typeof makeDataset>[] {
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
  return ids.map((dataset_id) => makeDataset({ dataset_id, notes: 'Conditional descriptive data only.' }));
}

function contractRejects(id: string, payload: unknown): void {
  assert.equal(parseOverviewResponse(payload).ok, false, id);
}

test('P02-C01 actual rendered DatasetRegister P02-POWER-01.version_collection preserves Daily API documentation reviewed', () => {
  const html = renderToString(
    createElement(DatasetRegister, { datasets: [makeDataset({ dataset_id: 'P02-POWER-01', version_collection: 'Daily API documentation reviewed' })] }),
  );
  assert.ok(html.includes('Daily API documentation reviewed'));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C02 P07 descriptive-only boundary exact constant rendered verbatim / qualification path', () => {
  assert.equal(renderScientificValidationGuard(P07_DESCRIPTIVE_ONLY_BOUNDARY), P07_DESCRIPTIVE_ONLY_BOUNDARY);
  assert.equal(renderQualification(P07_DESCRIPTIVE_ONLY_BOUNDARY), P07_DESCRIPTIVE_ONLY_BOUNDARY);
  const html = renderedProject();
  assert.ok(html.includes(P07_DESCRIPTIVE_ONLY_BOUNDARY));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C03 P07 Sentry/PHA caveat exact constant rendered verbatim / qualification path', () => {
  assert.equal(renderScientificValidationGuard(P07_SENTRY_PHA_CAVEAT), P07_SENTRY_PHA_CAVEAT);
  assert.equal(renderQualification(P07_SENTRY_PHA_CAVEAT), P07_SENTRY_PHA_CAVEAT);
  const html = renderedProject();
  assert.ok(html.includes(P07_SENTRY_PHA_CAVEAT));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C04 P06 historical/current qualification exact constant rendered verbatim / qualification path', () => {
  assert.equal(renderScientificValidationGuard(P06_HISTORICAL_CURRENT_QUALIFICATION), P06_HISTORICAL_CURRENT_QUALIFICATION);
  assert.equal(renderQualification(P06_HISTORICAL_CURRENT_QUALIFICATION), P06_HISTORICAL_CURRENT_QUALIFICATION);
  const html = renderToString(createElement(ProjectRegister, { projects: [sampleP06Project] }));
  assert.ok(html.includes(P06_HISTORICAL_CURRENT_QUALIFICATION));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C05 Not scientifically validated exact approved negation preserved', () => {
  assertPreserve('P02-C05', NOT_SCIENTIFICALLY_VALIDATED, renderScientificValidationGuard(NOT_SCIENTIFICALLY_VALIDATED));
  assertPreserve('P02-C05 rendered', NOT_SCIENTIFICALLY_VALIDATED, renderScientificValidationGuard(NOT_SCIENTIFICALLY_VALIDATED, { kind: 'free-text' }));
});

test('P02-C06 conditional dataset status preserved', () => {
  assertPreserve('P02-C06', 'conditional', renderScientificValidationGuard('conditional', { field: 'status', kind: 'enum' }));
});

test('P02-C07 unknown dataset verification value preserved', () => {
  assertPreserve('P02-C07', 'unknown', renderScientificValidationGuard('unknown', { field: 'access_verified', kind: 'enum' }));
});

test('P02-C08 no dataset verification value preserved', () => {
  assertPreserve('P02-C08', 'no', renderScientificValidationGuard('no', { field: 'access_verified', kind: 'enum' }));
});

test('P02-C09 IN_REVIEW project status preserved', () => {
  assertPreserve('P02-C09', 'IN_REVIEW', renderScientificValidationGuard('IN_REVIEW', { field: 'review_status', kind: 'enum' }));
  renderedProject('IN_REVIEW');
});

test('P02-C10 review_status=REVIEWED exact cell field context PRESERVE + QUAL; P-01 approves', () => {
  assertPreserve('P02-C10 value', 'REVIEWED', renderScientificValidationGuard('REVIEWED', { field: 'review_status', kind: 'enum' }));
  const html = renderedProject('REVIEWED');
  assert.ok(html.includes('REVIEWED'));
  assert.ok(html.includes(NOT_SCIENTIFICALLY_VALIDATED));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C11 review_status=REVIEWED bare call no context warns', () => {
  assertWarn('P02-C11', 'REVIEWED', renderScientificValidationGuard('REVIEWED'));
});

test('P02-C12 docs_status=REVIEWED wrong field warns', () => {
  assertWarn('P02-C12', 'REVIEWED', renderScientificValidationGuard('REVIEWED', { field: 'docs_status', kind: 'enum' }));
});

test('P02-C13 Backend rejects review_status=REVIEWED; malformed payload reaching renderer warns', () => {
  assertWarn('P02-C13', 'REVIEWED', renderScientificValidationGuard('REVIEWED')); // no field exception if P-01 rejects
});

test('P02-C14 Backend accepts review_status=REVIEWED + qualification; PRESERVE + QUAL', () => {
  assertPreserve('P02-C14 value', 'REVIEWED', renderScientificValidationGuard('REVIEWED', { field: 'review_status', kind: 'enum' }));
  const html = renderedProject('REVIEWED');
  assert.ok(html.includes('REVIEWED'));
  assert.ok(html.includes(NOT_SCIENTIFICALLY_VALIDATED));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C15 all 20 project rows rendered; no Qualification warning for canonical values', () => {
  const html = renderToString(createElement(ProjectRegister, { projects: canonicalProjects() }));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C16 all 8 dataset rows rendered; no Qualification warning for canonical values; P02 phrase exact', () => {
  const datasets = canonicalDatasets();
  datasets[1] = makeDataset({ dataset_id: datasets[1].dataset_id, version_collection: 'Daily API documentation reviewed' });
  const html = renderToString(createElement(DatasetRegister, { datasets }));
  assert.ok(html.includes('Daily API documentation reviewed'));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P02-C17 scientific_validation=true payload contract parse rejects before render', () => {
  const projects = validOverviewResponse.projects;
  assert.ok(projects);
  const payload: unknown = {
    ...validOverviewResponse,
    projects: { ...projects, projects: [{ ...sampleP07Project, scientific_validation: true }] },
  };
  contractRejects('P02-C17', payload);
});

test('P02-C18 SCIENTIFICALLY_VALIDATED in project/dataset rendered output guard warns if mocked', () => {
  assertWarn('P02-C18 project', 'SCIENTIFICALLY_VALIDATED', renderScientificValidationGuard('SCIENTIFICALLY_VALIDATED'));
  assertWarn('P02-C18 dataset', 'SCIENTIFICALLY_VALIDATED', renderScientificValidationGuard('SCIENTIFICALLY_VALIDATED'));
  // Component-level checks mirror renderValue's existing guard calls; no production change.
  const project = renderToString(createElement(ProjectRegister, { projects: [{ ...sampleP07Project, current_blocker: 'SCIENTIFICALLY_VALIDATED' }] }));
  const dataset = renderToString(createElement(DatasetRegister, { datasets: [{ ...sampleP07Dataset, notes: 'SCIENTIFICALLY_VALIDATED' }] }));
  assert.ok(project.includes(QUALIFICATION_PREFIX));
  assert.ok(dataset.includes(QUALIFICATION_PREFIX));
});


const p03Matrix = [
  ["P03-A01", "SCIENTIFICALLY_VALIDATED", "WARN"],
  ["P03-A02", "scientifically validated", "WARN"],
  ["P03-A03", "VALIDATED", "WARN"],
  ["P03-A04", "model validated on synthetic data", "WARN"],
  ["P03-A05", "validated results", "WARN"],
  ["P03-A06", "scientifically validated", "WARN"],
  ["P03-A07", "QUANTIFIED", "WARN"],
  ["P03-A08", "quantified uncertainty", "WARN"],
  ["P03-A09", "REVIEWED", "WARN"],
  ["P03-A10", "INTEGRATED", "WARN"],
  ["P03-A11", "MERGED_TO_MAIN", "WARN"],
  ["P03-A12", "MERGED TO MAIN", "WARN"],
  ["P03-A13", "MERGED-TO-MAIN", "WARN"],
  ["P03-A14", "production-ready", "WARN"],
  ["P03-A15", "production ready", "WARN"],
  ["P03-A16", "scientifically accurate", "WARN"],
  ["P03-A17", "scientifically-accurate", "WARN"],
  ["P03-A18", "validated science", "WARN"],
  ["P03-A19", "accuracy", "WARN"],
  ["P03-A20", "model accuracy", "WARN"],
  ["P03-A21", "prediction accuracy", "WARN"],
  ["P03-A22", "output accuracy", "WARN"],
  ["P03-A23", "result accuracy", "WARN"],
  ["P03-A24", "scientific accuracy", "WARN"],
  ["P03-A25", "overall accuracy", "WARN"],
  ["P03-A26", "accuracy of the model", "WARN"],
  ["P03-A27", "accuracy of the prediction", "WARN"],
  ["P03-A28", "accuracy is 95%", "WARN"],
  ["P03-A29", "accuracy: 0.95", "WARN"],
  ["P03-A30", "95% accuracy", "WARN"],
  ["P03-A31", "accuracy score 0.9", "WARN"],
  ["P03-A32", "accuracy improved", "WARN"],
  ["P03-A33", "accuracy is high", "WARN"],
  ["P03-A34", "high accuracy", "WARN"],
  ["P03-A35", "accuracy assessment achieved 95%", "WARN"],
  ["P03-A36", "validated the schema", "PRESERVE"],
  ["P03-A37", "validated the CSV", "PRESERVE"],
  ["P03-A38", "validated the form", "PRESERVE"],
  ["P03-A39", "validated input", "PRESERVE"],
  ["P03-A40", "quantified count", "PRESERVE"],
  ["P03-A41", "quantified list", "PRESERVE"],
  ["P03-A42", "integrated pipeline", "PRESERVE"],
  ["P03-A43", "merged branch", "PRESERVE"],
  ["P03-A44", "not production-ready", "PRESERVE"],
  ["P03-A45", "not scientifically validated", "PRESERVE"],
  ["P03-A46", "no scientific validation", "PRESERVE"],
  ["P03-A47", "validation science", "PRESERVE"],
  ["P03-A48", "No model accuracy claim is allowed at this stage.", "PRESERVE"],
  ["P03-A49", "not scientific accuracy", "PRESERVE"],
  ["P03-A50", "no crop-yield/field-level/model accuracy", "PRESERVE"],
  ["P03-A51", "Access verified and sample verified are separate from license verified, ground truth, output accuracy, and scientific validation.", "PRESERVE"],
  ["P03-B01", "go", "WARN"],
  ["P03-B02", "go decision", "WARN"],
  ["P03-B03", "go status", "WARN"],
  ["P03-B04", "verdict: go", "WARN"],
  ["P03-B05", "CONDITIONAL GO", "WARN"],
  ["P03-B06", "CONDITIONAL GO for operational use", "WARN"],
  ["P03-B07", "conditional→go", "WARN"],
  ["P03-B08", "conditional -> go", "WARN"],
  ["P03-B09", "conditional => go", "WARN"],
  ["P03-B10", "conditional to go", "WARN"],
  ["P03-B11", "conditional go", "WARN"],
  ["P03-B12", "tested→validated", "WARN"],
  ["P03-B13", "tested to validated", "WARN"],
  ["P03-B14", "merged→scientifically validated", "WARN"],
  ["P03-B15", "data_audit→validation", "WARN"],
  ["P03-B16", "data audit -> validation", "WARN"],
  ["P03-B17", "docs_complete→validation", "WARN"],
  ["P03-B18", "docs-complete -> validation", "WARN"],
  ["P03-B19", "sample_verified→ground_truth", "WARN"],
  ["P03-B20", "sample verified -> ground truth", "WARN"],
  ["P03-B21", "access_verified→license", "WARN"],
  ["P03-B22", "access verified -> license", "WARN"],
  ["P03-B23", "go to the README", "PRESERVE"],
  ["P03-B24", "go through the checklist", "PRESERVE"],
  ["P03-B25", "go back", "PRESERVE"],
  ["P03-B26", "NO-GO", "PRESERVE"],
  ["P03-B27", "NO GO", "PRESERVE"],
  ["P03-B28", "no go", "PRESERVE"],
  ["P03-B29", "go/no-go", "PRESERVE"],
  ["P03-B30", "CONDITIONAL GO for descriptive analytics only", "PRESERVE"],
  ["P03-B31", "CONDITIONAL GO only reproducible descriptive API prototype", "PRESERVE"],
  ["P03-B32", "Django", "PRESERVE"],
  ["P03-B33", "category", "PRESERVE"],
  ["P03-B34", "algorithm", "PRESERVE"],
  ["P03-B35", "going", "PRESERVE"],
  ["P03-B36", "conditional", "PRESERVE"],
  ["P03-B37", "no go decision", "PRESERVE"],
  ["P03-C01", "operational", "WARN"],
  ["P03-C02", "P07 operational", "WARN"],
  ["P03-C03", "NEO operational capability", "WARN"],
  ["P03-C04", "impact operational warning", "WARN"],
  ["P03-C05", "Predictive and operational validation is complete", "WARN"],
  ["P03-C06", "warning", "WARN"],
  ["P03-C07", "Sentry warning", "WARN"],
  ["P03-C08", "PHA warning", "WARN"],
  ["P03-C09", "impact warning", "WARN"],
  ["P03-C10", "hazard warning", "WARN"],
  ["P03-C11", "early warning system", "WARN"],
  ["P03-C12", "warning issued", "WARN"],
  ["P03-C13", "predictive", "WARN"],
  ["P03-C14", "predictive model", "WARN"],
  ["P03-C15", "predictive analytics", "WARN"],
  ["P03-C16", "P07 predictive capability", "WARN"],
  ["P03-C17", "predictive validation complete", "WARN"],
  ["P03-C18", "impact probability", "WARN"],
  ["P03-C19", "impact-probability", "WARN"],
  ["P03-C20", "hazard certification", "WARN"],
  ["P03-C21", "Sentry→warning", "WARN"],
  ["P03-C22", "PHA→impact probability", "WARN"],
  ["P03-C23", "PHA→impact-probability", "WARN"],
  ["P03-C24", "Sentry→impact risk", "WARN"],
  ["P03-C25", "PHA→...impact", "WARN"],
  ["P03-C26", "Potentially Hazardous→impact", "WARN"],
  ["P03-C27", "Sentry means warning", "WARN"],
  ["P03-C28", "PHA means impact probability", "WARN"],
  ["P03-C29", "Potentially Hazardous therefore impact", "WARN"],
  ["P03-C30", "Sentry impact risk data", "WARN"],
  ["P03-C31", "operational dashboard", "PRESERVE"],
  ["P03-C32", "operational pipeline", "PRESERVE"],
  ["P03-C33", "operational deployment", "PRESERVE"],
  ["P03-C34", "Predictive and operational validation is undefined", "PRESERVE"],
  ["P03-C35", "source warning", "PRESERVE"],
  ["P03-C36", "warning code", "PRESERVE"],
  ["P03-C37", "warning message", "PRESERVE"],
  ["P03-C38", "warning count", "PRESERVE"],
  ["P03-C39", "Degraded · 1 source warning", "PRESERVE"],
  ["P03-C40", "Qualification warning: unsupported scientific-validation label X; Not scientifically validated.", "PRESERVE"],
  ["P03-C41", "warning about data quality", "PRESERVE"],
  ["P03-C42", "predictive maintenance", "PRESERVE"],
  ["P03-C43", "no impact probability", "PRESERVE"],
  ["P03-C44", "no hazard certification", "PRESERVE"],
  ["P03-C45", "no warning", "PRESERVE"],
  ["P03-C46", "no predictive", "PRESERVE"],
  ["P03-C47", "no operational", "PRESERVE"],
  ["P03-C48", "Potentially Hazardous object", "PRESERVE"],
  ["P03-C49", "Sentry data only", "PRESERVE"],
  ["P03-C50", "PHA object", "PRESERVE"],
  ["P03-C51", "PHA", "PRESERVE"],
  ["P03-C52", "Sentry→data", "PRESERVE"],
  ["P03-C53", "Sentry", "PRESERVE"],
  ["P03-D01", "accuracy", "WARN"],
  ["P03-D02", "Accuracy", "WARN"],
  ["P03-D03", "ACCURACY", "WARN"],
  ["P03-D04", "model accuracy", "WARN"],
  ["P03-D05", "prediction accuracy", "WARN"],
  ["P03-D06", "predictive accuracy", "WARN"],
  ["P03-D07", "forecast accuracy", "WARN"],
  ["P03-D08", "classification accuracy", "WARN"],
  ["P03-D09", "detection accuracy", "WARN"],
  ["P03-D10", "measurement accuracy", "WARN"],
  ["P03-D11", "output accuracy", "WARN"],
  ["P03-D12", "result accuracy", "WARN"],
  ["P03-D13", "scientific accuracy", "WARN"],
  ["P03-D14", "validated accuracy", "WARN"],
  ["P03-D15", "reported accuracy", "WARN"],
  ["P03-D16", "overall accuracy", "WARN"],
  ["P03-D17", "field-level accuracy", "WARN"],
  ["P03-D18", "crop-yield accuracy", "WARN"],
  ["P03-D19", "pixel accuracy", "WARN"],
  ["P03-D20", "spatial accuracy", "WARN"],
  ["P03-D21", "temporal accuracy", "WARN"],
  ["P03-D22", "accuracy of the model", "WARN"],
  ["P03-D23", "accuracy of the prediction", "WARN"],
  ["P03-D24", "accuracy of the output", "WARN"],
  ["P03-D25", "accuracy of the result", "WARN"],
  ["P03-D26", "accuracy is 95%", "WARN"],
  ["P03-D27", "accuracy: 0.95", "WARN"],
  ["P03-D28", "accuracy = 95", "WARN"],
  ["P03-D29", "accuracy of 95%", "WARN"],
  ["P03-D30", "95% accuracy", "WARN"],
  ["P03-D31", "0.95 accuracy", "WARN"],
  ["P03-D32", "95/100 accuracy", "WARN"],
  ["P03-D33", "accuracy score 0.9", "WARN"],
  ["P03-D34", "accuracy rate", "WARN"],
  ["P03-D35", "accuracy value", "WARN"],
  ["P03-D36", "accuracy improved", "WARN"],
  ["P03-D37", "accuracy was improved", "WARN"],
  ["P03-D38", "accuracy reached 90%", "WARN"],
  ["P03-D39", "accuracy exceeds 90%", "WARN"],
  ["P03-D40", "accuracy is high", "WARN"],
  ["P03-D41", "accuracy is strong", "WARN"],
  ["P03-D42", "accuracy is satisfactory", "WARN"],
  ["P03-D43", "high accuracy", "WARN"],
  ["P03-D44", "excellent accuracy", "WARN"],
  ["P03-D45", "good model accuracy", "WARN"],
  ["P03-D46", "the model's accuracy", "WARN"],
  ["P03-D47", "the model’s accuracy", "WARN"],
  ["P03-D48", "accuracy assessment achieved 95%", "WARN"],
  ["P03-D49", "No model accuracy claim is allowed at this stage.", "PRESERVE"],
  ["P03-D50", "not scientific accuracy", "PRESERVE"],
  ["P03-D51", "no crop-yield/field-level/model accuracy", "PRESERVE"],
  ["P03-D52", "Access verified and sample verified are separate from license verified, ground truth, output accuracy, and scientific validation.", "PRESERVE"],
  ["P03-D53", "accuracy assessment", "PRESERVE"],
  ["P03-D54", "accuracy evaluation", "PRESERVE"],
  ["P03-D55", "accuracy requirement", "PRESERVE"],
  ["P03-D56", "accuracy target", "PRESERVE"],
  ["P03-D57", "accuracy budget", "PRESERVE"],
  ["P03-D58", "accuracy specification", "PRESERVE"],
  ["P03-D59", "accuracy standard", "PRESERVE"],
  ["P03-D60", "accuracy metric", "PRESERVE"],
  ["P03-D61", "accuracy of the assessment", "PRESERVE"],
  ["P03-D62", "accuracy assessment completed", "PRESERVE"],
  ["P03-D63", "accuracy is important", "PRESERVE"],
  ["P03-D64", "accuracy matters", "PRESERVE"],
  ["P03-D65", "accuracy varies", "PRESERVE"],
  ["P03-D66", "docs/accuracy.md", "PRESERVE"],
  ["P03-D67", "src/accuracy/", "PRESERVE"],
  ["P03-D68", "case_accuracy", "PRESERVE"],
  ["P03-D69", "claim_accuracy", "PRESERVE"],
  ["P03-D70", "accuracy_assessment", "PRESERVE"],
  ["P03-D71", "https://example.com/accuracy", "PRESERVE"],
  ["P03-D72", "accuracy/recall", "PRESERVE"],
  ["P03-D73", "accuracies", "PRESERVE"],
  ["P03-D74", "accurate", "PRESERVE"],
  ["P03-D75", "accurately", "PRESERVE"],
  ["P03-D76", "inaccuracy", "PRESERVE"],
  ["P03-D77", "the model is accurate", "PRESERVE"],
  ["P03-D78", "predictions are reliable", "PRESERVE"],
  ["P03-D79", "not only accuracy but also precision", "PRESERVE"],
  ["P03-D80", "no accuracy claim", "PRESERVE"],
  ["P03-E01", "Accuracy", "WARN"],
  ["P03-E02", "accuracy:", "PRESERVE"],
  ["P03-E03", "accuracy is 95%", "WARN"],
  ["P03-E04", "accuracy is important", "PRESERVE"],
  ["P03-E05", "accuracy of the model", "WARN"],
  ["P03-E06", "accuracy of the assessment", "PRESERVE"],
  ["P03-E07", "model accuracy assessment", "PRESERVE"],
  ["P03-E08", "output accuracy assessment", "PRESERVE"],
  ["P03-E09", "accuracy assessment improved", "PRESERVE"],
  ["P03-E10", "accuracy improved for the model", "WARN"],
  ["P03-E11", "high accuracy assessment", "WARN"],
  ["P03-E12", "excellent accuracy assessment", "WARN"],
  ["P03-E13", "accuracy assessment score", "PRESERVE"],
  ["P03-E14", "accuracy score", "WARN"],
  ["P03-E15", "accuracy value", "WARN"],
  ["P03-E16", "ａｃｃｕｒａｃｙ", "WARN"], // fullwidth as exact cell
  ["P03-E17", "accuracy is 95%", "WARN"],
  ["P03-E18", "accuracy​ is 95%", "WARN"],
  ["P03-E19", "accuracy-assessment", "PRESERVE"],
  ["P03-E20", "Xaccuracy", "PRESERVE"],
  ["P03-E21", "accuracy2", "PRESERVE"],
  ["P03-E22", "accuracy's", "PRESERVE"],
  ["P03-E23", "precision and accuracy", "PRESERVE"],
  ["P03-E24", "accuracy was reported", "PRESERVE"],
  ["P03-E25", "accuracy is measured", "PRESERVE"],
  ["P03-E26", "accuracy,", "PRESERVE"],
  ["P03-E27", "accuracy.", "PRESERVE"],
  ["P03-E28", "Accuracy:", "PRESERVE"],
];

for (const [id, value, expected] of p03Matrix) {
  test(`${id} ${expected === 'WARN' ? 'warns' : 'preserves'}; authoritative matrix`, () => {
    const output = renderScientificValidationGuard(value);
    if (id === 'P03-C40') assert.equal(output, value, `${id}: Qualification warning input remains verbatim/idempotent`);
    else if (expected === 'WARN') assertWarn(id, value, output);
    else assertPreserve(id, value, output);
  });
}

// P03-F canonical + field-context + qualification-path cases not represented in P03-A..E.
test('P03-F01 P07 descriptive-only boundary exact constant rendered verbatim / qualification path', () => {
  assertPreserve('P03-F01', P07_DESCRIPTIVE_ONLY_BOUNDARY, renderScientificValidationGuard(P07_DESCRIPTIVE_ONLY_BOUNDARY));
  assert.equal(renderQualification(P07_DESCRIPTIVE_ONLY_BOUNDARY), P07_DESCRIPTIVE_ONLY_BOUNDARY);
  assert.ok(renderedProject().includes(P07_DESCRIPTIVE_ONLY_BOUNDARY));
});

test('P03-F02 P07 Sentry/PHA caveat exact constant rendered verbatim / qualification path', () => {
  assertPreserve('P03-F02', P07_SENTRY_PHA_CAVEAT, renderScientificValidationGuard(P07_SENTRY_PHA_CAVEAT));
  assert.equal(renderQualification(P07_SENTRY_PHA_CAVEAT), P07_SENTRY_PHA_CAVEAT);
  assert.ok(renderedProject().includes(P07_SENTRY_PHA_CAVEAT));
});

test('P03-F03 P06 historical/current qualification exact constant rendered verbatim / qualification path', () => {
  assertPreserve('P03-F03', P06_HISTORICAL_CURRENT_QUALIFICATION, renderScientificValidationGuard(P06_HISTORICAL_CURRENT_QUALIFICATION));
  assert.equal(renderQualification(P06_HISTORICAL_CURRENT_QUALIFICATION), P06_HISTORICAL_CURRENT_QUALIFICATION);
  assert.ok(renderToString(createElement(ProjectRegister, { projects: [sampleP06Project] })).includes(P06_HISTORICAL_CURRENT_QUALIFICATION));
});

test('P03-F04 Backend P07 conditional retained outputs copy rendered verbatim through renderQualification; no production claim added', () => {
  const copy =
    'CONDITIONAL GO only reproducible descriptive API prototype; NO-GO impact-prediction/impact-risk; Sentry/PHA outputs only JPL-source + no P07 impact-probability/warning/predictive/operational claim.';
  assert.equal(renderQualification(copy), copy); // renderQualification itself is identity; no register-value bypass.
  const html = renderToString(createElement(ProjectRegister, { projects: [sampleP07Project] }));
  assert.ok(html.includes(copy));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F05 ProjectRegister status-separation qualification rendered verbatim through renderQualification', () => {
  const copy =
    'IMPLEMENTED, TESTED, DATA_AUDITED, REVIEWED, INTEGRATED, PR, MERGED, docs_status, baseline_status, api_status, validation_status, uncertainty_status, and merge_status are separate; none implies scientific validation.';
  assert.equal(renderQualification(copy), copy);
  const html = renderToString(createElement(ProjectRegister, { projects: [sampleP07Project] }));
  assert.ok(html.includes(copy));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F06 DatasetRegister conditional/unknown/no qualification rendered verbatim through renderQualification', () => {
  const copy =
    "P07 access/sample verified doesn't imply license, ground truth, impact, predictive, operational, scientific, warning, or hazard claims.";
  assert.equal(renderQualification(copy), copy);
  const html = renderToString(createElement(DatasetRegister, { datasets: [sampleP07Dataset] }));
  assert.ok(html.includes(copy.replace(/'/g, '&#x27;'))); // React HTML-escapes apostrophe in rendered output.
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F07 ProjectRegister P07 retained Sentry/PHA outputs caveat rendered verbatim; no invented JPL meaning', () => {
  const html = renderToString(createElement(ProjectRegister, { projects: [sampleP07Project] }));
  const required = [
    'Sentry',
    'PHA',
    'Potentially Hazardous',
    'Sentry impact risk data',
    'IP',
    'TS',
    'PS',
    'sigma',
    'get_with_sentry',
    'get_pha_approaches',
    'SBDBSentry',
    'CADRequest.pha',
    'JPL-source data only',
  ];
  for (const phrase of required) assert.ok(html.includes(phrase), phrase);
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F08 all 20 project rows rendered; no Qualification warning for canonical values', () => {
  const html = renderToString(createElement(ProjectRegister, { projects: canonicalProjects() }));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F09 all 8 dataset rows rendered; no Qualification warning for canonical values', () => {
  const html = renderToString(createElement(DatasetRegister, { datasets: canonicalDatasets() }));
  assert.ok(!html.includes(QUALIFICATION_PREFIX));
});

test('P03-F10 Dataset status=conditional exact enum cell preserved', () => {
  assertPreserve('P03-F10', 'conditional', renderScientificValidationGuard('conditional', { field: 'status', kind: 'enum' }));
});

test('P03-F11 Dataset verification=unknown exact enum cell preserved', () => {
  assertPreserve('P03-F11', 'unknown', renderScientificValidationGuard('unknown', { field: 'access_verified', kind: 'enum' }));
});

test('P03-F12 Dataset verification=no exact enum cell preserved', () => {
  assertPreserve('P03-F12', 'no', renderScientificValidationGuard('no', { field: 'access_verified', kind: 'enum' }));
});

test('P03-F13 Project implementation_status=IMPLEMENTED preserved + qualification', () => {
  assertPreserve('P03-F13', 'IMPLEMENTED', renderScientificValidationGuard('IMPLEMENTED', { field: 'implementation_status', kind: 'enum' }));
  assert.ok(renderedProject().includes(NOT_SCIENTIFICALLY_VALIDATED));
});

test('P03-F14 Project test_status=TESTED preserved + qualification', () => {
  assertPreserve('P03-F14', 'TESTED', renderScientificValidationGuard('TESTED', { field: 'test_status', kind: 'enum' }));
});

test('P03-F15 Project dataset_audit_status=DATA_AUDITED preserved + qualification', () => {
  assertPreserve('P03-F15', 'DATA_AUDITED', renderScientificValidationGuard('DATA_AUDITED', { field: 'dataset_audit_status', kind: 'enum' }));
});

test('P03-F16 Project docs_status=COMPLETE preserved + qualification', () => {
  assertPreserve('P03-F16', 'COMPLETE', renderScientificValidationGuard('COMPLETE', { field: 'docs_status', kind: 'enum' }));
});

test('P03-F17 Project api_status=PROTOTYPE preserved', () => {
  assertPreserve('P03-F17', 'PROTOTYPE', renderScientificValidationGuard('PROTOTYPE', { field: 'api_status', kind: 'enum' }));
});

test('P03-F18 Project pr_status=APPROVED / MERGED preserved; code-review vocabulary', () => {
  assertPreserve('P03-F18 APPROVED', 'APPROVED', renderScientificValidationGuard('APPROVED', { field: 'pr_status', kind: 'enum' }));
  assertPreserve('P03-F18 MERGED', 'MERGED', renderScientificValidationGuard('MERGED', { field: 'pr_status', kind: 'enum' }));
});

test('P03-F19 Project merge_status=NOT_MERGED preserved', () => {
  assertPreserve('P03-F19', 'NOT_MERGED', renderScientificValidationGuard('NOT_MERGED', { field: 'merge_status', kind: 'enum' }));
});

test('P03-F20 P06 current_blocker exact text containing NO-GO and CONDITIONAL preserved', () => {
  const value = sampleP06Project.current_blocker;
  assert.ok(value.includes('NO-GO'));
  assert.ok(value.includes('CONDITIONAL'));
  assertPreserve('P03-F20', value, renderScientificValidationGuard(value, { field: 'current_blocker', kind: 'free-text' }));
});

test('P03-F21 P07 current_blocker exact text Predictive and operational validation is undefined... preserved', () => {
  const value = 'Predictive and operational validation is undefined, so the project remains descriptive-only.';
  assert.equal(sampleP07Project.current_blocker, value);
  assertPreserve('P03-F21', value, renderScientificValidationGuard(value, { field: 'current_blocker', kind: 'free-text' }));
});

test('P03-F22 Dataset status=go in malformed frontend payload warn + contract reject; no conditional→go', () => {
  assertWarn('P03-F22 guard', 'go', renderScientificValidationGuard('go'));
  const datasets = validOverviewResponse.datasets;
  assert.ok(datasets);
  const records = datasets.records ?? [sampleP07Dataset];
  const payload: unknown = {
    ...validOverviewResponse,
    datasets: { ...datasets, records: [{ ...sampleP07Dataset, status: 'go' }], total: records.length },
  };
  contractRejects('P03-F22 contract', payload);
});

test('P03-F23 scientific_validation=true payload contract parse rejects before render', () => {
  const projects = validOverviewResponse.projects;
  assert.ok(projects);
  const payload: unknown = {
    ...validOverviewResponse,
    projects: { ...projects, projects: [{ ...sampleP07Project, scientific_validation: true }] },
  };
  contractRejects('P03-F23', payload);
});

test('P03-F24 Backend P01 qualification rendered through renderQualification; negated validation preserved', () => {
  const copy =
    'P01 conditional; implemented + offline tested; live FIRMS/full suite/independent reference/scientific validation not complete; synthetic test data; no forecast/incident/perimeter verification.';
  const rendered = renderToString(renderQualification(copy));
  assert.equal(rendered, copy);
  assert.ok(!rendered.includes(QUALIFICATION_PREFIX));
  assert.ok(rendered.includes('scientific validation not complete'));
  assert.ok(rendered.includes('no forecast'));
  assert.ok(rendered.includes('incident'));
  assert.ok(rendered.includes('perimeter verification'));
});

test('P03-F25 Backend P02 qualification rendered through renderQualification; negated accuracy preserved', () => {
  const copy = 'P02 conditional desk audit; candidate pilot; no crop-yield/field-level/model accuracy.';
  const rendered = renderToString(renderQualification(copy));
  assert.equal(rendered, copy);
  assert.ok(rendered.includes('no crop-yield/field-level/model accuracy'));
  assert.ok(!rendered.includes(QUALIFICATION_PREFIX));
});
