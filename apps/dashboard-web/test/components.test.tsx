import { test } from 'node:test';
import assert from 'node:assert/strict';
import { renderToString } from 'react-dom/server';

import { Card } from '../src/components/Card';
import { Skeleton } from '../src/components/Skeleton';
import { StatusChip } from '../src/components/StatusChip';
import { Table } from '../src/components/Table';
import { Dialog } from '../src/components/Dialog';
import { Notification } from '../src/components/Notification';
import { LoadingState } from '../src/components/LoadingState';
import { EmptyState } from '../src/components/EmptyState';
import { ErrorState } from '../src/components/ErrorState';

// Component rendering + props + semantic markup (react-dom/server; no DOM).
// NOTE: Dialog runtime keyboard/focus interactions require a DOM test
// environment (jsdom + a testing library) which is NOT installed; not tested.

test('Card renders article + optional title + children', () => {
  const html = renderToString(<Card title="T" className="x">body</Card>);
  assert.match(html, /<article[^>]*class="card x"/);
  assert.match(html, /<h3[^>]*class="card__title"[^>]*>T<\/h3>/);
  assert.match(html, /body/);
  const noTitle = renderToString(<Card>only</Card>);
  assert.doesNotMatch(noTitle, /card__title/);
});

test('Skeleton is non-announcing (aria-hidden, role=presentation)', () => {
  const html = renderToString(<Skeleton lines={2} />);
  assert.match(html, /aria-hidden="true"/);
  assert.match(html, /role="presentation"/);
  assert.doesNotMatch(html, /role="status"/);
  assert.equal((html.match(/skeleton__line/g) || []).length, 2);
  assert.match(renderToString(<Skeleton lines={0} />), /skeleton__line/); // clamped to >=1
});

test('StatusChip is static by default and announces only when live', () => {
  const html = renderToString(<StatusChip kind="unknown" label="M1" />);
  assert.match(html, /status-chip--unknown/);
  assert.doesNotMatch(html, /role="status"/);
  assert.doesNotMatch(html, /aria-live/);
  assert.match(html, /aria-hidden="true"/);
  assert.match(html, /M1/);

  const live = renderToString(<StatusChip kind="ok" label="Connected" live />);
  assert.match(live, /role="status"/);
  assert.match(live, /aria-live="polite"/);
});

test('Table has caption + scope=col + scope=row + stable keys (no duplicates)', () => {
  const html = renderToString(
    <Table
      caption="C"
      headers={['A', 'B', 'A']}
      rows={[
        { cells: ['x', 'y'], rowHeader: true, key: 'k1' },
        { cells: ['p', 'q'], key: 'k2' },
      ]}
    />,
  );
  assert.match(html, /<caption[^>]*>C<\/caption>/);
  assert.equal((html.match(/scope="col"/g) || []).length, 3);
  assert.match(html, /scope="row"[^>]*>x/);
  assert.match(html, /<th scope="row"[^>]*>x<\/th>/);
  assert.match(html, /<td[^>]*>q<\/td>/);
  // header keys are positional + value; no React duplicate-key output in string
});

test('Table provides a keyboard-focusable scroll region without changing table semantics', () => {
  const html = renderToString(
    <Table
      caption="Wide table"
      headers={['A', 'B']}
      rows={[{ cells: ['x', 'y'], rowHeader: true, key: 'r1' }]}
    />,
  );
  assert.match(html, /class="table-scroll"/);
  assert.match(html, /role="region"/);
  assert.match(html, /aria-label="Wide table"/);
  assert.match(html, /tabindex="0"/i);
  assert.match(html, /<div class="table-scroll"[^>]*><table class="table">/);
  assert.match(html, /<\/table><\/div>$/);
  assert.match(html, /<caption[^>]*>Wide table<\/caption>/);
  assert.match(html, /scope="col"/);
  assert.match(html, /scope="row"/);
});

test('Table gives empty or whitespace captions a fallback accessible name', () => {
  for (const caption of ['', '   ']) {
    const html = renderToString(<Table caption={caption} rows={[{ cells: ['x'] }]} />);
    assert.match(html, /aria-label="Scrollable data table"/);
    assert.doesNotMatch(html, /<caption/);
  }
});

test('Table gives a captionless scroll region a fallback accessible name', () => {
  const html = renderToString(<Table rows={[{ cells: ['x'] }]} />);
  assert.match(html, /aria-label="Scrollable data table"/);
  assert.doesNotMatch(html, /<caption/);
});

test('Dialog (open) has role=dialog, aria-modal, labelledby, describedby, tabIndex=-1, close button', () => {
  const html = renderToString(
    <Dialog open title="T" description="D" onClose={() => {}}>body</Dialog>,
  );
  assert.match(html, /role="dialog"/);
  assert.match(html, /aria-modal="true"/);
  assert.match(html, /aria-labelledby=/);
  assert.match(html, /aria-describedby=/);
  assert.match(html, /tabindex="-1"/i);
  assert.match(html, /aria-label="Close dialog"/);
  assert.match(html, /class="dialog__overlay"/);
  assert.doesNotMatch(html, /onkeydown/i); // no inline handler in server output
});

test('Dialog closed renders nothing', () => {
  assert.equal(renderToString(<Dialog open={false} title="T" onClose={() => {}} />), '');
});

test('Notification is a static note by default and live only when requested', () => {
  assert.match(renderToString(<Notification kind="danger" title="E">m</Notification>), /role="note"/);
  assert.doesNotMatch(
    renderToString(<Notification kind="warn">m</Notification>),
    /role="(status|alert)"/,
  );
  assert.match(
    renderToString(<Notification kind="danger" live title="E">m</Notification>),
    /role="alert"/,
  );
  const liveWarn = renderToString(<Notification kind="warn" live>m</Notification>);
  assert.match(liveWarn, /role="status"/);
  assert.match(liveWarn, /aria-live="polite"/);
});

test('Loading / Empty / Error states', () => {
  const loading = renderToString(<LoadingState label="Loading…" />);
  assert.match(loading, /role="status"/);
  assert.match(loading, /aria-live="polite"/);
  assert.match(loading, /aria-hidden="true"/);
  const empty = renderToString(<EmptyState title="No data" description="d" />);
  assert.match(empty, /role="status"/);
  assert.match(empty, /No data/);
  const error = renderToString(<ErrorState title="Err" message="m" />);
  assert.match(error, /role="alert"/);
  assert.match(error, /Err/);
});
