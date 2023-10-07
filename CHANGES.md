# PowerBox Sniffer — Changelog

---

## v20.3 — 2026-02-06

### Fixes

- Fixed `Error: <path> attribute d: Expected number, "MNaN,464LNaN,30..."` —
  Plotly charts and gauges were initialized in hidden containers (display:none)
  causing zero-width SVG paths with NaN coordinates. Now uses lazy init:
  gauges and charts are only created when their view first becomes visible.
- Added `_gaugesReady` / `_chartsReady` guards to all `Plotly.update()` calls
  so gauge updates are silently skipped until gauges exist.
- Default view always triggers `switchView()` on init (no silent fallthrough).

**Files changed:** `ui/scripts/dashboard.js`

---

## v20.2 — 2026-02-06

### Fixes

- Fixed `TypeError: Cannot read properties of undefined (reading 'add')` in
  `azPreset()` — when called from `azInit()` during DOMContentLoaded, `event.target`
  is `document` which has no `classList`. Added optional chain: `?.classList?.add()`.
- Added inline SVG favicon (⚡) to dashboard and web launcher to prevent 404.

**Files changed:** `ui/analyzer_module.py`, `ui/templates/shell.html`, `launcher_server.py`

---

## v20.1 — 2026-02-06

### Fixes

- Fixed Python detection bug in `powerbox.sh` — `find_python()` was called
  inside a `$()` subshell, so `_PYTHON` never persisted to the parent shell.
  Now called directly, storing version in `_PYTHON_VER` global.

### Web Super Launcher

- Redesigned `launcher_server.py` with full super launcher web UI and E2-CAD
  branding (logo badge in header, logo + tagline in footer).
- New tabs: **Health** (system checks, package status, disk, ports, LAN IP,
  last session), **Serial Ports** (full diagnostics table with read/write/lock/
  open tests, ModemManager warning), **Cleanup** (old logs, compression, empty
  logs, orphan reports, pycache, orphan processes — individual or bulk).
- New API endpoints: `/api/health`, `/api/serial`, `/api/cleanup/scan`,
  `/api/cleanup/run`.
- DM Sans typography, dark theme with cyan accent palette.
- Health tab auto-refreshes every 30 seconds.

**Files changed:** `powerbox.sh`, `launcher_server.py`

---

## v20.0 — 2026-02-06

### New: Super Launcher (`powerbox.sh`)

Unified entry point for the entire PowerBox Diagnostic Suite. Replaces
the need to remember which script to run and how to configure it.

#### Pre-flight health checks
Automatic startup diagnostics: Python version, package availability,
`dialout` group membership, network port conflicts, disk space, serial
port enumeration, LAN IP detection, and last session summary. All
displayed in a compact 2-line status bar on every menu redraw.

#### Quick launch modes
- **Quick Sim + Dashboard** (option 3): One-shot simulation with
  scenario picker. Auto-opens browser, Ctrl+C cleanly stops everything.
- **Quick Hardware + Dashboard** (option 4): Validates serial ports are
  present, readable, writable, and not locked before launching. Shows
  both localhost and LAN URLs.

#### Serial port management (option 5)
Full diagnostic listing of all serial ports:
- Device description and manufacturer via `udevadm`
- `/dev/serial/by-id` symlink resolution
- Read/write permission checks
- Lock detection via `fuser` with process name resolution
- Actual open/close test via `pyserial`
- ModemManager active warning
- Dialout group check
- Auto-assign offer when exactly 2 free ports detected
- Manual port assignment with immediate config save

#### Process management
- PID file tracking (`.powerbox.pid`) for launcher and all children
- Stale process detection on startup with warning
- Orphaned process finder (sniffer, flask, websocket)
- `--stop` CLI flag to kill all running instances and release ports
- `trap`-based clean shutdown of all child processes on Ctrl+C

#### Cleanup system (option 9)
Interactive cleanup menu with live scan results:
- Delete logs older than 7 days (with size preview and confirmation)
- Compress old logs to `logs/archive/YYYY-MM.tar.gz`
- Kill orphaned sniffer/server processes
- Clear `__pycache__` and `.pyc` files throughout project
- Remove empty CSV logs and orphaned HTML reports (no matching CSV)
- Full cleanup (all of the above in one pass)
- Delete ALL logs (requires typing 'DELETE' to confirm)
- Reset configuration to defaults

#### Config persistence
Settings saved to `.powerbox.conf` and auto-loaded on next launch:
serial ports, network ports, verbosity level, last mode used.
No more re-entering ports every session.

#### First-run wizard
Detects first launch (no config file, no logs). Offers guided setup:
install dependencies, detect serial ports, configure ports — then
drops into the main menu.

#### Install / Repair (option 7)
5-step interactive installer:
1. Virtual environment detection/creation
2. `pip install -r requirements.txt` with fallback strategies
3. Dialout group check and `usermod` offer
4. ModemManager detection with stop/disable offer
5. Optional udev rule installation for stable `/dev/powerbox_pb` and
   `/dev/powerbox_evic` symlinks based on USB serial numbers

#### CLI flags
Non-interactive operation for scripting and systemd:
`--sim [scenario]`, `--hw`, `--web`, `--terminal`, `--ports`,
`--cleanup`, `--stop`, `--status`, `--install`, `--help`

#### Delegated launchers
Options 1 and 2 launch the existing `launcher.sh` (terminal TUI) and
`launcher_server.py` (web GUI) unchanged. The super launcher is a thin
dispatcher — no duplicated logic.

#### Quality of life
- LAN IP displayed alongside localhost URLs
- Command history (last 5 actions shown in status bar)
- Last session summary (filename, size, message count, age)
- Port conflict resolution with kill offer
- Disk space warning when <500MB free
- Returns to menu after every action (no exit-on-finish)

**Files:** `powerbox.sh` (new)

---

---

## v10.3 — 2026-02-06

### Bug Fixes

#### Correct fix for `</script>` inside report template literal
The v10.2 fix (string concatenation with backticks: `<` + `script>`) was itself
broken: the backtick characters prematurely closed the JavaScript template
literal that wraps the report HTML, causing `SyntaxError: Unexpected end of
input`. The correct approach uses **template expression concatenation**:
`${'<'+'script>'}` and `${'</'+'script>'}`. Inside `${}`, the JS engine
evaluates the string concatenation at runtime, producing the correct `<script>`
and `</script>` tags in the generated report HTML. The HTML parser never sees a
contiguous `</script>` sequence in the source, so the dashboard's script block
is no longer prematurely terminated.

**Files:** `ui/report_module.py` — `_rptBuildHTML()`

---

---

## v10.2 — 2026-02-06

### Bug Fixes

#### ⚠️ Broken fix — `</script>` inside report template literal (see v10.3)
The `_rptBuildHTML()` function in `report_module.py` generates a standalone HTML
report document using a JavaScript template literal. That template contained a
literal `<script>` / `</script>` tag pair (for the report's scroll-spy and
navigation helpers). When the report module's JS was injected into the
dashboard's second `<script>` block (alongside analyzer and measurement modules),
the browser's HTML parser encountered the `</script>` inside the template string
and **prematurely terminated the entire script block**. This prevented all
functions from analyzer, measurement, and report modules from being defined —
manifesting as `Uncaught ReferenceError: azFeedData is not defined` on every
incoming WebSocket message.

**Fix:** Replaced the literal `<script>` and `</script>` tags inside the
template literal with string-concatenation expressions (`<` + `script>` and
`</` + `script>`). The JavaScript engine evaluates these to the correct strings
at runtime when generating reports, but the HTML parser no longer sees them as
real script-block delimiters.

**Files:** `ui/report_module.py` — `_rptBuildHTML()`

---

---

## v10.1 — 2026-02-06

### Bug Fixes

#### Dropdown button shows active sub-view
`switchView()` now updates the dropdown button text to show a breadcrumb of the
selected sub-view, e.g. `🔧 Debug › Fields ▼`. Added `_dropdownDefaults` array
mapping dropdown IDs to their default labels. Non-active dropdowns reset to
default text. Leading emoji stripped from sub-item names to avoid duplication.

**Files:** `ui/scripts/dashboard.js` — `_dropdownDefaults`, `switchView()`

---

#### CHANGES.md included in distribution package
Previously CHANGES.md was only delivered as a separate download. Now included
in the tarball alongside all other project files.

---

---

## v10.0 — 2026-02-06

### Visual & Design Polish

#### #1 — Header redesign with glassmorphism
Header now uses `backdrop-filter: blur(16px) saturate(1.2)` with semi-transparent
`--glass-bg` background variable. Provides a frosted-glass effect that shows content
scrolling underneath while keeping controls legible.

**Files:** `ui/styles/dashboard.css` — `header` rule

---

#### #2 — Card hover effects with depth
All cards, chart boxes, and diagnostic sections gain `transition` on `box-shadow`
and `border-color`. On hover: elevated shadow (`--shadow-card-hover`) and a subtle
accent-tinted border using `color-mix(in srgb, var(--accent) 25%, var(--border))`.

**Files:** `ui/styles/dashboard.css` — `.card:hover`, `.chart-box:hover`

---

#### #5 — Custom themed scrollbars
WebKit and Firefox scrollbar styling using theme variables. Track uses `--bg-dark`,
thumb uses `--border` with `--text-dim` on hover. Per-theme overrides for light.

**Files:** `ui/styles/dashboard.css` — `::-webkit-scrollbar-*`, `scrollbar-color`

---

#### #6 — New CSS design tokens
Added `--glass-bg`, `--glass-border`, `--transition-fast/med/slow`, `--shadow-card`,
`--shadow-card-hover`, `--radius-sm/md/lg` to `:root`. All new v10 components use
these tokens for consistent styling.

**Files:** `ui/styles/dashboard.css` — `:root`

---

### UX & Interaction

#### #7 — Smooth view transitions
Views now transition with `opacity` and `translateY(6px)` on enter. The `.view`
class starts at `opacity:0; transform:translateY(6px)` and `.view.active` smoothly
fades/slides in. Eliminates the hard-swap feel between tabs.

**Files:** `ui/styles/dashboard.css` — `.view`, `.view.active`

---

#### #8 — Dropdown open/close animations
Dropdown menus gain `opacity`/`transform`/`scale` transitions on open. Items also
get a subtle `padding-left` shift on hover for a "slide-in" micro-interaction.

**Files:** `ui/styles/dashboard.css` — `.nav-dropdown-content`, `.nav-dropdown-item:hover`

---

#### #9 — Settings modal animation
Modal appears with a `scale(0.95) translateY(10px) → scale(1) translateY(0)`
keyframe animation for a polished entrance.

**Files:** `ui/styles/dashboard.css` — `@keyframes modal-enter`

---

#### #10 — Toast progress bar
Each auto-dismissing toast now includes a thin progress bar (`toast-progress`) at
the bottom that shrinks over the toast duration. Uses pure CSS animation
(`@keyframes toast-progress-shrink`).

**Files:** `ui/styles/dashboard.css` — `.toast-progress`, `@keyframes toast-progress-shrink`
**Files:** `ui/scripts/dashboard.js` — `showToast()` — creates progress bar element

---

#### #12 — Skeleton loading CSS
Added `@keyframes shimmer` animation and `.skeleton`, `.skeleton-line`,
`.skeleton-card` classes for future use in loading states.

**Files:** `ui/styles/dashboard.css`

---

### New Features

#### #22 — Fullscreen mode
`toggleFullscreenMode()` toggles `fullscreen-mode` class on `<body>`, which hides
header, footer, and sidebar. A floating "Press F11 or click to exit" hint appears
in the top-right corner. F11 key is intercepted to use this custom fullscreen
instead of browser default. Fullscreen button (⛶) added to header controls.

**Files:** `ui/styles/dashboard.css` — `.fullscreen-mode`, `.fullscreen-exit-hint`
**Files:** `ui/scripts/dashboard.js` — `toggleFullscreenMode()`
**Files:** `ui/templates/body.html` — fullscreen button, exit hint div

---

#### #23 — One-click session data export
`exportSessionData()` builds a CSV from all chart buffers (V/I/P/SC/T/FSM) and
triggers a browser download. Export button (📥) added to header controls next to
pause/clear.

**Files:** `ui/scripts/dashboard.js` — `exportSessionData()`
**Files:** `ui/templates/body.html` — export button in header

---

#### #25 — Fault count badge on Debug dropdown
A `<span class="nav-badge">` is placed inside the Debug dropdown button. Updated
by `updateFaultBadge()` whenever a fault is detected. Badge uses pop animation
on count change. Hidden when count is 0.

**Files:** `ui/styles/dashboard.css` — `.nav-badge`, `@keyframes badge-pop`
**Files:** `ui/scripts/dashboard.js` — `updateFaultBadge()`, called from `handleMsg(STATUS)`
**Files:** `ui/templates/body.html` — badge span in Debug dropdown

---

#### #26 — Cache management: Clear Cache & Reload
`clearCacheReload()` removes all `pb-*` localStorage keys and forces
`window.location.reload(true)`. Button added in Settings modal under new "Cache"
section. Build stamp `v10.0` shown in status footer.

**Files:** `ui/scripts/dashboard.js` — `clearCacheReload()`
**Files:** `ui/templates/body.html` — Cache section in settings modal, build stamp

---

#### #27 — Persist field visibility, update rate, show-zero sync
`applyFieldVisibility()` now saves checkbox states to `localStorage` key
`pb-field-vis`. `loadFieldVisibility()` restores on page load.

Update rate slider saves to `pb-update-rate` on change. `loadUpdateRate()` restores
slider position and `CHART_UPDATE_INTERVAL` on page load.

Both are called from `init()` after `loadChartOptions()`.

**Files:** `ui/scripts/dashboard.js` — `applyFieldVisibility()`, `loadFieldVisibility()`,
update rate handler, `loadUpdateRate()`, `init()`

---

#### #28 — Quick Delta measurement (2-click, zero popups)
New `Δt Measure` button in measurement toolbar. Click activates quick-delta mode:

1. First click places green "A" marker (auto-labeled, no popup)
2. Second click places red "B" marker → instantly shows draggable overlay with
   `Δt`, `ΔV`, `ΔI`, `ΔP` for all visible traces
3. Esc clears the measurement and overlay

Overlay uses `backdrop-filter: blur(8px)` glassmorphism and is mouse-draggable.
The full marker system (label popup, notes, list, persistence) remains available
for advanced use.

**Files:** `ui/measurement_module.py` — `get_measurement_html()`, `get_measurement_js()`
  - Added: `mtStartQuickDelta()`, `mtHandleQuickDeltaClick()`, `mtClearQuickDelta()`
  - Modified: click handler to check `QD.active` first, Esc handler to clear overlay
**Files:** `ui/styles/dashboard.css` — `.mt-quick-delta-btn`, `.mt-delta-overlay`

---

### Theme

#### New theme: Midnight Cyan
Dark blue-black palette with cyan accent (`#22d3ee`) and pink secondary (`#f472b6`).
Includes per-theme overrides for header, dropdown, footer, and SVG glow.

Chart colors: `text: #e0f2fe, grid: #1e3a5f, plotBg: rgba(17,24,39,0.8)`.

**Files:** `ui/styles/dashboard.css` — `[data-theme="midnight"]`
**Files:** `ui/scripts/dashboard.js` — `THEME_CHART_COLORS['midnight']`
**Files:** `ui/templates/body.html` — theme swatch in settings modal

---

### Enhanced Live Indicator
The LIVE `●` indicator in the status footer gains a `connected` class with a
pulsing ring animation (`@keyframes live-pulse-ring`) when WebSocket is open.
Removed on disconnect.

**Files:** `ui/styles/dashboard.css` — `.live-indicator.connected`, `@keyframes live-pulse-ring`
**Files:** `ui/scripts/dashboard.js` — `ws.onopen`, `ws.onclose`

---

### Diagnostic Report Generator

#### #29 — Full diagnostic report (HTML + .log), 20 sections
New `📋 Report` button in header toolbar. `generateDiagReport()` collects all
live data, buffer history, timeline, and derived analytics, then generates:

- **HTML report** — opens in new browser tab with hybrid sidebar + accordion layout
  - Sticky left sidebar with scroll-spy navigation
  - 20 collapsible sections with status badges (✅⚠️❌)
  - Inline SVG sparkline charts (V/I/P/T/SC trends)
  - SVG pie charts (FSM time-in-state, message distribution)
  - SVG fault register 32-bit visualization
  - Print-friendly `@media print` rules (expand all, hide sidebar)
  - Self-contained: zero external dependencies

- **Plain-text .log** — auto-downloaded for archiving, grep, diff, bug tickets
  - Structured with box-drawing characters
  - Same 20 sections in text-table format
  - Pass/fail verdicts with ✓/✗ indicators

**20 Report Sections:**

| # | Section | Content |
|---|---------|---------|
| 1 | Session Header | Device info, FW, SN, mode, duration |
| 2 | Executive Summary | Traffic-light KPI cards |
| 3 | Fault Analysis | 32-bit register vis, LED summary, current state |
| 4 | Electrical Summary | V/I/P per-phase min/max/avg + sparklines |
| 5 | Power Quality | PF, frequency, reactive/apparent power |
| 6 | Temperature Report | T1/T2 stats, headroom, trend charts |
| 7 | FSM State Analysis | Pie chart, time-in-state table, transitions |
| 8 | Safety & Protection | IMD, RCM, proximity, relay weld, lock |
| 9 | Communication Integrity | CRC stats, error events |
| 10 | Contactor & Timeline | Cycles, ON time, FSM transitions table |
| 11 | Charging Sessions | Auto-detected from FSM, per-session stats |
| 12 | Fault Sessions | Per-fault context, severity, recovery path, MTBF |
| 13 | Anomaly Detection | Voltage sags, current spikes, phase imbalance, SC droop |
| 14 | Timing Analysis | Transitional state durations, stuck-state detection |
| 15 | Contactor Health | Cycle count, bounce detection, weld check, asymmetry |
| 16 | Supercap & Power Supply | SC voltage stats, brownout events, trend |
| 17 | Protocol Health | Message type distribution pie, missing types |
| 18 | Comparison Baseline | IEC 61851 pass/fail per parameter |
| 19 | Recommendations | Auto-generated actionable items from all findings |
| 20 | Raw Data Appendix | Event log, FSM transitions, debug raw log |

**New module:** `ui/report_module.py` — `get_report_css()`, `get_report_js()`
**Placeholders:** `%%RPT_CSS%%`, `%%RPT_JS%%` in `shell.html`
**Files:** `ui/report_module.py`, `ui/dashboard_html.py`, `ui/templates/shell.html`, `ui/templates/body.html`

---

### Version Bump

Updated version string from **v5.2** (internal) / **v6.0** (UI) to **v10.0** in:

- `ui/templates/shell.html` — page title
- `ui/templates/body.html` — header badge, help section, build stamp
- `ui/dashboard_html.py` — module docstring
- `ui/measurement_module.py` — module docstring, JS version comment
- `launcher_server.py` — console banner
- `launcher.sh` — menu banner
- `README.md` — title, features, version history, footer
- `CHANGES.md` — this entry

---

## v5.2 — 2026-02-05

### Bug Fixes

#### Initial state data discarded on connect/reconnect
`handleInitialConfig()` only processed `msg.config` (mode, ports), ignoring
the entire `msg.data` snapshot sent by the server: `last_status`, `last_meter`,
`last_temperature`, `last_version`, chart history buffers, and CRC stats. On
page refresh or opening a second tab, all gauges, sidebar, and charts started
empty and took seconds to populate.

**Fix:** `handleInitialConfig()` now hydrates all `live.*` fields from the
snapshot, populates chart buffers from history arrays, restores CRC counters,
and calls `updateStatus/updateMeter/updateTemp/updateDevice/scheduleChartUpdate`
immediately.

**File:** `ui/scripts/dashboard.js` — `handleInitialConfig()`

---

#### WebSocket URL hardcoded to `localhost`
The WS connection used `ws://localhost:${WS_PORT}`, breaking remote access when
the dashboard is served from a Raspberry Pi or lab PC and opened from another
machine.

**Fix:** Changed to `ws://${window.location.hostname || 'localhost'}:${WS_PORT}`.

**File:** `ui/scripts/dashboard.js` — `connect()`

---

#### `clearAllData()` misses `buf.fsm`
The FSM chart data array was not cleared, so after "Clear All Data" the system
chart still showed stale FSM state history.

**Fix:** Added `buf.fsm = [];` to `clearAllData()`.

**File:** `ui/scripts/dashboard.js` — `clearAllData()`

---

#### No `visibilitychange` handling
When the browser tab was backgrounded, `setInterval` timers throttle. On return,
the msg/s rate counter would spike or show stale data. If the WebSocket died
while backgrounded, reconnection timers may have stalled.

**Fix:** Added `visibilitychange` listener that resets the rate counter, refreshes
stats/footer, and triggers reconnection if WS is dead.

**File:** `ui/scripts/dashboard.js` — `init()`

---

### Security

#### No HTML escaping on protocol data in `innerHTML`
All `innerHTML` injections of protocol field names, values, hex data, and event
text had no escaping. A malformed serial frame could inject HTML/JS. Added
`escHtml()` utility and applied it to: `fmtDbgVal`, `dbgField`, raw debug log
renderer, `renderChange`, history event title, and sidebar event log.

**File:** `ui/scripts/dashboard.js`

---

### Performance

#### `updateHistoryDisplay()` full DOM rebuild on every change
`addHistoryEvent()` called `updateHistoryDisplay()` (up to 2000 event innerHTML
rebuild) on every field change, even when the History tab was hidden. At 14 msg/s
this caused constant unnecessary DOM thrash.

**Fix:** Added `_historyDirty` deferred-render pattern (same as debug raw log):
only render when `_currentView === 'history'`, flush on `switchView('history')`.

**File:** `ui/scripts/dashboard.js` — `addHistoryEvent()`, `switchView()`

---

### Version Bump

Updated version string from **v5.1** to **v5.2** in:

- `ui/templates/body.html` — header badge, help section
- `ui/dashboard_html.py` — module docstring

---

## v5.1 — 2026-02-05

### Bug Fixes

#### Debug Raw Log and Debug Fields views never populate
Both debug views (`🔧 Fields` and `📜 Raw Log`) were completely non-functional.
All 21 real-time update guards in `handleMsg()` checked
`_currentView === 'diag'` (the Diagnostics tab), but the actual view IDs are
`'debug-live'` and `'debug-raw'`. The condition was never true, so:

- The Raw Log showed "Waiting for messages..." permanently despite 14+ msg/s
  flowing through the system.
- The Fields view never received parsed field updates.
- The `switchView()` handler for `'diag'` incorrectly ran `refreshDiagPanels()`
  (which updates debug-live fields) and flushed `_debugRawDirty` (for debug-raw)
  when the user opened the unrelated Diagnostics tab.

**Fix:** Changed all 21 `handleMsg()` guards to `_currentView === 'debug-live'`,
changed the `addDebugRawEntry()` guard to `_currentView === 'debug-raw'`, and
split the `switchView()` handler into three correct branches: `'diag'` (gauge
resize only), `'debug-live'` (refresh cached field panels), and `'debug-raw'`
(flush deferred log entries).

**File:** `ui/scripts/dashboard.js` — `handleMsg()`, `addDebugRawEntry()`,
`switchView()`

---

#### Analyzer strip charts empty on first open
Plotly charts in the Analyzer view were created at page load inside a hidden
`<div>` (`display: none`), causing Plotly to assign them 0×0 pixel dimensions.
Switching to the Analyzer view only called `Plotly.update()`, which refreshes
data but does **not** recalculate layout.

**Fix:** On the first visit to the Analyzer tab, `azRebuildStrips()` is called
to fully recreate the Plotly charts now that the container has real dimensions.
Subsequent visits use `Plotly.Plots.resize()` followed by `azUpdateAllCharts()`
to avoid the overhead of a full rebuild.

**File:** `ui/scripts/dashboard.js` — `switchView()`, analyzer branch

---

#### Overview gauges render at 0×0
The six overview gauges (`g-volt`, `g-curr`, `g-pwr`, `g-sc`, `g-t1`, `g-freq`)
were initialised via `Plotly.newPlot()` inside the hidden `view-overview` div.
They are only ever updated with `Plotly.update()` (value-only, no layout
recalc), so they remained invisible or collapsed when the Overview tab was
opened.

**Fix:** Added an explicit `Plotly.Plots.resize()` call for all six gauge
elements when switching to the Overview view.

**File:** `ui/scripts/dashboard.js` — `switchView()`, overview branch

---

#### Diagnostics gauges render at 0×0
Same root cause as the overview gauges. The four diagnostic gauges (`dg-sc`,
`dg-t1`, `dg-t2`, `dg-freq`) were created hidden and never resized.

**Fix:** Added `Plotly.Plots.resize()` for all four diagnostic gauge elements
when switching to the Diagnostics view.

**File:** `ui/scripts/dashboard.js` — `switchView()`, diag branch

---

#### Theme changes not applied to main charts
`updateChartTheme()` referenced wrong element IDs: `chart-v`, `chart-i`,
`chart-p`, `chart-sys` instead of the actual IDs `ch-v`, `ch-i`, `ch-p`,
`ch-sys`. It also referenced three non-existent power-quality chart IDs
(`ch-pq-v`, `ch-pq-i`, `ch-pq-thd`). As a result, switching themes had no
effect on the four main strip charts.

**Fix:** Corrected the ID list to `['ch-v', 'ch-i', 'ch-p', 'ch-sys', 'ch-radar']`.

**File:** `ui/scripts/dashboard.js` — `updateChartTheme()`

---

### Performance

#### Removed redundant Plotly calls on hidden charts
`updateMeter()` fired five `Plotly.update()` calls on every incoming WebSocket
message — four for sparklines (`sp-v`, `sp-i`, `sp-p`, `sp-sc`) and one for
the radar chart (`ch-radar`) — regardless of whether their parent views were
visible. These charts are already properly refreshed via `Plotly.react()` in
`doChartUpdate()` (which is guarded by view-visibility checks), making the
per-message calls pure waste.

**Fix:** Removed the five redundant `Plotly.update()` calls from
`updateMeter()`. Sparkline text labels (`sp-v-val`, etc.) still update on every
message as before. Chart data continues to be updated via `Plotly.react()` in
`doChartUpdate()` when the relevant view is active.

**File:** `ui/scripts/dashboard.js` — `updateMeter()`

---

### Version Bump

Updated version string from **v5.0** to **v5.1** in:

- `ui/templates/body.html` — header badge (`<span class="version">`)
- `ui/templates/body.html` — help section intro text
- `ui/dashboard_html.py` — module docstring

---

## v5.0 — 2026-02-05

### Bug Fixes

- **Analyzer strip charts empty on first open** — Plotly charts created in
  hidden `view-analyzer` div got 0×0 dimensions; added lazy rebuild on first
  show with `Plotly.Plots.resize()` on subsequent visits.
- **Overview gauges render at 0×0** — Added explicit `Plotly.Plots.resize()`
  for all 6 overview gauges when switching to overview.
- **Diagnostics gauges render at 0×0** — Same fix for the 4 diagnostic gauges.
- **Theme changes not applied to main charts** — `updateChartTheme()` referenced
  wrong element IDs (`chart-v` instead of `ch-v`, etc.) and non-existent
  `ch-pq-*` IDs; corrected to actual IDs.

### Performance

- Removed 5 redundant `Plotly.update()` calls from `updateMeter()` (sparklines
  + radar) that fired every message even when their views were hidden.

### Version Bump

Updated version string from **v4.0** to **v5.0**.

---

## v4.0

Initial release of the patched dashboard.
