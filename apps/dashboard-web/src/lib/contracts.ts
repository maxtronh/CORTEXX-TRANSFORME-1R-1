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

export interface OverviewDatasetInfo {
  source: string;
  total: number;
  by_status: Record<string, number>;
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((entry) => typeof entry === 'string');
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
