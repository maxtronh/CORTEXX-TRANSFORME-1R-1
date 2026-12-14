import { Card } from './Card';
import { Qualification } from './Qualification';
import { StatusChip } from './StatusChip';
import { Table } from './Table';
import type { TableRow } from './Table';
import type { DatasetRegisterEntry } from '../lib/contracts';
import {
  NOT_SCIENTIFICALLY_VALIDATED,
  P07_SENTRY_PHA_CAVEAT,
  renderConditional,
  renderNo,
  renderQualification,
  renderScientificValidationGuard,
  renderUnknown,
  renderVerbatim,
  type GuardContext,
} from '../lib/statusLabels';

const DATASET_COLUMNS = [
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
] as const;

const DATASET_ENUM_COLUMNS = new Set<string>([
  'access_status',
  'ground_truth_available',
  'access_verified',
  'sample_verified',
  'license_verified',
  'status',
]);

const DATASET_CONDITIONAL_COPY = renderQualification(
  "P07 access/sample verified doesn't imply license, ground truth, impact, predictive, operational, scientific, warning, or hazard claims.",
);
const DATASET_RETAINED_OUTPUTS_COPY = renderQualification(
  'Any retained Sentry, PHA, Potentially Hazardous, Sentry impact risk data, IP, TS, PS, sigma, get_with_sentry, get_pha_approaches, SBDBSentry, CADRequest.pha outputs are JPL-source data only; no P07 impact-probability, warning, predictive, or operational claim.',
);

function renderValue(
  value: string | number | boolean | null | undefined,
  field?: string,
): string {
  if (value === null || value === undefined || value === '') return renderUnknown();
  if (typeof value === 'number' || typeof value === 'boolean') return renderScientificValidationGuard(String(value));
  const context: GuardContext | undefined =
    field !== undefined && DATASET_ENUM_COLUMNS.has(field) ? { field, kind: 'enum' } : undefined;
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

function isSafeExternalHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === 'http:' || url.protocol === 'https:';
  } catch {
    return false;
  }
}

function SourceReference({ value }: { value: string }): JSX.Element {
  if (value === '' || value === 'unknown') return <span>unknown</span>;
  if (isSafeExternalHttpUrl(value)) return <a href={value}>{renderScientificValidationGuard(value)}</a>;
  if (!isSafeRepoRelative(value)) return <span>{renderScientificValidationGuard(value)}</span>;
  return <a href={value}>{renderScientificValidationGuard(value)}</a>;
}

function ProvenanceReferences({ value }: { value: string }): JSX.Element {
  const sources = sourceList(value);
  if (sources.length === 0) return <span>unknown</span>;
  return (
    <ul className="card__list">
      {sources.map((source) => (
        <li key={source}>
          <SourceReference value={source} />
        </li>
      ))}
    </ul>
  );
}

export function DatasetRegister({ datasets }: { datasets: DatasetRegisterEntry[] }): JSX.Element {
  const ordered = [...datasets].sort((a, b) => a.dataset_id.localeCompare(b.dataset_id));
  const rows: TableRow[] = ordered.map((dataset) => ({
    key: dataset.dataset_id,
    rowHeader: true,
    cells: DATASET_COLUMNS.map((column) => {
      if (column === 'official_url') return <SourceReference value={dataset.official_url} />;
      if (column === 'provenance_reference') return <ProvenanceReferences value={dataset.provenance_reference} />;
      return renderValue(dataset[column], column);
    }),
  }));

  const conditional = ordered.filter((dataset) => dataset.status === renderConditional()).length;
  const unknownFields = ordered.flatMap((dataset) => dataset.unknown_fields.map((field) => `${dataset.dataset_id}:${field}`));
  const p07SentryPha = ordered.filter((dataset) => dataset.project_id === '07');

  return (
    <Card title="Canonical dataset register">
      <p className="page__lede">
        Source <code>data_registry/DATASET_REGISTER.csv</code>; 8 dataset rows when complete; `status` remains last in
        the CSV + name unchanged. <strong>{renderScientificValidationGuard(NOT_SCIENTIFICALLY_VALIDATED)}</strong>
      </p>
      <p className="page__lede">
        <StatusChip kind="info" label={renderConditional()} /> <StatusChip kind="unknown" label={renderUnknown()} />{' '}
        <StatusChip kind="info" label={renderNo()} /> <StatusChip kind="warn" label="not verified" />
      </p>
      <Qualification title="Conditional / unknown / no are distinct">
        conditional on named gaps is not go; conditional is not scientifically validated. unknown = not recorded / not
        verified / cannot assess; no = no / not acquired / not verified as required by field; not selected, VERIFY,
        product-specific, not inferred, unverified, not started remain explicit. no does not prove absence; unknown does
        not mean no. Access verified and sample verified are separate from license verified, ground truth, output
        accuracy, and scientific validation. license=unknown; ground_truth_available=unknown; license_verified=no or
        unknown. last_verified and date_accessed are not scientific validation; date_accessed=unknown isn't today.
        provenance + evidence + source + official_url + usage_terms_citation + version + format + resolution + coverage +
        QA + units + matching + license checks are only shown when recorded. no invented values.
      </Qualification>
      <Qualification title="Currently conditional / verification boundaries" kind="info">
        {conditional} shown conditional in this rendering. P07 access_verified/sample_verified may be yes; no
        license_verified=yes; {DATASET_CONDITIONAL_COPY} {renderQualification(P07_SENTRY_PHA_CAVEAT)}
      </Qualification>
      {unknownFields.length > 0 ? (
        <Qualification title="Explicit unknown / verification-needed fields" kind="warn">
          {unknownFields.slice(0, 24).join(' · ')}
          {unknownFields.length > 24 ? ` · +${unknownFields.length - 24} more` : ''}. These are not inferred.
        </Qualification>
      ) : null}
      {p07SentryPha.length > 0 ? (
        <Qualification title="P07 Sentry / PHA scope" kind="warn">
          {DATASET_RETAINED_OUTPUTS_COPY} No impact-probability inference; no warning.
        </Qualification>
      ) : null}

      <Table
        caption="Canonical dataset register fields; verbatim value + explicit conditional / unknown / no qualification"
        headers={[...DATASET_COLUMNS]}
        rows={rows}
      />
    </Card>
  );
}
