import type { DatasetRegisterEntry, OverviewResponse, ProjectRegisterEntry } from '../src/lib/contracts';

export function makeProject(overrides: Partial<ProjectRegisterEntry> = {}): ProjectRegisterEntry {
  return {
    project_id: '07',
    project_name: 'NEO Analytics',
    scientific_domain: 'astronomy',
    objective: 'Provide reproducible SBDB/CAD API client output.',
    scope: 'Small-body data and close-approach research analytics',
    historical_attribution: 'Manthan',
    wave: 1,
    owner_execution_mode: 'owner-led',
    implementation_status: 'IMPLEMENTED',
    dataset_audit_status: 'DATA_AUDITED',
    baseline_status: 'IN_PROGRESS',
    validation_status: 'NOT_STARTED',
    uncertainty_status: 'NOT_STARTED',
    test_status: 'TESTED',
    api_status: 'NOT_STARTED',
    dashboard_status: 'NOT_STARTED',
    docs_status: 'MINIMAL',
    review_status: 'NOT_STARTED',
    pr_status: 'NONE',
    merge_status: 'NOT_MERGED',
    current_blocker: 'Predictive and operational validation is undefined, so the project remains descriptive-only.',
    next_task: 'Document the descriptive-only boundary and define the independent reference needed for validation.',
    evidence_reference: 'submissions/manthan-neo/DATA_AUDIT.md; projects/07-neo/README.md',
    last_verified: '2026-12-09',
    evidence_sources: ['submissions/manthan-neo/DATA_AUDIT.md', 'projects/07-neo/README.md'],
    qualifications: ['Not scientifically validated', 'P07 descriptive-only'],
    scientific_validation: false,
    ...overrides,
  };
}

export function makeDataset(overrides: Partial<DatasetRegisterEntry> = {}): DatasetRegisterEntry {
  return {
    dataset_id: 'P07-SBDB-01',
    project_id: '07',
    historical_attribution: 'Manthan',
    provider: 'JPL SSD/CNEOS',
    dataset_product: 'Small-Body Database API',
    version_collection: 'API 1.3 observed',
    official_url: 'https://ssd-api.jpl.nasa.gov/doc/sbdb.html',
    access_method: 'Public HTTPS GET; sstr=433 with phys-par and full-prec',
    access_status: 'open',
    spatial_resolution: 'Per-object orbit and physical parameters; not gridded',
    temporal_resolution: 'Object-specific orbit solution and observation arc',
    coverage: 'Known cataloged small bodies; sample object 433 Eros',
    variables_units: 'Orbital elements with element sigmas; diameter in km with reported sigma',
    format: 'JSON',
    ground_truth_source: 'No supervised target defined',
    ground_truth_available: 'unknown',
    usage_terms_citation: 'Cite JPL SBDB API documentation and record retrieval date and query',
    license: 'unknown',
    access_verified: 'yes',
    sample_verified: 'yes',
    license_verified: 'unknown',
    date_accessed: '2026-11-30',
    last_verified: '2026-12-09',
    provenance_reference: 'submissions/manthan-neo/DATA_AUDIT.md',
    notes: 'Sample returned SPK 20000433; no impact-probability claim',
    status: 'conditional',
    provenance_sources: ['submissions/manthan-neo/DATA_AUDIT.md'],
    qualifications: ['Not scientifically validated', 'conditional', 'unknown/no'],
    unknown_fields: ['license', 'license_verified', 'ground_truth_available'],
    ...overrides,
  };
}

export const sampleP06Project = makeProject({
  project_id: '06',
  project_name: 'Air Quality Intelligence',
  scientific_domain: 'health',
  historical_attribution: 'Manoj',
  implementation_status: 'NOT_STARTED',
  test_status: 'NOT_STARTED',
  current_blocker:
    'The 2026-11-28 top-level submission recorded NO-GO for the Delhi winter 2023 pilot, while the 2026-12-07 owner audit is CONDITIONAL with no pilot selected.',
  evidence_reference:
    'submissions/air-quality-intelligence.md; submissions/manoj-air-quality/DATA_AUDIT.md; projects/06-air-quality/README.md',
  evidence_sources: [
    'submissions/air-quality-intelligence.md',
    'submissions/manoj-air-quality/DATA_AUDIT.md',
    'projects/06-air-quality/README.md',
  ],
});

export const sampleP07Project = makeProject();
export const sampleP07Dataset = makeDataset();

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
  projects: {
    source: 'docs/PROJECT_REGISTER.csv',
    total: 1,
    projects: [sampleP07Project],
  },
  datasets: {
    source: 'data_registry/DATASET_REGISTER.csv',
    total: 8,
    by_status: { conditional: 8 },
    records: [sampleP07Dataset],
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
