export type FreshnessState = 'current' | 'stale' | 'unknown';

export interface OverviewWarning {
  code: string;
  source: string;
  message: string;
}

export interface OverviewApiInfo {
  status: 'ok';
  version: string;
  environment: string;
  offline: boolean;
}

export interface OverviewRepositoryInfo {
  source: string;
  branch: string | null;
  head: string | null;
  head_short: string | null;
}

export interface OverviewFreshness {
  state: FreshnessState;
  current_head: string | null;
}

export interface OverviewMilestone {
  id: string;
  title: string;
  status: string;
  verdict: string | null;
  pushed: boolean | null;
  depends_on: string[];
}

export interface OverviewMilestoneCounts {
  total: number;
  by_status: Record<string, number>;
}

export interface OverviewMemoryInfo {
  source: string;
  schema_version: string | null;
  updated_at: string | null;
  snapshot_head: string | null;
  freshness: OverviewFreshness;
  milestones: OverviewMilestone[];
  counts: OverviewMilestoneCounts;
}

export interface OverviewGovernanceInfo {
  source: string;
  sequence: string[];
  parallel_execution_allowed: boolean;
  active_lease: boolean;
}

export type ProjectImplementationStatus = 'NOT_STARTED' | 'IMPLEMENTATION_IN_PROGRESS' | 'IMPLEMENTED';
export type ProjectDatasetAuditStatus = 'NOT_STARTED' | 'DATA_AUDIT_PENDING' | 'DATA_AUDITED' | 'BLOCKED';
export type ProjectBaselineStatus = 'NOT_STARTED' | 'IN_PROGRESS' | 'REPRODUCIBLE';
export type ProjectValidationStatus = 'NOT_STARTED' | 'IN_PROGRESS' | 'VALIDATED' | 'NOT_APPLICABLE';
export type ProjectUncertaintyStatus = 'NOT_STARTED' | 'IN_PROGRESS' | 'QUANTIFIED' | 'NOT_APPLICABLE';
export type ProjectTestStatus = 'NOT_STARTED' | 'PARTIAL' | 'TESTED' | 'BLOCKED';
export type ProjectApiStatus = 'NOT_STARTED' | 'PROTOTYPE' | 'VERIFIED';
export type ProjectDashboardStatus = 'NOT_STARTED' | 'INTEGRATED' | 'VERIFIED';
export type ProjectDocsStatus = 'MINIMAL' | 'PARTIAL' | 'COMPLETE' | 'STALE';
export type ProjectReviewStatus = 'NOT_STARTED' | 'IN_REVIEW' | 'REVIEWED';
export type ProjectPrStatus = 'NONE' | 'OPEN' | 'CHANGES_REQUESTED' | 'APPROVED' | 'MERGED' | 'CLOSED';
export type ProjectMergeStatus = 'NOT_MERGED' | 'MERGED_TO_MAIN';

export interface ProjectRegisterEntry {
  project_id: string;
  project_name: string;
  scientific_domain: string;
  objective: string;
  scope: string;
  historical_attribution: string;
  wave: number;
  owner_execution_mode: 'owner-led';
  implementation_status: ProjectImplementationStatus;
  dataset_audit_status: ProjectDatasetAuditStatus;
  baseline_status: ProjectBaselineStatus;
  validation_status: ProjectValidationStatus;
  uncertainty_status: ProjectUncertaintyStatus;
  test_status: ProjectTestStatus;
  api_status: ProjectApiStatus;
  dashboard_status: ProjectDashboardStatus;
  docs_status: ProjectDocsStatus;
  review_status: ProjectReviewStatus;
  pr_status: ProjectPrStatus;
  merge_status: ProjectMergeStatus;
  current_blocker: string;
  next_task: string;
  evidence_reference: string;
  last_verified: string;
  evidence_sources: string[];
  qualifications: string[];
  scientific_validation: false;
}

export interface ProjectRegisterInfo {
  source: string;
  total: number;
  projects: ProjectRegisterEntry[];
}

export type DatasetStatus = 'candidate' | 'conditional' | 'go' | 'no_go' | 'blocked' | 'retired';
export type DatasetAccessStatus = 'open' | 'registration' | 'restricted' | 'unknown';
export type DatasetVerification = 'yes' | 'no' | 'unknown';

export interface DatasetRegisterEntry {
  dataset_id: string;
  project_id: string;
  historical_attribution: string;
  provider: string;
  dataset_product: string;
  version_collection: string;
  official_url: string;
  access_method: string;
  access_status: DatasetAccessStatus;
  spatial_resolution: string;
  temporal_resolution: string;
  coverage: string;
  variables_units: string;
  format: string;
  ground_truth_source: string;
  ground_truth_available: DatasetVerification;
  usage_terms_citation: string;
  license: string;
  access_verified: DatasetVerification;
  sample_verified: DatasetVerification;
  license_verified: DatasetVerification;
  date_accessed: string;
  last_verified: string;
  provenance_reference: string;
  notes: string;
  status: DatasetStatus;
  provenance_sources: string[];
  qualifications: string[];
  unknown_fields: string[];
}

export interface OverviewDatasetInfo {
  source: string;
  total: number;
  by_status: Record<string, number>;
  records?: DatasetRegisterEntry[];
}

export interface OverviewEngineInfo {
  state: string;
  queries_enabled: boolean;
}

export interface OverviewResponse {
  generated_at: string;
  api: OverviewApiInfo;
  repository: OverviewRepositoryInfo | null;
  memory: OverviewMemoryInfo | null;
  governance: OverviewGovernanceInfo | null;
  projects?: ProjectRegisterInfo | null;
  datasets: OverviewDatasetInfo | null;
  engine: OverviewEngineInfo;
  warnings: OverviewWarning[];
}

export type OverviewParseResult =
  | { ok: true; value: OverviewResponse }
  | { ok: false; error: string };

const GIT_WARNING_SOURCE = 'git';
const TASK_GRAPH_WARNING_SOURCE = 'PROJECT_MEMORY/TASK_GRAPH.json';
const AGENT_STATE_WARNING_SOURCE = 'PROJECT_MEMORY/AGENT_STATE.json';
const DATASET_REGISTRY_WARNING_SOURCE = 'data_registry/DATASET_REGISTER.csv';
const PROJECT_REGISTER_WARNING_SOURCE = 'docs/PROJECT_REGISTER.csv';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((entry) => typeof entry === 'string');
}

function isOneOf<T extends string>(value: unknown, allowed: readonly T[]): value is T {
  return typeof value === 'string' && (allowed as readonly string[]).includes(value);
}

function isNonBlankString(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

function isCountRecord(value: unknown): value is Record<string, number> {
  return (
    isRecord(value) &&
    Object.values(value).every(
      (count) => typeof count === 'number' && Number.isInteger(count) && count >= 0,
    )
  );
}

function isNonNegativeInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0;
}

function sumCounts(counts: Record<string, number>): number {
  return Object.values(counts).reduce((total, count) => total + count, 0);
}

function fail(error: string): OverviewParseResult {
  return { ok: false, error };
}

function isFreshness(value: unknown): value is OverviewFreshness {
  if (!isRecord(value)) return false;
  return (
    (value.state === 'current' || value.state === 'stale' || value.state === 'unknown') &&
    isNullableString(value.current_head)
  );
}

function isMilestone(value: unknown): value is OverviewMilestone {
  if (!isRecord(value)) return false;
  return (
    typeof value.id === 'string' &&
    typeof value.title === 'string' &&
    typeof value.status === 'string' &&
    isNullableString(value.verdict) &&
    (value.pushed === null || typeof value.pushed === 'boolean') &&
    isStringArray(value.depends_on)
  );
}

const PROJECT_IMPLEMENTATION_STATUSES = ['NOT_STARTED', 'IMPLEMENTATION_IN_PROGRESS', 'IMPLEMENTED'] as const;
const PROJECT_DATASET_AUDIT_STATUSES = ['NOT_STARTED', 'DATA_AUDIT_PENDING', 'DATA_AUDITED', 'BLOCKED'] as const;
const PROJECT_BASELINE_STATUSES = ['NOT_STARTED', 'IN_PROGRESS', 'REPRODUCIBLE'] as const;
const PROJECT_VALIDATION_STATUSES = ['NOT_STARTED', 'IN_PROGRESS', 'NOT_APPLICABLE'] as const;
const PROJECT_UNCERTAINTY_STATUSES = ['NOT_STARTED', 'IN_PROGRESS', 'NOT_APPLICABLE'] as const;
const PROJECT_TEST_STATUSES = ['NOT_STARTED', 'PARTIAL', 'TESTED', 'BLOCKED'] as const;
const PROJECT_API_STATUSES = ['NOT_STARTED', 'PROTOTYPE', 'VERIFIED'] as const;
const PROJECT_DASHBOARD_STATUSES = ['NOT_STARTED', 'INTEGRATED', 'VERIFIED'] as const;
const PROJECT_DOCS_STATUSES = ['MINIMAL', 'PARTIAL', 'COMPLETE', 'STALE'] as const;
const PROJECT_REVIEW_STATUSES = ['NOT_STARTED', 'IN_REVIEW', 'REVIEWED'] as const;
const PROJECT_PR_STATUSES = ['NONE', 'OPEN', 'CHANGES_REQUESTED', 'APPROVED', 'MERGED', 'CLOSED'] as const;
const PROJECT_MERGE_STATUSES = ['NOT_MERGED', 'MERGED_TO_MAIN'] as const;
const DATASET_STATUSES = ['candidate', 'conditional', 'no_go', 'blocked', 'retired'] as const;
const DATASET_ACCESS_STATUSES = ['open', 'registration', 'restricted', 'unknown'] as const;
const DATASET_VERIFICATIONS = ['yes', 'no', 'unknown'] as const;

function isProjectRegisterEntry(value: unknown): value is ProjectRegisterEntry {
  if (!isRecord(value)) return false;
  return (
    isNonBlankString(value.project_id) &&
    isNonBlankString(value.project_name) &&
    isNonBlankString(value.scientific_domain) &&
    isNonBlankString(value.objective) &&
    isNonBlankString(value.scope) &&
    isNonBlankString(value.historical_attribution) &&
    typeof value.wave === 'number' &&
    Number.isInteger(value.wave) &&
    value.wave >= 1 &&
    value.wave <= 5 &&
    value.owner_execution_mode === 'owner-led' &&
    isOneOf(value.implementation_status, PROJECT_IMPLEMENTATION_STATUSES) &&
    isOneOf(value.dataset_audit_status, PROJECT_DATASET_AUDIT_STATUSES) &&
    isOneOf(value.baseline_status, PROJECT_BASELINE_STATUSES) &&
    isOneOf(value.validation_status, PROJECT_VALIDATION_STATUSES) &&
    isOneOf(value.uncertainty_status, PROJECT_UNCERTAINTY_STATUSES) &&
    isOneOf(value.test_status, PROJECT_TEST_STATUSES) &&
    isOneOf(value.api_status, PROJECT_API_STATUSES) &&
    isOneOf(value.dashboard_status, PROJECT_DASHBOARD_STATUSES) &&
    isOneOf(value.docs_status, PROJECT_DOCS_STATUSES) &&
    isOneOf(value.review_status, PROJECT_REVIEW_STATUSES) &&
    isOneOf(value.pr_status, PROJECT_PR_STATUSES) &&
    isOneOf(value.merge_status, PROJECT_MERGE_STATUSES) &&
    isNonBlankString(value.current_blocker) &&
    isNonBlankString(value.next_task) &&
    isNonBlankString(value.evidence_reference) &&
    isNonBlankString(value.last_verified) &&
    isStringArray(value.evidence_sources) &&
    isStringArray(value.qualifications) &&
    value.scientific_validation === false
  );
}

function isDatasetRegisterEntry(value: unknown): value is DatasetRegisterEntry {
  if (!isRecord(value)) return false;
  return (
    isNonBlankString(value.dataset_id) &&
    isNonBlankString(value.project_id) &&
    isNonBlankString(value.historical_attribution) &&
    isNonBlankString(value.provider) &&
    isNonBlankString(value.dataset_product) &&
    isNonBlankString(value.version_collection) &&
    isNonBlankString(value.official_url) &&
    isNonBlankString(value.access_method) &&
    isOneOf(value.access_status, DATASET_ACCESS_STATUSES) &&
    isNonBlankString(value.spatial_resolution) &&
    isNonBlankString(value.temporal_resolution) &&
    isNonBlankString(value.coverage) &&
    isNonBlankString(value.variables_units) &&
    isNonBlankString(value.format) &&
    isNonBlankString(value.ground_truth_source) &&
    isOneOf(value.ground_truth_available, DATASET_VERIFICATIONS) &&
    isNonBlankString(value.usage_terms_citation) &&
    isNonBlankString(value.license) &&
    isOneOf(value.access_verified, DATASET_VERIFICATIONS) &&
    isOneOf(value.sample_verified, DATASET_VERIFICATIONS) &&
    isOneOf(value.license_verified, DATASET_VERIFICATIONS) &&
    isNonBlankString(value.date_accessed) &&
    isNonBlankString(value.last_verified) &&
    isNonBlankString(value.provenance_reference) &&
    isNonBlankString(value.notes) &&
    isOneOf(value.status, DATASET_STATUSES) &&
    isStringArray(value.provenance_sources) &&
    isStringArray(value.qualifications) &&
    isStringArray(value.unknown_fields)
  );
}

function isWarning(value: unknown): value is OverviewWarning {
  if (!isRecord(value)) return false;
  return (
    typeof value.code === 'string' &&
    typeof value.source === 'string' &&
    typeof value.message === 'string'
  );
}

function isWarningArray(value: unknown): value is OverviewWarning[] {
  return Array.isArray(value) && value.every(isWarning);
}

function hasWarningFor(warnings: OverviewWarning[], source: string): boolean {
  return warnings.some((warning) => warning.source === source);
}

/**
 * Validate the untrusted JSON boundary. Extra fields are ignored so a future
 * additive backend field does not break the page.
 */
export function parseOverviewResponse(input: unknown): OverviewParseResult {
  if (!isRecord(input)) return fail('response must be an object');
  if (typeof input.generated_at !== 'string') {
    return fail('generated_at must be a string');
  }
  if (!isWarningArray(input.warnings)) {
    return fail('warnings must be an array of warning objects');
  }
  const warnings = input.warnings;

  const api = input.api;
  if (!isRecord(api)) return fail('api must be an object');
  if (api.status !== 'ok') return fail('api.status must be "ok"');
  if (typeof api.version !== 'string') return fail('api.version must be a string');
  if (typeof api.environment !== 'string') {
    return fail('api.environment must be a string');
  }
  if (typeof api.offline !== 'boolean') return fail('api.offline must be a boolean');

  const repository = input.repository;
  if (repository !== null && !isRecord(repository)) {
    return fail('repository must be an object or null');
  }
  if (isRecord(repository)) {
    if (typeof repository.source !== 'string') {
      return fail('repository.source must be a string');
    }
    if (!isNullableString(repository.branch)) {
      return fail('repository.branch must be a string or null');
    }
    if (!isNullableString(repository.head)) {
      return fail('repository.head must be a string or null');
    }
    if (!isNullableString(repository.head_short)) {
      return fail('repository.head_short must be a string or null');
    }
  }

  const memory = input.memory;
  if (memory !== null && !isRecord(memory)) {
    return fail('memory must be an object or null');
  }
  if (isRecord(memory)) {
    if (typeof memory.source !== 'string') return fail('memory.source must be a string');
    if (!isNullableString(memory.schema_version)) {
      return fail('memory.schema_version must be a string or null');
    }
    if (!isNullableString(memory.updated_at)) {
      return fail('memory.updated_at must be a string or null');
    }
    if (!isNullableString(memory.snapshot_head)) {
      return fail('memory.snapshot_head must be a string or null');
    }
    if (!isFreshness(memory.freshness)) return fail('memory.freshness is invalid');
    if (!Array.isArray(memory.milestones) || !memory.milestones.every(isMilestone)) {
      return fail('memory.milestones must be an array of milestone objects');
    }
    const counts = memory.counts;
    if (!isRecord(counts)) return fail('memory.counts must be an object');
    const total = counts.total;
    if (!isNonNegativeInteger(total)) {
      return fail('memory.counts.total must be a non-negative integer');
    }
    if (!isCountRecord(counts.by_status)) {
      return fail('memory.counts.by_status must map statuses to counts');
    }
    if (total !== memory.milestones.length) {
      return fail('memory.counts.total does not match memory.milestones');
    }
    if (sumCounts(counts.by_status) !== total) {
      return fail('memory.counts.by_status does not sum to memory.counts.total');
    }
  }

  const governance = input.governance;
  if (governance !== null && !isRecord(governance)) {
    return fail('governance must be an object or null');
  }
  if (isRecord(governance)) {
    if (typeof governance.source !== 'string') {
      return fail('governance.source must be a string');
    }
    if (!isStringArray(governance.sequence)) {
      return fail('governance.sequence must be an array of strings');
    }
    if (typeof governance.parallel_execution_allowed !== 'boolean') {
      return fail('governance.parallel_execution_allowed must be a boolean');
    }
    if (typeof governance.active_lease !== 'boolean') {
      return fail('governance.active_lease must be a boolean');
    }
  }

  const projects = input.projects;
  if (projects !== undefined && projects !== null && !isRecord(projects)) {
    return fail('projects must be an object or null');
  }
  if (projects === null && !hasWarningFor(warnings, PROJECT_REGISTER_WARNING_SOURCE)) {
    return fail('projects is null but no corresponding warning was reported');
  }
  if (isRecord(projects)) {
    if (typeof projects.source !== 'string') return fail('projects.source must be a string');
    const total = projects.total;
    if (!isNonNegativeInteger(total)) return fail('projects.total must be a non-negative integer');
    if (!Array.isArray(projects.projects) || !projects.projects.every(isProjectRegisterEntry)) {
      return fail('projects.projects must be an array of project register entries');
    }
    if (projects.total !== projects.projects.length) {
      return fail('projects.total does not match projects.projects');
    }
  }

  const datasets = input.datasets;
  if (datasets !== null && !isRecord(datasets)) {
    return fail('datasets must be an object or null');
  }
  if (isRecord(datasets)) {
    if (typeof datasets.source !== 'string') {
      return fail('datasets.source must be a string');
    }
    const total = datasets.total;
    if (!isNonNegativeInteger(total)) {
      return fail('datasets.total must be a non-negative integer');
    }
    if (!isCountRecord(datasets.by_status)) {
      return fail('datasets.by_status must map statuses to counts');
    }
    if (sumCounts(datasets.by_status) > total) {
      return fail('datasets.by_status cannot exceed datasets.total');
    }
    if (datasets.records !== undefined) {
      if (!Array.isArray(datasets.records) || !datasets.records.every(isDatasetRegisterEntry)) {
        return fail('datasets.records must be an array of dataset register entries');
      }
      if (datasets.records.length > total) return fail('datasets.records cannot exceed datasets.total');
    }
  }

  if (repository === null && !hasWarningFor(warnings, GIT_WARNING_SOURCE)) {
    return fail('repository is null but no corresponding warning was reported');
  }
  if (memory === null && !hasWarningFor(warnings, TASK_GRAPH_WARNING_SOURCE)) {
    return fail('memory is null but no corresponding warning was reported');
  }
  if (governance === null && !hasWarningFor(warnings, AGENT_STATE_WARNING_SOURCE)) {
    return fail('governance is null but no corresponding warning was reported');
  }
  if (datasets === null && !hasWarningFor(warnings, DATASET_REGISTRY_WARNING_SOURCE)) {
    return fail('datasets is null but no corresponding warning was reported');
  }

  const engine = input.engine;
  if (!isRecord(engine)) return fail('engine must be an object');
  if (typeof engine.state !== 'string') return fail('engine.state must be a string');
  if (typeof engine.queries_enabled !== 'boolean') {
    return fail('engine.queries_enabled must be a boolean');
  }

  // Every field above is validated; the cast keeps the view layer typed.
  return { ok: true, value: input as unknown as OverviewResponse };
}
