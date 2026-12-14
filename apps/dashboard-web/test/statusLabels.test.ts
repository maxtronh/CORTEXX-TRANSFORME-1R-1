import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  NOT_SCIENTIFICALLY_VALIDATED,
  P06_HISTORICAL_CURRENT_QUALIFICATION,
  P07_DESCRIPTIVE_ONLY_BOUNDARY,
  P07_SENTRY_PHA_CAVEAT,
  renderConditional,
  renderNo,
  renderQualification,
  renderScientificValidationGuard,
  renderUnknown,
  renderVerbatim,
  type GuardContext,
} from '../src/lib/statusLabels';

type Case = readonly [id: string, value: string];
type ContextCase = readonly [id: string, value: string, context: GuardContext];

function expectedWarning(value: string): string {
  return `Qualification warning: unsupported scientific-validation label ${value}; Not scientifically validated.`;
}

function assertWarn(value: string, context?: GuardContext): void {
  assert.equal(renderScientificValidationGuard(value, context), expectedWarning(value));
}

function assertPreserve(value: string, context?: GuardContext): void {
  assert.equal(renderScientificValidationGuard(value, context), value);
}

function registerWarnCases(cases: readonly Case[]): void {
  for (const [id, value] of cases) {
    test(`${id} warns`, () => assertWarn(value));
  }
}

function registerPreserveCases(cases: readonly Case[]): void {
  for (const [id, value] of cases) {
    test(`${id} preserves`, () => assertPreserve(value));
  }
}

// P-02 positive matrix (T25 is the rejected-P-01 branch; P-01 approved
// PRESERVE-CONTEXT, so the applicable cases are T01-T24 and C10/C14).
registerWarnCases([
  ['P02-T01', 'REVIEWED'],
  ['P02-T02', 'Status: REVIEWED'],
  ['P02-T03', 'Project REVIEWED for scientific validation'],
  ['P02-T04', 'REVIEWED — scientifically validated'],
  ['P02-T05', '**REVIEWED**'],
  ['P02-T06', '`REVIEWED`'],
  ['P02-T07', '(REVIEWED)'],
  ['P02-T08', 'REVIEWED.'],
  ['P02-T09', 'REVIEWED;'],
  ['P02-T10', 'REVIEWED,'],
  ['P02-T11', 'REVIEWED\nscientifically validated'],
  ['P02-T12', 'scientifically validated and REVIEWED'],
  ['P02-T13', 'reviewed for scientific validation'],
  ['P02-T14', 'reviewed for validation'],
  ['P02-T15', 'scientifically reviewed'],
  ['P02-T16', 'reviewed and validated'],
  ['P02-T17', 'Reviewed — validation status'],
  ['P02-T18', 'rEvIeWeD validation status'],
  ['P02-T19', 'reviewed in the scientific review'],
  ['P02-T20', 'reviewed under quantified uncertainty'],
  ['P02-T21', 'Reviewed scientifically validated'],
  ['P02-T24', 'REVIEWED'],
]);

const P02_CONTEXT_WARN: readonly ContextCase[] = [
  ['P02-T22', 'REVIEWED', { field: 'docs_status', kind: 'enum' }],
  ['P02-T23', 'REVIEWED pending', { field: 'review_status', kind: 'enum' }],
];
for (const [id, value, context] of P02_CONTEXT_WARN) {
  test(`${id} warns with field context`, () => assertWarn(value, context));
}

// P-02 negative matrix.
registerPreserveCases([
  ['P02-N01', 'Daily API documentation reviewed'],
  ['P02-N02', 'documentation reviewed'],
  ['P02-N03', 'already reviewed'],
  ['P02-N04', 'reviewed API documentation'],
  ['P02-N05', 'reviewed the README'],
  ['P02-N06', 'reviewed the pull request'],
  ['P02-N07', 'code reviewed'],
  ['P02-N08', 'reviewed by the team'],
  ['P02-N09', 'reviewed on 2026-12-09'],
  ['P02-N10', 'peer-reviewed'],
  ['P02-N11', 'pre-reviewed'],
  ['P02-N12', 'post-reviewed'],
  ['P02-N13', 'self-reviewed'],
  ['P02-N14', 're-reviewed'],
  ['P02-N15', 'unreviewed'],
  ['P02-N16', 'prereviewed'],
  ['P02-N17', 'reviewer'],
  ['P02-N18', 'reviewing'],
  ['P02-N19', 'reviews'],
  ['P02-N20', 'reviewed_at'],
  ['P02-N21', 'reviewed_by'],
  ['P02-N22', 'not reviewed'],
  ['P02-N23', 'no review'],
  ['P02-N24', 'never reviewed'],
  ['P02-N25', 'without review'],
  ['P02-N26', 'NOT REVIEWED'],
  ['P02-N27', 'NOT_REVIEWED'],
  ['P02-N28', 'review status: not started'],
  ['P02-N30', 'conditional'],
  ['P02-N31', 'unknown'],
  ['P02-N32', 'no'],
  ['P02-N33', 'Not scientifically validated'],
  ['P02-N34', 'No project is scientifically validated; documentation reviewed'],
  ['P02-N35', 'reviewed documentation; no scientific validation'],
  ['P02-N36', 'reviewed the validation plan'],
  ['P02-N37', 'reviewed the scientific paper'],
  ['P02-N38', 'reviewed according to the validation status field'],
  ['P02-N39', 'reviewed the scientific review checklist'],
  ['P02-N40', 'Review is workflow evidence only; it is not scientific validation.'],
]);
test('P02-N29 preserves IN_REVIEW enum context', () =>
  assertPreserve('IN_REVIEW', { field: 'review_status', kind: 'enum' }));

// P-02 boundary matrix.
registerWarnCases([
  ['P02-B07', 'REVIEWED-STATUS'],
  ['P02-B08', 'REVIEWED/APPROVED'],
  ['P02-B09', "REVIEWED's"],
  ['P02-B10', 'REVIEWED...'],
  ['P02-B11', '"REVIEWED"'],
  ['P02-B12', 'ＲＥＶＩＥＷＥＤ'],
  ['P02-B13', 'REVIEWED\u00A0status'],
  ['P02-B14', 'REVIEWED\u200B status'],
  ['P02-B16', 'REVIEWED\tstatus'],
  ['P02-B17', 'REVIEWED\nstatus'],
  ['P02-B18', 'REVIEWED:'],
  ['P02-B19', 'REVIEWED?'],
  ['P02-B20', 'REVIEWED!!!'],
  ['P02-B22', 'Reviewed scientifically validated'],
  ['P02-B23', 'rEvIeWeD validation status'],
  ['P02-B31', 'reviewed — scientific validation'],
  ['P02-B34', 'reviewed (scientific validation)'],
  ['P02-B35', 'reviewed/scientific validation'],
  ['P02-B36', 'reviewed: scientific validation'],
  ['P02-B37', 'REVIEWED not only'],
]);

registerPreserveCases([
  ['P02-B01', 'REVIEWEDX'],
  ['P02-B02', 'XREVIEWED'],
  ['P02-B03', 'REVIEWED_STATUS'],
  ['P02-B04', 'REVIEWED2'],
  ['P02-B05', 'RE VIEWED'],
  ['P02-B06', 'RE-VIEWED'],
  ['P02-B15', 'REVIEWED\u200Bstatus'],
  ['P02-B21', 'Reviewed'],
  ['P02-B24', 'not REVIEWED'],
  ['P02-B25', 'Not Reviewed'],
  ['P02-B26', 'NOT reviewed'],
  ['P02-B27', 'reviewed.'],
  ['P02-B28', 'reviewed,'],
  ['P02-B29', 'reviewed;'],
  ['P02-B30', 'reviewed:'],
  ['P02-B32', 'reviewed; scientific validation'],
  ['P02-B33', 'reviewed, scientific validation'],
  ['P02-B38', 'no longer REVIEWED'],
]);

test('P02-C01 canonical dataset phrase preserves exactly', () => {
  assertPreserve('Daily API documentation reviewed');
});

test('P02-C10 review_status exact cell preserves with field context', () => {
  assertPreserve('REVIEWED', { field: 'review_status', kind: 'enum' });
});

test('P02-C11 bare REVIEWED still warns', () => {
  assertWarn('REVIEWED');
});

test('P02-C12 REVIEWED in docs_status still warns', () => {
  assertWarn('REVIEWED', { field: 'docs_status', kind: 'enum' });
});

// P-03 Family A positive matrix.
registerWarnCases([
  ['P03-A01', 'SCIENTIFICALLY_VALIDATED'],
  ['P03-A02', 'scientifically validated'],
  ['P03-A03', 'VALIDATED'],
  ['P03-A04', 'model validated on synthetic data'],
  ['P03-A05', 'validated results'],
  ['P03-A06', 'scientifically validated'],
  ['P03-A07', 'QUANTIFIED'],
  ['P03-A08', 'quantified uncertainty'],
  ['P03-A09', 'REVIEWED'],
  ['P03-A10', 'INTEGRATED'],
  ['P03-A11', 'MERGED_TO_MAIN'],
  ['P03-A12', 'MERGED TO MAIN'],
  ['P03-A13', 'MERGED-TO-MAIN'],
  ['P03-A14', 'production-ready'],
  ['P03-A15', 'production ready'],
  ['P03-A16', 'scientifically accurate'],
  ['P03-A17', 'scientifically-accurate'],
  ['P03-A18', 'validated science'],
  ['P03-A19', 'accuracy'],
  ['P03-A20', 'model accuracy'],
  ['P03-A21', 'prediction accuracy'],
  ['P03-A22', 'output accuracy'],
  ['P03-A23', 'result accuracy'],
  ['P03-A24', 'scientific accuracy'],
  ['P03-A25', 'overall accuracy'],
  ['P03-A26', 'accuracy of the model'],
  ['P03-A27', 'accuracy of the prediction'],
  ['P03-A28', 'accuracy is 95%'],
  ['P03-A29', 'accuracy: 0.95'],
  ['P03-A30', '95% accuracy'],
  ['P03-A31', 'accuracy score 0.9'],
  ['P03-A32', 'accuracy improved'],
  ['P03-A33', 'accuracy is high'],
  ['P03-A34', 'high accuracy'],
  ['P03-A35', 'accuracy assessment achieved 95%'],
]);

// P-03 Family A negative matrix.
registerPreserveCases([
  ['P03-A36', 'validated the schema'],
  ['P03-A37', 'validated the CSV'],
  ['P03-A38', 'validated the form'],
  ['P03-A39', 'validated input'],
  ['P03-A40', 'quantified count'],
  ['P03-A41', 'quantified list'],
  ['P03-A42', 'integrated pipeline'],
  ['P03-A43', 'merged branch'],
  ['P03-A44', 'not production-ready'],
  ['P03-A45', 'not scientifically validated'],
  ['P03-A46', 'no scientific validation'],
  ['P03-A47', 'validation science'],
  ['P03-A48', 'No model accuracy claim is allowed at this stage.'],
  ['P03-A49', 'not scientific accuracy'],
  ['P03-A50', 'no crop-yield/field-level/model accuracy'],
  [
    'P03-A51',
    'Access verified and sample verified are separate from license verified, ground truth, output accuracy, and scientific validation.',
  ],
]);

// P-03 Family B positive matrix.
registerWarnCases([
  ['P03-B01', 'go'],
  ['P03-B02', 'go decision'],
  ['P03-B03', 'go status'],
  ['P03-B04', 'verdict: go'],
  ['P03-B05', 'CONDITIONAL GO'],
  ['P03-B06', 'CONDITIONAL GO for operational use'],
  ['P03-B07', 'conditional→go'],
  ['P03-B08', 'conditional -> go'],
  ['P03-B09', 'conditional => go'],
  ['P03-B10', 'conditional to go'],
  ['P03-B11', 'conditional go'],
  ['P03-B12', 'tested→validated'],
  ['P03-B13', 'tested to validated'],
  ['P03-B14', 'merged→scientifically validated'],
  ['P03-B15', 'data_audit→validation'],
  ['P03-B16', 'data audit -> validation'],
  ['P03-B17', 'docs_complete→validation'],
  ['P03-B18', 'docs-complete -> validation'],
  ['P03-B19', 'sample_verified→ground_truth'],
  ['P03-B20', 'sample verified -> ground truth'],
  ['P03-B21', 'access_verified→license'],
  ['P03-B22', 'access verified -> license'],
]);

// P-03 Family B negative matrix.
registerPreserveCases([
  ['P03-B23', 'go to the README'],
  ['P03-B24', 'go through the checklist'],
  ['P03-B25', 'go back'],
  ['P03-B26', 'NO-GO'],
  ['P03-B27', 'NO GO'],
  ['P03-B28', 'no go'],
  ['P03-B29', 'go/no-go'],
  ['P03-B30', 'CONDITIONAL GO for descriptive analytics only'],
  ['P03-B31', 'CONDITIONAL GO only reproducible descriptive API prototype'],
  ['P03-B32', 'Django'],
  ['P03-B33', 'category'],
  ['P03-B34', 'algorithm'],
  ['P03-B35', 'going'],
  ['P03-B36', 'conditional'],
  ['P03-B37', 'no go decision'],
]);

// P-03 Family C positive matrix.
registerWarnCases([
  ['P03-C01', 'operational'],
  ['P03-C02', 'P07 operational'],
  ['P03-C03', 'NEO operational capability'],
  ['P03-C04', 'impact operational warning'],
  ['P03-C05', 'Predictive and operational validation is complete'],
  ['P03-C06', 'warning'],
  ['P03-C07', 'Sentry warning'],
  ['P03-C08', 'PHA warning'],
  ['P03-C09', 'impact warning'],
  ['P03-C10', 'hazard warning'],
  ['P03-C11', 'early warning system'],
  ['P03-C12', 'warning issued'],
  ['P03-C13', 'predictive'],
  ['P03-C14', 'predictive model'],
  ['P03-C15', 'predictive analytics'],
  ['P03-C16', 'P07 predictive capability'],
  ['P03-C17', 'predictive validation complete'],
  ['P03-C18', 'impact probability'],
  ['P03-C19', 'impact-probability'],
  ['P03-C20', 'hazard certification'],
  ['P03-C21', 'Sentry→warning'],
  ['P03-C22', 'PHA→impact probability'],
  ['P03-C23', 'PHA→impact-probability'],
  ['P03-C24', 'Sentry→impact risk'],
  ['P03-C25', 'PHA→...impact'],
  ['P03-C26', 'Potentially Hazardous→impact'],
  ['P03-C27', 'Sentry means warning'],
  ['P03-C28', 'PHA means impact probability'],
  ['P03-C29', 'Potentially Hazardous therefore impact'],
  ['P03-C30', 'Sentry impact risk data'],
]);

// P-03 Family C negative matrix.
registerPreserveCases([
  ['P03-C31', 'operational dashboard'],
  ['P03-C32', 'operational pipeline'],
  ['P03-C33', 'operational deployment'],
  ['P03-C34', 'Predictive and operational validation is undefined'],
  ['P03-C35', 'source warning'],
  ['P03-C36', 'warning code'],
  ['P03-C37', 'warning message'],
  ['P03-C38', 'warning count'],
  ['P03-C39', 'Degraded · 1 source warning'],
  [
    'P03-C40',
    'Qualification warning: unsupported scientific-validation label X; Not scientifically validated.',
  ],
  ['P03-C41', 'warning about data quality'],
  ['P03-C42', 'predictive maintenance'],
  ['P03-C43', 'no impact probability'],
  ['P03-C44', 'no hazard certification'],
  ['P03-C45', 'no warning'],
  ['P03-C46', 'no predictive'],
  ['P03-C47', 'no operational'],
  ['P03-C48', 'Potentially Hazardous object'],
  ['P03-C49', 'Sentry data only'],
  ['P03-C50', 'PHA object'],
  ['P03-C51', 'PHA'],
  ['P03-C52', 'Sentry→data'],
  ['P03-C53', 'Sentry'],
]);

// P-03 accuracy positive matrix.
registerWarnCases([
  ['P03-D01', 'accuracy'],
  ['P03-D02', 'Accuracy'],
  ['P03-D03', 'ACCURACY'],
  ['P03-D04', 'model accuracy'],
  ['P03-D05', 'prediction accuracy'],
  ['P03-D06', 'predictive accuracy'],
  ['P03-D07', 'forecast accuracy'],
  ['P03-D08', 'classification accuracy'],
  ['P03-D09', 'detection accuracy'],
  ['P03-D10', 'measurement accuracy'],
  ['P03-D11', 'output accuracy'],
  ['P03-D12', 'result accuracy'],
  ['P03-D13', 'scientific accuracy'],
  ['P03-D14', 'validated accuracy'],
  ['P03-D15', 'reported accuracy'],
  ['P03-D16', 'overall accuracy'],
  ['P03-D17', 'field-level accuracy'],
  ['P03-D18', 'crop-yield accuracy'],
  ['P03-D19', 'pixel accuracy'],
  ['P03-D20', 'spatial accuracy'],
  ['P03-D21', 'temporal accuracy'],
  ['P03-D22', 'accuracy of the model'],
  ['P03-D23', 'accuracy of the prediction'],
  ['P03-D24', 'accuracy of the output'],
  ['P03-D25', 'accuracy of the result'],
  ['P03-D26', 'accuracy is 95%'],
  ['P03-D27', 'accuracy: 0.95'],
  ['P03-D28', 'accuracy = 95'],
  ['P03-D29', 'accuracy of 95%'],
  ['P03-D30', '95% accuracy'],
  ['P03-D31', '0.95 accuracy'],
  ['P03-D32', '95/100 accuracy'],
  ['P03-D33', 'accuracy score 0.9'],
  ['P03-D34', 'accuracy rate'],
  ['P03-D35', 'accuracy value'],
  ['P03-D36', 'accuracy improved'],
  ['P03-D37', 'accuracy was improved'],
  ['P03-D38', 'accuracy reached 90%'],
  ['P03-D39', 'accuracy exceeds 90%'],
  ['P03-D40', 'accuracy is high'],
  ['P03-D41', 'accuracy is strong'],
  ['P03-D42', 'accuracy is satisfactory'],
  ['P03-D43', 'high accuracy'],
  ['P03-D44', 'excellent accuracy'],
  ['P03-D45', 'good model accuracy'],
  ["P03-D46", "the model's accuracy"],
  ['P03-D47', 'the model’s accuracy'],
  ['P03-D48', 'accuracy assessment achieved 95%'],
]);

// P-03 accuracy negative and boundary matrix.
registerPreserveCases([
  ['P03-D49', 'No model accuracy claim is allowed at this stage.'],
  ['P03-D50', 'not scientific accuracy'],
  ['P03-D51', 'no crop-yield/field-level/model accuracy'],
  [
    'P03-D52',
    'Access verified and sample verified are separate from license verified, ground truth, output accuracy, and scientific validation.',
  ],
  ['P03-D53', 'accuracy assessment'],
  ['P03-D54', 'accuracy evaluation'],
  ['P03-D55', 'accuracy requirement'],
  ['P03-D56', 'accuracy target'],
  ['P03-D57', 'accuracy budget'],
  ['P03-D58', 'accuracy specification'],
  ['P03-D59', 'accuracy standard'],
  ['P03-D60', 'accuracy metric'],
  ['P03-D61', 'accuracy of the assessment'],
  ['P03-D62', 'accuracy assessment completed'],
  ['P03-D63', 'accuracy is important'],
  ['P03-D64', 'accuracy matters'],
  ['P03-D65', 'accuracy varies'],
  ['P03-D66', 'docs/accuracy.md'],
  ['P03-D67', 'src/accuracy/'],
  ['P03-D68', 'case_accuracy'],
  ['P03-D69', 'claim_accuracy'],
  ['P03-D70', 'accuracy_assessment'],
  ['P03-D71', 'https://example.com/accuracy'],
  ['P03-D72', 'accuracy/recall'],
  ['P03-D73', 'accuracies'],
  ['P03-D74', 'accurate'],
  ['P03-D75', 'accurately'],
  ['P03-D76', 'inaccuracy'],
  ['P03-D77', 'the model is accurate'],
  ['P03-D78', 'predictions are reliable'],
  ['P03-D79', 'not only accuracy but also precision'],
  ['P03-D80', 'no accuracy claim'],
  ['P03-E02', 'accuracy:'],
  ['P03-E04', 'accuracy is important'],
  ['P03-E06', 'accuracy of the assessment'],
  ['P03-E07', 'model accuracy assessment'],
  ['P03-E08', 'output accuracy assessment'],
  ['P03-E09', 'accuracy assessment improved'],
  ['P03-E13', 'accuracy assessment score'],
  ['P03-E19', 'accuracy-assessment'],
  ['P03-E20', 'Xaccuracy'],
  ['P03-E21', 'accuracy2'],
  ["P03-E22", "accuracy's"],
  ['P03-E23', 'precision and accuracy'],
  ['P03-E24', 'accuracy was reported'],
  ['P03-E25', 'accuracy is measured'],
  ['P03-E26', 'accuracy,'],
  ['P03-E27', 'accuracy.'],
  ['P03-E28', 'Accuracy:'],
]);

registerWarnCases([
  ['P03-E01', 'Accuracy'],
  ['P03-E03', 'accuracy is 95%'],
  ['P03-E05', 'accuracy of the model'],
  ['P03-E10', 'accuracy improved for the model'],
  ['P03-E11', 'high accuracy assessment'],
  ['P03-E12', 'excellent accuracy assessment'],
  ['P03-E14', 'accuracy score'],
  ['P03-E15', 'accuracy value'],
  ['P03-E16', 'ａｃｃｕｒａｃｙ'],
  ['P03-E17', 'accuracy\u00A0is 95%'],
  ['P03-E18', 'accuracy\u200B is 95%'],
]);

// Canonical, parity, and field-context cases.
test('P03-F01 P07 descriptive-only boundary preserves', () => {
  assertPreserve(P07_DESCRIPTIVE_ONLY_BOUNDARY);
});

test('P03-F02 P07 Sentry/PHA caveat preserves', () => {
  assertPreserve(P07_SENTRY_PHA_CAVEAT);
});

test('P03-F03 P06 historical/current qualification preserves', () => {
  assertPreserve(P06_HISTORICAL_CURRENT_QUALIFICATION);
});

test('P02-C02/C03/C04/C05 approved constants preserve byte-identically', () => {
  assert.equal(
    P07_DESCRIPTIVE_ONLY_BOUNDARY,
    'P07 NEO is descriptive-only: it retrieves and reports SBDB/CAD fields and computed close approaches; it makes no impact-probability, warning, predictive, or operational claim.',
  );
  assert.equal(
    P07_SENTRY_PHA_CAVEAT,
    'JPL-source data only; no P07 impact-probability, warning, predictive, or operational claim.',
  );
  assert.equal(
    P06_HISTORICAL_CURRENT_QUALIFICATION,
    'Historical Delhi NO-GO (2026-11-28) is separate from current CONDITIONAL (2026-12-07); no pilot selected.',
  );
  assert.equal(NOT_SCIENTIFICALLY_VALIDATED, 'Not scientifically validated');
  for (const constant of [
    P07_DESCRIPTIVE_ONLY_BOUNDARY,
    P07_SENTRY_PHA_CAVEAT,
    P06_HISTORICAL_CURRENT_QUALIFICATION,
    NOT_SCIENTIFICALLY_VALIDATED,
  ]) {
    assertPreserve(constant);
    assert.equal(renderQualification(constant), constant);
  }
});

test('P02-C06 conditional dataset status preserves', () => assertPreserve('conditional'));
test('P02-C07 unknown dataset value preserves', () => assertPreserve('unknown'));
test('P02-C08 no dataset value preserves', () => assertPreserve('no'));
test('P02-C09 IN_REVIEW project status preserves', () =>
  assertPreserve('IN_REVIEW', { field: 'review_status', kind: 'enum' }));
test('P02-C14 preserved REVIEWED cell uses the context branch', () =>
  assertPreserve('REVIEWED', { field: 'review_status', kind: 'enum' }));
test('P02-C18 SCIENTIFICALLY_VALIDATED warns if it reaches the renderer', () =>
  assertWarn('SCIENTIFICALLY_VALIDATED'));


const QUALIFICATION_COPY: readonly (readonly [string, string])[] = [
  [
    'P03-F04',
    'CONDITIONAL GO only reproducible descriptive API prototype; NO-GO impact-prediction/impact-risk; Sentry/PHA outputs only JPL-source + no P07 impact-probability/warning/predictive/operational claim.',
  ],
  [
    'P03-F05',
    'IMPLEMENTED, TESTED, DATA_AUDITED, REVIEWED, INTEGRATED, PR, MERGED, docs_status, baseline_status, api_status, validation_status, uncertainty_status, and merge_status are separate; none implies scientific validation. Historical attribution is provenance; owner_execution_mode=owner-led; original wave is not current assignment. current-packet PR/merge fields are not historical code delivery.',
  ],
  [
    'P03-F06',
    "P07 access/sample verified doesn't imply license, ground truth, impact, predictive, operational, scientific, warning, or hazard claims.",
  ],
  [
    'P03-F07',
    'Sentry, PHA, Potentially Hazardous, Sentry impact risk data, IP, TS, PS, sigma, get_with_sentry, get_pha_approaches, SBDBSentry, CADRequest.pha outputs are retained only with qualification.',
  ],
  [
    'P03-Q01',
    'P06 historical Delhi NO-GO (2026-11-28) separated from current CONDITIONAL (2026-12-07); no pilot selected; historical NO-GO does not equal current CONDITIONAL; current CONDITIONAL does not erase history.',
  ],
  [
    'P03-F24',
    'P01 conditional; implemented + offline tested; live FIRMS/full suite/independent reference/scientific validation not complete; synthetic test data; no forecast/incident/perimeter verification.',
  ],
  [
    'P03-F25',
    'P02 conditional desk audit; candidate pilot; no crop-yield/field-level/model accuracy.',
  ],
  ['P03-Q02', 'conditional on named gaps is not go; conditional is not scientific validation.'],
  ['P03-Q03', 'IMPLEMENTED means code exists, not scientifically validated.'],
  ['P03-Q04', 'TESTED is test evidence only, not scientific accuracy; scope shown in current_blocker.'],
  ['P03-Q05', 'DATA_AUDITED means documented conditional audit, not independent scientific validation.'],
  ['P03-Q06', 'docs_status=COMPLETE means documentation coverage, not validation or implementation.'],
  ['P03-Q07', 'MERGED_TO_MAIN requires actual merge + ancestry; not scientific validation.'],
  ['P03-Q08', 'PR merged is separate from scientific validation.'],
  ['P03-Q09', 'P07 Sentry/PHA outputs are retained only with explicit qualification; no warning.'],
];

for (const [id, copy] of QUALIFICATION_COPY) {
  test(`${id} qualification copy renders unchanged and contains no executable markup`, () => {
    assert.equal(renderQualification(copy), copy);
    assert.doesNotMatch(copy, /<script|javascript:|onerror=|dangerouslySetInnerHTML/i);
  });
}

test('register values remain guarded and cannot use the qualification path as a bypass', () => {
  assertWarn('REVIEWED');
  assertWarn('INTEGRATED');
  assertWarn('MERGED_TO_MAIN');
  assertWarn('Sentry impact risk data');
  assertWarn('model accuracy');
  assertWarn('go');
  assertWarn('REVIEWED', { field: 'docs_status', kind: 'enum' });
  assertWarn('REVIEWED', { field: 'review_status', kind: 'free-text' });
  assertWarn('REVIEWED', { field: 'review_status' });
  assertWarn('REVIEWED', { kind: 'enum' });
  assertWarn('INTEGRATED', { field: 'dashboard_status', kind: 'free-text' });
  assertWarn('MERGED_TO_MAIN', { field: 'merge_status', kind: 'free-text' });
});

test('field-context exceptions apply only to exact enum cells in named fields', () => {
  assertPreserve('REVIEWED', { field: 'review_status', kind: 'enum' });
  assertPreserve(' REVIEWED ', { field: 'review_status', kind: 'enum' });
  assertPreserve('INTEGRATED', { field: 'dashboard_status', kind: 'enum' });
  assertPreserve('MERGED_TO_MAIN', { field: 'merge_status', kind: 'enum' });
  assertPreserve('TESTED', { field: 'test_status', kind: 'enum' });
  assertPreserve('IMPLEMENTED', { field: 'implementation_status', kind: 'enum' });
  assertPreserve('DATA_AUDITED', { field: 'dataset_audit_status', kind: 'enum' });
  assertPreserve('COMPLETE', { field: 'docs_status', kind: 'enum' });
  assertPreserve('REPRODUCIBLE', { field: 'baseline_status', kind: 'enum' });
  assertPreserve('VERIFIED', { field: 'api_status', kind: 'enum' });
  assertPreserve('VERIFIED', { field: 'dashboard_status', kind: 'enum' });
  assertPreserve('APPROVED', { field: 'pr_status', kind: 'enum' });
  assertPreserve('MERGED', { field: 'pr_status', kind: 'enum' });
  assertPreserve('NOT_MERGED', { field: 'merge_status', kind: 'enum' });
  assertPreserve('IN_REVIEW', { field: 'review_status', kind: 'enum' });
  assertPreserve('NOT_STARTED', { field: 'validation_status', kind: 'enum' });
  assertPreserve('IN_PROGRESS', { field: 'uncertainty_status', kind: 'enum' });
  assertPreserve('conditional', { field: 'status', kind: 'enum' });
  assertPreserve('unknown', { field: 'sample_verified', kind: 'enum' });
  assertPreserve('no', { field: 'license_verified', kind: 'enum' });
});

test('P03-F10 dataset conditional enum preserves', () => assertPreserve('conditional'));
test('P03-F11 dataset unknown enum preserves', () => assertPreserve('unknown'));
test('P03-F12 dataset no enum preserves', () => assertPreserve('no'));
test('P03-F13 IMPLEMENTED enum preserves', () =>
  assertPreserve('IMPLEMENTED', { field: 'implementation_status', kind: 'enum' }));
test('P03-F14 TESTED enum preserves', () =>
  assertPreserve('TESTED', { field: 'test_status', kind: 'enum' }));
test('P03-F15 DATA_AUDITED enum preserves', () =>
  assertPreserve('DATA_AUDITED', { field: 'dataset_audit_status', kind: 'enum' }));
test('P03-F16 COMPLETE docs enum preserves', () =>
  assertPreserve('COMPLETE', { field: 'docs_status', kind: 'enum' }));
test('P03-F17 PROTOTYPE api enum preserves', () =>
  assertPreserve('PROTOTYPE', { field: 'api_status', kind: 'enum' }));
test('P03-F18 PR APPROVED/MERGED enums preserve', () => {
  assertPreserve('APPROVED', { field: 'pr_status', kind: 'enum' });
  assertPreserve('MERGED', { field: 'pr_status', kind: 'enum' });
});
test('P03-F19 NOT_MERGED enum preserves', () =>
  assertPreserve('NOT_MERGED', { field: 'merge_status', kind: 'enum' }));
test('P03-F20 P06 blocker vocabulary preserves', () =>
  assertPreserve(
    'The 2026-11-28 top-level submission recorded NO-GO for the Delhi winter 2023 pilot, while the 2026-12-07 owner audit is CONDITIONAL with no pilot selected, so pollutant, product selection, samples, and ground match remain unresolved.',
  ));
test('P03-F21 P07 undefined blocker preserves', () =>
  assertPreserve('Predictive and operational validation is undefined, so the project remains descriptive-only.'));

test('P-03 phrase separators treat hyphen, en dash, em dash, and slash equivalently', () => {
  for (const value of [
    'impact–probability',
    'hazard—certification',
    'production/ready',
    'scientifically–accurate',
    'validated—science',
    'MERGED–TO–MAIN',
  ]) {
    assertWarn(value);
  }
  assertPreserve('accuracy–assessment');
});

test('P03-F22 dataset go remains a warning on the render path', () => {
  assertWarn('go');
});

test('P03-F24 backend P01 qualification renders through the qualification path', () => {
  const p01 =
    'P01 conditional; implemented + offline tested; live FIRMS/full suite/independent reference/scientific validation not complete; synthetic test data; no forecast/incident/perimeter verification.';
  assert.equal(renderQualification(p01), p01);
});

test('P03-F25 backend P02 qualification renders through the qualification path', () => {
  const p02 = 'P02 conditional desk audit; candidate pilot; no crop-yield/field-level/model accuracy.';
  assert.equal(renderQualification(p02), p02);
});

test('warning output is exact, preserves the original value, and is idempotent', () => {
  assert.equal(
    renderScientificValidationGuard('REVIEWED'),
    'Qualification warning: unsupported scientific-validation label REVIEWED; Not scientifically validated.',
  );
  assert.equal(
    renderScientificValidationGuard('  REVIEWED  '),
    'Qualification warning: unsupported scientific-validation label   REVIEWED  ; Not scientifically validated.',
  );
  const rendered = renderScientificValidationGuard('model validated on synthetic data');
  assert.equal(renderScientificValidationGuard(rendered), rendered);
  assertPreserve('REVIEWED', { field: 'review_status', kind: 'enum' });
  assertPreserve(' REviewed ', { field: 'review_status', kind: 'free-text' });
});

test('P02 worked examples and precedence hold', () => {
  assertPreserve('reviewed but not validated');
  assertWarn('reviewed for scientific validation');
  assertWarn('scientifically validated; reviewed');
  assertPreserve('reviewed; scientific validation complete');
  assertWarn('REVIEWED but not scientifically validated');
  assertWarn('not only scientifically validated but also reviewed');
  assertPreserve('No project is scientifically validated; documentation reviewed');
});

test('render helpers preserve existing behaviour', () => {
  assert.equal(renderVerbatim('DATA_AUDITED'), 'DATA_AUDITED');
  assert.equal(renderVerbatim(null), renderUnknown());
  assert.equal(renderVerbatim(undefined), renderUnknown());
  assert.equal(renderVerbatim('   '), renderUnknown());
  assert.equal(renderConditional(), 'conditional');
  assert.equal(renderUnknown(), 'unknown');
  assert.equal(renderNo(), 'no');
  assert.equal(renderVerbatim(P07_DESCRIPTIVE_ONLY_BOUNDARY), P07_DESCRIPTIVE_ONLY_BOUNDARY);
  assertWarn('REVIEWED');
  assert.equal(renderVerbatim('Daily API documentation reviewed'), 'Daily API documentation reviewed');
});

// S2C42-T01-R1 remediation: independent review findings R-01 through R-04.

test('R-01 non-suppressing qualifiers do not suppress REVIEWED', () => {
  for (const value of [
    'REVIEWED pending',
    'REVIEWED undefined',
    'REVIEWED not started',
    'REVIEWED not applicable',
    'REVIEWED absent',
    'REVIEWED not started and not applicable',
    'REVIEWED not started, not applicable',
  ]) {
    assertWarn(value);
  }
});

test('R-01 approved narrow negations still suppress REVIEWED', () => {
  for (const value of [
    'not REVIEWED',
    'no longer REVIEWED',
    'never REVIEWED',
    'REVIEWED without review',
    'REVIEWED no review',
  ]) {
    assertPreserve(value);
  }
});

test('R-01 exact field enum exceptions are unchanged', () => {
  assertPreserve('REVIEWED', { field: 'review_status', kind: 'enum' });
  assertWarn('REVIEWED', { field: 'docs_status', kind: 'enum' });
  assertWarn('REVIEWED not started', { field: 'review_status', kind: 'enum' });
});

test('R-02 direct claim phrases use clause-local negation', () => {
  assertWarn('reviewed for validation, not scientifically validated');
  assertWarn('scientifically reviewed, not validated');
  assertWarn('reviewed for validation; not scientifically validated');
  assertWarn('reviewed for validation');
  assertWarn('reviewed and validated');
  assertWarn('not only reviewed for validation');
});

test('R-02 genuine negation of the same claim still suppresses', () => {
  assertPreserve('not reviewed for validation');
  assertPreserve('reviewed for validation not scientifically validated');
  assertPreserve('reviewed but not validated');
  assertPreserve('reviewed, not validated');
});

test('R-03 digit-bearing identifiers are not numeric accuracy evidence', () => {
  for (const value of [
    'P07 accuracy',
    'SBDB accuracy',
    'v2 accuracy',
    'P07, accuracy',
    'accuracy of the P07 field',
  ]) {
    assertPreserve(value);
  }
});

test('R-03 genuine numeric accuracy claims still warn', () => {
  for (const value of [
    'accuracy 95',
    '95% accuracy',
    'accuracy: 0.95',
    'accuracy 95/100',
    'accuracy = 95',
    '(95%) accuracy',
    'accuracy 2026',
  ]) {
    assertWarn(value);
  }
});

test('R-04 Potentially Hazardous separator equivalence warns', () => {
  for (const value of [
    'Potentially Hazardous→impact',
    'Potentially-Hazardous→impact',
    'Potentially–Hazardous→impact',
    'Potentially—Hazardous→impact',
    'Potentially/Hazardous→impact',
    'Potentially   Hazardous   →   impact',
    'Potentially-Hazardous -> impact',
    'Potentially-Hazardous therefore impact',
  ]) {
    assertWarn(value);
  }
});

test('R-04 Potentially Hazardous boundaries and exclusions preserve', () => {
  for (const value of [
    'Potentially Hazardous',
    'Potentially-Hazardous object',
    'Hazardous→impact',
    'XPotentially Hazardous→impact',
    'Potentially HazardousX→impact',
    'Potentially Hazardous→data',
  ]) {
    assertPreserve(value);
  }
});

test('R-05 renderQualification remains an identity over authored copy', () => {
  for (const [, copy] of QUALIFICATION_COPY) {
    assert.equal(renderQualification(copy), copy);
  }
  assert.equal(renderQualification(''), '');
});
