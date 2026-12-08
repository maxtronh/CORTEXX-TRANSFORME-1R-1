import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const APP_ROOT = path.resolve(__dirname, '..');

const VIEWPORTS = [320, 390, 768, 872, 1024, 1280, 1440];
const VIEWPORT_HEIGHT = 900;
const TOLERANCE_PX = 1;
const ROUTE = '/';

const EXPECTED_SHA = '376249e27dd53e8c38435277a13ba74bc47ab862';
// Long unbroken branch identifier intentionally stress-tests H2 wrapping inside the
// Repository card while keeping repository.source aligned to the backend Literal["git"].
const EXPECTED_BRANCH =
  'feat/cortexx-dashboard-responsive-layout-gate/long-unbroken-branch-identifier-verification-stress-fixture';
const EXPECTED_SOURCE = 'git';

const OVERVIEW_FIXTURE = {
  generated_at: '2026-12-07T12:00:00+00:00',
  api: {
    status: 'ok',
    version: '0.1.0-layout',
    environment: 'layout-test',
    offline: true,
  },
  repository: {
    source: EXPECTED_SOURCE,
    branch: EXPECTED_BRANCH,
    head: EXPECTED_SHA,
    head_short: '376249e',
  },
  memory: {
    source: 'PROJECT_MEMORY/TASK_GRAPH.json',
    schema_version: '1.0.0',
    updated_at: '2026-12-06T20:57:23+05:30',
    snapshot_head: 'd1a2364924bd377a9ba57c7544da3ba6013f2e92',
    freshness: {
      state: 'stale',
      current_head: EXPECTED_SHA,
    },
    milestones: [
      {
        id: 'M2.4.17',
        title: 'Validator remediation and responsive layout verification across narrow viewports',
        status: 'VERIFIED_COMPLETE',
        verdict: 'PASS',
        pushed: true,
        depends_on: ['M2.4.16'],
      },
      {
        id: 'M2.4.18',
        title: 'Holdout evaluation (unstarted baseline gate and regression coverage)',
        status: 'NOT_STARTED',
        verdict: null,
        pushed: false,
        depends_on: ['M2.4.17'],
      },
      {
        id: 'M2.4.19',
        title: 'Deterministic schema and contract audit for overview payload integrity',
        status: 'IN_PROGRESS',
        verdict: null,
        pushed: null,
        depends_on: ['M2.4.18'],
      },
    ],
    counts: {
      total: 3,
      by_status: {
        VERIFIED_COMPLETE: 1,
        NOT_STARTED: 1,
        IN_PROGRESS: 1,
      },
    },
  },
  governance: {
    source: 'PROJECT_MEMORY/AGENT_STATE.json',
    sequence: ['antigravity', 'opencode', 'cline'],
    parallel_execution_allowed: false,
    active_lease: false,
  },
  datasets: {
    source: 'data_registry/DATASET_REGISTER.csv',
    total: 8,
    by_status: {
      'To audit': 8,
    },
  },
  engine: {
    state: 'not_connected',
    queries_enabled: false,
  },
  warnings: [
    {
      code: 'stale_snapshot',
      source: 'PROJECT_MEMORY/TASK_GRAPH.json',
      message: 'Snapshot head d1a2364 differs from repository head 376249e.',
    },
  ],
};

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isExecutableFile(filePath) {
  try {
    const stat = fs.statSync(filePath);
    if (!stat.isFile()) return false;
    if (process.platform !== 'win32') {
      fs.accessSync(filePath, fs.constants.X_OK);
    }
    return true;
  } catch {
    return false;
  }
}

function resolveCommandOnPath(commandNames) {
  if (process.platform === 'win32') {
    const pathEnv = process.env.PATH ?? '';
    const pathExts = (process.env.PATHEXT ?? '.EXE;.CMD;.BAT;.COM')
      .split(';')
      .map((ext) => ext.trim())
      .filter(Boolean);

    for (const name of commandNames) {
      const whereRes = spawnSync('where.exe', [name], {
        encoding: 'utf8',
        windowsHide: true,
      });
      if (whereRes.status === 0 && whereRes.stdout) {
        const candidates = whereRes.stdout
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean);
        for (const candidate of candidates) {
          if (isExecutableFile(candidate)) return candidate;
        }
      }

      for (const dir of pathEnv.split(';').filter(Boolean)) {
        const direct = path.join(dir, name);
        if (isExecutableFile(direct)) return direct;
        for (const ext of pathExts) {
          const withExt = path.join(dir, `${name}${ext}`);
          if (isExecutableFile(withExt)) return withExt;
        }
      }
    }
    return null;
  }

  for (const name of commandNames) {
    const whichRes = spawnSync('which', [name], { encoding: 'utf8' });
    if (whichRes.status === 0 && whichRes.stdout) {
      const candidate = whichRes.stdout.split(/\r?\n/)[0]?.trim();
      if (candidate && isExecutableFile(candidate)) return candidate;
    }
  }
  return null;
}

function discoverBrowser() {
  const overrideVars = ['LAYOUT_BROWSER_PATH', 'EDGE_BIN', 'CHROME_BIN'];
  for (const envName of overrideVars) {
    const configured = process.env[envName]?.trim();
    if (configured) {
      const resolved = path.isAbsolute(configured)
        ? configured
        : resolveCommandOnPath([configured]);
      if (resolved && isExecutableFile(resolved)) {
        return resolved;
      }
      throw new Error(
        `Configured browser override ${envName}="${configured}" was not found or is not an executable file.`,
      );
    }
  }

  const checkedPaths = [];
  if (process.platform === 'win32') {
    const localAppData = process.env.LOCALAPPDATA ?? '';
    const standardPaths = [
      'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
      'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
      'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
      'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
      ...(localAppData
        ? [path.join(localAppData, 'Google', 'Chrome', 'Application', 'chrome.exe')]
        : []),
    ];
    for (const candidate of standardPaths) {
      checkedPaths.push(candidate);
      if (isExecutableFile(candidate)) {
        return candidate;
      }
    }
  } else if (process.platform === 'darwin') {
    const macPaths = [
      '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    ];
    for (const candidate of macPaths) {
      checkedPaths.push(candidate);
      if (isExecutableFile(candidate)) {
        return candidate;
      }
    }
  } else {
    const linuxPaths = [
      '/usr/bin/microsoft-edge',
      '/usr/bin/google-chrome',
      '/usr/bin/chromium',
      '/usr/bin/chromium-browser',
    ];
    for (const candidate of linuxPaths) {
      checkedPaths.push(candidate);
      if (isExecutableFile(candidate)) {
        return candidate;
      }
    }
  }

  const pathNames = ['msedge', 'chrome', 'chromium', 'google-chrome'];
  const fromPath = resolveCommandOnPath(pathNames);
  if (fromPath) {
    return fromPath;
  }

  throw new Error(
    [
      'No compatible headless Chromium/Edge browser executable was found.',
      `Checked standard paths: ${checkedPaths.join(', ') || '(none)'}`,
      `Checked PATH executables: ${pathNames.join(', ')}`,
      'Set LAYOUT_BROWSER_PATH, EDGE_BIN, or CHROME_BIN to a valid Edge/Chrome binary path.',
    ].join('\n'),
  );
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      if (!address || typeof address === 'string') {
        server.close(() => reject(new Error('Failed to allocate ephemeral TCP port.')));
        return;
      }
      const { port } = address;
      server.close((err) => {
        if (err) reject(err);
        else resolve(port);
      });
    });
  });
}

function startMockApiServer() {
  return new Promise((resolve, reject) => {
    const stats = {
      overviewHits: 0,
      unexpectedRequests: [],
    };
    const payload = JSON.stringify(OVERVIEW_FIXTURE);

    const server = http.createServer((req, res) => {
      const method = req.method ?? 'GET';
      const urlPath = (req.url ?? '/').split('?')[0];

      res.setHeader('Access-Control-Allow-Origin', '*');
      res.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
      res.setHeader('Access-Control-Allow-Headers', 'Accept, Content-Type');

      if (method === 'OPTIONS' && urlPath === '/api/v1/overview') {
        res.writeHead(204);
        res.end();
        return;
      }

      if (method === 'GET' && urlPath === '/api/v1/overview') {
        stats.overviewHits += 1;
        res.writeHead(200, {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store',
        });
        res.end(payload);
        return;
      }

      stats.unexpectedRequests.push(`${method} ${req.url ?? '/'}`);
      res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify({ error: 'Not found', method, path: urlPath }));
    });

    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      if (!address || typeof address === 'string') {
        server.close(() => reject(new Error('Mock API server failed to bind 127.0.0.1:0')));
        return;
      }
      resolve({ server, port: address.port, stats });
    });
  });
}

async function startViteServer(mockApiPort, registerProc) {
  const viteBin = path.join(APP_ROOT, 'node_modules', 'vite', 'bin', 'vite.js');
  if (!fs.existsSync(viteBin)) {
    throw new Error(`Local Vite binary not found at ${viteBin}`);
  }

  let lastError = null;
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const port = await getFreePort();
    const child = spawn(
      process.execPath,
      [
        viteBin,
        '--host',
        '127.0.0.1',
        '--port',
        String(port),
        '--strictPort',
        '--clearScreen',
        'false',
      ],
      {
        cwd: APP_ROOT,
        env: {
          ...process.env,
          VITE_API_BASE_URL: `http://127.0.0.1:${mockApiPort}`,
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        windowsHide: true,
      },
    );
    registerProc(child);

    let output = '';
    child.stdout?.on('data', (chunk) => {
      output += chunk.toString();
    });
    child.stderr?.on('data', (chunk) => {
      output += chunk.toString();
    });

    let exitedEarly = false;
    let exitInfo = '';
    child.once('exit', (code, signal) => {
      exitedEarly = true;
      exitInfo = `code=${code} signal=${signal}`;
    });

    const baseUrl = `http://127.0.0.1:${port}`;
    const deadline = Date.now() + 15_000;
    let ready = false;
    while (Date.now() < deadline) {
      if (exitedEarly) {
        lastError = new Error(
          `Vite server exited prematurely (${exitInfo}) on attempt ${attempt}:\n${output}`,
        );
        break;
      }
      try {
        const response = await fetch(`${baseUrl}/`, { method: 'GET' });
        if (response.ok) {
          const html = await response.text();
          if (html.includes('<div id="root"></div>')) {
            ready = true;
            break;
          }
        }
      } catch {
        // Server not ready yet.
      }
      await sleep(100);
    }

    if (ready) {
      return { proc: child, port, baseUrl };
    }

    await killProcessTree(child);
    if (!lastError) {
      lastError = new Error(
        `Timed out waiting 15s for Vite server at ${baseUrl}:\n${output}`,
      );
    }
  }

  throw lastError ?? new Error('Failed to start Vite dev server.');
}

function launchBrowser(browserPath, userDataDir, registerProc) {
  return new Promise((resolve, reject) => {
    const args = [
      '--headless=new',
      '--remote-debugging-port=0',
      `--user-data-dir=${userDataDir}`,
      '--no-first-run',
      '--no-default-browser-check',
      '--disable-gpu',
      '--disable-extensions',
      '--disable-background-networking',
      'about:blank',
    ];

    const child = spawn(browserPath, args, {
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    });
    registerProc(child);

    let stderrText = '';
    let settled = false;

    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        reject(
          new Error(
            `Timed out waiting 10s for DevTools WebSocket URL from ${browserPath}.\nStderr:\n${stderrText}`,
          ),
        );
      }
    }, 10_000);

    const handleChunk = (chunk) => {
      stderrText += chunk.toString();
      const match = stderrText.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (match && !settled) {
        settled = true;
        clearTimeout(timer);
        resolve({ proc: child, wsUrl: match[1] });
      }
    };

    child.stderr?.on('data', handleChunk);
    child.stdout?.on('data', (chunk) => {
      stderrText += chunk.toString();
    });

    child.once('exit', (code, signal) => {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        reject(
          new Error(
            `Browser exited prematurely (code=${code}, signal=${signal}) before emitting DevTools URL.\nOutput:\n${stderrText}`,
          ),
        );
      }
    });

    child.once('error', (err) => {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        reject(err);
      }
    });
  });
}

class CdpClient {
  #ws;
  #nextId = 1;
  #pending = new Map();
  #eventHandlers = new Map();
  #closed = false;

  constructor(ws) {
    this.#ws = ws;
    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(typeof event.data === 'string' ? event.data : String(event.data));
      if (typeof msg.id === 'number') {
        const entry = this.#pending.get(msg.id);
        if (entry) {
          this.#pending.delete(msg.id);
          if (msg.error) {
            entry.reject(
              new Error(`CDP error (${entry.method}): ${msg.error.message} (${msg.error.code})`),
            );
          } else {
            entry.resolve(msg.result);
          }
        }
        return;
      }

      if (msg.method) {
        const handlers = this.#eventHandlers.get(msg.method);
        if (handlers) {
          for (const handler of handlers) {
            handler(msg.params, msg.sessionId);
          }
        }
      }
    });

    ws.addEventListener('close', () => {
      this.#closed = true;
      for (const [, entry] of this.#pending) {
        entry.reject(new Error(`CDP connection closed while waiting for ${entry.method}`));
      }
      this.#pending.clear();
    });
  }

  static async connect(wsUrl) {
    const ws = new WebSocket(wsUrl);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        reject(new Error(`Timed out connecting CDP WebSocket to ${wsUrl}`));
      }, 10_000);
      ws.addEventListener(
        'open',
        () => {
          clearTimeout(timer);
          resolve();
        },
        { once: true },
      );
      ws.addEventListener(
        'error',
        (err) => {
          clearTimeout(timer);
          reject(new Error(`CDP WebSocket error connecting to ${wsUrl}: ${err.message ?? err}`));
        },
        { once: true },
      );
    });
    return new CdpClient(ws);
  }

  on(method, handler) {
    let list = this.#eventHandlers.get(method);
    if (!list) {
      list = [];
      this.#eventHandlers.set(method, list);
    }
    list.push(handler);
  }

  send(method, params = {}, sessionId = undefined) {
    if (this.#closed || this.#ws.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error(`Cannot send CDP command ${method}: socket is not open`));
    }
    const id = this.#nextId++;
    const payload = sessionId ? { id, sessionId, method, params } : { id, method, params };
    return new Promise((resolve, reject) => {
      this.#pending.set(id, { resolve, reject, method });
      this.#ws.send(JSON.stringify(payload));
    });
  }

  async evaluate(sessionId, expression) {
    const res = await this.send(
      'Runtime.evaluate',
      {
        expression,
        awaitPromise: true,
        returnByValue: true,
      },
      sessionId,
    );
    if (res.exceptionDetails) {
      const detail =
        res.exceptionDetails.exception?.description ??
        res.exceptionDetails.text ??
        'Unknown runtime evaluation exception';
      throw new Error(`Page evaluation failed: ${detail}`);
    }
    return res.result?.value;
  }

  async closeGracefully() {
    if (this.#closed) return;
    try {
      await Promise.race([this.send('Browser.close'), sleep(1500)]);
    } catch {
      // Ignore errors during shutdown.
    }
    try {
      this.#ws.close();
    } catch {
      // Ignore.
    }
  }
}

async function killProcessTree(proc) {
  if (!proc || proc.pid === undefined) return;
  if (proc.exitCode !== null || proc.signalCode !== null) return;

  if (process.platform === 'win32') {
    spawnSync('taskkill', ['/PID', String(proc.pid), '/T', '/F'], {
      stdio: 'ignore',
      windowsHide: true,
    });
  } else {
    try {
      proc.kill('SIGKILL');
    } catch {
      // Process already exited.
    }
  }

  const deadline = Date.now() + 2000;
  while (proc.exitCode === null && proc.signalCode === null && Date.now() < deadline) {
    await sleep(50);
  }
}

async function removeDirWithRetries(dirPath) {
  if (!dirPath || !fs.existsSync(dirPath)) return;
  const maxAttempts = 10;
  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      fs.rmSync(dirPath, { recursive: true, force: true });
      return;
    } catch (err) {
      const code = err && typeof err === 'object' ? err.code : undefined;
      if ((code === 'EBUSY' || code === 'EPERM' || code === 'ENOTEMPTY') && attempt < maxAttempts) {
        await sleep(150);
        continue;
      }
      throw err;
    }
  }
}

async function waitForOverviewMount(cdp, sessionId, pageErrors) {
  const deadline = Date.now() + 10_000;
  while (Date.now() < deadline) {
    if (pageErrors.length > 0) {
      throw new Error(`Runtime/console error during mount: ${pageErrors.join(' | ')}`);
    }
    const status = await cdp.evaluate(
      sessionId,
      `(() => {
        const alert = document.querySelector('[role="alert"]');
        if (alert) {
          return { state: 'error', text: alert.textContent?.trim() ?? 'Error alert rendered' };
        }
        const busy = document.querySelector('[aria-busy="true"]');
        const bodyText = document.body?.innerText ?? '';
        const cards = Array.from(document.querySelectorAll('article.card'));
        const repoCard = cards.find((c) => c.querySelector('h3.card__title')?.textContent?.trim() === 'Repository');
        const milestoneCard = cards.find((c) => c.querySelector('h3.card__title')?.textContent?.trim() === 'Milestone snapshot');
        const milestoneRows = milestoneCard ? milestoneCard.querySelectorAll('tbody tr').length : 0;
        return {
          state: 'ok',
          pathname: window.location.pathname,
          readyState: document.readyState,
          hasBusy: Boolean(busy),
          hasApiConnected: bodyText.includes('API connected'),
          hasFullSha: Boolean(repoCard && repoCard.textContent?.includes('${EXPECTED_SHA}')),
          milestoneRows,
        };
      })()`,
    );

    if (status.state === 'error') {
      throw new Error(`Overview rendered ErrorView ([role="alert"]): ${status.text}`);
    }

    if (
      status.pathname === ROUTE &&
      status.readyState === 'complete' &&
      !status.hasBusy &&
      status.hasApiConnected &&
      status.hasFullSha &&
      status.milestoneRows >= 3
    ) {
      return;
    }

    await sleep(100);
  }

  throw new Error(
    `Timed out waiting 10s for Overview success state (API connected, 40-char SHA, >= 3 milestone rows) on ${ROUTE}.`,
  );
}

async function waitForStableLayout(cdp, sessionId) {
  const result = await cdp.evaluate(
    sessionId,
    `(async () => {
      if (document.fonts && document.fonts.ready) {
        await document.fonts.ready;
      }
      const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve));
      const snapshot = () => {
        const doc = document.documentElement;
        const cards = Array.from(document.querySelectorAll('article.card')).map((c) => {
          const r = c.getBoundingClientRect();
          return [Math.round(r.left * 100), Math.round(r.top * 100), Math.round(r.right * 100), Math.round(r.bottom * 100)].join(',');
        }).join('|');
        return doc.scrollWidth + ':' + doc.clientWidth + ':' + document.body.scrollWidth + ':' + cards;
      };
      await nextFrame();
      let prev = snapshot();
      for (let i = 0; i < 20; i += 1) {
        await nextFrame();
        const curr = snapshot();
        if (curr === prev) {
          return { stable: true, frames: i + 1 };
        }
        prev = curr;
      }
      return { stable: false, frames: 20 };
    })()`,
  );
  if (!result?.stable) {
    throw new Error('Layout geometry did not stabilize within 20 animation frames.');
  }
}

async function collectViewportFailures(cdp, sessionId, viewportWidth) {
  const evalPayload = {
    viewportWidth,
    tolerance: TOLERANCE_PX,
    route: ROUTE,
    expectedSha: EXPECTED_SHA,
    expectedBranch: EXPECTED_BRANCH,
    expectedSource: EXPECTED_SOURCE,
  };

  return cdp.evaluate(
    sessionId,
    `(async () => {
      const cfg = ${JSON.stringify(evalPayload)};
      const T = cfg.tolerance;
      const failures = [];
      const docEl = document.documentElement;
      const bodyEl = document.body;
      const docDims = {
        scrollWidth: docEl.scrollWidth,
        clientWidth: docEl.clientWidth,
        bodyScrollWidth: bodyEl.scrollWidth,
        innerWidth: window.innerWidth,
      };

      const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve));

      function rectObj(r) {
        return {
          left: Number(r.left.toFixed(2)),
          right: Number(r.right.toFixed(2)),
          top: Number(r.top.toFixed(2)),
          bottom: Number(r.bottom.toFixed(2)),
          width: Number(r.width.toFixed(2)),
          height: Number(r.height.toFixed(2)),
        };
      }

      function describeEl(el) {
        if (!el) return '(null)';
        const tag = el.tagName.toLowerCase();
        const id = el.id ? '#' + el.id : '';
        const cls = typeof el.className === 'string' && el.className.trim()
          ? '.' + el.className.trim().split(/\\s+/).join('.')
          : '';
        const card = el.closest('article.card');
        const cardTitle = card?.querySelector('h3.card__title')?.textContent?.trim();
        const ariaLabel = el.getAttribute?.('aria-label');
        const parts = [tag + id + cls];
        if (cardTitle) parts.push('card="' + cardTitle + '"');
        if (ariaLabel) parts.push('aria-label="' + ariaLabel + '"');
        return parts.join(' ');
      }

      function pushFailure(assertion, offendingElement, actualBounds, expectedBounds, containerDimensions = null) {
        failures.push({
          route: cfg.route,
          viewportWidth: cfg.viewportWidth + 'px',
          assertion,
          offendingElement,
          actualBounds,
          expectedBounds,
          documentDimensions: docDims,
          containerDimensions,
        });
      }

      // 0. Route check
      if (window.location.pathname !== cfg.route) {
        pushFailure(
          'route-check',
          'window.location.pathname',
          { pathname: window.location.pathname },
          'pathname === "' + cfg.route + '"',
        );
      }

      // 1. Document horizontal overflow guard (H1 — geometry first!)
      if (docEl.scrollWidth > docEl.clientWidth + T) {
        pushFailure(
          'document-horizontal-overflow',
          'html (document.documentElement)',
          { scrollWidth: docEl.scrollWidth, clientWidth: docEl.clientWidth },
          'documentElement.scrollWidth <= clientWidth + ' + T + ' (' + (docEl.clientWidth + T) + ')',
        );
      }
      if (bodyEl.scrollWidth > docEl.clientWidth + T) {
        pushFailure(
          'body-horizontal-overflow',
          'body (document.body)',
          { scrollWidth: bodyEl.scrollWidth, clientWidth: docEl.clientWidth },
          'body.scrollWidth <= documentElement.clientWidth + ' + T + ' (' + (docEl.clientWidth + T) + ')',
        );
      }

      // 2. .table-scroll containment & local scroll reachability (H1 — geometry before CSS overflowX)
      const tableScrolls = Array.from(document.querySelectorAll('.table-scroll'));
      if (tableScrolls.length < 3) {
        pushFailure(
          'table-scroll-count',
          '.table-scroll',
          { count: tableScrolls.length },
          'count >= 3',
        );
      }

      let milestoneTableScrollChecked = false;
      for (const ts of tableScrolls) {
        const card = ts.closest('article.card');
        const cardRect = card ? card.getBoundingClientRect() : null;
        const tsRect = ts.getBoundingClientRect();
        const cardTitle = card?.querySelector('h3.card__title')?.textContent?.trim() ?? '';

        if (cardRect) {
          if (tsRect.left < cardRect.left - T || tsRect.right > cardRect.right + T) {
            pushFailure(
              'table-scroll-card-containment',
              describeEl(ts),
              rectObj(tsRect),
              'left >= ' + (cardRect.left - T).toFixed(2) + ' && right <= ' + (cardRect.right + T).toFixed(2),
              rectObj(cardRect),
            );
          }
        }

        if (tsRect.right > docEl.clientWidth + T) {
          pushFailure(
            'table-scroll-viewport-containment',
            describeEl(ts),
            rectObj(tsRect),
            'right <= docClientWidth + ' + T + ' (' + (docEl.clientWidth + T) + ')',
            cardRect ? rectObj(cardRect) : null,
          );
        }

        // Check table reachability via local horizontal scrolling
        if (ts.scrollLeft !== 0) {
          ts.scrollLeft = 0;
          await nextFrame();
        }

        const firstHeader = ts.querySelector('thead th:first-child');
        const lastHeader = ts.querySelector('thead th:last-child');
        const firstRowFirstCell = ts.querySelector('tbody tr:first-child > :first-child');
        const firstRowLastCell = ts.querySelector('tbody tr:first-child > :last-child');

        const isMilestone = cardTitle === 'Milestone snapshot';
        const overflowsLocally = ts.scrollWidth > ts.clientWidth + T;
        if (isMilestone && cfg.viewportWidth === 320) {
          milestoneTableScrollChecked = true;
          if (!overflowsLocally) {
            pushFailure(
              'milestone-table-local-scroll-exercised-at-320',
              describeEl(ts),
              { scrollWidth: ts.scrollWidth, clientWidth: ts.clientWidth },
              'scrollWidth > clientWidth + ' + T + ' at 320px so local horizontal scrolling is genuinely exercised',
              rectObj(tsRect),
            );
          }
        }

        const freshTsRect = ts.getBoundingClientRect();
        for (const el of [firstHeader, firstRowFirstCell].filter(Boolean)) {
          const r = el.getBoundingClientRect();
          if (r.width <= freshTsRect.width + T) {
            if (r.left < freshTsRect.left - T || r.right > freshTsRect.right + T) {
              pushFailure(
                'table-first-column-visible-at-scroll-zero',
                describeEl(el),
                rectObj(r),
                'within [' + (freshTsRect.left - T).toFixed(2) + ', ' + (freshTsRect.right + T).toFixed(2) + ']',
                rectObj(freshTsRect),
              );
            }
          } else {
            // Column itself is wider than the narrow scroll viewport (e.g. long filename in 254px container at 320px):
            // verify start is visible at scrollLeft=0 and end is reachable via local horizontal scroll.
            if (r.left < freshTsRect.left - T || r.left > freshTsRect.right - T) {
              pushFailure(
                'table-first-column-start-visible-at-scroll-zero',
                describeEl(el),
                rectObj(r),
                'left within [' + (freshTsRect.left - T).toFixed(2) + ', ' + (freshTsRect.right - T).toFixed(2) + ']',
                rectObj(freshTsRect),
              );
            }
            const maxScroll = ts.scrollWidth - ts.clientWidth;
            const targetScroll = Math.min(maxScroll, Math.ceil(r.right - freshTsRect.right));
            if (maxScroll <= 0 || targetScroll <= 0) {
              pushFailure(
                'table-first-column-end-reachable-via-local-scroll',
                describeEl(el),
                { ...rectObj(r), scrollWidth: ts.scrollWidth, clientWidth: ts.clientWidth },
                'locally scrollable so column right edge enters viewport',
                rectObj(freshTsRect),
              );
            } else {
              ts.scrollLeft = targetScroll;
              await nextFrame();
              const scrolledRect = ts.getBoundingClientRect();
              const scrolledCellRect = el.getBoundingClientRect();
              if (scrolledCellRect.right > scrolledRect.right + T || scrolledCellRect.right < scrolledRect.left - T) {
                pushFailure(
                  'table-first-column-end-reachable-via-local-scroll',
                  describeEl(el),
                  rectObj(scrolledCellRect),
                  'right within [' + (scrolledRect.left - T).toFixed(2) + ', ' + (scrolledRect.right + T).toFixed(2) + ']',
                  rectObj(scrolledRect),
                );
              }
              ts.scrollLeft = 0;
              await nextFrame();
            }
          }
        }

        if (overflowsLocally) {
          ts.scrollLeft = ts.scrollWidth - ts.clientWidth;
          await nextFrame();
          const scrolledTsRect = ts.getBoundingClientRect();
          if (ts.scrollLeft <= 0) {
            pushFailure(
              'table-local-scroll-scrollable',
              describeEl(ts),
              { scrollLeft: ts.scrollLeft, scrollWidth: ts.scrollWidth, clientWidth: ts.clientWidth },
              'scrollLeft > 0 after scrolling to end',
              rectObj(scrolledTsRect),
            );
          }
          for (const el of [lastHeader, firstRowLastCell].filter(Boolean)) {
            const r = el.getBoundingClientRect();
            if (r.width <= scrolledTsRect.width + T) {
              if (r.left < scrolledTsRect.left - T || r.right > scrolledTsRect.right + T) {
                pushFailure(
                  'table-last-column-reachable-via-local-scroll',
                  describeEl(el),
                  rectObj(r),
                  'within [' + (scrolledTsRect.left - T).toFixed(2) + ', ' + (scrolledTsRect.right + T).toFixed(2) + ']',
                  rectObj(scrolledTsRect),
                );
              }
            } else if (r.right > scrolledTsRect.right + T || r.right < scrolledTsRect.left - T) {
              pushFailure(
                'table-last-column-reachable-via-local-scroll',
                describeEl(el),
                rectObj(r),
                'right within [' + (scrolledTsRect.left - T).toFixed(2) + ', ' + (scrolledTsRect.right + T).toFixed(2) + ']',
                rectObj(scrolledTsRect),
              );
            }
          }
          ts.scrollLeft = 0;
          await nextFrame();
        } else {
          for (const el of [lastHeader, firstRowLastCell].filter(Boolean)) {
            const r = el.getBoundingClientRect();
            if (r.left < freshTsRect.left - T || r.right > freshTsRect.right + T) {
              pushFailure(
                'table-last-column-visible-without-scroll',
                describeEl(el),
                rectObj(r),
                'within [' + (freshTsRect.left - T).toFixed(2) + ', ' + (freshTsRect.right + T).toFixed(2) + ']',
                rectObj(freshTsRect),
              );
            }
          }
        }

        // Computed CSS check AFTER geometry checks
        const overflowX = getComputedStyle(ts).overflowX;
        if (overflowX !== 'auto' && overflowX !== 'scroll') {
          pushFailure(
            'table-scroll-computed-overflow-x',
            describeEl(ts),
            { overflowX, scrollWidth: ts.scrollWidth, clientWidth: ts.clientWidth },
            'getComputedStyle(.table-scroll).overflowX === "auto" | "scroll"',
            rectObj(tsRect),
          );
        }
      }

      if (cfg.viewportWidth === 320 && !milestoneTableScrollChecked) {
        pushFailure(
          'milestone-table-scroll-present',
          'article.card[Milestone snapshot] .table-scroll',
          { found: false },
          'Milestone snapshot .table-scroll present at 320px',
        );
      }

      // 3. 40-char SHA & long repository identifier containment (H2)
      const cards = Array.from(document.querySelectorAll('article.card'));
      const repoCard = cards.find(
        (c) => c.querySelector('h3.card__title')?.textContent?.trim() === 'Repository',
      );
      if (!repoCard) {
        pushFailure(
          'repository-card-present',
          'article.card[Repository]',
          { found: false },
          'Repository card present',
        );
      } else {
        const repoText = repoCard.textContent ?? '';
        for (const [label, expectedVal] of [
          ['40-char SHA', cfg.expectedSha],
          ['branch', cfg.expectedBranch],
          ['source', cfg.expectedSource],
        ]) {
          if (!repoText.includes(expectedVal)) {
            pushFailure(
              'repository-content-present',
              describeEl(repoCard),
              { textPreview: repoText.slice(0, 200) },
              'Repository card contains ' + label + ' (' + expectedVal + ')',
            );
          }
        }
      }

      const grid = document.querySelector('.grid');
      const gridRect = grid ? grid.getBoundingClientRect() : null;

      for (const card of cards) {
        const cardRect = card.getBoundingClientRect();
        if (cardRect.right > docEl.clientWidth + T) {
          pushFailure(
            'card-viewport-containment',
            describeEl(card),
            { ...rectObj(cardRect), scrollWidth: card.scrollWidth, clientWidth: card.clientWidth },
            'cardRect.right <= docClientWidth + ' + T + ' (' + (docEl.clientWidth + T) + ')',
            docDims,
          );
        }
        if (grid && card.parentElement === grid && gridRect) {
          if (cardRect.right > gridRect.right + T || cardRect.left < gridRect.left - T) {
            pushFailure(
              'card-grid-containment',
              describeEl(card),
              rectObj(cardRect),
              'within grid horizontal bounds [' + (gridRect.left - T).toFixed(2) + ', ' + (gridRect.right + T).toFixed(2) + ']',
              rectObj(gridRect),
            );
          }
        }

        const codeElements = Array.from(card.querySelectorAll('code'));
        for (const codeEl of codeElements) {
          const enclosingTableScroll = codeEl.closest('.table-scroll');
          const containerRect = enclosingTableScroll
            ? enclosingTableScroll.getBoundingClientRect()
            : cardRect;

          const range = document.createRange();
          range.selectNodeContents(codeEl);
          const rangeRect = range.getBoundingClientRect();
          const lineRects = Array.from(range.getClientRects());
          const elRect = codeEl.getBoundingClientRect();
          const codeStyle = getComputedStyle(codeEl);

          for (const [kind, r] of [
            ['Range.getBoundingClientRect', rangeRect],
            ['element.getBoundingClientRect', elRect],
            ...lineRects.map((lr, idx) => ['Range.getClientRects[' + idx + ']', lr]),
          ]) {
            if (r.left < containerRect.left - T || r.right > containerRect.right + T) {
              pushFailure(
                'code-card-containment',
                describeEl(codeEl) + ' (' + kind + ', text="' + (codeEl.textContent ?? '').slice(0, 48) + '")',
                rectObj(r),
                'within container horizontal bounds [' + (containerRect.left - T).toFixed(2) + ', ' + (containerRect.right + T).toFixed(2) + ']',
                rectObj(containerRect),
              );
              break;
            }
          }

          if (codeStyle.display !== 'inline' && codeEl.scrollWidth > codeEl.clientWidth + T) {
            pushFailure(
              'code-scroll-overflow',
              describeEl(codeEl),
              { scrollWidth: codeEl.scrollWidth, clientWidth: codeEl.clientWidth },
              'code.scrollWidth <= code.clientWidth + ' + T,
              rectObj(containerRect),
            );
          }
        }
      }

      // 4. Card clipping & horizontal overlap checks
      for (const card of cards) {
        const cardRect = card.getBoundingClientRect();
        const cs = getComputedStyle(card);
        if (cs.overflowX === 'hidden' && card.scrollWidth > card.clientWidth + T) {
          pushFailure(
            'card-hidden-overflow-x-clipping',
            describeEl(card),
            { overflowX: cs.overflowX, scrollWidth: card.scrollWidth, clientWidth: card.clientWidth },
            'no horizontal clipping via overflow-x: hidden',
            rectObj(cardRect),
          );
        }
        if (cs.overflowY === 'hidden' && card.scrollHeight > card.clientHeight + T) {
          pushFailure(
            'card-hidden-overflow-y-clipping',
            describeEl(card),
            { overflowY: cs.overflowY, scrollHeight: card.scrollHeight, clientHeight: card.clientHeight },
            'no vertical clipping via overflow-y: hidden',
            rectObj(cardRect),
          );
        }

        const childSelectors = [
          'h3.card__title',
          'ul.card__list > li',
          ':scope > p',
          ':scope > .notification',
          ':scope > .state',
          '.status-chip',
          'button.button',
        ];
        const childrenToCheck = Array.from(card.querySelectorAll(childSelectors.join(', '))).filter(
          (el) => !el.closest('.table-scroll'),
        );
        for (const child of childrenToCheck) {
          const cr = child.getBoundingClientRect();
          if (cr.width <= 0 || cr.height <= 0) {
            pushFailure(
              'card-child-nonzero-bounds',
              describeEl(child),
              rectObj(cr),
              'width > 0 && height > 0',
              rectObj(cardRect),
            );
          }
          if (
            cr.left < cardRect.left - T ||
            cr.right > cardRect.right + T ||
            cr.top < cardRect.top - T ||
            cr.bottom > cardRect.bottom + T
          ) {
            pushFailure(
              'card-child-containment',
              describeEl(child),
              rectObj(cr),
              'within card bounds [' +
                (cardRect.left - T).toFixed(2) + ', ' +
                (cardRect.top - T).toFixed(2) + ', ' +
                (cardRect.right + T).toFixed(2) + ', ' +
                (cardRect.bottom + T).toFixed(2) + ']',
              rectObj(cardRect),
            );
          }
        }
      }

      // Pairwise horizontal overlap check across all cards
      const cardBoxes = cards.map((c) => ({ el: c, rect: c.getBoundingClientRect() }));
      for (let i = 0; i < cardBoxes.length; i += 1) {
        for (let j = i + 1; j < cardBoxes.length; j += 1) {
          const a = cardBoxes[i];
          const b = cardBoxes[j];
          const verticalOverlap = a.rect.bottom > b.rect.top + T && b.rect.bottom > a.rect.top + T;
          if (!verticalOverlap) continue;
          const horizontalOverlap = a.rect.right > b.rect.left + T && b.rect.right > a.rect.left + T;
          if (horizontalOverlap) {
            pushFailure(
              'card-horizontal-overlap',
              describeEl(a.el) + ' vs ' + describeEl(b.el),
              { a: rectObj(a.rect), b: rectObj(b.rect) },
              'a.right <= b.left + ' + T + ' || b.right <= a.left + ' + T,
            );
          }
        }
      }

      // .sidenav vs .content / .topbar non-overlap
      const sidenav = document.querySelector('.sidenav');
      const content = document.querySelector('.content');
      const topbar = document.querySelector('.topbar');
      if (sidenav && content && topbar) {
        const sn = sidenav.getBoundingClientRect();
        const ct = content.getBoundingClientRect();
        const tb = topbar.getBoundingClientRect();
        if (cfg.viewportWidth <= 768) {
          if (sn.bottom > tb.top + T || sn.bottom > ct.top + T) {
            pushFailure(
              'shell-stacked-non-overlap',
              '.sidenav vs .topbar/.content',
              { sidenav: rectObj(sn), topbar: rectObj(tb), content: rectObj(ct) },
              'sidenav.bottom <= topbar.top + ' + T + ' && sidenav.bottom <= content.top + ' + T,
            );
          }
        } else {
          if (sn.right > tb.left + T || sn.right > ct.left + T) {
            pushFailure(
              'shell-sidebar-non-overlap',
              '.sidenav vs .topbar/.content',
              { sidenav: rectObj(sn), topbar: rectObj(tb), content: rectObj(ct) },
              'sidenav.right <= topbar.left + ' + T + ' && sidenav.right <= content.left + ' + T,
            );
          }
        }
      }

      return {
        docDims,
        cardCount: cards.length,
        tableScrollCount: tableScrolls.length,
        failures,
      };
    })()`,
  );
}

function formatFailures(failures) {
  return failures
    .map(
      (f, idx) =>
        `  [${idx + 1}] assertion=${f.assertion} route=${f.route} viewport=${f.viewportWidth}\n` +
        `      offendingElement: ${f.offendingElement}\n` +
        `      actualBounds: ${JSON.stringify(f.actualBounds)}\n` +
        `      expectedBounds: ${f.expectedBounds}\n` +
        `      documentDimensions: ${JSON.stringify(f.documentDimensions)}` +
        (f.containerDimensions
          ? `\n      containerDimensions: ${JSON.stringify(f.containerDimensions)}`
          : ''),
    )
    .join('\n');
}

async function main() {
  const browserPath = discoverBrowser();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cortexx-layout-'));

  let mockServer = null;
  let viteProc = null;
  let browserProc = null;
  let cdp = null;
  let cleanupPromise = null;

  const cleanup = async () => {
    if (cleanupPromise) return cleanupPromise;
    cleanupPromise = (async () => {
      if (cdp) {
        await cdp.closeGracefully();
        cdp = null;
      }
      if (browserProc) {
        await killProcessTree(browserProc);
        browserProc = null;
      }
      if (viteProc) {
        await killProcessTree(viteProc);
        viteProc = null;
      }
      if (mockServer) {
        await new Promise((resolve) => {
          mockServer.closeAllConnections?.();
          mockServer.close(() => resolve());
        });
        mockServer = null;
      }
      await removeDirWithRetries(userDataDir);
    })();
    return cleanupPromise;
  };

  const onSignal = (sig) => {
    void cleanup().finally(() => {
      process.exit(sig === 'SIGINT' ? 130 : 143);
    });
  };
  process.once('SIGINT', onSignal);
  process.once('SIGTERM', onSignal);
  process.once('SIGHUP', onSignal);

  try {
    const mock = await startMockApiServer();
    mockServer = mock.server;

    const vite = await startViteServer(mock.port, (proc) => {
      viteProc = proc;
    });

    const browser = await launchBrowser(browserPath, userDataDir, (proc) => {
      browserProc = proc;
    });

    cdp = await CdpClient.connect(browser.wsUrl);
    const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await cdp.send('Target.attachToTarget', {
      targetId,
      flatten: true,
    });

    const pageErrors = [];
    cdp.on('Runtime.exceptionThrown', (params, evSessionId) => {
      if (evSessionId && evSessionId !== sessionId) return;
      const desc =
        params?.exceptionDetails?.exception?.description ??
        params?.exceptionDetails?.text ??
        'Uncaught Runtime.exceptionThrown';
      pageErrors.push(`Runtime.exceptionThrown: ${desc}`);
    });
    cdp.on('Runtime.consoleAPICalled', (params, evSessionId) => {
      if (evSessionId && evSessionId !== sessionId) return;
      if (params?.type === 'error') {
        const text = (params.args ?? [])
          .map((arg) => arg.value ?? arg.description ?? JSON.stringify(arg))
          .join(' ');
        pageErrors.push(`console.error: ${text}`);
      }
    });

    await cdp.send('Page.enable', {}, sessionId);
    await cdp.send('Runtime.enable', {}, sessionId);
    await cdp.send('DOM.enable', {}, sessionId);
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: VIEWPORTS[0],
      height: VIEWPORT_HEIGHT,
      deviceScaleFactor: 1,
      mobile: VIEWPORTS[0] < 768,
    }, sessionId);

    await cdp.send('Page.navigate', { url: `${vite.baseUrl}${ROUTE}` }, sessionId);
    await waitForOverviewMount(cdp, sessionId, pageErrors);

    assert.ok(
      mock.stats.overviewHits >= 1,
      `Expected at least 1 GET /api/v1/overview call, got ${mock.stats.overviewHits}`,
    );
    assert.equal(
      mock.stats.unexpectedRequests.length,
      0,
      `Unexpected mock API requests: ${mock.stats.unexpectedRequests.join(', ')}`,
    );

    const allFailures = [];
    for (const width of VIEWPORTS) {
      await cdp.send(
        'Emulation.setDeviceMetricsOverride',
        {
          width,
          height: VIEWPORT_HEIGHT,
          deviceScaleFactor: 1,
          mobile: width < 768,
        },
        sessionId,
      );
      await waitForStableLayout(cdp, sessionId);
      const report = await collectViewportFailures(cdp, sessionId, width);

      if (report.failures.length > 0) {
        console.error(
          `[FAIL] ${ROUTE} @ ${width}px (${report.failures.length} failure(s)):\n${formatFailures(report.failures)}`,
        );
        allFailures.push(...report.failures);
      } else {
        console.log(
          `[PASS] ${ROUTE} @ ${width}px (docScroll=${report.docDims.scrollWidth}, docClient=${report.docDims.clientWidth}, cards=${report.cardCount}, tableScrolls=${report.tableScrollCount})`,
        );
      }
    }

    if (pageErrors.length > 0) {
      throw new Error(`Page runtime/console errors detected:\n  ${pageErrors.join('\n  ')}`);
    }

    if (allFailures.length > 0) {
      throw new Error(
        `Layout regression gate failed with ${allFailures.length} assertion failure(s) across ${VIEWPORTS.length} viewports.`,
      );
    }

    console.log(
      `Layout gate PASSED across all ${VIEWPORTS.length} viewports (${VIEWPORTS.join(', ')}px) using ${path.basename(browserPath)}.`,
    );
  } finally {
    process.removeListener('SIGINT', onSignal);
    process.removeListener('SIGTERM', onSignal);
    process.removeListener('SIGHUP', onSignal);
    await cleanup();
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exitCode = 1;
});
