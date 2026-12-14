export const P07_DESCRIPTIVE_ONLY_BOUNDARY =
  'P07 NEO is descriptive-only: it retrieves and reports SBDB/CAD fields and computed close approaches; it makes no impact-probability, warning, predictive, or operational claim.';

export const P07_SENTRY_PHA_CAVEAT =
  'JPL-source data only; no P07 impact-probability, warning, predictive, or operational claim.';

export const P06_HISTORICAL_CURRENT_QUALIFICATION =
  'Historical Delhi NO-GO (2026-11-28) is separate from current CONDITIONAL (2026-12-07); no pilot selected.';

export const NOT_SCIENTIFICALLY_VALIDATED = 'Not scientifically validated';

export type GuardContext = { field?: string; kind?: 'enum' | 'free-text' };

// Exact authored strings. They are byte-identical to the backend qualification
// constants and bypass the register-value scanner.
const APPROVED_CONSTANTS: ReadonlySet<string> = new Set([
  NOT_SCIENTIFICALLY_VALIDATED,
  P07_DESCRIPTIVE_ONLY_BOUNDARY,
  P07_SENTRY_PHA_CAVEAT,
  P06_HISTORICAL_CURRENT_QUALIFICATION,
]);

// Exact enum cells that are workflow/evidence vocabulary, never scientific
// validation. The exception only applies to an exact cell in the named field.
const FIELD_EXCEPTIONS: Readonly<Record<string, ReadonlySet<string>>> = {
  review_status: new Set(['REVIEWED', 'NOT_STARTED', 'IN_REVIEW']),
  dashboard_status: new Set(['INTEGRATED', 'VERIFIED']),
  merge_status: new Set(['MERGED_TO_MAIN', 'NOT_MERGED']),
  test_status: new Set(['TESTED']),
  implementation_status: new Set(['IMPLEMENTED']),
  dataset_audit_status: new Set(['DATA_AUDITED']),
  docs_status: new Set(['COMPLETE']),
  baseline_status: new Set(['REPRODUCIBLE']),
  api_status: new Set(['VERIFIED']),
  pr_status: new Set(['OPEN', 'CHANGES_REQUESTED', 'APPROVED', 'MERGED', 'CLOSED']),
  validation_status: new Set(['NOT_STARTED', 'IN_PROGRESS', 'NOT_APPLICABLE']),
  uncertainty_status: new Set(['NOT_STARTED', 'IN_PROGRESS', 'NOT_APPLICABLE']),
  status: new Set(['conditional', 'candidate', 'no_go', 'blocked', 'retired']),
  access_status: new Set(['open', 'registration', 'restricted', 'unknown']),
  access_verified: new Set(['yes', 'no', 'unknown']),
  sample_verified: new Set(['yes', 'no', 'unknown']),
  license_verified: new Set(['yes', 'no', 'unknown']),
  ground_truth_available: new Set(['yes', 'no', 'unknown']),
};

const EXACT_STATUS_CLAIMS: ReadonlySet<string> = new Set([
  'operational',
  'warning',
  'predictive',
  'go',
  'accuracy',
]);

const ZERO_WIDTH_CHARACTERS = /[\u200B\u200C\u200D\uFEFF]/g;
const SEGMENT_BOUNDARY = /[.;!?]+|\b(?:but|while|whereas|however|although|yet)\b/i;
const CLAUSE_BOUNDARY = /[.;,!?]+|\b(?:but|and|or|while|whereas|however|although|yet)\b/i;
const ARROW_SYMBOL = /→|⟶|⇒|»|->|=>/;

const ARTIFACT_NOUNS: ReadonlySet<string> = new Set([
  'field',
  'column',
  'value',
  'header',
  'cell',
  'checklist',
  'plan',
  'process',
  'procedure',
  'guide',
  'document',
  'documentation',
  'readme',
]);

const REVIEW_COMPOUNDS = [
  'unreviewed',
  'prereviewed',
  'pre-reviewed',
  'post-reviewed',
  'peer-reviewed',
  'self-reviewed',
  're-reviewed',
  'reviewer',
  'reviewers',
  'reviewing',
  'reviews',
  'reviewed_at',
  'reviewed_by',
].map((compound) => tokenPattern(compound, 'gi'));

const REVIEW_NEGATIONS = [
  'no',
  'not',
  'never',
  'without',
  'none',
  'neither',
  'nor',
  'cannot',
  "can't",
  "isn't",
  "aren't",
  "wasn't",
  "weren't",
  "doesn't",
  "don't",
  "didn't",
  'unreviewed',
  'not reviewed',
  'no review',
].map(phrasePattern);

// R7 qualifiers that must not suppress an affirmative REVIEWED token even
// though they contain the bare `not` marker (spec 4.3.7).
const R7_NON_SUPPRESSING_QUALIFIERS = [/\bnot\s+started\b/gi, /\bnot\s+applicable\b/gi];

const NEGATIONS = [
  'no',
  'not',
  'never',
  'without',
  'none',
  'neither',
  'nor',
  'cannot',
  "can't",
  "isn't",
  "aren't",
  "wasn't",
  "weren't",
  "doesn't",
  "don't",
  "didn't",
  'unvalidated',
  'unverified',
  'not verified',
  'not started',
  'not applicable',
  'undefined',
  'not defined',
  'unresolved',
  'pending',
  'absent',
  'out of scope',
  'not in scope',
  'separate from',
  'distinct from',
  'independent of',
  'does not imply',
  "doesn't imply",
  'do not imply',
  "don't imply",
  'does not mean',
  "doesn't mean",
  'not a claim',
  'no claim',
  'not claimed',
  'no evidence',
  'not supported',
  'not measured',
  'not assessed',
  'not quantified',
  'not reviewed',
  'no review',
  'NO-GO',
  'NO GO',
  'not scientifically validated',
  'not validated',
  'not production-ready',
  'not operational',
  'not predictive',
  'no warning',
  'no impact probability',
  'no hazard certification',
].map(phrasePattern);

const SEPARATIONS = [
  'separate from',
  'distinct from',
  'independent of',
  'does not imply',
  "doesn't imply",
  'do not imply',
  "don't imply",
  'does not mean',
  "doesn't mean",
  'not a claim',
  'no claim',
  'not claimed',
].map(phrasePattern);

const REVIEW_CONTEXT_TERMS = [
  'scientifically validated',
  'scientific validation',
  'validation status',
  'validated',
  'quantified',
  'scientific review',
];

const REVIEW_DIRECT_CLAIMS = [
  'scientifically reviewed',
  'reviewed for scientific validation',
  'reviewed for validation',
  'reviewed and validated',
].map(phrasePattern);

const VALIDATED_SUBJECTS = [
  'scientifically',
  'scientific',
  'model',
  'models',
  'result',
  'results',
  'accuracy',
  'uncertainty',
  'validation',
  'physics',
  'algorithm',
];

const QUANTIFIED_SUBJECTS = [
  'scientifically',
  'scientific',
  'uncertainty',
  'uncertainties',
  'result',
  'results',
  'model',
  'validation',
];

const OPERATIONAL_CONTEXTS = [
  'P07',
  'NEO',
  'impact',
  'hazard',
  'warning',
  'predictive',
  'forecast',
  'readiness',
  'capability',
  'claim',
  'validation',
  'validated',
  'complete',
  'ready',
  'production',
];

const PREDICTIVE_CONTEXTS = [
  'P07',
  'NEO',
  'impact',
  'hazard',
  'forecast',
  'model',
  'capability',
  'claim',
  'analytics',
  'prediction',
  'validation',
  'validated',
  'complete',
  'ready',
  'production',
];

const P07_WARNING_CONTEXTS = [
  /impact[\s\u2013\u2014-]+warning/i,
  /hazard[\s\u2013\u2014-]+warning/i,
  /early[\s\u2013\u2014-]+warning/i,
  /warning[\s\u2013\u2014-]+system/i,
  /warning[\s\u2013\u2014-]+issued/i,
  /Sentry[\s\u2013\u2014-]+warning/i,
  /PHA[\s\u2013\u2014-]+warning/i,
  /Potentially[\s\u2013\u2014-]+Hazardous[\s\u2013\u2014-]+warning/i,
  /asteroid[\s\u2013\u2014-]+warning/i,
  /NEO[\s\u2013\u2014-]+warning/i,
];

const PHRASE_SEPARATOR = String.raw`[\s_\u2013\u2014/-]+`;
const TOKEN_SEPARATOR = String.raw`[\s\u2013\u2014/-]+`;
const ARROW = String.raw`(?:\s*(?:→|⟶|⇒|»|->|=>)\s*|\s+to\s+)`;
const BOUNDED_GAP = String.raw`(?:(?:\.{3}|[^\s.;!?→⟶⇒»>]+)\s*){0,6}`;

const ARROW_CLAIMS: RegExp[] = [
  new RegExp(`(?<![A-Za-z0-9_])conditional${ARROW}go(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])tested${ARROW}validated(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])merged${ARROW}scientifically${PHRASE_SEPARATOR}validated(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])data${PHRASE_SEPARATOR}audit${ARROW}validation(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])docs${PHRASE_SEPARATOR}complete${ARROW}validation(?![A-Za-z0-9_])`, 'i'),
  new RegExp(
    `(?<![A-Za-z0-9_])sample${PHRASE_SEPARATOR}verified${ARROW}ground${PHRASE_SEPARATOR}truth(?![A-Za-z0-9_])`,
    'i',
  ),
  new RegExp(`(?<![A-Za-z0-9_])access${PHRASE_SEPARATOR}verified${ARROW}license(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])Sentry${ARROW}warning(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])PHA${ARROW}impact${PHRASE_SEPARATOR}probability(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])Sentry${ARROW}${BOUNDED_GAP}impact(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])PHA${ARROW}${BOUNDED_GAP}impact(?![A-Za-z0-9_])`, 'i'),
  new RegExp(`(?<![A-Za-z0-9_])Potentially${TOKEN_SEPARATOR}Hazardous${ARROW}impact(?![A-Za-z0-9_])`, 'i'),
];

const PROMOTION_CLAIMS: RegExp[] = [
  /(?<![A-Za-z0-9_])Sentry\s+(?:means|therefore|implies)\s+warning(?![A-Za-z0-9_])/i,
  new RegExp(
    `(?<![A-Za-z0-9_])PHA\\s+(?:means|therefore|implies)\\s+impact${PHRASE_SEPARATOR}probability(?![A-Za-z0-9_])`,
    'i',
  ),
  new RegExp(
    `(?<![A-Za-z0-9_])Potentially${TOKEN_SEPARATOR}Hazardous\\s+(?:means|therefore|implies)\\s+impact(?![A-Za-z0-9_])`,
    'i',
  ),
];

const GO_PROMOTION_PATTERNS: RegExp[] = [
  /(?<![A-Za-z0-9_])go\s+(?:decision|status|gate)(?![A-Za-z0-9_])/i,
  /(?<![A-Za-z0-9_])(?:promote|promotion)\s+(?:to\s+)?go(?![A-Za-z0-9_])/i,
  /(?<![A-Za-z0-9_])(?:recommendation|verdict)\s*:?\s*go(?![A-Za-z0-9_])/i,
  /(?<![A-Za-z0-9_])status\s*[=:]\s*go(?![A-Za-z0-9_])/i,
];

const CONDITIONAL_GO = /(?<![A-Za-z0-9_])conditional[\s\u2013\u2014-]+go(?![A-Za-z0-9_])/i;

const UPPERCASE_REVIEW_TOKEN = /(?<![A-Za-z0-9_])REVIEWED(?![A-Za-z0-9_])/;
const REVIEW_TOKEN_GLOBAL = /(?<![A-Za-z0-9_])reviewed(?![A-Za-z0-9_])/gi;
const VALIDATED_TOKEN_GLOBAL = /(?<![A-Za-z0-9_])validated(?![A-Za-z0-9_])/gi;
const QUANTIFIED_TOKEN_GLOBAL = /(?<![A-Za-z0-9_])quantified(?![A-Za-z0-9_])/gi;
const ACCURACY_TOKEN = /(?<![A-Za-z0-9_])accuracy(?![A-Za-z0-9_])/i;

const ACCURACY_QUALITATIVE: ReadonlySet<string> = new Set([
  'high',
  'low',
  'good',
  'poor',
  'excellent',
  'strong',
  'weak',
  'better',
  'best',
  'acceptable',
  'sufficient',
  'insufficient',
  'satisfactory',
  'unsatisfactory',
  'near-perfect',
  'perfect',
]);

const ACCURACY_PREDICATES: ReadonlySet<string> = new Set([
  'reached',
  'achieved',
  'exceeds',
  'exceeded',
  'improved',
  'improves',
  'score',
  'rate',
  'value',
]);

const ACCURACY_COPULAS: ReadonlySet<string> = new Set(['is', 'was', 'are', 'were']);

const ACCURACY_PROCESS_NOUNS: ReadonlySet<string> = new Set([
  'assessment',
  'evaluation',
  'requirement',
  'requirements',
  'target',
  'targets',
  'budget',
  'specification',
  'standard',
  'metric',
  'method',
  'procedure',
]);

const ACCURACY_SUBJECTS: ReadonlySet<string> = new Set([
  'model',
  'models',
  'prediction',
  'predictions',
  'predictive',
  'forecast',
  'forecasts',
  'classification',
  'detection',
  'measurement',
  'measurements',
  'output',
  'outputs',
  'result',
  'results',
  'scientific',
  'validated',
  'reported',
  'claimed',
  'overall',
  'field-level',
  'crop-yield',
  'pixel',
  'spatial',
  'temporal',
]);

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function tokenPattern(token: string, flags = 'i'): RegExp {
  return new RegExp(`(?<![A-Za-z0-9_])${escapeRegExp(token)}(?![A-Za-z0-9_])`, flags);
}

function phrasePattern(phrase: string): RegExp {
  const body = phrase.split(' ').map(escapeRegExp).join('\\s+');
  return new RegExp(`(?<![A-Za-z0-9_])${body}(?![A-Za-z0-9_])`, 'i');
}

function normalizeForMatching(value: string): string {
  return value
    .normalize('NFKC')
    .replace(/[\u00A0\u202F]/g, ' ')
    .replace(ZERO_WIDTH_CHARACTERS, '')
    // `...` is a bounded gap in the approved P07 arrow forms, not a sentence
    // boundary; keep it inside the clause during match-only normalization.
    .replace(/\.{3}/g, '\u2026')
    .replace(/\s+/g, ' ')
    .trim();
}

function splitSegments(value: string): string[] {
  return value
    .split(SEGMENT_BOUNDARY)
    .map((segment) => segment.trim())
    .filter(Boolean);
}

function splitClauses(segment: string): string[] {
  return segment
    .split(CLAUSE_BOUNDARY)
    .map((clause) => clause.trim())
    .filter(Boolean);
}

function withoutNotOnly(text: string): string {
  return text.replace(/\bnot\s+only\b/gi, ' ');
}

function hasNegation(text: string, markers: readonly RegExp[]): boolean {
  const scrubbed = withoutNotOnly(text);
  return markers.some((marker) => marker.test(scrubbed));
}

function maskR7NonSuppressingQualifiers(text: string): string {
  return R7_NON_SUPPRESSING_QUALIFIERS.reduce((current, pattern) => current.replace(pattern, ' '), text);
}

function maskReviewCompounds(text: string): string {
  return REVIEW_COMPOUNDS.reduce((current, compound) => current.replace(compound, ' '), text);
}

function normalizedToken(token: string): string {
  return token
    .replace(/^[.,;:!?'"()[\]{}<>]+/, '')
    .replace(/[.,;:!?'"()[\]{}<>]+$/, '')
    .replace(/['’]s$/i, '')
    .toLowerCase();
}

function isArtifactReference(text: string, endIndex: number): boolean {
  const rest = text.slice(endIndex).trimStart();
  const next = rest.split(/\s+/)[0] ?? '';
  return ARTIFACT_NOUNS.has(normalizedToken(next));
}

function isLocallyNegated(text: string, index: number): boolean {
  const window = text.slice(0, index).trim().split(/\s+/).slice(-4).join(' ');
  return hasNegation(window, NEGATIONS);
}

function hasAffirmativeReviewContext(clause: string): boolean {
  for (const term of REVIEW_CONTEXT_TERMS) {
    const pattern = new RegExp(phrasePattern(term).source, 'gi');
    for (const match of clause.matchAll(pattern)) {
      const start = match.index ?? 0;
      if (isLocallyNegated(clause, start)) continue;
      if (isArtifactReference(clause, start + match[0].length)) continue;
      return true;
    }
  }
  return false;
}

function hasUnsupportedReviewClaim(clause: string): boolean {
  const scrubbed = maskReviewCompounds(clause);

  if (
    UPPERCASE_REVIEW_TOKEN.test(scrubbed) &&
    !hasNegation(maskR7NonSuppressingQualifiers(scrubbed), REVIEW_NEGATIONS)
  ) {
    return true;
  }

  const lowerOrMixed = [...scrubbed.matchAll(REVIEW_TOKEN_GLOBAL)].some((match) => match[0] !== 'REVIEWED');
  if (!lowerOrMixed) return false;
  if (hasNegation(scrubbed, NEGATIONS)) return false;
  return hasAffirmativeReviewContext(scrubbed);
}

function hasDirectReviewClaim(segment: string): boolean {
  for (const pattern of REVIEW_DIRECT_CLAIMS) {
    const global = new RegExp(pattern.source, 'gi');
    for (const match of segment.matchAll(global)) {
      const start = match.index ?? 0;
      const end = start + match[0].length;
      // Commas are clause separators (R6); a negation in a different comma
      // clause must not suppress this affirmative direct claim.
      const clauseStart = segment.lastIndexOf(',', start) + 1;
      const nextComma = segment.indexOf(',', end);
      const clause = segment.slice(clauseStart, nextComma === -1 ? segment.length : nextComma);
      if (!hasNegation(clause, NEGATIONS)) return true;
    }
  }
  return false;
}

function hasTokenWithContext(clause: string, token: string, contexts: readonly string[]): boolean {
  if (!tokenPattern(token).test(clause)) return false;
  return contexts.some((context) => tokenPattern(context).test(clause));
}

function hasContextualLowercaseClaim(
  clause: string,
  tokenRegex: RegExp,
  subjects: readonly string[],
): boolean {
  const occurrences = [...clause.matchAll(tokenRegex)];
  if (occurrences.length === 0) return false;
  const subjectPatterns = subjects.map((subject) => tokenPattern(subject));
  return occurrences.some(
    (match) => match[0] !== match[0].toUpperCase() && subjectPatterns.some((pattern) => pattern.test(clause)),
  );
}

function hasScientificTokenClaim(clause: string): boolean {
  if (tokenPattern('SCIENTIFICALLY_VALIDATED', '').test(clause)) return true;
  if (tokenPattern('VALIDATED', '').test(clause)) return true;
  if (tokenPattern('QUANTIFIED', '').test(clause)) return true;
  if (tokenPattern('INTEGRATED', '').test(clause)) return true;
  if (/(?<![A-Za-z0-9_])MERGED[ _\u2013\u2014/-]TO[ _\u2013\u2014/-]MAIN(?![A-Za-z0-9_])/.test(clause)) return true;
  if (/\bproduction[\s\u2013\u2014/-]+ready\b/i.test(clause)) return true;
  if (/\bscientifically[\s\u2013\u2014/-]+accurate\b/i.test(clause)) return true;
  if (/\bvalidated[\s\u2013\u2014/-]+science\b/i.test(clause)) return true;
  if (hasContextualLowercaseClaim(clause, VALIDATED_TOKEN_GLOBAL, VALIDATED_SUBJECTS)) return true;
  if (hasContextualLowercaseClaim(clause, QUANTIFIED_TOKEN_GLOBAL, QUANTIFIED_SUBJECTS)) return true;
  return false;
}

function hasArrowClaim(clause: string): boolean {
  return ARROW_CLAIMS.some((pattern) => pattern.test(clause));
}

function hasGoPromotionClaim(clause: string): boolean {
  if (CONDITIONAL_GO.test(clause)) {
    const descriptive = /\b(?:descriptive|descriptive-only)\b/i.test(clause);
    return !descriptive || ARROW_SYMBOL.test(clause);
  }
  return GO_PROMOTION_PATTERNS.some((pattern) => pattern.test(clause));
}

function hasP07Claim(clause: string): boolean {
  if (hasTokenWithContext(clause, 'operational', OPERATIONAL_CONTEXTS)) return true;
  if (hasTokenWithContext(clause, 'predictive', PREDICTIVE_CONTEXTS)) return true;
  if (P07_WARNING_CONTEXTS.some((pattern) => pattern.test(clause))) return true;
  if (/\bimpact[\s\u2013\u2014/-]+probability\b/i.test(clause)) return true;
  if (/\bhazard[\s\u2013\u2014/-]+certification\b/i.test(clause)) return true;
  if (/(?<![A-Za-z0-9_])Sentry(?![A-Za-z0-9_])[^.;!?]*\bimpact\b/i.test(clause)) return true;
  return PROMOTION_CLAIMS.some((pattern) => pattern.test(clause));
}

function isPathOrIdentifierToken(rawToken: string): boolean {
  const token = rawToken
    .replace(/^[.,;:!?'"()[\]{}<>]+/, '')
    .replace(/[.,;:!?'"()[\]{}<>]+$/, '');
  if (token.includes('\\') || token.includes('_') || token.includes('@') || token.includes('://')) return true;
  if (token.startsWith('/') || token.startsWith('./') || token.startsWith('../')) return true;
  return token.includes('/') && /\.[A-Za-z0-9]{1,8}$/.test(token);
}

function accuracyTokenIndices(tokens: readonly string[]): number[] {
  const indices: number[] = [];
  tokens.forEach((token, index) => {
    if (!ACCURACY_TOKEN.test(token)) return;
    if (isPathOrIdentifierToken(token)) return;
    indices.push(index);
  });
  return indices;
}

function isNumberToken(token: string): boolean {
  // Strip surrounding punctuation only: digit-bearing identifiers such as
  // `P07` or `v2` are not numeric accuracy evidence.
  const cleaned = token
    .replace(/^[.,;:!?'"()[\]{}<>]+/, '')
    .replace(/[.,;:!?'"()[\]{}<>]+$/, '');
  return /^(?:\d+(?:[.,]\d+)?%?|\d+\/\d+)$/.test(cleaned);
}

function hasNumberNear(tokens: readonly string[], index: number): boolean {
  const start = Math.max(0, index - 3);
  const end = Math.min(tokens.length - 1, index + 3);
  for (let cursor = start; cursor <= end; cursor += 1) {
    if (isNumberToken(tokens[cursor])) return true;
  }
  return false;
}

function hasAccuracyPredicate(tokens: readonly string[], index: number): boolean {
  if (ACCURACY_QUALITATIVE.has(normalizedToken(tokens[index - 1] ?? ''))) return true;

  const next = normalizedToken(tokens[index + 1] ?? '');
  if (ACCURACY_PREDICATES.has(next)) return true;
  if (!ACCURACY_COPULAS.has(next)) return false;

  const afterCopula = normalizedToken(tokens[index + 2] ?? '');
  return ACCURACY_QUALITATIVE.has(afterCopula) || ACCURACY_PREDICATES.has(afterCopula);
}

function isAccuracyProcessOccurrence(tokens: readonly string[], index: number): boolean {
  const current = tokens[index] ?? '';
  const processPattern = /^accuracy[\s\u2013\u2014-]+(?:assessment|evaluation|requirements?|targets?|budget|specification|standard|metric|method|procedure)\b/i;
  if (processPattern.test(current)) return true;
  if (processPattern.test(`${current} ${tokens[index + 1] ?? ''}`)) return true;

  if (normalizedToken(tokens[index + 1] ?? '') !== 'of') return false;
  let offset = 2;
  if (normalizedToken(tokens[index + 2] ?? '') === 'the') offset = 3;
  return ACCURACY_PROCESS_NOUNS.has(normalizedToken(tokens[index + offset] ?? ''));
}

function hasAccuracySubject(tokens: readonly string[], index: number): boolean {
  for (const offset of [1, 2]) {
    if (ACCURACY_SUBJECTS.has(normalizedToken(tokens[index - offset] ?? ''))) return true;
  }

  if (normalizedToken(tokens[index + 1] ?? '') !== 'of') return false;
  let offset = 2;
  if (normalizedToken(tokens[index + 2] ?? '') === 'the') offset = 3;
  return ACCURACY_SUBJECTS.has(normalizedToken(tokens[index + offset] ?? ''));
}

function hasAccuracyClaim(clause: string): boolean {
  const tokens = clause.split(/\s+/).filter(Boolean);
  const indices = accuracyTokenIndices(tokens);
  if (indices.length === 0) return false;

  for (const index of indices) {
    if (hasNumberNear(tokens, index)) return true;
    if (hasAccuracyPredicate(tokens, index)) return true;
    if (isAccuracyProcessOccurrence(tokens, index)) continue;
    if (hasAccuracySubject(tokens, index)) return true;
  }
  return false;
}

function hasUnsupportedClaim(normalized: string): boolean {
  if (EXACT_STATUS_CLAIMS.has(normalized.toLowerCase())) return true;

  for (const segment of splitSegments(normalized)) {
    if (hasNegation(segment, SEPARATIONS)) continue;
    if (hasDirectReviewClaim(segment)) return true;

    for (const clause of splitClauses(segment)) {
      if (hasNegation(clause, NEGATIONS)) {
        if (hasUnsupportedReviewClaim(clause)) return true;
        continue;
      }
      if (hasArrowClaim(clause)) return true;
      if (hasScientificTokenClaim(clause)) return true;
      if (hasGoPromotionClaim(clause)) return true;
      if (hasP07Claim(clause)) return true;
      if (hasAccuracyClaim(clause)) return true;
      if (hasUnsupportedReviewClaim(clause)) return true;
    }
  }

  return false;
}

export function renderVerbatim(value: string | null | undefined, context?: GuardContext): string {
  if (value === null || value === undefined || value.trim() === '') return renderUnknown();
  return renderScientificValidationGuard(value, context);
}

export function renderUnknown(): string {
  return 'unknown';
}

export function renderNo(): string {
  return 'no';
}

export function renderConditional(): string {
  return 'conditional';
}

export function renderScientificValidationGuard(value: string, context?: GuardContext): string {
  if (value.trim() === '') return renderUnknown();
  if (value.trimStart().startsWith('Qualification warning:')) return value;

  const trimmed = value.trim();
  if (APPROVED_CONSTANTS.has(trimmed)) return value;
  if (
    context?.kind === 'enum' &&
    context.field !== undefined &&
    FIELD_EXCEPTIONS[context.field]?.has(trimmed)
  ) {
    return value;
  }

  const normalized = normalizeForMatching(value);
  if (hasUnsupportedClaim(normalized)) {
    return `Qualification warning: unsupported scientific-validation label ${value}; ${NOT_SCIENTIFICALLY_VALIDATED}.`;
  }
  return value;
}

// Fixed/authored qualification copy only. Register values must stay on the
// register-value path above; this helper deliberately does not scan or mutate.
export function renderQualification(value: string): string {
  return value;
}
