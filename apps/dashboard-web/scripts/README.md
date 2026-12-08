# Responsive Layout Regression Gate (`test:layout`)

`apps/dashboard-web/scripts/layout-check.mjs` runs a zero-dependency headless browser check against the CORTEXX dashboard Overview route (`/`) using Node.js 24 built-ins, a local Vite dev server, an in-process mock `/api/v1/overview` HTTP server, and Chrome DevTools Protocol (CDP) over native `WebSocket`.

## Usage

Run from `apps/dashboard-web`:

```bash
npm run test:layout
```

## Browser Discovery & Environment Overrides

The runner discovers a Chromium-based browser automatically in this order:

1. Environment overrides: `LAYOUT_BROWSER_PATH`, `EDGE_BIN`, `CHROME_BIN` (if set, must point to an existing executable).
2. Standard Edge and Chrome installation paths on Windows/macOS/Linux.
3. `PATH` lookup (`where.exe` / `PATHEXT` on Windows; `which` on POSIX) for `msedge`, `chrome`, `chromium`, `google-chrome`.

Example override in PowerShell:

```powershell
$env:LAYOUT_BROWSER_PATH = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npm run test:layout
```

## Viewports Covered

Each run verifies `/` at all 7 viewport widths (`height: 900`, `deviceScaleFactor: 1`, `mobile: width < 768`):

- `320px`
- `390px`
- `768px`
- `872px`
- `1024px`
- `1280px`
- `1440px`

## Asserted Invariants

After waiting for the Overview success state (`API connected`, full 40-char SHA, milestone rows rendered), `document.fonts.ready`, and two animation frames with zero geometry delta, the gate checks:

1. **No document horizontal overflow (H1)**: `documentElement.scrollWidth <= clientWidth + 1` and `body.scrollWidth <= clientWidth + 1`, without confusing local `.table-scroll` scrolling with document overflow.
2. **Table containment and local scroll reachability (H1)**: At least 3 `.table-scroll` regions exist, stay within their parent `.card` and `clientWidth + 1`, genuinely exercise horizontal scrolling on the Milestone table at `320px`, keep both first and last columns reachable via local `scrollLeft`, and maintain `overflow-x: auto | scroll`.
3. **40-character Git SHA & long repository identifier containment (H2)**: The Repository card displays the 40-character SHA, a long `branch` identifier (stress-testing wrapping), and `repository.source = 'git'` (matching the backend contract); all `<code>` elements (measured via `Range.getBoundingClientRect()` / `getClientRects()` and element bounds) and `.card` / `.grid` containers stay within card and viewport bounds.
4. **No clipped card content or horizontal overlap**: Cards do not clip content via hidden overflow, card children stay inside card bounds with non-zero size, cards with vertical overlap never overlap horizontally, and `.sidenav` does not overlap `.topbar` or `.content`.
5. **Runtime & lifecycle cleanliness**: Zero `Runtime.exceptionThrown` or `console.error` events, deterministic `/api/v1/overview` contract consumption, and automatic cleanup of CDP socket, browser/Vite process trees, mock HTTP server, and temporary `--user-data-dir`.
