import type { ReactNode } from 'react';

import { Card } from '../components/Card';
import { DatasetRegister } from '../components/DatasetRegister';
import { EmptyState } from '../components/EmptyState';
import { ErrorState } from '../components/ErrorState';
import { LoadingState } from '../components/LoadingState';
import { Notification } from '../components/Notification';
import { ProjectRegister } from '../components/ProjectRegister';
import { Qualification } from '../components/Qualification';
import { Skeleton } from '../components/Skeleton';
import { StatusChip } from '../components/StatusChip';
import { Table } from '../components/Table';
import type { OverviewState } from '../hooks/useOverview';
import type { ApiError } from '../lib/api';
import type { OverviewFreshness, OverviewResponse } from '../lib/contracts';

function OverviewHeader({ lede }: { lede: ReactNode }): JSX.Element {
  return (
    <header className="page__header">
      <p className="page__kicker">Sprint 2A · Read-only API integration</p>
      <h2 id="overview-title">CORTEXX Scientific Dashboard</h2>
      <p className="page__lede">{lede}</p>
    </header>
  );
}

function FreshnessChip({ state }: { state: OverviewFreshness['state'] }): JSX.Element {
  if (state === 'current') return <StatusChip kind="ok" label="Current" />;
  if (state === 'stale') return <StatusChip kind="warn" label="Stale snapshot" />;
  return <StatusChip kind="unknown" label="Freshness unknown" />;
}

function shortSha(value: string | null): string {
  return value ? value.slice(0, 7) : 'UNKNOWN';
}

function pushedLabel(value: boolean | null): string {
  if (value === null) return 'Unknown';
  return value ? 'Yes' : 'No';
}

function formatCounts(counts: Record<string, number>): string {
  const entries = Object.entries(counts);
  if (entries.length === 0) return 'No statuses recorded';
  return entries.map(([status, count]) => `${count} ${status}`).join(' · ');
}

function errorTitle(error: ApiError): string {
  switch (error.kind) {
    case 'timeout':
    case 'network':
      return 'Dashboard API unavailable';
    case 'http':
      return `Dashboard API error (HTTP ${error.status ?? 'unknown'})`;
    case 'contract':
      return 'Dashboard API contract error';
    case 'aborted':
      return 'Dashboard API request cancelled';
    default:
      return 'Dashboard API request failed';
  }
}

function errorMessage(error: ApiError): string {
  switch (error.kind) {
    case 'timeout':
      return 'The Dashboard API did not respond within 5 seconds.';
    case 'network':
      return 'The Dashboard API could not be reached. Confirm it is running and that VITE_API_BASE_URL is correct.';
    case 'http':
      return `The Dashboard API returned HTTP ${error.status ?? 'error'}.`;
    case 'contract':
      return 'The Dashboard API response did not match the expected read-only contract.';
    case 'aborted':
      return 'The Dashboard API request was cancelled.';
    default:
      return 'The Dashboard API request failed.';
  }
}

function LoadingView(): JSX.Element {
  return (
    <section aria-labelledby="overview-title" className="page">
      <OverviewHeader lede="Requesting the read-only Overview from the local Dashboard API." />
      <div aria-busy="true">
        <LoadingState label="Loading dashboard status…" />
        <div className="grid">
          <Card title="Dashboard API">
            <Skeleton lines={3} />
          </Card>
          <Card title="Memory snapshot">
            <Skeleton lines={5} />
          </Card>
          <Card title="Dataset registry">
            <Skeleton lines={3} />
          </Card>
        </div>
      </div>
    </section>
  );
}

function ErrorView({
  error,
  onRetry,
}: {
  error: ApiError;
  onRetry: () => void;
}): JSX.Element {
  return (
    <section aria-labelledby="overview-title" className="page">
      <OverviewHeader lede="The Overview could not be loaded from the local Dashboard API." />
      <ErrorState title={errorTitle(error)} message={errorMessage(error)} />
      <p>
        <button type="button" className="button" onClick={onRetry}>
          Retry
        </button>
      </p>
    </section>
  );
}

function SuccessView({
  data,
  onRetry,
}: {
  data: OverviewResponse;
  onRetry: () => void;
}): JSX.Element {
  const { api, repository, memory, governance, projects, datasets, engine, warnings } = data;

  return (
    <section aria-labelledby="overview-title" className="page">
      <OverviewHeader
        lede={
          <>
            Every value below was read from the local Dashboard API at{' '}
            <code>{data.generated_at}</code>. The scientific engine is not connected in
            Sprint 2A; no scientific results are shown.
          </>
        }
      />

      <div className="grid">
        <Card title="Dashboard API">
          <p>
            <StatusChip kind="ok" label="API connected" live />{' '}
            {api.offline ? (
              <StatusChip kind="info" label="Offline mode" />
            ) : (
              <StatusChip kind="warn" label="Offline mode disabled" />
            )}
            {warnings.length > 0 ? (
              <>
                {' '}
                <StatusChip
                  kind="warn"
                  label={`Degraded · ${warnings.length} source warning${
                    warnings.length === 1 ? '' : 's'
                  }`}
                />
              </>
            ) : null}
          </p>
          <ul className="card__list">
            <li>
              API version: <code>{api.version}</code>
            </li>
            <li>
              Environment: <code>{api.environment}</code>
            </li>
            <li>
              Checked at: <code>{data.generated_at}</code>
            </li>
          </ul>
          <p className="page__lede">
            Connectivity is to the Dashboard API only, not to the scientific engine.
          </p>
          <p>
            <button type="button" className="button" onClick={onRetry}>
              Refresh
            </button>
          </p>
        </Card>

        <Card title="Repository">
          {repository ? (
            <ul className="card__list">
              <li>
                Branch: <code>{repository.branch ?? 'detached HEAD'}</code>
              </li>
              <li>
                HEAD: <code>{repository.head_short ?? shortSha(repository.head)}</code>
              </li>
              <li>
                Full HEAD: <code>{repository.head ?? 'UNKNOWN'}</code>
              </li>
              <li>
                Source: <code>{repository.source}</code>
              </li>
            </ul>
          ) : (
            <>
              <p>
                <StatusChip kind="unknown" label="Git state unavailable" />
              </p>
              <p className="page__lede">
                Freshness cannot be compared without a repository HEAD.
              </p>
            </>
          )}
        </Card>

        <Card title="Memory snapshot">
          {memory ? (
            <>
              <p>
                <FreshnessChip state={memory.freshness.state} />
              </p>
              <ul className="card__list">
                <li>
                  Source: <code>{memory.source}</code>
                </li>
                <li>
                  Snapshot updated: <code>{memory.updated_at ?? 'UNKNOWN'}</code>
                </li>
                <li>
                  Snapshot HEAD: <code>{shortSha(memory.snapshot_head)}</code>
                </li>
                <li>
                  Current HEAD: <code>{shortSha(memory.freshness.current_head)}</code>
                </li>
                <li>Milestones recorded: {memory.counts.total}</li>
              </ul>
            </>
          ) : (
            <>
              <p>
                <StatusChip kind="unknown" label="Snapshot unavailable" />
              </p>
              <p className="page__lede">
                No milestone counts are shown because the source could not be read.
              </p>
            </>
          )}
        </Card>

        <Card title="Execution governance">
          {governance ? (
            <ul className="card__list">
              <li>
                Sequence: <code>{governance.sequence.join(' → ')}</code>
              </li>
              <li>
                Parallel execution:{' '}
                <code>{governance.parallel_execution_allowed ? 'allowed' : 'disabled'}</code>
              </li>
              <li>
                Active lease: <code>{governance.active_lease ? 'present' : 'none'}</code>
              </li>
            </ul>
          ) : (
            <p>
              <StatusChip kind="unknown" label="Governance unavailable" />
            </p>
          )}
          <p className="page__lede">
            Policy state only; no agent is implied to be online.
          </p>
        </Card>

        {projects ? (
          <ProjectRegister projects={projects.projects} />
        ) : (
          <Card title="Canonical project register">
            <Qualification title="Project register unavailable" kind="danger">
              Source <code>docs/PROJECT_REGISTER.csv</code> is unavailable, missing, stale, malformed, or blocked; no
              records, statuses, evidence, or scientific claims are invented. See source warnings. unknown / no /
              conditional are not substituted.
            </Qualification>
            <EmptyState title="Project register unavailable" description="The source could not be read; nothing is inferred." />
          </Card>
        )}

        <Qualification title="Scientific-validation safeguard">
          IMPLEMENTED, TESTED, DATA_AUDITED, REVIEWED, INTEGRATED, PR, MERGED, MERGED_TO_MAIN, docs_status=COMPLETE,
          baseline_status=REPRODUCIBLE, api_status=VERIFIED, conditional, CONDITIONAL, CONDITIONAL GO, NO-GO,
          access_verified, sample_verified, license_verified, provenance, evidence, last_verified, and unknown fields do
          not imply scientific validation. No project is scientifically validated. conditional is not go; unknown is not
          no; no is not unavailable; not verified is not verified; not selected is not not required; historical attribution
          is not current assignment. current-packet merge status is separate from historical code delivery.
        </Qualification>

        <Card title="Dataset registry">
          {datasets ? (
            <>
              <p>
                <StatusChip
                  kind={datasets.total === 0 ? 'unknown' : 'info'}
                  label={`${datasets.total} registered`}
                />
              </p>
              {Object.keys(datasets.by_status).length === 0 ? (
                <p className="page__lede">No status values recorded.</p>
              ) : (
                <Table
                  caption="Dataset registry counts by exact source status"
                  headers={['Status', 'Rows']}
                  rows={Object.entries(datasets.by_status).map(([status, count]) => ({
                    key: status,
                    rowHeader: true,
                    cells: [status, String(count)],
                  }))}
                />
              )}
            </>
          ) : (
            <p>
              <StatusChip kind="unknown" label="Registry unavailable" />
            </p>
          )}
          <p className="page__lede">
            Registry status only; not a data-quality score.
          </p>
        </Card>

        {datasets ? (
          <DatasetRegister datasets={datasets.records ?? []} />
        ) : (
          <Card title="Canonical dataset register">
            <Qualification title="Dataset register unavailable" kind="danger">
              Source <code>data_registry/DATASET_REGISTER.csv</code> is unavailable, missing, stale, malformed, or
              blocked; no records, statuses, verification, provenance, or scientific claims are invented. unknown / no /
              conditional are not substituted. `status` remains last in CSV + name unchanged.
            </Qualification>
          </Card>
        )}

        <Card title="Scientific engine">
          <p>
            <StatusChip
              kind={engine.state === 'not_connected' ? 'unknown' : 'warn'}
              label={engine.state === 'not_connected' ? 'Not connected' : engine.state}
            />
          </p>
          <ul className="card__list">
            <li>
              State: <code>{engine.state}</code>
            </li>
            <li>
              Queries enabled: <code>{engine.queries_enabled ? 'yes' : 'no'}</code>
            </li>
          </ul>
          <p className="page__lede">
            Configuration fact only; no engine adapter is imported or queried.
          </p>
        </Card>
      </div>

      <Card title="Milestone snapshot">
        {memory === null ? (
          <EmptyState
            title="Milestone data unavailable"
            description="The memory snapshot could not be read; nothing is inferred."
          />
        ) : memory.milestones.length === 0 ? (
          <EmptyState
            title="No milestones recorded"
            description="The snapshot contains an empty milestone list."
          />
        ) : (
          <>
            <p className="page__lede">{formatCounts(memory.counts.by_status)}</p>
            <Table
              caption="Milestones from the memory snapshot, using exact source status strings"
              headers={['Milestone', 'Title', 'Status', 'Pushed']}
              rows={memory.milestones.map((milestone) => ({
                key: milestone.id,
                rowHeader: true,
                cells: [
                  milestone.id,
                  milestone.title,
                  milestone.status,
                  pushedLabel(milestone.pushed),
                ],
              }))}
            />
          </>
        )}
      </Card>

      <Card title="Sources and warnings">
        <Table
          caption="Read-only sources used for this page"
          headers={['Source', 'State']}
          rows={[
            {
              key: 'api',
              rowHeader: true,
              cells: ['Dashboard API', 'Connected'],
            },
            {
              key: 'git',
              rowHeader: true,
              cells: ['Git repository', repository ? 'Available' : 'Unavailable'],
            },
            {
              key: 'memory',
              rowHeader: true,
              cells: [
                memory?.source ?? 'PROJECT_MEMORY/TASK_GRAPH.json',
                memory ? `Available (${memory.freshness.state})` : 'Unavailable',
              ],
            },
            {
              key: 'governance',
              rowHeader: true,
              cells: [
                governance?.source ?? 'PROJECT_MEMORY/AGENT_STATE.json',
                governance ? 'Available' : 'Unavailable',
              ],
            },
            {
              key: 'projects',
              rowHeader: true,
              cells: [
                projects?.source ?? 'docs/PROJECT_REGISTER.csv',
                projects ? `Available (${projects.total})` : 'Unavailable',
              ],
            },
            {
              key: 'datasets',
              rowHeader: true,
              cells: [
                datasets?.source ?? 'data_registry/DATASET_REGISTER.csv',
                datasets ? 'Available' : 'Unavailable',
              ],
            },
          ]}
        />
        {warnings.length === 0 ? (
          <p className="page__lede">No source warnings.</p>
        ) : (
          warnings.map((warning, index) => (
            <Notification
              key={`${warning.code}:${warning.source}:${index}`}
              kind="warn"
              title={warning.code}
            >
              {warning.message}{' '}
              <span>
                Source: <code>{warning.source}</code>
              </span>
            </Notification>
          ))
        )}
      </Card>

      <Card title="Not shown in Sprint 2A">
        <ul className="card__list">
          <li>No recent activity or event stream; no event log is available.</li>
          <li>No agent availability or execution; governance is policy state only.</li>
          <li>No pipeline throughput or scientific KPIs.</li>
          <li>No live NASA/JPL data.</li>
          <li>No scientific-engine results; the engine is not connected.</li>
          <li>No fabricated values: unavailable sources are shown as unavailable.</li>
        </ul>
      </Card>
    </section>
  );
}

export function OverviewView({
  state,
  onRetry,
}: {
  state: OverviewState;
  onRetry: () => void;
}): JSX.Element {
  if (state.status === 'loading') return <LoadingView />;
  if (state.status === 'error') return <ErrorView error={state.error} onRetry={onRetry} />;
  return <SuccessView data={state.data} onRetry={onRetry} />;
}
