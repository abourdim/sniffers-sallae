# PowerBox Diagnostic Sniffer v20.3

## EVIC ↔ Power Board Communication Analyzer

Professional diagnostic tool for real-time capture and decoding of **ALL 21 message types** in IoTecha PowerBox Level 2 AC EV chargers (firmware git-356169a4a45b).

---

## Features

- **Complete Message Decoding**: All 21 TLV message types with full field extraction
- **Real-Time HTML Dashboard**: 10+ view modes, grouped tabs, glassmorphism header, status footer
- **🔬 Analyzer Tab**: Synchronized strip charts with field correlation, markers, delta measurement, triggers, export
- **📐 Quick Delta Measurement**: 2-click instant Δt/ΔV/ΔI/ΔP with draggable overlay — no popups
- **History Tab**: Track ALL 80+ field changes with visual duration bars
- **I/O Controller**: Arduino Firmata-based relay control, pulse generator, sequences
- **PiP Camera**: Picture-in-Picture USB camera for charging surveillance
- **Toast Notifications**: Real-time alerts with progress bars, browser notifications
- **📋 Diagnostic Report**: One-click 20-section HTML+.log report — charging sessions, fault analysis, anomaly detection, IEC 61851 baseline, recommendations
- **Data Export**: One-click CSV session export from header toolbar
- **6 Themes**: GitHub Dark, Slate Pro, Industrial, Arctic, Midnight Cyan, Light
- **Fullscreen Mode**: Distraction-free dashboard for wall-mounted displays (F11)
- **Fault Badges**: Live fault count on Debug dropdown
- **Settings Persistence**: Field visibility, update rate, theme — all saved to localStorage
- **Cache Management**: Clear Cache & Reload button in Settings
- **Custom Scrollbars**: Theme-aware styled scrollbars across all views
- **View Transitions**: Smooth fade/slide animations between views
- **Interactive Menu Launcher**: Easy-to-use bash menu for all operations
- **Simulation Mode**: Test without hardware using realistic scenarios
- **10 Pre-built Scenarios**: Power failure, ground fault, overcurrent, and more
- **Real-Time Console**: Colored output, change detection, trend indicators
- **Comprehensive Logging**: .log (human-readable) + .csv (machine-parseable)
- **HTML Reports**: Interactive Plotly.js charts, fault timeline, health score
- **Statistics Engine**: Message rates, fault tracking, anomaly detection
- **Log Analyzer**: Post-mortem analysis with anomaly detection & charging session detection
- **Log Comparison Tool**: Compare two sessions side-by-side
- **Thread-Safe Processing**: Lock-protected data pipeline with O(1) deque buffers
- **Memory-Bounded Buffers**: Automatic trimming prevents unbounded growth
- **Accessibility**: Keyboard navigation (1-5, A, H), ARIA landmarks, focus indicators, skip link
- **Modular Architecture**: CSS, HTML, JS split into separate files — safe to edit, diff, and lint
- **Light Theme Polish**: Properly themed LEDs, fault bits, cards, and debug panels

---

## Project Structure

```
powerbox_sniffer/
├── core/                    # Core sniffer modules
│   ├── sniffer.py           # Main application
│   ├── message_decoder.py   # Protocol decoder (21 message types)
│   ├── slip_decoder.py      # SLIP framing & CRC
│   ├── constants.py         # Protocol constants & enums
│   └── statistics_engine.py # Statistics collection
│
├── ui/                      # User interface modules
│   ├── dashboard_html.py    # Assembler — reads components, returns HTML
│   ├── styles/
│   │   └── dashboard.css    # All dashboard CSS (2,700 lines)
│   ├── templates/
│   │   ├── shell.html       # HTML skeleton with placeholders
│   │   └── body.html        # Header, views, PiP camera HTML
│   ├── scripts/
│   │   └── dashboard.js     # All dashboard JavaScript (4,000 lines)
│   ├── analyzer_module.py   # Analyzer tab (strip charts, correlation)
│   ├── console_logger.py    # Console output & file logging
│   └── websocket_server.py  # Real-time data streaming
│
├── tools/                   # Analysis tools
│   ├── log_analyzer.py      # CSV log analysis
│   ├── log_compare.py       # Compare two logs
│   ├── report_generator.py  # HTML report generation
│   └── scenarios.py         # Test scenarios (10 built-in)
│
├── hardware/                # Hardware interfaces
│   └── arduino_bridge.py    # Arduino I/O controller
│
├── docs/                    # Documentation (HTML)
├── logs/                    # Log files (auto-created)
├── reports/                 # Generated reports (auto-created)
│
├── launcher.sh              # Terminal menu launcher
├── launcher_server.py       # Web launcher
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Installation](#installation)
3. [Interactive Launcher](#interactive-launcher)
4. [Log Analysis Tools](#log-analysis-tools)
5. [Command Line Options](#command-line-options)
6. [Real-Time Dashboard](#real-time-html-dashboard-v100)
7. [🔬 Analyzer Tab](#-analyzer-tab)
8. [History Tab](#history-tab)
9. [I/O Controller](#io-controller)
10. [PiP Camera](#pip-camera)
11. [Simulation Mode](#simulation-mode)
12. [Scenarios](#scenarios)
13. [How the Simulator Works](#how-the-simulator-works)
14. [Generated Files](#generated-files)
15. [Message Types](#message-types-21-total)
16. [Keyboard Shortcuts](#keyboard-shortcuts)
17. [What's New in v20.0](#whats-new-in-v200)
18. [Troubleshooting](#troubleshooting)
19. [Files Reference](#files-reference)

---

## Quick Start

```bash
# Extract and install
unzip powerbox_sniffer.zip
cd powerbox_sniffer
pip install flask pyserial websockets

# Option 1: Web Launcher (Recommended)
python launcher_server.py
# Opens http://localhost:8080 automatically

# Option 2: Terminal Menu
./launcher.sh

# Option 3: Command Line
python core/sniffer.py --simulate --websocket
# Open: http://localhost:8766
```

---

## Interactive Launcher

Two launcher options are available:

### Option 1: Web Launcher (Recommended)

```bash
python launcher_server.py
```

Opens a modern web interface at `http://localhost:8080` with:

- **Live Sniffer Control** - Start/stop simulation or hardware mode
- **Log Analysis** - Visual file browser, one-click analysis
- **Log Comparison** - Side-by-side file selection
- **Embedded Dashboard** - View real-time data in same window
- **Results Viewer** - Tabbed HTML report viewer
- **Settings** - Persistent configuration

### Option 2: Terminal Menu

```bash
./launcher.sh
```

### Main Menu (Terminal)

```
╔═══════════════════════════════════════════════════════════════════╗
║              ⚡ PowerBox Diagnostic Sniffer v3.9.0 ⚡              ║
╚═══════════════════════════════════════════════════════════════════╝

  Live Sniffing:
  1) Run Simulation
  2) Run Scenario          → Select from 10 scenarios
  3) Run with Hardware
  4) Launch Dashboard Only

  Log Analysis:
  5) Analyze Log File      → Full analysis + HTML report
  6) Compare Two Logs      → Side-by-side comparison

  7) Settings              → Serial ports, verbosity
  8) View Documentation    → README, message types, shortcuts
  9) View Log Files        → Recent logs, reports, cleanup
  i) Install Dependencies

  0) Exit
```

### Run Options

When selecting simulation or scenario, you can choose:
- **Console only**: No dashboard
- **With Dashboard**: Start WebSocket server
- **Dashboard + Browser**: Auto-open browser

---

## Log Analysis Tools

### Log Analyzer (`log_analyzer.py`)

Analyze a single CSV log file with full statistics, anomaly detection, and charging session detection.

```bash
# Full summary to console
python log_analyzer.py session.csv

# Generate interactive HTML report
python log_analyzer.py session.csv --html report.html

# Find specific events
python log_analyzer.py session.csv --find faults
python log_analyzer.py session.csv --find state-changes
python log_analyzer.py session.csv --find crc-errors
python log_analyzer.py session.csv --find anomalies
python log_analyzer.py session.csv --find sessions

# Quick stats only
python log_analyzer.py session.csv --stats-only
```

#### Analysis Features

| Feature | Description |
|---------|-------------|
| **Session Overview** | Duration, message count, rate |
| **Message Breakdown** | Count by type, percentage |
| **CRC Status** | Valid/errors, error rate |
| **FSM States** | Transitions, time in each state |
| **Fault Analysis** | Fault counts, timeline |
| **Electrical Stats** | Min/max/avg/σ for V, I, P, f |
| **Temperature** | Min/max/avg for sensors |
| **Anomaly Detection** | Gaps, out-of-range values, CRC bursts |
| **Charging Sessions** | Auto-detect sessions, energy delivered |

#### Anomaly Detection

| Anomaly Type | Trigger |
|--------------|---------|
| `DATA_GAP` | Time between messages > 500ms |
| `VOLTAGE_ANOMALY` | Voltage outside 200-260V |
| `FREQUENCY_ANOMALY` | Frequency outside 49-51Hz |
| `TEMP_ANOMALY` | Temperature outside 0-80°C |
| `CRC_BURST` | 3+ CRC errors within 5 seconds |
| `RAPID_STATE_CHANGE` | 5+ FSM changes in 10 seconds |

#### Charging Session Detection

Automatically detects charging sessions by FSM state transitions:
- **Start**: NORM → CHARGING_MAIN or CHARGING_AUX
- **End**: CHARGING_* → NORM, FAULT, or log end

Per session reports:
- Start/end time and duration
- Peak current and power
- Energy delivered (Wh/kWh)
- End reason (normal/fault/log_end)

---

### Log Comparison (`log_compare.py`)

Compare two CSV log files side-by-side with tolerance checking.

```bash
# Basic comparison
python log_compare.py baseline.csv test.csv

# Generate HTML comparison report
python log_compare.py baseline.csv test.csv --html comparison.html

# Custom tolerances
python log_compare.py v1.csv v2.csv -t voltage=2.0 -t current=0.5 -t power=50
```

#### Comparison Features

| Feature | Description |
|---------|-------------|
| **Session Overview** | Duration, messages, CRC errors |
| **FSM Comparison** | State durations, missing states |
| **Fault Comparison** | Faults only in A, only in B |
| **Electrical Comparison** | Averages with tolerance check |
| **Overlaid Charts** | Visual comparison in HTML report |

#### Default Tolerances

| Parameter | Tolerance |
|-----------|-----------|
| Voltage | ±5.0V |
| Current | ±1.0A |
| Power | ±100W |
| Frequency | ±0.1Hz |
| Temperature | ±5.0°C |

---

## Installation

### Using Shell Script (Recommended)

```bash
./powerbox_sniffer.sh install
```

This will:
- Install Python dependencies (pyserial, websockets)
- Add user to `dialout` group for serial port access
- Create necessary directories

### Manual Installation

```bash
pip install pyserial websockets
sudo usermod -a -G dialout $USER
# Log out and back in for group change
```

---

## Command Line Options

### Main Script (sniffer.py)

```
usage: sniffer.py [options]

PowerBox Diagnostic Sniffer - EVIC ↔ Power Board Communication Monitor

options:
  -h, --help            Show help message and exit
  
Serial Ports:
  --pb-port, -p PORT    Serial port for Power Board TX line (PB → EVIC)
  --evic-port, -e PORT  Serial port for EVIC TX line (EVIC → PB)

Simulation:
  --simulate, -s        Run in simulation mode with fake data
  --scenario, -c NAME   Use specific simulation scenario
  --list-scenarios      List available scenarios and exit

Output:
  --verbosity, -v {0,1,2,3}
                        Verbosity level:
                        0 = quiet (faults only)
                        1 = normal (changes + faults)
                        2 = verbose (all messages)
                        3 = debug (raw hex)
  --log-path, -l PATH   Base path for log files (default: auto-generated)

Dashboard:
  --websocket, -w       Enable WebSocket server for real-time HTML dashboard
  --ws-port PORT        WebSocket server port (default: 8765)
```

### Examples

```bash
# Simulation with verbose output
python3 sniffer.py --simulate -v 2

# Simulation with specific scenario
python3 sniffer.py --simulate --scenario ground_fault

# Simulation with dashboard
python3 sniffer.py --simulate --scenario normal --websocket

# Hardware with dashboard
python3 sniffer.py -p /dev/ttyUSB0 -e /dev/ttyUSB1 --websocket

# List scenarios
python3 sniffer.py --list-scenarios

# Custom log path
python3 sniffer.py --simulate -l /home/user/logs/powerbox
```

### Shell Script (powerbox_sniffer.sh)

```bash
./powerbox_sniffer.sh <command> [options]

Commands:
  install     Install dependencies and setup permissions
  run         Run the sniffer (passes all options to sniffer.py)
  help        Show help message

Examples:
  ./powerbox_sniffer.sh install
  ./powerbox_sniffer.sh run --simulate
  ./powerbox_sniffer.sh run --simulate --scenario power_failure --websocket
  ./powerbox_sniffer.sh run -p /dev/ttyUSB0 -e /dev/ttyUSB1 -w
```

---

## Real-Time HTML Dashboard v3.13

The sniffer includes a comprehensive WebSocket-based real-time dashboard with **10 view modes**, **ALL data fields monitored**, and a clean **two-row header with grouped tabs**.

### New in v3.13
- **🏷 Analyzer State Names**: FSM, socket lock, proximity, and fault strips show firmware enum names (e.g. `CHARGING_MAIN`, `LOCKED`, `R220_32A`) on Y-axis ticks and tooltips instead of raw integers
- **📡 Mode & Ports in Footer**: Footer shows `Mode: HW` or `Mode: SIM (scenario)` and serial ports (`PB: /dev/ttyUSB0  EVIC: /dev/ttyUSB1` or `PB: SIM  EVIC: SIM`), sent via config in WS initial message
- **🔌 Footer WS Status Fix**: Footer connection indicator now correctly updates (`WS: Connected` / `WS: Disconnected`) — was permanently stuck on "Offline"
- **⚙ Firmware Alignment Fixes**: Meter type UNKNOWN mapping corrected (0→UNDEFINED_0, 7→UNKNOWN), ATM90E32AS v2 decoder now extracts temperature + EMM state registers, meter live data dispatch uses `meter_type` from METER_INFO instead of fragile size heuristic

### New in v3.11
- **🔬 Analyzer tab**: Synchronized strip charts for multi-field correlation
- **Live + Offline modes**: Analyze live data or load CSV files
- **Markers & Delta**: Annotate and measure time/value differences
- **Trigger alerts**: Auto-highlight when values cross limits
- **Event log**: State changes, faults, triggers with click-to-jump
- **Export**: PNG, CSV, clipboard report
- **📥 Chart CSV Export**: Export voltage/current/power/temp data from main Charts view
- **🔔 Toast Notifications**: Fault alerts, connection status, browser notifications
- **♿ Accessibility**: Keyboard nav (1-5, A, H), ARIA landmarks, skip link, focus indicators
- **🏗 Architecture Split**: Monolith → separate CSS/HTML/JS files (safe editing, proper linting)
- **🎨 Light Theme Polish**: LEDs, fault bits, cards, debug panels properly themed
- **16 bug fixes**: Critical FSM, decoder, threading, memory fixes
- **Thread-safe deque buffers**: O(1) append/evict, lock-protected reads
- **JSON.parse error boundary**: Malformed WS messages no longer crash the feed
- **requestAnimationFrame**: Chart redraws sync with browser paint cycle
- **Port reuse**: Dashboard survives restart without port conflicts
- **Proper signal handling**: Clean shutdown on Ctrl+C

### Launch Dashboard

```bash
# Via launcher
./launcher.sh → 4) Launch Dashboard Only

# Via command line
python core/sniffer.py --simulate --websocket
# Open: http://localhost:8766
```

### Header Layout (NEW in v3.9)

Two-row header with grouped tabs:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [E2-CAD] ⚡ PowerBox Dashboard v3.13                          [▶][🗑][⚙]        │
├─────────────────────────────────────────────────────────────────────────────────┤
│ ┌MONITOR──────────────────┐ ┌DEBUG──────────────┐ ┌CONTROL───┐ ┌INFO┐   [+][-]│
│ │Overview│Charts│3-Phase  │ │History│Diag│Fields│ │I/O │ Cam │ │Help│         │
│ │Timeline│🔬 Analyzer     │ │Raw                │ │          │ │    │         │
│ └────────────────────────┘ └───────────────────┘ └──────────┘ └────┘         │
├─────────────────────────────────────────────────────────────────────────────────┤
│                              CONTENT                                            │
├─────────────────────────────────────────────────────────────────────────────────┤
│ ● LIVE │ Rate: 8.0 msg/s │ CRC: 4500 OK  0 Err │ Session: 00:15:32 │ Online    │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Tab Groups

| Group | Tabs | Color | Purpose |
|-------|------|-------|---------|
| **MONITOR** | Overview, Charts, 3-Phase, Timeline, **Analyzer** | Blue | Real-time data viewing & correlation |
| **DEBUG** | History, Diag, Fields, Raw | Purple | Troubleshooting & analysis |
| **CONTROL** | I/O, Cam | Orange | Hardware interaction |
| **INFO** | Help | Gray | Documentation |

### Header Controls

| Control | Description |
|---------|-------------|
| **[▶/⏸]** | Pause/Resume updates |
| **[🗑]** | Clear ALL data (charts, history, debug, timeline) |
| **[⚙]** | Settings / Field selector |
| **[+][-][⟲]** | Zoom in/out/reset charts |
| **[⏱]** | Update rate slider (100ms - 2000ms) |

### Status Footer

Always visible at bottom:

| Item | Description |
|------|-------------|
| **● LIVE** | Blinks green when data refreshes |
| **Rate** | Message rate (msg/s) |
| **CRC** | OK count / Error count |
| **Session** | Session duration (HH:MM:SS) |
| **Online/Offline** | Connection status |

### View Modes (10 Total)

| Mode | Description | Best For |
|------|-------------|----------|
| **Overview** | Gauges, sparklines, LED panel | Quick status check |
| **Charts** | Line charts with history (default) | Trend analysis |
| **3-Phase** | Phase balance bars + radar chart | Phase imbalance detection |
| **Timeline** | FSM state timeline with zoom & hover | Session analysis |
| **🔬 Analyzer** | **Synchronized strip charts, multi-field correlation** | **Cross-signal debugging** |
| **📜 History** | **ALL field changes with visual bars** | **Ultimate debugging** |
| **⚠ Diag** | Fault LEDs, safety status, system gauges | Troubleshooting faults |
| **🔧 Fields** | ALL decoded fields from all 21 message types | Protocol analysis |
| **Raw** | Raw hex log with filters, export | Deep debugging |
| **🎛️ I/O** | Arduino relay control, pulse generator | Hardware testing |
| **📷 Cam** | Picture-in-Picture camera toggle | Visual monitoring |
| **❓ Help** | Documentation & protocol reference | Learning |

### 🔬 Analyzer Tab - Multi-Field Correlation

The Analyzer is a synchronized strip chart viewer for correlating multiple fields in real-time or offline. It works like a logic analyzer / oscilloscope for protocol data.

#### Layout

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  Fields          │  ⏸  │ 🔍+ 🔍− ⟲  │ 📌 📏 📊 ⚡ │ 📋 │ 📸 💾 📋 │ 🌙 ⛶  │
│ ──────────────── │─────────────────────────────────────────────────────────────│
│ ● LIVE           │  Voltage L1/L2/L3 (V)           min:229.1 avg:230.2 max:231 │
│                  │  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌  │
│ ⚡ Electrical    │ ─────────────────────────────────────────────────────────── │
│  ☑ Voltage L1   │  Current L1/L2/L3 (A)                                       │
│  ☑ Voltage L2   │  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌  │
│  ☑ Voltage L3   │ ─────────────────────────────────────────────────────────── │
│  ☑ Current L1   │  FSM State                                                  │
│  ☐ Active Power │  ▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊  │
│  ...             │ ─────────────────────────────────────────────────────────── │
│ 🖥 System       │  Contactors L1N/L2L3                                        │
│  ☑ Supercap     │  ▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊▊  │
│  ☐ Temp 1       │───────────────────────────────────────────────────────────── │
│ 🔲 Digital      │  06:22:31.778 — 06:23:45.012 (73.2s) | Scroll=zoom          │
│ ──────────────── │─────────────────────────────────────────────────────────────│
│ 📁 Load CSV     │                                                              │
│ 📡 Go Live      │                                                              │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Modes

| Mode | Description |
|------|-------------|
| **● LIVE** | Streams from WebSocket in real-time, auto-scrolls |
| **⏸ PAUSED** | Freezes live view for inspection |
| **📁 OFFLINE** | Loads a saved CSV log file for post-session analysis |

#### Available Fields (19 Total)

| Group | Fields |
|-------|--------|
| **⚡ Electrical** | Voltage L1/L2/L3, Current L1/L2/L3, Active Power, Power Factor, Frequency |
| **🖥 System** | Supercap Voltage, Temp 1, Temp 2, RCM |
| **🔲 Digital** | FSM State, Contactor L1N, Contactor L2L3, Fault Code, Socket Lock, Proximity |

Related fields automatically share the same strip (e.g., Voltage L1/L2/L3 on one chart).

#### Presets

| Preset | Fields |
|--------|--------|
| **⚡ Electrical** | Voltage L1/L2/L3, Current L1/L2/L3, Active Power, Frequency |
| **🌡 Thermal** | Temp 1, Temp 2, Supercap |
| **🔲 Digital** | FSM State, Contactor L1N, Contactor L2L3, Fault Code |
| **🔌 Charging** | Voltage L1, Current L1, Active Power, FSM, Contactors, Supercap, Frequency |
| **📋 Full** | All 19 fields |
| **✕ Clear** | None |

#### Zoom & Navigation

| Action | Mouse | Keyboard |
|--------|-------|----------|
| **Zoom in** | Scroll up | `+` or `=` |
| **Zoom out** | Scroll down | `-` |
| **Select range** | Click + drag | — |
| **Pan left** | — | `←` |
| **Pan right** | — | `→` |
| **Reset zoom** | — | `Home` |

All strips zoom and pan together (synchronized time axis).

#### Analysis Tools

| Tool | Shortcut | Description |
|------|----------|-------------|
| **📌 Marker** | `M` | Click anywhere to drop a named marker (vertical line across all strips) |
| **📏 Delta** | `D` | Click two points to see Δt and Δvalue for all visible fields |
| **📊 Stats** | `S` | Show min/avg/max overlay on each strip for the visible time range |
| **⚡ Triggers** | `T` | Auto-highlight when values cross defined limits |

#### Trigger Limits

| Field | Min | Max |
|-------|-----|-----|
| Voltage L1/L2/L3 | 207V | 253V |
| Frequency | 49.5Hz | 50.5Hz |
| Supercap | 22V | 30V |
| Temp 1/Temp 2 | −10°C | 70°C |

When enabled, trigger crossings appear as events in the Event Log and as dashed limit lines on strips.

#### Event Log

Toggle with `E` or the 📋 Events button. Shows:
- **State changes**: FSM transitions
- **Faults**: Fault code activations
- **Triggers**: Limit crossings
- **Markers**: User annotations

Click any event to jump the view to that timestamp.

#### Export

| Button | Shortcut | Output |
|--------|----------|--------|
| **📸** | — | PNG image per strip |
| **💾** | — | CSV of the visible time range |
| **📋** | — | Text report copied to clipboard (stats, markers, events) |

#### Resizable Strips

- **Drag handle** between strips to resize height
- **Double-click** strip header to collapse/expand
- **⛶ button** on strip header for per-strip fullscreen

#### Other Controls

| Control | Shortcut | Description |
|---------|----------|-------------|
| **Pause** | `Space` | Toggle live data pause |
| **Theme** | `L` | Toggle dark/light theme |
| **Fullscreen** | `F` | Toggle analyzer fullscreen |
| **Preset 1-5** | `1`-`5` | Quick-switch presets |
| **Escape** | `Esc` | Exit fullscreen/marker/delta mode |

#### CSV Offline Mode

1. Click **📁 Load CSV** in the sidebar
2. Select a `.csv` file saved by the sniffer
3. Mode switches to **📁 OFFLINE** — full zoom/pan over entire session
4. Click **📡 Go Live** to return to live WebSocket mode

The CSV parser reads the standard sniffer CSV format (columns: `timestamp_iso`, `fsm_state`, `voltage_l1`, etc.).

---

### History Tab - Ultimate Debugging Tool

The most powerful debugging feature - tracks ALL 80+ field changes with visual timeline.

#### View Modes
| Mode | Description |
|------|-------------|
| **Unified** | All changes in chronological order (newest first), correlated events grouped |
| **Grouped** | Changes organized by category (FSM, Contactors, Faults, etc.) |
| **Correlation** | Only moments where multiple fields changed together |
| **Faults Only** | Focus on fault events with before/after context |

#### Features
| Feature | Description |
|---------|-------------|
| **80+ fields tracked** | Every STATUS, COMMAND, METER, TEMP field |
| **Visual duration bars** | See how long each state lasted |
| **Newest first** | Latest events always at top |
| **Correlation view** | See what changed together (cause → effect) |
| **Fault analysis** | Before/after context for fault events |
| **Playback controls** | Step through events, play/pause, speed control |
| **Time filters** | Last 1m, 5m, 15m, or all |
| **Search** | Find specific fields or values |
| **Markers** | Add user annotations at any point |
| **Export** | JSON/CSV export for analysis |
| **Mini timeline** | Quick overview of FSM, contactors, faults |

#### Tracked Fields (80+)

| Category | Fields |
|----------|--------|
| FSM & State | fsm_state, ready |
| Contactors | l1_n, l2_l3, ds, hold, chp_out, weld_out, rcm_test |
| Socket | lock_state, lock_command, sense_enable |
| Faults | fault_code, severity, bits, relay_weld |
| IMD/RCM | imd_state, test_state, rcm_value |
| Limits | hard, soft, aux, proximity |
| Inputs | fault_reset, main_enable, aux_enable, user_button |
| Phase | phase_map, 3_phase_mode |
| Signals | in_chp, day_night, fuse_sense, plug_sense |
| Commands | cont_en, socket, max_current, phase_map |
| Meter | voltage, current, power, frequency, PF |
| Temperature | temp1, temp2 |

#### Thresholds (for high-frequency fields)
| Field | Threshold |
|-------|-----------|
| Voltage | ±5V |
| Current | ±0.5A |
| Power | ±100W |
| Frequency | ±0.2Hz |
| Temperature | ±1°C |

### Timeline Features

The Timeline view includes:

| Feature | Description |
|---------|-------------|
| **State Labels** | FSM state name shown inside each segment |
| **14 Distinct Colors** | Each FSM state has unique color |
| **Zoom Controls** | 🔍+ Zoom In, 🔍− Zoom Out, ⟲ Fit |
| **Horizontal Scroll** | Scroll through zoomed timeline |
| **Hover Popup** | Shows state name + duration on hover |
| **Legend** | Color key for all FSM states + contactors |

### Debug Tabs (NEW in v3.5)

Two new tabs for complete protocol visibility:

#### 🔧 Debug Live
All decoded fields from **21 message types**:
- FSM STATE: Current state, inputs, outputs, signals, history
- FAULTS & ERRORS: Fault code, bits, IMD, RCM, weld, CRC
- METER VALUES: V, I, P, Q, S, PF, Energy, Frequency, Temperature
- TX→ COMMAND: All command fields
- RX← STATUS: All 45 status fields
- RX← TEMPERATURE, VERSION, METER_INFO, METER_COEFS, DEBUG
- RX← RT_CONFIG, NVM_INFO, PEN_INFO, TIC_DATA
- CALIBRATION (5 types), GRIDCODES (2 types)
- TX→ MB_WATCHDOG, SERVICE_COMMAND

#### 📜 Debug Raw
Raw hex message log with:
- Direction filters (TX→ / RX←)
- Message type filters
- CRC status highlighting
- Copy All / Export JSON / Export CSV

### All Monitored Data

#### Electrical (from METER_LIVE_DATA)
| Field | Description |
|-------|-------------|
| Voltage L1/L2/L3 | 3-phase voltage |
| Current L1/L2/L3 | 3-phase current |
| Active Power (P) | Real power (W) - total and per phase |
| Reactive Power (Q) | Reactive power (VAR) - total and per phase |
| Apparent Power (S) | Apparent power (VA) - total and per phase |
| Power Factor | Total and per phase |
| Frequency | Grid frequency (Hz) |
| Energy | Forward/Reverse active & reactive (Wh) |

#### Status (from STATUS)
| Field | Description |
|-------|-------------|
| FSM State | State machine state |
| Supercap Voltage | Backup capacitor voltage |
| Current Limits | Hard, Soft, Aux limits |
| Contactors | L1/N, L2/L3 state |
| Socket Lock | Lock state and sense |
| Fault Code | Active fault code |
| Fault Bits | 32-bit fault register |
| Proximity | Cable current rating |
| IMD State | Insulation monitor |
| RCM Value | Residual current (mA) |
| Tick/Uptime | System uptime |

#### Temperature (from TEMPERATURE)
| Field | Description |
|-------|-------------|
| Temp 1 | Temperature sensor 1 (°C) |
| Temp 2 | Temperature sensor 2 (°C) |

#### Device (from VERSION)
| Field | Description |
|-------|-------------|
| Firmware | Git version hash |
| Serial Number | Device serial |
| Board Revision | Hardware revision |

### Visualization Types

| Type | Count | Description |
|------|-------|-------------|
| Gauges | 10 | Circular dials with color zones |
| Sparklines | 4 | Mini inline trend charts |
| Status LEDs | 12 | Charging, Ready, Connected, Fault, etc. |
| Fault LEDs | 12 | Overcurrent, Overvoltage, Ground, etc. |
| I/O LEDs | 12 | Relay, RCM Test, CHP, Inputs |
| Line Charts | 4 | Voltage, Current, Power, System |
| Phase Bars | 9 | Voltage, Current, Power per phase |
| Radar Chart | 1 | 3-phase voltage balance |
| Fault Bits | 32 | Individual bit display |

### Chart Features

| Feature | Description |
|---------|-------------|
| **Dark Theme** | Professional dark styling |
| **Min/Max Labels** | Shows ▲max and ▼min on charts |
| **Scroll Zoom** | Mouse wheel to zoom |
| **Mode Bar** | Zoom, Pan, Reset buttons on hover |
| **Fill Areas** | Semi-transparent fill under lines |
| **Threshold Lines** | Warning levels on Supercap chart |

### Field Selector (⚙ Button)

Click **⚙** to open the field selector:

```
┌──────────────────────────────────────────────────────────────┐
│ ⚙ Field Selection                                            │
├──────────────────────────────────────────────────────────────┤
│ Sidebar Fields                              [All] [None]     │
│ ☑ Voltage ☑ Current ☑ Power ☑ Frequency ...                 │
├──────────────────────────────────────────────────────────────┤
│ Chart Data                                  [All] [None]     │
│ ☑ Voltage ☑ Current ☑ Power ☑ Energy ...                    │
├──────────────────────────────────────────────────────────────┤
│ Diagnostics Fields                          [All] [None]     │
│ ☑ Fault Register ☑ Safety ☑ Gauges ...                      │
├──────────────────────────────────────────────────────────────┤
│  [Clear All]      [Select All]      [Apply & Close]          │
└──────────────────────────────────────────────────────────────┘
```

| Button | Action |
|--------|--------|
| **[All]** | Select all fields in section |
| **[None]** | Clear all fields in section |
| **[Clear All]** | Clear ALL fields |
| **[Select All]** | Select ALL fields |

### Diagnostics View (Enhanced)

The Diagnostics view is designed for troubleshooting and includes:

1. **Fault Register**
   - Hex display (0x00000000)
   - 32-bit visual display
   - 12 fault LEDs with names

2. **Safety Status**
   - IMD State
   - RCM Value (mA)
   - Proximity (cable rating)
   - Socket Lock
   - Relay Weld detection
   - PE/Ground status

3. **System Gauges**
   - Supercap Voltage (with thresholds)
   - Temperature 1
   - Temperature 2
   - Grid Frequency

4. **Power Quality**
   - Active Power (W)
   - Reactive Power (VAR)
   - Apparent Power (VA)
   - Power Factor
   - Frequency

5. **Raw I/O Status**
   - Output LEDs: Relays, RCM Test, CHP, Weld, DS
   - Input LEDs: CHP, Day/Night, Fuse, Plug, Key, User

### Performance Tips

| Tip | Description |
|-----|-------------|
| **Increase update interval** | Slide to 1000-2000ms for better responsiveness |
| **Pause when analyzing** | Click ⏸ to freeze all updates |
| **Use zoom buttons** | [+][−][⟲] instead of mouse drag |
| **Clear old data** | Click 🗑 to reset buffers if sluggish |
| **Hide unused fields** | Use ⚙ selector to reduce rendering |

### Ports

| Port | Service |
|------|---------|
| 8765 | WebSocket data stream |
| 8766 | HTTP dashboard server |

---

## I/O Controller

The I/O Controller tab provides Arduino Firmata-based hardware control directly from the dashboard.

### Requirements

- **Browser**: Chrome 89+ or Edge 89+ (WebSerial API required)
- **Arduino**: Mega (or Uno) with StandardFirmata firmware
- **Baud Rate**: 57600 (Firmata default)

### Arduino Setup

```bash
# Upload StandardFirmata
Arduino IDE → File → Examples → Firmata → StandardFirmata → Upload
```

### Pin Mapping

| Function | Pin | Dashboard Label |
|----------|-----|-----------------|
| Relay 1 | D7 | K1 |
| Relay 2 | D6 | K2 |
| Relay 3 | D5 | K3 |
| Relay 4 | D4 | K4 |
| Input 1 | D8 | IN1 |
| Input 2 | D9 | IN2 |
| Input 3 | D10 | IN3 |
| Input 4 | D11 | IN4 |
| Analog 0 | A0 | A0 |
| Analog 1 | A1 | A1 |
| Analog 2 | A2 | A2 |
| Analog 3 | A3 | A3 |

### Features

| Feature | Description |
|---------|-------------|
| **Relay Control** | Toggle K1-K4, All ON/OFF buttons |
| **Logic Inversion** | Toggle for Active LOW/HIGH relay modules |
| **Digital Inputs** | Real-time LED indicators for IN1-IN4 |
| **Analog Inputs** | Voltage display with progress bars (0-5V) |
| **Pulse Generator** | Single, Repeat, Toggle modes with timing control |
| **Sequence Builder** | Chain relay actions with delays |
| **Quick Macros** | Pre-built test sequences |

### Relay Logic Inversion

Most relay modules are **Active LOW** (LOW signal = relay ON). The dashboard includes an inversion toggle:

| Setting | ON Action | OFF Action | Use Case |
|---------|-----------|------------|----------|
| ☑️ Invert (default) | Send LOW | Send HIGH | Most relay modules |
| ☐ Normal | Send HIGH | Send LOW | Active HIGH modules |

### Pulse Generator Modes

| Mode | Description |
|------|-------------|
| **Single** | One ON→OFF pulse |
| **Repeat** | Multiple pulses (1-1000 or ∞) |
| **Toggle** | Flip current relay state |

### Quick Macros

| Macro | Action |
|-------|--------|
| 🔌 Contactor Test | K1 ON → 500ms → K2 ON → 1s → All OFF |
| 🔒 Lock Cycle | K3 ON → 2s → K3 OFF |
| 💡 Blink All | Flash all relays 5× |
| 🌊 Cascade | K1→K2→K3→K4 wave |

### Connecting

1. Click **🎛️ I/O Control** tab
2. Click **🔌 Connect** button
3. Select Arduino port from browser dialog
4. Status shows **● Connected**

---

## PiP Camera

Picture-in-Picture floating camera widget for charging surveillance.

### Features

| Feature | Description |
|---------|-------------|
| **Draggable** | Move anywhere on screen |
| **Resizable** | 200×180 to 800×600 pixels |
| **Camera Selection** | Choose from multiple USB cameras |
| **Snapshot** | Save PNG image |
| **Recording** | Record WebM video |
| **Flip** | Horizontal/vertical mirror |
| **Minimize** | Collapse to floating icon |
| **Fullscreen** | Expand to full screen |

### Controls

| Button | Action |
|--------|--------|
| 📷 | Toggle camera panel |
| [─] | Minimize to icon |
| [□] | Fullscreen |
| [✕] | Close |
| [📸] | Take snapshot |
| [⏺] | Start/stop recording |
| [↔] | Flip horizontal |
| [↕] | Flip vertical |

### Usage

1. Click **📷** button in dashboard header
2. Allow camera permission when prompted
3. Select camera from dropdown (if multiple)
4. Drag title bar to reposition
5. Drag corners/edges to resize

---

## Simulation Mode

Simulation mode generates realistic PowerBox traffic for testing without hardware.

### Basic Simulation

```bash
# Random simulation (no scenario)
./powerbox_sniffer.sh run --simulate

# With specific scenario
./powerbox_sniffer.sh run --simulate --scenario normal
```

### Simulation vs Scenario

| Mode | Command | Behavior |
|------|---------|----------|
| Random | `--simulate` | Random state changes, occasional faults |
| Scenario | `--simulate --scenario <name>` | Pre-defined sequence of events |

---

## Scenarios

Pre-defined test scenarios for different diagnostic situations.

### List Available Scenarios

```bash
python3 sniffer.py --list-scenarios
```

### Available Scenarios (10 Total)

| Scenario | Description | Duration | Loop |
|----------|-------------|----------|------|
| `normal` | Complete charge cycle: idle → ready → charging → complete | 43s | Yes |
| `power_failure` | AC mains loss during active charging | 16s | Yes |
| `ground_fault` | RCD trip - earth leakage detected | 20s | Yes |
| `overcurrent` | Current exceeds limit - protection activates | 15s | Yes |
| `overvoltage` | Grid voltage exceeds safe limits (>253V) | 14s | Yes |
| `undervoltage` | Grid voltage drops below safe limits (<207V) | 14s | Yes |
| `contactor_weld` | Welded contactor detected during safety check | 18s | Yes |
| `temperature` | Temperature rise during extended high-power charging | 31s | Yes |
| `mc2_comm` | MC2 safety controller communication failure | 20s | Yes |
| `phase_imbalance` | 3-phase voltage/current imbalance (phase loss) | 16s | Yes |

### Running Scenarios

```bash
# Normal charging session
./powerbox_sniffer.sh run --simulate --scenario normal --websocket

# Power failure test
./powerbox_sniffer.sh run --simulate --scenario power_failure -v 2

# Ground fault with dashboard
./powerbox_sniffer.sh run --simulate --scenario ground_fault --websocket
```

### Creating Custom Scenarios

Edit `scenarios.py` and add a new function:

```python
def scenario_my_custom() -> Scenario:
    return Scenario(
        name="My Custom Test",
        description="Description of the test",
        loop=True,  # Loop forever or run once
        steps=[
            ScenarioStep(
                duration_ms=5000,          # Step duration in milliseconds
                fsm_state=FSMState.CHARGING.value,  # 5 = CHARGING
                fault_code=0,              # 0 = no fault
                voltage_l1=230.0,          # Grid voltage (V)
                current=32.0,              # Charging current (A)
                supercap_voltage=24.5,     # Supercap voltage (V)
                temp1=45.0,                # Temperature sensor 1 (°C)
                temp2=40.0,                # Temperature sensor 2 (°C)
                contactors_l1n=True,       # L1/N contactor state
                contactors_l2l3=False,     # L2/L3 contactor state
                description="Charging at 32A"
            ),
            # Add more steps...
        ]
    )

# Register the scenario
SCENARIOS["my_custom"] = scenario_my_custom
```

### FSM States (for scenarios)

| Value | Name | Description |
|-------|------|-------------|
| 0 | INIT | System initialization |
| 1 | IDLE | Waiting for vehicle |
| 2 | CONNECTED | Vehicle connected, not ready |
| 3 | READY | Ready to charge |
| 4 | PREPARING | Pre-charge checks |
| 5 | CHARGING | Active charging |
| 6 | FINISHING | Session ending |
| 7 | FAULT | Fault condition |
| 8 | MAINTENANCE | Maintenance mode |
| 9 | DISABLED | Charger disabled |

---

## How the Simulator Works

The simulator generates realistic fake PowerBox traffic for testing without hardware.

### Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    _run_simulation()                         │
│                                                              │
│  ┌─────────────┐   ┌──────────┐   ┌───────────┐   ┌───────┐│
│  │ Get Step    │ → │ Generate │ → │   SLIP    │ → │Process││
│  │ Values      │   │ Messages │   │  Encode   │   │ Data  ││
│  └─────────────┘   └──────────┘   └───────────┘   └───────┘│
│         ↑                                              ↓    │
│         │           Loop every 100ms                   │    │
│         └──────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

### Message Generation

**1. STATUS Message** (every cycle)
- Tick counter (uptime)
- FSM state from scenario or random
- Supercap voltage
- Fault code and fault bits
- Contactor states

**2. METER_LIVE_DATA Message** (50% chance when charging, 20% otherwise)
- 3-phase voltage (L1, L2, L3)
- 3-phase current (L1, L2, L3)
- Active power (total and per-phase)
- Frequency (50Hz ± noise)
- Power factor

**3. TEMPERATURE Message** (10% chance)
- Temperature sensor 1
- Temperature sensor 2

**4. COMMAND Message** (30% chance)
- Contactor enable command
- Max current limit

### Scenario Execution

```
Scenario
   │
   ├── Step 1 (duration: 5000ms)
   │      ├── fsm_state = IDLE
   │      ├── voltage = 230V
   │      └── description = "Waiting for vehicle"
   │
   ├── Step 2 (duration: 3000ms)
   │      ├── fsm_state = READY
   │      └── description = "Vehicle connected"
   │
   ├── Step 3 (duration: 20000ms)
   │      ├── fsm_state = CHARGING
   │      ├── current = 32A
   │      ├── contactors_l1n = True
   │      └── description = "Charging at 32A"
   │
   └── (loop or end)
```

### Timing

- Main loop: 100ms interval
- STATUS: Every cycle
- METER: 50% when charging, 20% otherwise
- TEMPERATURE: 10% chance
- COMMAND: 30% chance

---

## Generated Files

The sniffer creates several output files during operation.

### File Naming

Files are auto-named with timestamp:
```
powerbox_diagnostic_YYYY-MM-DD_HH-MM-SS.<ext>
```

### Output Files

| File | Extension | Description |
|------|-----------|-------------|
| Log File | `.log` | Human-readable detailed log |
| CSV File | `.csv` | Machine-parseable data log |
| HTML Report | `.html` | Interactive diagnostic report |

### Log File (.log)

Human-readable format with timestamps and formatted values:

```
================================================================================
PowerBox Diagnostic Log
Started: 2026-02-01 19:30:00
================================================================================

[19:30:00.123] PB→EVIC STATUS
  FSM State:       CHARGING (5)
  Supercap:        24.5V
  Fault:           NO_FAULT (0)
  Contactors:      L1/N=ON L2/L3=OFF

[19:30:00.234] PB→EVIC METER_LIVE_DATA
  Voltage L1:      230.5V
  Voltage L2:      231.0V
  Voltage L3:      229.8V
  Current L1:      32.10A
  Active Power:    7360W
  Frequency:       50.02Hz
  Power Factor:    0.980
```

### CSV File (.csv)

Machine-parseable comma-separated values with comprehensive fields:

**CSV Columns:**

| Column | Source | Description |
|--------|--------|-------------|
| `timestamp_iso` | All | ISO timestamp |
| `timestamp_ms` | All | Unix timestamp (ms) |
| `direction` | All | PB_TO_EVIC or EVIC_TO_PB |
| `type` | All | Message type name |
| `crc` | All | CRC byte (hex) |
| `crc_valid` | All | 1=valid, 0=error |
| `fsm_state` | STATUS | FSM state name |
| `fault_code` | STATUS | Fault code number |
| `fault_name` | STATUS | Fault code name |
| `fault_bits` | STATUS | 32-bit fault bitmap (hex) |
| `proximity` | STATUS | Proximity state name |
| `imd_state` | STATUS | IMD state name |
| `socket_lock` | STATUS | Socket lock state name |
| `supercap_v` | STATUS | Supercap voltage (V) |
| `contactors_l1n` | STATUS | L1/N contactor (1/0) |
| `contactors_l2l3` | STATUS | L2/L3 contactor (1/0) |
| `ready` | STATUS | Ready flag (1/0) |
| `rcm_value` | STATUS | RCM value (mA) |
| `voltage_l1` | METER | Voltage L1 (V) |
| `voltage_l2` | METER | Voltage L2 (V) |
| `voltage_l3` | METER | Voltage L3 (V) |
| `current_l1` | METER | Current L1 (A) |
| `current_l2` | METER | Current L2 (A) |
| `current_l3` | METER | Current L3 (A) |
| `power_w` | METER | Total active power (W) |
| `power_factor` | METER | Total power factor |
| `frequency` | METER | Frequency (Hz) |
| `energy_fwd` | METER | Forward energy (Wh) |
| `temp1` | TEMPERATURE | Sensor 1 (°C) |
| `temp2` | TEMPERATURE | Sensor 2 (°C) |
| `cont_command` | COMMAND | Contactor command |
| `socket_command` | COMMAND | Socket lock command |
| `max_current` | COMMAND | Max current limit (A) |
| `raw_hex` | All | Raw payload hex |

Example:
```csv
timestamp_iso,timestamp_ms,direction,type,crc,crc_valid,fsm_state,fault_code,...
2026-02-01T19:30:00.123,1706817000123,PB_TO_EVIC,STATUS,0x4E,1,CHARGING_MAIN,0,...
2026-02-01T19:30:00.234,1706817000234,PB_TO_EVIC,METER_LIVE_DATA,0x1F,1,,,...
```

### HTML Report (.html)

Interactive report generated with `[R]` key, includes:

- Session summary and health score
- Interactive Plotly.js charts:
  - Voltage over time
  - Current and power
  - Frequency
  - Temperature
  - Supercap voltage
- Fault event timeline
- Message statistics
- Anomaly list

---

## Message Types (21 Total)

| ID | Type | Direction | Description |
|----|------|-----------|-------------|
| 0 | VERSION | PB→EVIC | Firmware version, serial number |
| 1 | STATUS | PB→EVIC | FSM state, faults, contactors |
| 2 | METER_INFO | PB→EVIC | Meter configuration |
| 3 | METER_COEFS | PB→EVIC | Calibration coefficients |
| 4 | METER_LIVE_DATA | PB→EVIC | Real-time electrical measurements |
| 5 | TEMPERATURE | PB→EVIC | NTC temperature sensors |
| 6 | DEBUG | PB→EVIC | Debug messages |
| 7 | COMMAND | EVIC→PB | Control commands |
| 8 | RT_CONFIG | EVIC→PB | Runtime configuration |
| 9 | NVM_INFO | Both | Non-volatile memory info |
| 10 | PEN_INFO | PB→EVIC | Protective Earth Neutral info |
| 11 | TIC_DATA | PB→EVIC | French Linky meter data |
| 12 | BROADCAST_CMD | EVIC→PB | Broadcast commands |
| 13 | BROADCAST_RESP | PB→EVIC | Broadcast responses |
| 14 | PLC_STATE | PB→EVIC | PLC network state |
| 15 | PLC_DEBUG | PB→EVIC | PLC debug data |
| 16 | SLAC_STATE | PB→EVIC | SLAC protocol state |
| 17 | SLAC_DEBUG | PB→EVIC | SLAC debug data |
| 18 | MB_WATCHDOG | EVIC→PB | Modbus watchdog |
| 19 | SERVICE_CMD | EVIC→PB | Service commands |
| 20 | CALIB_CMD | EVIC→PB | Calibration commands |
| 21 | CALIB_NEW_COEFS | EVIC→PB | New calibration coefficients |

---

## Keyboard Shortcuts

### Dashboard (global)

| Key | Action |
|-----|--------|
| `1` | Switch to Overview |
| `2` | Switch to Charts |
| `3` | Switch to 3-Phase |
| `4` | Switch to Timeline |
| `5` | Switch to Diagnostics |
| `A` | Switch to Analyzer |
| `H` | Switch to Help |
| `Tab` | Navigate focusable elements |

### Console (during sniffer operation)

| Key | Action |
|-----|--------|
| `Q` | Quit the sniffer |
| `S` | Show statistics summary |
| `R` | Generate HTML report |
| `V` | Toggle verbosity level |
| `C` | Clear screen |
| `H` | Show help |

### Analyzer Tab (when active)

| Key | Action |
|-----|--------|
| `Space` | Pause/Resume live feed |
| `+` / `=` | Zoom in |
| `-` | Zoom out |
| `←` / `→` | Pan left/right |
| `Home` | Reset zoom to full range |
| `M` | Toggle marker mode |
| `D` | Toggle delta measurement mode |
| `S` | Toggle statistics overlay |
| `T` | Toggle trigger highlights |
| `E` | Toggle event log panel |
| `L` | Toggle light/dark theme |
| `F` | Toggle fullscreen |
| `1`-`5` | Switch presets (Electrical, Thermal, Digital, Charging, Full) |
| `Esc` | Exit fullscreen / cancel marker / cancel delta |

---

## Bug Fixes in v3.11

16 of 17 originally identified bugs corrected, plus 7 additional robustness and performance improvements.

### Critical (3)

| Bug | File | Fix |
|-----|------|-----|
| **FSM State Enum Mismatch** | `tools/scenarios.py` | Rewrote `FSMState` enum to match `constants.py` exactly (58 references updated) |
| **Broken Import** | `core/sniffer.py:292` | Fixed `from slip_decoder` → `from core.slip_decoder` |
| **Meter Message Size** | `core/message_decoder.py:1180` | Changed v2 format check from `>= 88` to `>= 86` bytes |

### High (6)

| Bug | File | Fix |
|-----|------|-----|
| **Console Logger Names** | `ui/console_logger.py` | Fixed 4 mismatched message type strings |
| **FSM State Colors** | `ui/console_logger.py` | Updated color logic to use actual FSM_STATES names |
| **STATUS Outputs Offset** | `core/sniffer.py:487` | Fixed byte offset `data[23]` → `data[24]` for outputs |
| **Thread Safety** | `core/sniffer.py:237` | Added `threading.Lock()` around `_process_data()` |
| **Duplicate METER_TYPES** | `core/constants.py` + `message_decoder.py` | Consolidated to single source of truth |
| **WebSocket Dead Clients** | `ui/websocket_server.py` | Added cleanup of failed clients after broadcast |

### Medium (4)

| Bug | File | Fix |
|-----|------|-----|
| **Proximity Value** | `core/sniffer.py:472` | Changed `0x03` (R680_20A) → `0x04` (R220_32A) |
| **NVM Decoder Check** | `core/message_decoder.py:1316` | Fixed inner length check from `>= 2` to `>= 31` |
| **Unbounded Memory** | `core/statistics_engine.py` | Added `MAX_SAMPLES = 100,000` with auto-trim |
| **Stale main_loop Call** | `core/sniffer.py:443` | Removed spurious `_main_loop()` after simulation |

### Low (3)

| Bug | File | Fix |
|-----|------|-----|
| **Decoder Docstrings** | `core/message_decoder.py` | Corrected 6 type number references |
| **ArduinoBridge Race** | `hardware/arduino_bridge.py` | Added `self.loop = None` guard in `_broadcast_state()` |
| **CSV Comma Escaping** | `ui/console_logger.py` | Added proper RFC 4180 quoting for fields with commas |

### Infrastructure Fixes

| Fix | Description |
|-----|-------------|
| **Port reuse** | HTTP server uses `allow_reuse_address = True`; WebSocket uses `reuse_address=True` |
| **Port conflict recovery** | HTTP server retries with `fuser -k` if port is occupied |
| **Signal handling** | `SIGINT` and `SIGTERM` both call `sniffer.stop()` for clean shutdown |
| **Launcher path safety** | `launcher.sh` uses bash arrays instead of `eval` (handles spaces and parentheses in paths) |

### Robustness & Performance (NEW)

| Fix | File(s) | Description |
|-----|---------|-------------|
| **Architecture split** | `ui/` | 8,849-line monolith → separate CSS/HTML/JS files with thin assembler |
| **JSON.parse crash** | `dashboard.js` | WebSocket `onmessage` wrapped in try/catch — malformed frames logged, not fatal |
| **Interval cleanup** | `dashboard.js` | All `setInterval` IDs stored; `init()` clears before re-creating (safe re-init) |
| **deque buffers** | `websocket_server.py` | 13 history lists → `collections.deque(maxlen=N)` — O(1) evict, no `pop(0)` |
| **Buffer lock** | `websocket_server.py` | `threading.Lock` on `_update_buffers` writes; snapshot under lock for client reads |
| **requestAnimationFrame** | `dashboard.js` | Chart redraws sync with browser paint cycle instead of raw `setTimeout` |
| **View-gated DOM updates** | `dashboard.js` | Diagnostics `innerHTML` updates skipped when not on Diagnostics view (~300 DOM ops/sec saved) |
| **Console cleanup** | `dashboard.js` | 10 `console.log` statements removed; only `console.error`/`console.warn` remain |

---

## Fixes in v3.13

### Firmware Alignment (3)

Based on sniffer ↔ firmware alignment audit against `iotc-ac-l2-power-controller-Sb-g172be7d7`.

| Issue | Severity | File | Fix |
|-------|----------|------|-----|
| **Meter type UNKNOWN mapping** | Low | `core/constants.py` | `METER_TYPES[0]` changed from `"UNKNOWN"` to `"UNDEFINED_0"`; added `7: "UNKNOWN"` to match firmware enum `HOST_IF__METER_TYPE_UNKNOWN = 7` |
| **ATM90E32AS v2 missing fields** | Low | `core/message_decoder.py` | Added `temperature`, `emm_state_0`, `emm_state_1` decode after frequency (offsets 86–91), matching `meter_m90e32as__live_values_v2_t` |
| **v2/v3 meter live data dispatch** | Medium | `core/message_decoder.py` | Dispatch now uses `self.meter_type` from METER_INFO message instead of fragile payload size ranges (both v2 and v3 structs are 92 bytes). Size heuristic retained as fallback |

### Analyzer Enhancements (3)

| Feature | File(s) | Description |
|---------|---------|-------------|
| **State name Y-axis labels** | `ui/analyzer_module.py` | FSM (14 states), socket lock (7), proximity (8) strips show firmware enum names on Y-axis ticks. Fault code strip shows names only for values present in data. Left margin auto-widened for label fit |
| **State name tooltips** | `ui/analyzer_module.py` | Hover on state traces shows `CHARGING_MAIN (4)` instead of just `4`. Binary traces show `ON`/`OFF`. Applied to both live feed and CSV import paths |
| **State name events** | `ui/analyzer_module.py` | Event log entries use `azStateName()` lookup for FSM and fault code, both live and CSV-imported |

### Dashboard / Infrastructure (3)

| Fix | File(s) | Description |
|-----|---------|-------------|
| **Mode & ports in footer** | `core/sniffer.py`, `ui/websocket_server.py`, `ui/scripts/dashboard.js`, `ui/templates/body.html` | Sniffer config (mode, ports, scenario) passed to WS server and included in `initial` message. Footer shows `Mode: HW`/`SIM` and `PB:`/`EVIC:` port paths |
| **Footer WS status bug** | `ui/scripts/dashboard.js`, `ui/templates/body.html` | `#footer-conn` was never updated after page load (always showed "Offline"). Now updates on `ws.onopen`/`ws.onclose`. Renamed to `WS: Connected`/`WS: Disconnected` to avoid confusion with analyzer's LIVE/OFFLINE badge |
| **Initial message counter** | `ui/scripts/dashboard.js` | `initial` config message no longer increments `msgCount`/`totalMsgs` (was inflating message rate) |

---

## Troubleshooting

### Serial Port Permission Denied

```bash
sudo usermod -a -G dialout $USER
# Log out and back in
```

### WebSocket Connection Failed

1. Check sniffer is running with `--websocket` flag
2. Verify ports 8765/8766 are not in use
3. Try different browser or disable ad-blockers

### No Data in Dashboard

1. Check console output shows messages being processed
2. Verify WebSocket connects (status badge turns green)
3. Try refreshing the browser

### Import Errors

```bash
pip install pyserial websockets --break-system-packages
```

### Dashboard Charts Not Updating

1. Check browser console for JavaScript errors
2. Ensure WebSocket is connected (green badge)
3. Verify simulation is generating data

---

## Files Reference

### Core Module (`core/`)

| File | Description |
|------|-------------|
| `sniffer.py` | Main application entry point |
| `message_decoder.py` | TLV message parser (all 21 types) |
| `slip_decoder.py` | SLIP protocol encoder/decoder & CRC |
| `constants.py` | Protocol constants and enums |
| `statistics_engine.py` | Statistics and anomaly detection |

### UI Module (`ui/`)

| File | Description |
|------|-------------|
| `dashboard_html.py` | Assembler — reads component files, injects analyzer, returns complete HTML |
| `styles/dashboard.css` | All dashboard CSS (themes, layouts, components, toast, accessibility) |
| `templates/shell.html` | HTML skeleton with `%%PLACEHOLDER%%` markers |
| `templates/body.html` | Header, 10 views, PiP camera widget HTML |
| `scripts/dashboard.js` | All dashboard JavaScript (WS, charts, views, notifications, export) |
| `analyzer_module.py` | Analyzer tab: strip charts, markers, delta, triggers, export |
| `measurement_module.py` | Measurement tools: markers, quick delta, cursor tracking |
| `report_module.py` | Diagnostic report generator: 20-section HTML+.log dual output |
| `console_logger.py` | Console output and file logging |
| `websocket_server.py` | WebSocket server with thread-safe deque buffers |

### Tools Module (`tools/`)

| File | Description |
|------|-------------|
| `log_analyzer.py` | Post-mortem log analysis tool |
| `log_compare.py` | Log comparison tool |
| `report_generator.py` | HTML report generation |
| `scenarios.py` | Simulation scenario definitions (10 built-in) |

### Hardware Module (`hardware/`)

| File | Description |
|------|-------------|
| `arduino_bridge.py` | Arduino Firmata bridge for I/O control |

### Scripts (Root)

| File | Description |
|------|-------------|
| `launcher_server.py` | Web-based launcher (Flask) |
| `launcher.sh` | Terminal menu launcher |

### Configuration & Documentation

| File | Description |
|------|-------------|
| `requirements.txt` | Python dependencies |
| `.gitignore` | Git ignore patterns |
| `README.md` | This file (Markdown) |
| `README.html` | HTML version of documentation |

### Documentation (`docs/`)

| File | Description |
|------|-------------|
| `IO_CONTROLLER.html` | I/O Controller guide |
| `STATUS_LEDS.html` | Status LED reference |
| `RAW_IO.html` | Raw inputs/outputs reference |
| `PROTOCOL_VERIFICATION.html` | EVIC vs PB protocol comparison |
| `ISLAND_FAULT.html` | Anti-islanding documentation |
| `PWR_ACTIVE.html` | Power active signal documentation |

### Auto-Generated Directories

| Directory | Description |
|-----------|-------------|
| `logs/` | Log files (.log and .csv) |
| `reports/` | Generated HTML reports |

---

## Version History

- **v20.3** - 🐛 Fixed Plotly NaN SVG path error — lazy init for charts/gauges (only created when view becomes visible). Guarded all `Plotly.update()` calls.
- **v20.2** - 🐛 Fixed `azPreset()` TypeError crash (classList.add on document node). Added ⚡ favicon to dashboard and web launcher.
- **v20.1** - 🐛 Fixed Python detection bug in `powerbox.sh` (subshell variable loss). 🌐 Redesigned web launcher with E2-CAD branding, new Health/Serial Ports/Cleanup tabs, DM Sans typography. New API endpoints: `/api/health`, `/api/serial`, `/api/cleanup/scan`, `/api/cleanup/run`.
- **v20.0** - 🚀 Super Launcher (`powerbox.sh`): unified entry point with pre-flight health checks, quick sim/hardware launch, serial port diagnostics (permission/lock/open test, ModemManager detection, auto-assign), process management (PID tracking, orphan detection, clean Ctrl+C), cleanup system (old logs, compression, cache, temp files, config reset), config persistence (`.powerbox.conf`), first-run wizard, install/repair (venv, pip, dialout, udev rules), CLI flags (`--sim`, `--hw`, `--ports`, `--stop`, etc.), LAN IP display, last session summary, command history.
- **v10.3** - 🐛 Correct fix for `</script>` in report template literal using `${'</'+'script>'}` template expressions. (v10.2 fix was broken — backticks split the template literal.)
- **v10.2** - ⚠️ Broken fix attempt for script-block termination bug (see v10.3).
- **v10.1** - 🐛 Dropdown buttons now show active sub-view breadcrumb (e.g. `🔧 Debug › Fields ▼`). CHANGES.md included in distribution package.
- **v10.0** - 🎨 Major UI/UX overhaul: glassmorphism header with backdrop-blur, smooth view transitions, dropdown animations, card hover effects, custom themed scrollbars, toast progress bars, skeleton loading states. New Midnight Cyan theme. Quick Delta measurement (2-click Δt/ΔV/ΔI/ΔP with draggable overlay). Fullscreen mode (F11). One-click CSV session export. Fault count badge on Debug dropdown. Settings persistence (field visibility, update rate saved to localStorage). Clear Cache & Reload in Settings. **📋 Diagnostic Report Generator** — 20-section HTML+.log dual output with sidebar/accordion layout, inline SVG charts, charging session analysis, fault session analysis, anomaly detection, timing analysis, contactor health, supercap monitoring, IEC 61851 baseline comparison, and auto-generated recommendations. Build stamp in footer. Enhanced live pulse indicator. CSS custom properties cleanup with new design tokens.
- **v5.2** - Bug fixes: initial state hydration on connect, WS URL hostname fix, clearAllData missing buf.fsm, visibilitychange handler, HTML escaping security, history deferred rendering.
- **v5.1** - Bug fixes: debug views never populating (21 wrong guards), analyzer/overview/diag gauges at 0×0, theme changes not applied to charts. Performance: removed 5 redundant Plotly.update calls.
- **v5.0** - Architecture: separate CSS/HTML/JS files. Bug fixes for hidden chart init, theme IDs.
- **v3.13** - Analyzer state names on Y-axis and tooltips. Mode & ports in footer. Firmware alignment fixes.
- **v3.11** - 🔬 Analyzer tab (synchronized strip charts, field correlation, markers, delta measurement, trigger alerts, event log, CSV offline mode, PNG/CSV/report export, dark/light theme, fullscreen, keyboard shortcuts). Architecture split (monolith → separate CSS/HTML/JS files). Toast notifications with browser Notification API. Chart CSV export. Accessibility (keyboard nav, ARIA, skip link, focus indicators). Light theme polish. Thread-safe deque buffers. JSON.parse error boundary. requestAnimationFrame for charts. View-gated DOM updates. 16 bug fixes.
- **v3.9.0** - Reorganized structure (core/, ui/, tools/, hardware/), grouped tabs, status footer
- **v3.8.0** - History tab with 80+ fields, visual duration bars, correlation view, markers, export
- **v3.7.0** - Timeline zoom & hover, fault bits fix, version badge
- **v3.6.0** - Timeline labels, legend, 14 FSM state colors
- **v3.5.0** - Debug Live & Raw tabs with all 21 message types
- **v3.4.0** - WebSocket keepalive, auto-reconnect
- **v3.2.0** - I/O Controller tab (Arduino Firmata), PiP camera widget, protocol verification docs
- **v3.1.0** - Log analyzer with anomaly detection & charging session detection, log comparison tool
- **v3.0.0** - Comprehensive dashboard with 5 views, ALL data fields, field selector, zoom controls
- **v1.2.0** - Flexible dashboard with 10 configurable charts, 10 simulation scenarios
- **v1.1.0** - Real-time WebSocket dashboard
- **v1.0.0** - Initial release with all 21 message types

---

## License

Internal diagnostic tool for IoTecha PowerBox EV chargers.

---

*PowerBox Diagnostic Sniffer v20.0*
