import { Card } from './Card';
import { Qualification } from './Qualification';
import { StatusChip } from './StatusChip';
import { Table } from './Table';
import type { TableRow } from './Table';
import type { ProjectRegisterEntry } from '../lib/contracts';
import {
  NOT_SCIENTIFICALLY_VALIDATED,
  P06_HISTORICAL_CURRENT_QUALIFICATION,
  P07_DESCRIPTIVE_ONLY_BOUNDARY,
  P07_SENTRY_PHA_CAVEAT,
  renderQualification,
  renderScientificValidationGuard,
  renderVerbatim,
  type GuardContext,
} from '../lib/statusLabels';

const PROJECT_COLUMNS = [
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
] as const;

const PROJECT_ENUM_COLUMNS = new Set<string>([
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
]);

const STATUS_SEPARATION_COPY = renderQualification(
  'IMPLEMENTED, TESTED, DATA_AUDITED, REVIEWED, INTEGRATED, PR, MERGED, docs_status, baseline_status, api_status, validation_status, uncertainty_status, and merge_status are separate; none implies scientific validation.',
);
const P07_CONDITIONAL_GO_COPY = renderQualification(
  'CONDITIONAL GO only reproducible descriptive API prototype; NO-GO impact-prediction/impact-risk; Sentry/PHA outputs only JPL-source + no P07 impact-probability/warning/predictive/operational claim.',
);
const P07_RETAINED_OUTPUTS_COPY = renderQualification(
  'Sentry, PHA, Potentially Hazardous, Sentry impact risk data, IP, TS, PS, sigma, get_with_sentry, get_pha_approaches, SBDBSentry, CADRequest.pha outputs are retained only with qualification.',
);

function renderValue(
  value: string | number | boolean | null | undefined,
  field?: string,
): string {
  if (value === null || value === undefined || value === '') return renderVerbatim('unknown');
  if (typeof value === 'number' || typeof value === 'boolean') return renderScientificValidationGuard(String(value));
  const context: GuardContext | undefined =
    field !== undefined && PROJECT_ENUM_COLUMNS.has(field) ? { field, kind: 'enum' } : undefined;
  return renderVerbatim(value, context);
}

function sourceList(value: string): string[] {
  return value
    .split(';')
    .map((source) => source.trim())
    .filter(Boolean);
}

function isSafeRepoRelative(source: string): boolean {
  if (source === '' || source.trim() !== source || source === '.' || source === '..') return false;
  if (/^[A-Za-z]$/.test(source)) return false; // D-05: bare drive-letter tokens are unsafe
  if (source.startsWith('/') || source.startsWith('\\') || source.includes('\\') || source.includes('\0')) return false;
  if (source.includes('://') || source.includes(':') || source.includes('?') || source.includes('#')) return false;
  const parts = source.split('/');
  if (parts.some((part) => part === '' || part === '.' || part === '..')) return false;
  return !/^[a-zA-Z][a-zA-Z\d+.-]*:/.test(source);
}

function EvidenceReferences({ value }: { value: string }): JSX.Element {
  const sources = sourceList(value);
  if (sources.length === 0) return <span>unknown</span>;
  return (
    <ul className="card__list">
      {sources.map((source) => (
        <li key={source}>
          {isSafeRepoRelative(source) ? <a href={source}>{renderScientificValidationGuard(source)}</a> : renderScientificValidationGuard(source)}
        </li>
      ))}
    </ul>
  );
}

function statusSummary(project: ProjectRegisterEntry): string {
  return [
    `implementation=${renderValue(project.implementation_status, 'implementation_status')}`,
    `tested=${renderValue(project.test_status, 'test_status')}`,
    `dataset_audit=${renderValue(project.dataset_audit_status, 'dataset_audit_status')}`,
    `review=${renderValue(project.review_status, 'review_status')}`,
    `integration=${renderValue(project.dashboard_status, 'dashboard_status')}`,
    `PR=${renderValue(project.pr_status, 'pr_status')}`,
    `merge=${renderValue(project.merge_status, 'merge_status')}`,
    renderVerbatim(NOT_SCIENTIFICALLY_VALIDATED),
  ].join(' · ');
}

export function ProjectRegister({ projects }: { projects: ProjectRegisterEntry[] }): JSX.Element {
  const ordered = [...projects].sort((a, b) => a.project_id.localeCompare(b.project_id));
  const byId = new Map(ordered.map((project) => [project.project_id, project]));
  const p01 = byId.get('01');
  const p02 = byId.get('02');
  const p06 = byId.get('06');
  const p07 = byId.get('07');
  const otherSixteen = ordered.filter((project) =>
    ['01', '02', '06', '07'].includes(project.project_id) === false,
  );

  const rows: TableRow[] = ordered.map((project) => ({
    key: project.project_id,
    rowHeader: true,
    cells: PROJECT_COLUMNS.map((column) => {
      if (column === 'evidence_reference') return <EvidenceReferences value={project.evidence_reference} />;
      const value = project[column];
      return renderValue(value, column);
    }),
  }));

  return (
    <>
      <Card title="Canonical project register">
        <p className="page__lede">
          20 projects when complete; source <code>docs/PROJECT_REGISTER.csv</code>; verbatim canonical status + explicit
          qualification. <strong>{renderScientificValidationGuard(NOT_SCIENTIFICALLY_VALIDATED)}</strong>
        </p>
        <p className="page__lede">
          <StatusChip kind="unknown" label="conditional" /> <StatusChip kind="unknown" label="unknown" />{' '}
          <StatusChip kind="info" label="no" /> <StatusChip kind="warn" label="historical attribution, not current assignment" />
        </p>
        <Qualification title="Status separation">
          {STATUS_SEPARATION_COPY} Historical attribution is provenance; owner_execution_mode=owner-led; original wave is not current
          assignment. current-packet PR/merge fields are not historical code delivery.
        </Qualification>

        <Table
          caption="Canonical project register fields with rendered verbatim values + conditional qualifications"
          headers={[...PROJECT_COLUMNS]}
          rows={rows}
        />
      </Card>

      <Card title="P01 / P02 / P06 / P07 / other 16 conditional summary">
        {p01 ? (
          <Qualification title="P01 conditional scope" kind="info">
            {statusSummary(p01)}; conditional desk audit; offline tested only; live FIRMS not verified; full test suite
            not verified; no independent reference; no scientific validation. Current blocker:{' '}
            {renderVerbatim(p01.current_blocker)} Next: {renderVerbatim(p01.next_task)}
          </Qualification>
        ) : null}
        {p02 ? (
          <Qualification title="P02 conditional scope" kind="info">
            {statusSummary(p02)}; conditional desk audit; candidate pilot; no sample; no independent reference; no
            crop-yield/field-level/model accuracy; no scientific validation. Current blocker:{' '}
            {renderVerbatim(p02.current_blocker)}
          </Qualification>
        ) : null}
      </Card>

      {p06 ? (
        <Card title="P06 — historical NO-GO separated from current CONDITIONAL">
          <Qualification title="P06 historical Delhi NO-GO" kind="danger">
            Historical Delhi NO-GO (2026-11-28); Delhi winter 2023 pilot; source{' '}
            <code>submissions/air-quality-intelligence.md</code>; NO-GO because first-prototype surface PM2.5 cannot be
            supported; column NO2/AOD are not direct surface PM2.5. Historical NO-GO does not equal current CONDITIONAL.
          </Qualification>
          <Qualification title="P06 current CONDITIONAL (2026-12-07)" kind="warn">
            Current assessment CONDITIONAL; no pilot selected; pollutant/region/time/output unresolved; product version,
            sample, QA, matching, ground reference, access/license checks unresolved. Current CONDITIONAL does not erase
            historical Delhi NO-GO. {renderQualification(P06_HISTORICAL_CURRENT_QUALIFICATION)}
          </Qualification>
          <Qualification title="P06 verbatim register fields" kind="info">
            {renderVerbatim(p06.current_blocker)} Next: {renderVerbatim(p06.next_task)} Evidence:{' '}
            <EvidenceReferences value={p06.evidence_reference} />
          </Qualification>
        </Card>
      ) : null}

      {p07 ? (
        <Card title="P07 NEO — strictly descriptive-only">
          <Qualification title="P07 descriptive-only boundary">
            {renderQualification(P07_DESCRIPTIVE_ONLY_BOUNDARY)}
          </Qualification>
          <Qualification title="P07 status separation" kind="info">
            {P07_CONDITIONAL_GO_COPY} IMPLEMENTED + TESTED for offline/mocked API-client tests; DATA_AUDITED conditional;
            not scientifically validated; not predictive; not operational. SBDB/CAD fields + JPL-computed close approaches
            + uncertainty + provenance; no impact claim. {renderVerbatim(p07.current_blocker, { field: 'current_blocker', kind: 'free-text' })}
          </Qualification>
          <Qualification title="P07 retained Sentry / PHA outputs caveat" kind="warn">
            {P07_RETAINED_OUTPUTS_COPY}{' '}
            {renderQualification(P07_SENTRY_PHA_CAVEAT)} Do not render Potentially Hazardous or Sentry
            IP/TS/PS/PS-or-sigma as a P07 warning or impact probability; JPL source meaning requires separate source
            check; no JPL-source meaning invented.
          </Qualification>
        </Card>
      ) : null}

      <Card title="Other 16 documentation-only projects">
        <Qualification title={`${otherSixteen.length} documentation-only`} kind="info">
          Other projects are documentation-only; data audit pending; no sample; no prototype; no scientific validation;
          conditional not inferred; unknown not inferred; not verified not verified. Currently {otherSixteen.length}{' '}
          other projects shown; canonical target is 16 other projects + P01 + P02 + P06 + P07 = 20.
        </Qualification>
      </Card>
    </>
  );
}
