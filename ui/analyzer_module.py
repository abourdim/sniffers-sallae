#!/usr/bin/env python3
"""
PowerBox Analyzer Module - Synchronized strip chart analyzer
Injected into the dashboard via dashboard_html.py assembler (%%AZ_CSS%%, %%AZ_HTML%%, %%AZ_JS%% placeholders)
"""

def get_analyzer_css():
    return '''
        /* =====================================================================
           ANALYZER TAB
           ===================================================================== */
        
        /* Analyzer Layout */
        .az-container {
            display: flex;
            height: calc(100vh - 90px);
            overflow: hidden;
        }
        
        /* Sidebar */
        .az-sidebar {
            width: 240px;
            min-width: 240px;
            background: var(--bg-card);
            border-right: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            overflow-y: auto;
            scrollbar-width: thin;
        }
        
        .az-sidebar-header {
            padding: 10px 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border);
            background: var(--bg-card2);
            position: sticky;
            top: 0;
            z-index: 2;
        }
        
        .az-sidebar-header h3 {
            font-size: 0.8rem;
            font-weight: 600;
            color: var(--text);
        }
        
        .az-mode-badge {
            font-size: 0.65rem;
            padding: 2px 8px;
            border-radius: 10px;
            font-weight: 600;
        }
        
        .az-mode-badge.live { background: var(--success); color: #000; }
        .az-mode-badge.offline { background: var(--accent2); color: #000; }
        .az-mode-badge.paused { background: var(--warning); color: #000; }
        
        /* Presets */
        .az-presets {
            padding: 8px;
            border-bottom: 1px solid var(--border);
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
        }
        
        .az-preset-btn {
            font-size: 0.65rem;
            padding: 3px 8px;
            border: 1px solid var(--border);
            border-radius: 4px;
            background: transparent;
            color: var(--text-dim);
            cursor: pointer;
            transition: all 0.15s;
        }
        
        .az-preset-btn:hover { background: rgba(255,255,255,0.08); color: var(--text); }
        .az-preset-btn.active { background: var(--accent); color: #000; border-color: var(--accent); }
        
        /* Field Groups */
        .az-field-group {
            border-bottom: 1px solid var(--border);
        }
        
        .az-field-group-header {
            padding: 6px 12px;
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-dim);
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: rgba(255,255,255,0.02);
        }
        
        .az-field-group-header:hover { background: rgba(255,255,255,0.05); }
        .az-field-group-header .arrow { font-size: 0.6rem; transition: transform 0.2s; }
        .az-field-group.collapsed .arrow { transform: rotate(-90deg); }
        .az-field-group.collapsed .az-field-list { display: none; }
        
        .az-field-list { padding: 2px 0; }
        
        .az-field-item {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 3px 12px 3px 16px;
            cursor: pointer;
            transition: background 0.1s;
            font-size: 0.75rem;
        }
        
        .az-field-item:hover { background: rgba(255,255,255,0.05); }
        
        .az-field-cb {
            width: 14px;
            height: 14px;
            accent-color: var(--accent);
            cursor: pointer;
        }
        
        .az-field-color {
            width: 10px;
            height: 10px;
            border-radius: 2px;
            flex-shrink: 0;
        }
        
        .az-field-label { flex: 1; color: var(--text); }
        .az-field-unit { color: var(--text-dim); font-size: 0.65rem; }
        
        /* Sidebar Actions */
        .az-sidebar-actions {
            padding: 8px;
            border-top: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            gap: 4px;
            margin-top: auto;
            background: var(--bg-card2);
            position: sticky;
            bottom: 0;
        }
        
        .az-action-btn {
            font-size: 0.7rem;
            padding: 5px 10px;
            border: 1px solid var(--border);
            border-radius: 4px;
            background: var(--bg-card);
            color: var(--text);
            cursor: pointer;
            text-align: left;
            transition: all 0.15s;
            display: flex;
            align-items: center;
            gap: 6px;
        }
        
        .az-action-btn:hover { background: rgba(255,255,255,0.08); }
        .az-action-btn .icon { font-size: 0.8rem; }
        
        /* Main Chart Area */
        .az-main {
            flex: 1;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            position: relative;
        }
        
        /* Toolbar */
        .az-toolbar {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 6px 12px;
            background: var(--bg-card);
            border-bottom: 1px solid var(--border);
            flex-shrink: 0;
        }
        
        .az-toolbar-group {
            display: flex;
            align-items: center;
            gap: 4px;
        }
        
        .az-toolbar-sep {
            width: 1px;
            height: 20px;
            background: var(--border);
            margin: 0 4px;
        }
        
        .az-tb-btn {
            font-size: 0.75rem;
            padding: 4px 8px;
            border: 1px solid var(--border);
            border-radius: 4px;
            background: transparent;
            color: var(--text-dim);
            cursor: pointer;
            transition: all 0.15s;
            white-space: nowrap;
        }
        
        .az-tb-btn:hover { background: rgba(255,255,255,0.08); color: var(--text); }
        .az-tb-btn.active { background: var(--accent); color: #000; border-color: var(--accent); }
        .az-tb-btn.danger { border-color: var(--danger); color: var(--danger); }
        .az-tb-btn.danger:hover { background: var(--danger); color: #fff; }
        
        .az-tb-label {
            font-size: 0.65rem;
            color: var(--text-dim);
            white-space: nowrap;
        }
        
        .az-toolbar-spacer { flex: 1; }
        
        /* Strips Container */
        .az-strips {
            flex: 1;
            overflow-y: auto;
            overflow-x: hidden;
            scrollbar-width: thin;
            padding: 4px 0;
        }
        
        .az-strip {
            border-bottom: 1px solid var(--border);
            position: relative;
            min-height: 60px;
        }
        
        .az-strip-header {
            display: flex;
            align-items: center;
            gap: 6px;
            padding: 2px 10px;
            background: rgba(255,255,255,0.02);
            font-size: 0.7rem;
            cursor: pointer;
            user-select: none;
        }
        
        .az-strip-header:hover { background: rgba(255,255,255,0.05); }
        
        .az-strip-title {
            font-weight: 600;
            color: var(--text);
            flex: 1;
        }
        
        .az-strip-stats {
            font-size: 0.65rem;
            color: var(--text-dim);
            font-family: monospace;
        }
        
        .az-strip-btn {
            font-size: 0.65rem;
            padding: 1px 5px;
            border: 1px solid var(--border);
            border-radius: 3px;
            background: transparent;
            color: var(--text-dim);
            cursor: pointer;
        }
        
        .az-strip-btn:hover { background: rgba(255,255,255,0.1); color: var(--text); }
        
        .az-strip-chart {
            width: 100%;
        }
        
        .az-strip.collapsed .az-strip-chart { display: none; }
        
        /* Resize Handle */
        .az-resize-handle {
            height: 4px;
            cursor: row-resize;
            background: transparent;
            transition: background 0.15s;
            position: relative;
            z-index: 1;
        }
        
        .az-resize-handle:hover,
        .az-resize-handle.active {
            background: var(--accent);
        }
        
        /* Crosshair Tooltip */
        .az-crosshair-tooltip {
            position: fixed;
            background: rgba(13,17,23,0.95);
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 8px 12px;
            font-size: 0.7rem;
            pointer-events: none;
            z-index: 200;
            display: none;
            max-width: 280px;
            box-shadow: 0 4px 16px rgba(0,0,0,0.5);
        }
        
        .az-tt-time {
            font-family: monospace;
            color: var(--accent);
            font-weight: 600;
            margin-bottom: 4px;
            font-size: 0.72rem;
        }
        
        .az-tt-row {
            display: flex;
            justify-content: space-between;
            gap: 16px;
            padding: 1px 0;
        }
        
        .az-tt-label { color: var(--text-dim); }
        .az-tt-value { color: var(--text); font-family: monospace; font-weight: 500; }
        
        /* Markers */
        .az-marker-input {
            position: fixed;
            background: var(--bg-card);
            border: 1px solid var(--accent);
            border-radius: 6px;
            padding: 8px;
            z-index: 300;
            display: none;
            box-shadow: 0 4px 16px rgba(0,0,0,0.5);
        }
        
        .az-marker-input input {
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 4px;
            color: var(--text);
            padding: 4px 8px;
            font-size: 0.75rem;
            width: 160px;
            outline: none;
        }
        
        .az-marker-input input:focus { border-color: var(--accent); }
        
        /* Event Log Panel */
        .az-events {
            width: 250px;
            min-width: 250px;
            background: var(--bg-card);
            border-left: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }
        
        .az-events.hidden { display: none; }
        
        .az-events-header {
            padding: 8px 12px;
            font-size: 0.75rem;
            font-weight: 600;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: var(--bg-card2);
        }
        
        .az-events-list {
            flex: 1;
            overflow-y: auto;
            scrollbar-width: thin;
        }
        
        .az-event-item {
            padding: 4px 12px;
            font-size: 0.68rem;
            border-bottom: 1px solid rgba(255,255,255,0.03);
            cursor: pointer;
            transition: background 0.1s;
            display: flex;
            gap: 8px;
        }
        
        .az-event-item:hover { background: rgba(255,255,255,0.05); }
        .az-event-time { color: var(--text-dim); font-family: monospace; white-space: nowrap; }
        .az-event-type { font-weight: 600; }
        .az-event-type.state { color: var(--accent); }
        .az-event-type.fault { color: var(--danger); }
        .az-event-type.trigger { color: var(--warning); }
        .az-event-type.marker { color: #a855f7; }
        .az-event-msg { color: var(--text); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        
        /* Delta Measurement */
        .az-delta-display {
            position: fixed;
            background: rgba(13,17,23,0.95);
            border: 1px solid var(--warning);
            border-radius: 6px;
            padding: 8px 12px;
            font-size: 0.7rem;
            pointer-events: none;
            z-index: 200;
            display: none;
        }
        
        .az-delta-display .dt { color: var(--warning); font-weight: 600; font-family: monospace; }
        
        /* Fullscreen */
        .az-container.fullscreen {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            height: 100vh;
            z-index: 9999;
            background: var(--bg-dark);
        }
        
        /* Theme: Light */
        .az-container.light {
            --bg-dark: #f6f8fa;
            --bg-card: #ffffff;
            --bg-card2: #f0f2f5;
            --border: #d0d7de;
            --text: #24292f;
            --text-dim: #656d76;
        }
        
        .az-container.light .az-strip-header { background: rgba(0,0,0,0.02); }
        .az-container.light .az-strip-header:hover { background: rgba(0,0,0,0.05); }
        .az-container.light .az-crosshair-tooltip { background: rgba(255,255,255,0.97); }
        
        /* Hidden file input */
        #az-csv-input { display: none; }
        
        /* Keyboard shortcut hints */
        .az-shortcut {
            display: inline-block;
            font-size: 0.55rem;
            padding: 0 4px;
            border: 1px solid var(--border);
            border-radius: 3px;
            color: var(--text-dim);
            font-family: monospace;
            margin-left: 4px;
            line-height: 1.4;
        }
    '''


def get_analyzer_html():
    return '''
        <!-- VIEW: Analyzer -->
        <div id="view-analyzer" class="view">
            <input type="file" id="az-csv-input" accept=".csv">
            
            <div class="az-container" id="az-container">
                <!-- Sidebar: Field Selector -->
                <div class="az-sidebar" id="az-sidebar">
                    <div class="az-sidebar-header">
                        <h3>📊 Fields</h3>
                        <span class="az-mode-badge live" id="az-mode-badge">● LIVE</span>
                    </div>
                    
                    <!-- Presets -->
                    <div class="az-presets">
                        <button class="az-preset-btn" onclick="azPreset('electrical')">⚡ Electrical</button>
                        <button class="az-preset-btn" onclick="azPreset('thermal')">🌡 Thermal</button>
                        <button class="az-preset-btn" onclick="azPreset('digital')">🔲 Digital</button>
                        <button class="az-preset-btn" onclick="azPreset('charging')">🔌 Charging</button>
                        <button class="az-preset-btn" onclick="azPreset('full')">📋 Full</button>
                        <button class="az-preset-btn" onclick="azPreset('none')">✕ Clear</button>
                    </div>
                    
                    <!-- Field Groups (built by JS) -->
                    <div id="az-field-groups"></div>
                    
                    <!-- Sidebar Actions -->
                    <div class="az-sidebar-actions">
                        <button class="az-action-btn" onclick="azLoadCSV()">
                            <span class="icon">📁</span> Load CSV (Offline)
                        </button>
                        <button class="az-action-btn" onclick="azGoLive()">
                            <span class="icon">📡</span> Go Live
                        </button>
                    </div>
                </div>
                
                <!-- Main Area -->
                <div class="az-main">
                    <!-- Toolbar -->
                    <div class="az-toolbar">
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" id="az-pause-btn" onclick="azTogglePause()" title="Pause/Resume (Space)">⏸ <span class="az-shortcut">Space</span></button>
                        </div>
                        <div class="az-toolbar-sep"></div>
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" onclick="azZoom(0.5)" title="Zoom In (+)">🔍+</button>
                            <button class="az-tb-btn" onclick="azZoom(2)" title="Zoom Out (-)">🔍−</button>
                            <button class="az-tb-btn" onclick="azResetZoom()" title="Reset Zoom (Home)">⟲ Reset</button>
                        </div>
                        <div class="az-toolbar-sep"></div>
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" id="az-marker-btn" onclick="azToggleMarkerMode()" title="Add Marker (M)">📌 Marker</button>
                            <button class="az-tb-btn" id="az-delta-btn" onclick="azToggleDeltaMode()" title="Measure Delta (D)">📏 Delta</button>
                            <button class="az-tb-btn" id="az-stats-btn" onclick="azToggleStats()" title="Show Statistics (S)">📊 Stats</button>
                            <button class="az-tb-btn" id="az-trigger-btn" onclick="azToggleTriggers()" title="Show Triggers (T)">⚡ Triggers</button>
                        </div>
                        <div class="az-toolbar-sep"></div>
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" id="az-events-btn" onclick="azToggleEvents()" title="Event Log (E)">📋 Events</button>
                        </div>
                        <div class="az-toolbar-spacer"></div>
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" onclick="azExportPNG()" title="Export PNG">📸</button>
                            <button class="az-tb-btn" onclick="azExportCSV()" title="Export Visible CSV">💾</button>
                            <button class="az-tb-btn" onclick="azCopyReport()" title="Copy Report">📋</button>
                        </div>
                        <div class="az-toolbar-sep"></div>
                        <div class="az-toolbar-group">
                            <button class="az-tb-btn" id="az-theme-btn" onclick="azToggleTheme()" title="Toggle Theme (L)">🌙</button>
                            <button class="az-tb-btn" id="az-fullscreen-btn" onclick="azToggleFullscreen()" title="Fullscreen (F)">⛶</button>
                        </div>
                    </div>
                    
                    <!-- Strips -->
                    <div class="az-strips" id="az-strips"></div>
                    
                    <!-- Time Range Bar -->
                    <div class="az-toolbar" style="justify-content:center;">
                        <span class="az-tb-label" id="az-range-label">No data</span>
                    </div>
                </div>
                
                <!-- Event Log Panel -->
                <div class="az-events hidden" id="az-events-panel">
                    <div class="az-events-header">
                        <span>Events</span>
                        <span id="az-event-count">0</span>
                    </div>
                    <div class="az-events-list" id="az-events-list"></div>
                </div>
            </div>
            
            <!-- Crosshair Tooltip -->
            <div class="az-crosshair-tooltip" id="az-tooltip"></div>
            <div class="az-delta-display" id="az-delta-display"></div>
            <div class="az-marker-input" id="az-marker-input">
                <input type="text" id="az-marker-name" placeholder="Marker name..." 
                       onkeydown="if(event.key==='Enter')azConfirmMarker();if(event.key==='Escape')azCancelMarker();">
            </div>
        </div>
    '''


def get_analyzer_js():
    return '''
        // =====================================================================
        // ANALYZER MODULE
        // =====================================================================
        
        const AZ_FIELDS = {
            voltage_l1:    { group:'electrical', label:'Voltage L1',    unit:'V',  color:'#f85149', strip:'voltage' },
            voltage_l2:    { group:'electrical', label:'Voltage L2',    unit:'V',  color:'#3fb950', strip:'voltage' },
            voltage_l3:    { group:'electrical', label:'Voltage L3',    unit:'V',  color:'#58a6ff', strip:'voltage' },
            current_l1:    { group:'electrical', label:'Current L1',    unit:'A',  color:'#f85149', strip:'current' },
            current_l2:    { group:'electrical', label:'Current L2',    unit:'A',  color:'#3fb950', strip:'current' },
            current_l3:    { group:'electrical', label:'Current L3',    unit:'A',  color:'#58a6ff', strip:'current' },
            active_power:  { group:'electrical', label:'Active Power',  unit:'W',  color:'#f59e0b', strip:'power' },
            power_factor:  { group:'electrical', label:'Power Factor',  unit:'',   color:'#a855f7', strip:'pf' },
            frequency:     { group:'electrical', label:'Frequency',     unit:'Hz', color:'#06b6d4', strip:'frequency' },
            supercap:      { group:'system',     label:'Supercap',      unit:'V',  color:'#f59e0b', strip:'supercap' },
            temp1:         { group:'system',     label:'Temp 1',        unit:'°C', color:'#ef4444', strip:'temperature' },
            temp2:         { group:'system',     label:'Temp 2',        unit:'°C', color:'#f97316', strip:'temperature' },
            rcm:           { group:'system',     label:'RCM',           unit:'mA', color:'#8b5cf6', strip:'rcm' },
            fsm_state:     { group:'digital',    label:'FSM State',     unit:'',   color:'#3b82f6', strip:'fsm',        type:'state' },
            contactor_l1n: { group:'digital',    label:'Contactor L1N', unit:'',   color:'#22c55e', strip:'contactors', type:'binary' },
            contactor_l2l3:{ group:'digital',    label:'Contactor L2L3',unit:'',   color:'#eab308', strip:'contactors', type:'binary' },
            fault_code:    { group:'digital',    label:'Fault Code',    unit:'',   color:'#ef4444', strip:'faults',     type:'state' },
            socket_lock:   { group:'digital',    label:'Socket Lock',   unit:'',   color:'#6366f1', strip:'socket',     type:'state' },
            proximity:     { group:'digital',    label:'Proximity',     unit:'',   color:'#14b8a6', strip:'proximity',  type:'state' },
        };
        
        const AZ_GROUPS = {
            electrical: { label: '⚡ Electrical', fields: [] },
            system:     { label: '🖥 System',     fields: [] },
            digital:    { label: '🔲 Digital / State', fields: [] },
        };
        
        // State name lookup tables (match firmware enums from constants.py)
        const AZ_STATE_NAMES = {
            fsm_state: {
                0: 'INIT', 1: 'IMD_INIT', 2: 'IMD_SELF_TEST', 3: 'NORM',
                4: 'CHARGING_MAIN', 5: 'CHARGING_AUX', 6: 'WELD_DETECT',
                7: 'WAIT_NORM', 8: 'FAULT', 9: 'PAUSE',
                10: 'USER_RESET_FAULT', 11: 'NON_RECOV_FAULT',
                12: 'IMD_METERS_TESTS', 13: 'RT_CALIBRATION',
            },
            socket_lock: {
                0: 'LOCKED', 1: 'UNLOCKED', 2: 'LOCKING',
                3: 'UNLOCKING', 4: 'UNKNOWN', 5: 'ERROR', 6: 'TEST',
            },
            proximity: {
                0: 'NOT_PRESENT', 1: 'DISCONNECTED', 2: 'R1500_13A',
                3: 'R680_20A', 4: 'R220_32A', 5: 'R100_63A',
                6: 'SHORT', 7: 'INVALID',
            },
            fault_code: {
                0:'NO_FAULT', 1:'BENDER_ERROR', 2:'BENDER_FAULT_1', 3:'BENDER_FAULT_2',
                4:'OVERTEMP_1', 5:'OVERTEMP_2', 6:'HARD_OVERCURRENT', 7:'OVERVOLTAGE',
                8:'UNDERVOLTAGE', 9:'HIGH_FREQ', 10:'LOW_FREQ', 11:'GROUND_FAULT',
                12:'CT_RCM_FAULT', 13:'PROXIMITY', 14:'PH2_3_MISSING', 15:'PHASE_SEQ_ERR',
                16:'CONT_WELDED', 17:'CODE_INTEGRITY', 18:'METER_FAULT',
                19:'IMM_BENDER_ERR', 20:'IMM_BENDER_F1', 21:'IMM_BENDER_F2',
                22:'IDLE_CURRENT', 23:'UNEXP_MAIN_EN', 24:'UNEXP_AUX_EN',
                25:'UNEXP_FAULT_RST', 26:'INVALID_PROX', 27:'PH2_MISSING', 28:'PH3_MISSING',
                29:'RELAY1_STUCK_OPEN', 30:'RELAY2_STUCK_OPEN',
                31:'RELAY1_STUCK_CLOSED', 32:'RELAY2_STUCK_CLOSED',
                33:'SOFT_OVERCURRENT', 34:'HOST_CMD_TIMEOUT',
                35:'3PH_NOT_AVAIL', 36:'INVALID_HARD_ILIM', 37:'POWER_FAILURE',
                38:'BENDER_INIT_ERR', 39:'BENDER_SELFTEST_ERR',
                40:'RELAYS_STUCK_OPEN', 41:'LOW_TEMP_1', 42:'LOW_TEMP_2',
                43:'EARTH_RELAY_OPEN', 44:'EARTH_RELAY_CLOSED',
                45:'OVERTEMP_3', 46:'LOW_TEMP_3', 47:'RELAY_FULL_V',
                48:'RELAY_HOLD_V', 49:'CT_TEST', 50:'VARIANT_SOCKET',
                51:'OVERTEMP_4', 52:'LOW_TEMP_4', 53:'NVM_DATA',
                54:'PEN_ERROR', 55:'PEN_FAULT', 56:'NE_FAULT',
                57:'LOCK_TEST', 58:'CONT_ERROR', 59:'INVALID_SN',
                60:'METER_CFG_RESET', 61:'ROCOF', 62:'OVERVOLTAGE_10M',
                63:'PH_BC_IN_1PH', 64:'GRIDCODE_CFG',
                65:'MC2_COMM', 66:'MC2_FAULT', 67:'MC2_ENABLE',
                68:'MC2_METER', 69:'MC2_EN_MISMATCH',
                70:'MC2_OV', 71:'MC2_UV', 72:'MC2_HI_FREQ', 73:'MC2_LO_FREQ',
                74:'MC2_ROCOF', 75:'MC2_OV_10M', 76:'MC2_CONT_WELDED',
                77:'MC2_CONT_OPEN', 78:'RESERVED_78', 79:'MC2_HI_TEMP', 80:'MC2_LO_TEMP',
            },
        };
        
        // Helper: resolve state value to name
        function azStateName(field, val) {
            const map = AZ_STATE_NAMES[field];
            if(map && map[val] !== undefined) return map[val];
            return String(val);
        }
        
        // Populate group field lists
        Object.entries(AZ_FIELDS).forEach(([k,v]) => { if(AZ_GROUPS[v.group]) AZ_GROUPS[v.group].fields.push(k); });
        
        const AZ_PRESETS = {
            electrical: ['voltage_l1','voltage_l2','voltage_l3','current_l1','current_l2','current_l3','active_power','frequency'],
            thermal: ['temp1','temp2','supercap'],
            digital: ['fsm_state','contactor_l1n','contactor_l2l3','fault_code'],
            charging: ['voltage_l1','current_l1','active_power','fsm_state','contactor_l1n','contactor_l2l3','supercap','frequency'],
            full: Object.keys(AZ_FIELDS),
            none: [],
        };
        
        const AZ_LIMITS = {
            voltage_l1: { min: 207, max: 253 }, voltage_l2: { min: 207, max: 253 }, voltage_l3: { min: 207, max: 253 },
            frequency: { min: 49.5, max: 50.5 },
            supercap: { min: 22, max: 30 },
            temp1: { min: -10, max: 70 }, temp2: { min: -10, max: 70 },
        };
        
        // Analyzer state
        const az = {
            data: {},           // { fieldKey: [{x: Date, y: number}] }
            enabled: {},        // { fieldKey: bool }
            mode: 'live',       // 'live' | 'offline'
            paused: false,
            strips: [],         // ordered strip IDs currently shown
            stripHeights: {},   // { stripId: px }
            xRange: null,       // [min, max] Date or null for auto
            fullRange: null,    // [min, max] of all data
            markers: [],        // [{x: Date, label: string}]
            events: [],         // [{x: Date, type: string, msg: string}]
            markerMode: false,
            deltaMode: false,
            deltaStart: null,   // Date
            showStats: false,
            showTriggers: false,
            showEvents: false,
            isFullscreen: false,
            isLight: false,
            plotlyCharts: {},   // { stripId: div element }
            syncingZoom: false,
            stripOrder: [],     // draggable order
            maxSamples: 50000,
            updateTimer: null,
            needsUpdate: false,
            csvFilename: null,
        };
        
        // Initialize field data arrays and enabled state
        Object.keys(AZ_FIELDS).forEach(k => {
            az.data[k] = [];
            az.enabled[k] = false;
        });
        
        // ---- INIT ----
        function azInit() {
            azBuildFieldSelector();
            azPreset('charging'); // default preset
        }
        
        function azBuildFieldSelector() {
            const container = document.getElementById('az-field-groups');
            if(!container) return;
            let html = '';
            Object.entries(AZ_GROUPS).forEach(([gk, g]) => {
                html += `<div class="az-field-group" id="az-grp-${gk}">`;
                html += `<div class="az-field-group-header" onclick="this.parentElement.classList.toggle('collapsed')">`;
                html += `<span>${g.label}</span><span class="arrow">▼</span></div>`;
                html += `<div class="az-field-list">`;
                g.fields.forEach(fk => {
                    const f = AZ_FIELDS[fk];
                    html += `<label class="az-field-item">`;
                    html += `<input type="checkbox" class="az-field-cb" id="az-cb-${fk}" onchange="azToggleField('${fk}')">`;
                    html += `<span class="az-field-color" style="background:${f.color}"></span>`;
                    html += `<span class="az-field-label">${f.label}</span>`;
                    html += `<span class="az-field-unit">${f.unit}</span>`;
                    html += `</label>`;
                });
                html += `</div></div>`;
            });
            container.innerHTML = html;
        }
        
        // ---- FIELD TOGGLE ----
        function azToggleField(key) {
            const cb = document.getElementById('az-cb-' + key);
            az.enabled[key] = cb ? cb.checked : !az.enabled[key];
            azRebuildStrips();
        }
        
        // ---- PRESETS ----
        function azPreset(name) {
            const fields = AZ_PRESETS[name] || [];
            // Update all checkboxes
            Object.keys(AZ_FIELDS).forEach(k => {
                az.enabled[k] = fields.includes(k);
                const cb = document.getElementById('az-cb-' + k);
                if(cb) cb.checked = az.enabled[k];
            });
            // Update preset buttons
            document.querySelectorAll('.az-preset-btn').forEach(b => b.classList.remove('active'));
            event?.target?.classList?.add('active');
            azRebuildStrips();
        }
        
        // ---- STRIP MANAGEMENT ----
        function azGetActiveStrips() {
            // Group enabled fields by strip
            const stripMap = {};
            Object.entries(AZ_FIELDS).forEach(([k, f]) => {
                if(az.enabled[k]) {
                    if(!stripMap[f.strip]) stripMap[f.strip] = [];
                    stripMap[f.strip].push(k);
                }
            });
            // Order: voltage, current, power, pf, frequency, supercap, temperature, rcm, fsm, contactors, faults, socket, proximity
            const order = ['voltage','current','power','pf','frequency','supercap','temperature','rcm','fsm','contactors','faults','socket','proximity'];
            return order.filter(s => stripMap[s]).map(s => ({ id: s, fields: stripMap[s] }));
        }
        
        function azRebuildStrips() {
            const stripsEl = document.getElementById('az-strips');
            if(!stripsEl) return;
            
            const activeStrips = azGetActiveStrips();
            az.strips = activeStrips;
            
            let html = '';
            activeStrips.forEach((strip, idx) => {
                const fields = strip.fields.map(k => AZ_FIELDS[k]);
                const title = fields.map(f => f.label).join(', ');
                const unit = fields[0]?.unit || '';
                const h = az.stripHeights[strip.id] || 120;
                
                html += `<div class="az-strip" id="az-strip-${strip.id}" data-strip="${strip.id}">`;
                html += `<div class="az-strip-header" ondblclick="azCollapseStrip('${strip.id}')">`;
                html += `<span class="az-strip-title">${title}${unit ? ' ('+unit+')' : ''}</span>`;
                html += `<span class="az-strip-stats" id="az-stats-${strip.id}"></span>`;
                html += `<button class="az-strip-btn" onclick="azFullscreenStrip('${strip.id}')" title="Fullscreen strip">⛶</button>`;
                html += `</div>`;
                html += `<div class="az-strip-chart" id="az-chart-${strip.id}" style="height:${h}px;"></div>`;
                if(idx < activeStrips.length - 1) {
                    html += `<div class="az-resize-handle" data-above="${strip.id}" data-below="${activeStrips[idx+1]?.id || ''}" onmousedown="azStartResize(event, this)"></div>`;
                }
                html += `</div>`;
            });
            
            stripsEl.innerHTML = html;
            
            // Initialize Plotly charts
            az.plotlyCharts = {};
            activeStrips.forEach(strip => {
                azCreateChart(strip);
            });
            
            azUpdateAllCharts();
        }
        
        // ---- PLOTLY CHART CREATION ----
        function azCreateChart(strip) {
            const el = document.getElementById('az-chart-' + strip.id);
            if(!el) return;
            
            const isDigital = strip.fields.some(k => AZ_FIELDS[k].type === 'state' || AZ_FIELDS[k].type === 'binary');
            
            const traces = strip.fields.map(fk => {
                const f = AZ_FIELDS[fk];
                const d = az.data[fk];
                const base = {
                    x: d.map(p => p.x),
                    y: d.map(p => p.y),
                    name: f.label,
                    line: { color: f.color, width: 1.5 },
                };
                if(f.type === 'state') {
                    // Resolve state names for hover text
                    const names = d.map(p => azStateName(fk, p.y));
                    return { ...base, mode: 'lines', line: { ...base.line, shape: 'hv', width: 2 },
                        fill: 'tozeroy', fillcolor: f.color + '15',
                        text: names,
                        hovertemplate: '%{text} (%{y})<extra>' + f.label + '</extra>',
                    };
                } else if(f.type === 'binary') {
                    const labels = d.map(p => p.y ? 'ON' : 'OFF');
                    return { ...base, mode: 'lines', line: { ...base.line, shape: 'hv', width: 2 },
                        fill: 'tozeroy', fillcolor: f.color + '25',
                        text: labels,
                        hovertemplate: '%{text}<extra>' + f.label + '</extra>',
                    };
                } else {
                    return { ...base, mode: 'lines', hoverinfo: 'x+y+name' };
                }
            });
            
            // Add marker lines
            const markerShapes = az.markers.map(m => ({
                type: 'line', x0: m.x, x1: m.x, y0: 0, y1: 1, yref: 'paper',
                line: { color: '#a855f7', width: 1, dash: 'dash' }
            }));
            
            // Add trigger bands
            const triggerShapes = [];
            if(az.showTriggers) {
                strip.fields.forEach(fk => {
                    const lim = AZ_LIMITS[fk];
                    if(lim) {
                        if(lim.min !== undefined) triggerShapes.push({
                            type: 'line', y0: lim.min, y1: lim.min, x0: 0, x1: 1, xref: 'paper',
                            line: { color: '#f59e0b44', width: 1, dash: 'dot' }
                        });
                        if(lim.max !== undefined) triggerShapes.push({
                            type: 'line', y0: lim.max, y1: lim.max, x0: 0, x1: 1, xref: 'paper',
                            line: { color: '#f59e0b44', width: 1, dash: 'dot' }
                        });
                    }
                });
            }
            
            // Stats annotations
            const annotations = [];
            if(az.showStats && !isDigital) {
                strip.fields.forEach(fk => {
                    const d = az.data[fk];
                    const visible = az.xRange ? d.filter(p => p.x >= az.xRange[0] && p.x <= az.xRange[1]) : d;
                    if(visible.length > 0) {
                        const vals = visible.map(p => p.y);
                        const min = Math.min(...vals), max = Math.max(...vals);
                        const avg = vals.reduce((a,b) => a+b, 0) / vals.length;
                        const statsEl = document.getElementById('az-stats-' + strip.id);
                        if(statsEl) statsEl.textContent = `min:${min.toFixed(1)} avg:${avg.toFixed(1)} max:${max.toFixed(1)}`;
                    }
                });
            } else {
                const statsEl = document.getElementById('az-stats-' + strip.id);
                if(statsEl) statsEl.textContent = '';
            }
            
            // Build Y-axis tick labels for state strips
            const yaxisCfg = {
                showgrid: true,
                gridcolor: az.isLight ? '#e5e7eb' : '#1e2430',
                zeroline: false,
                tickfont: { size: 10, color: az.isLight ? '#656d76' : '#8b949e' },
                autorange: true,
                fixedrange: true,
            };
            
            // For single state-field strips, use named tick labels on Y-axis
            const stateFields = strip.fields.filter(k => AZ_FIELDS[k].type === 'state');
            let leftMargin = 50;
            if(stateFields.length === 1 && AZ_STATE_NAMES[stateFields[0]]) {
                const sfk = stateFields[0];
                const nameMap = AZ_STATE_NAMES[sfk];
                // Only show ticks for values that appear in the data, plus key reference values
                const dataVals = new Set(az.data[sfk].map(p => p.y));
                const allVals = Object.keys(nameMap).map(Number);
                // For fault_code (many values), only show data values; for others show all
                const showVals = (sfk === 'fault_code') ? allVals.filter(v => dataVals.has(v)) : allVals;
                yaxisCfg.tickvals = showVals;
                yaxisCfg.ticktext = showVals.map(v => nameMap[v] || String(v));
                yaxisCfg.autorange = true;
                leftMargin = (sfk === 'fault_code') ? 130 : 120;
            }
            
            const layout = {
                margin: { l: leftMargin, r: 10, t: 2, b: 2 },
                paper_bgcolor: 'transparent',
                plot_bgcolor: 'transparent',
                xaxis: {
                    type: 'date',
                    showgrid: true,
                    gridcolor: az.isLight ? '#e5e7eb' : '#1e2430',
                    zeroline: false,
                    showticklabels: false,
                    range: az.xRange || undefined,
                },
                yaxis: yaxisCfg,
                showlegend: strip.fields.length > 1,
                legend: { orientation: 'h', x: 0.5, xanchor: 'center', y: 1.02, font: { size: 9, color: az.isLight ? '#656d76' : '#8b949e' } },
                shapes: [...markerShapes, ...triggerShapes],
                hovermode: 'x unified',
                hoverlabel: { bgcolor: az.isLight ? '#fff' : '#161b22', bordercolor: '#30363d', font: { size: 11 } },
                dragmode: 'zoom',
            };
            
            const config = {
                responsive: true,
                displayModeBar: false,
                scrollZoom: true,
            };
            
            Plotly.newPlot(el, traces, layout, config);
            az.plotlyCharts[strip.id] = el;
            
            // Sync zoom across strips
            el.on('plotly_relayout', (eventData) => {
                if(az.syncingZoom) return;
                az.syncingZoom = true;
                
                let newRange = null;
                if(eventData['xaxis.range[0]'] && eventData['xaxis.range[1]']) {
                    newRange = [eventData['xaxis.range[0]'], eventData['xaxis.range[1]']];
                } else if(eventData['xaxis.autorange']) {
                    newRange = null;
                }
                
                az.xRange = newRange;
                
                // Update all other strips
                Object.entries(az.plotlyCharts).forEach(([sid, div]) => {
                    if(sid !== strip.id) {
                        const update = newRange 
                            ? { 'xaxis.range': newRange }
                            : { 'xaxis.autorange': true };
                        Plotly.relayout(div, update);
                    }
                });
                
                azUpdateRangeLabel();
                if(az.showStats) azUpdateStats();
                
                setTimeout(() => { az.syncingZoom = false; }, 50);
            });
            
            // Click for markers / delta
            el.on('plotly_click', (eventData) => {
                if(!eventData.points || !eventData.points[0]) return;
                const clickX = new Date(eventData.points[0].x);
                
                if(az.markerMode) {
                    azShowMarkerInput(clickX, eventData.event);
                } else if(az.deltaMode) {
                    if(!az.deltaStart) {
                        az.deltaStart = clickX;
                    } else {
                        azShowDelta(az.deltaStart, clickX);
                        az.deltaStart = null;
                    }
                }
            });
        }
        
        // ---- UPDATE CHARTS ----
        function azUpdateAllCharts() {
            az.strips.forEach(strip => {
                const el = az.plotlyCharts[strip.id];
                if(!el) return;
                
                const traces = strip.fields.map((fk, i) => {
                    const f = AZ_FIELDS[fk];
                    const d = az.data[fk];
                    const result = { x: [d.map(p => p.x)], y: [d.map(p => p.y)] };
                    if(f.type === 'state') {
                        result.text = [d.map(p => azStateName(fk, p.y))];
                    } else if(f.type === 'binary') {
                        result.text = [d.map(p => p.y ? 'ON' : 'OFF')];
                    }
                    return result;
                });
                
                const indices = strip.fields.map((_, i) => i);
                const update = {
                    x: traces.map(t => t.x[0]),
                    y: traces.map(t => t.y[0]),
                };
                // Include text arrays for state/binary traces
                const textArrays = traces.map(t => t.text ? t.text[0] : undefined);
                if(textArrays.some(t => t !== undefined)) {
                    update.text = textArrays.map(t => t || []);
                }
                
                // Update yaxis tick labels for state strips
                const layoutUpdate = {
                    'xaxis.range': az.xRange || undefined,
                    'xaxis.autorange': !az.xRange,
                };
                const stateFields = strip.fields.filter(k => AZ_FIELDS[k].type === 'state');
                if(stateFields.length === 1 && AZ_STATE_NAMES[stateFields[0]]) {
                    const sfk = stateFields[0];
                    const nameMap = AZ_STATE_NAMES[sfk];
                    const dataVals = new Set(az.data[sfk].map(p => p.y));
                    const allVals = Object.keys(nameMap).map(Number);
                    const showVals = (sfk === 'fault_code') ? allVals.filter(v => dataVals.has(v)) : allVals;
                    layoutUpdate['yaxis.tickvals'] = showVals;
                    layoutUpdate['yaxis.ticktext'] = showVals.map(v => nameMap[v] || String(v));
                }
                
                Plotly.update(el, update, layoutUpdate, indices);
            });
            
            azUpdateRangeLabel();
        }
        
        function azScheduleUpdate() {
            az.needsUpdate = true;
            if(!az.updateTimer) {
                az.updateTimer = setTimeout(() => {
                    az.updateTimer = null;
                    if(az.needsUpdate && !az.paused) {
                        azUpdateAllCharts();
                        az.needsUpdate = false;
                    }
                }, 300);
            }
        }
        
        // ---- DATA FEED (called from handleMsg) ----
        function azFeedData(msg) {
            if(az.mode !== 'live') return;
            
            const d = msg.data;
            const ts = new Date(msg.timestamp);
            
            if(msg.type === 'STATUS') {
                azPush('fsm_state', ts, d.fsm_state || 0);
                azPush('contactor_l1n', ts, d.contactors_l1_n ? 1 : 0);
                azPush('contactor_l2l3', ts, d.contactors_l2_l3 ? 1 : 0);
                azPush('fault_code', ts, d.fault_code || 0);
                azPush('socket_lock', ts, d.socket_lock_state || 0);
                azPush('proximity', ts, d.proximity || 0);
                azPush('supercap', ts, d.supercap_voltage || 0);
                azPush('rcm', ts, d.rcm_value || 0);
                
                // Track events
                if(d.fault_code && d.fault_code !== az._lastFault) {
                    const fname = d.fault_code_name || azStateName('fault_code', d.fault_code);
                    azAddEvent(ts, 'fault', fname + ' (' + d.fault_code + ')');
                }
                az._lastFault = d.fault_code || 0;
                
                if(d.fsm_state !== az._lastFsm) {
                    const name = d.fsm_state_name || azStateName('fsm_state', d.fsm_state);
                    azAddEvent(ts, 'state', name);
                }
                az._lastFsm = d.fsm_state;
                
                // Trigger checks
                if(az.showTriggers) azCheckTriggers(ts);
            }
            else if(msg.type === 'METER_LIVE_DATA') {
                azPush('voltage_l1', ts, d.voltage_l1 || 0);
                azPush('voltage_l2', ts, d.voltage_l2 || 0);
                azPush('voltage_l3', ts, d.voltage_l3 || 0);
                azPush('current_l1', ts, d.current_l1 || 0);
                azPush('current_l2', ts, d.current_l2 || 0);
                azPush('current_l3', ts, d.current_l3 || 0);
                azPush('active_power', ts, d.active_power_total || 0);
                azPush('power_factor', ts, d.power_factor_total || 0);
                azPush('frequency', ts, d.frequency || 0);
                
                if(az.showTriggers) azCheckTriggers(ts);
            }
            else if(msg.type === 'TEMPERATURE') {
                azPush('temp1', ts, d.temp1_celsius || 0);
                azPush('temp2', ts, d.temp2_celsius || 0);
                
                if(az.showTriggers) azCheckTriggers(ts);
            }
            
            azScheduleUpdate();
        }
        
        // Internal event tracking
        az._lastFault = 0;
        az._lastFsm = null;
        az._lastTrigger = {};
        
        function azPush(key, ts, val) {
            az.data[key].push({ x: ts, y: val });
            if(az.data[key].length > az.maxSamples) {
                az.data[key] = az.data[key].slice(-Math.floor(az.maxSamples * 0.8));
            }
            // Update full range
            if(!az.fullRange) az.fullRange = [ts, ts];
            else { if(ts < az.fullRange[0]) az.fullRange[0] = ts; if(ts > az.fullRange[1]) az.fullRange[1] = ts; }
        }
        
        // ---- TRIGGERS ----
        function azCheckTriggers(ts) {
            Object.entries(AZ_LIMITS).forEach(([fk, lim]) => {
                const d = az.data[fk];
                if(d.length === 0) return;
                const val = d[d.length - 1].y;
                const wasTriggered = az._lastTrigger[fk];
                const isTriggered = (lim.min !== undefined && val < lim.min) || (lim.max !== undefined && val > lim.max);
                
                if(isTriggered && !wasTriggered) {
                    const f = AZ_FIELDS[fk];
                    azAddEvent(ts, 'trigger', `${f.label}: ${val.toFixed(1)}${f.unit} (limit: ${lim.min||''}..${lim.max||''})`);
                }
                az._lastTrigger[fk] = isTriggered;
            });
        }
        
        // ---- EVENTS ----
        function azAddEvent(ts, type, msg) {
            az.events.push({ x: ts, type, msg });
            if(az.events.length > 5000) az.events.shift();
            if(az.showEvents) azRenderEvents();
        }
        
        function azRenderEvents() {
            const list = document.getElementById('az-events-list');
            const count = document.getElementById('az-event-count');
            if(!list) return;
            
            // Show most recent 200
            const recent = az.events.slice(-200).reverse();
            count.textContent = az.events.length;
            
            list.innerHTML = recent.map(e => {
                const t = e.x instanceof Date ? e.x : new Date(e.x);
                const ts = t.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }) + '.' + String(t.getMilliseconds()).padStart(3,'0');
                return `<div class="az-event-item" onclick="azJumpTo(new Date('${t.toISOString()}'))">
                    <span class="az-event-time">${ts}</span>
                    <span class="az-event-type ${e.type}">${e.type}</span>
                    <span class="az-event-msg">${e.msg}</span>
                </div>`;
            }).join('');
        }
        
        function azJumpTo(ts) {
            // Center view on this timestamp with 10-second window
            const halfWin = 5000;
            az.xRange = [new Date(ts.getTime() - halfWin), new Date(ts.getTime() + halfWin)];
            Object.values(az.plotlyCharts).forEach(div => {
                Plotly.relayout(div, { 'xaxis.range': az.xRange });
            });
            azUpdateRangeLabel();
        }
        
        // ---- MARKERS ----
        function azToggleMarkerMode() {
            az.markerMode = !az.markerMode;
            az.deltaMode = false;
            document.getElementById('az-marker-btn')?.classList.toggle('active', az.markerMode);
            document.getElementById('az-delta-btn')?.classList.remove('active');
        }
        
        let _azPendingMarkerX = null;
        function azShowMarkerInput(x, evt) {
            _azPendingMarkerX = x;
            const input = document.getElementById('az-marker-input');
            const nameInput = document.getElementById('az-marker-name');
            input.style.display = 'block';
            input.style.left = evt.clientX + 'px';
            input.style.top = evt.clientY + 'px';
            nameInput.value = '';
            nameInput.focus();
        }
        
        function azConfirmMarker() {
            const name = document.getElementById('az-marker-name').value || 'Marker ' + (az.markers.length + 1);
            az.markers.push({ x: _azPendingMarkerX, label: name });
            azAddEvent(_azPendingMarkerX, 'marker', name);
            document.getElementById('az-marker-input').style.display = 'none';
            azRebuildStrips();
        }
        
        function azCancelMarker() {
            document.getElementById('az-marker-input').style.display = 'none';
        }
        
        // ---- DELTA MEASUREMENT ----
        function azToggleDeltaMode() {
            az.deltaMode = !az.deltaMode;
            az.markerMode = false;
            az.deltaStart = null;
            document.getElementById('az-delta-btn')?.classList.toggle('active', az.deltaMode);
            document.getElementById('az-marker-btn')?.classList.remove('active');
            document.getElementById('az-delta-display').style.display = 'none';
        }
        
        function azShowDelta(t1, t2) {
            const dt = Math.abs(t2 - t1);
            const dtStr = dt < 1000 ? dt + 'ms' : (dt / 1000).toFixed(2) + 's';
            
            // Find value deltas for all visible fields
            let details = '';
            az.strips.forEach(strip => {
                strip.fields.forEach(fk => {
                    const d = az.data[fk];
                    if(d.length < 2) return;
                    const v1 = azInterpolate(d, t1);
                    const v2 = azInterpolate(d, t2);
                    if(v1 !== null && v2 !== null) {
                        const f = AZ_FIELDS[fk];
                        const dv = (v2 - v1).toFixed(2);
                        details += `<div class="az-tt-row"><span class="az-tt-label">${f.label}</span><span class="az-tt-value">${dv > 0 ? '+' : ''}${dv} ${f.unit}</span></div>`;
                    }
                });
            });
            
            const el = document.getElementById('az-delta-display');
            el.innerHTML = `<div class="dt">Δt = ${dtStr}</div>${details}`;
            el.style.display = 'block';
            el.style.left = '50%';
            el.style.top = '50%';
            el.style.transform = 'translate(-50%, -50%)';
            el.style.pointerEvents = 'auto';
            el.onclick = () => { el.style.display = 'none'; el.style.pointerEvents = 'none'; };
        }
        
        function azInterpolate(data, ts) {
            const t = ts.getTime();
            let closest = null, minDist = Infinity;
            for(let i = 0; i < data.length; i++) {
                const dist = Math.abs(data[i].x.getTime() - t);
                if(dist < minDist) { minDist = dist; closest = data[i]; }
            }
            return closest && minDist < 5000 ? closest.y : null;
        }
        
        // ---- ZOOM & PAN ----
        function azZoom(factor) {
            if(!az.fullRange) return;
            const range = az.xRange || [az.fullRange[0], az.fullRange[1]];
            const center = (new Date(range[0]).getTime() + new Date(range[1]).getTime()) / 2;
            const halfSpan = (new Date(range[1]).getTime() - new Date(range[0]).getTime()) / 2 * factor;
            az.xRange = [new Date(center - halfSpan), new Date(center + halfSpan)];
            Object.values(az.plotlyCharts).forEach(div => {
                Plotly.relayout(div, { 'xaxis.range': az.xRange });
            });
            azUpdateRangeLabel();
        }
        
        function azResetZoom() {
            az.xRange = null;
            Object.values(az.plotlyCharts).forEach(div => {
                Plotly.relayout(div, { 'xaxis.autorange': true });
            });
            azUpdateRangeLabel();
        }
        
        function azPan(fraction) {
            if(!az.xRange) return;
            const span = new Date(az.xRange[1]).getTime() - new Date(az.xRange[0]).getTime();
            const shift = span * fraction;
            az.xRange = [new Date(new Date(az.xRange[0]).getTime() + shift), new Date(new Date(az.xRange[1]).getTime() + shift)];
            Object.values(az.plotlyCharts).forEach(div => {
                Plotly.relayout(div, { 'xaxis.range': az.xRange });
            });
            azUpdateRangeLabel();
        }
        
        function azUpdateRangeLabel() {
            const el = document.getElementById('az-range-label');
            if(!el) return;
            const anyData = Object.values(az.data).some(d => d.length > 0);
            if(!anyData) { el.textContent = 'No data'; return; }
            
            if(az.xRange) {
                const r0 = new Date(az.xRange[0]);
                const r1 = new Date(az.xRange[1]);
                const dt = r1 - r0;
                const fmt = d => d.toLocaleTimeString('en-US', {hour12:false}) + '.' + String(d.getMilliseconds()).padStart(3,'0');
                const dtStr = dt < 1000 ? dt + 'ms' : dt < 60000 ? (dt/1000).toFixed(1) + 's' : (dt/60000).toFixed(1) + 'min';
                el.textContent = `${fmt(r0)} — ${fmt(r1)}  (${dtStr})  |  Scroll=zoom  Drag=select  Arrows=pan`;
            } else {
                const total = Object.values(az.data).reduce((a, d) => a + d.length, 0);
                el.textContent = `Full range  |  ${total.toLocaleString()} samples  |  Scroll=zoom  Drag=select  Arrows=pan`;
            }
        }
        
        // ---- CONTROLS ----
        function azTogglePause() {
            az.paused = !az.paused;
            const btn = document.getElementById('az-pause-btn');
            if(btn) btn.innerHTML = az.paused ? '▶ <span class="az-shortcut">Space</span>' : '⏸ <span class="az-shortcut">Space</span>';
            const badge = document.getElementById('az-mode-badge');
            if(badge && az.mode === 'live') {
                badge.textContent = az.paused ? '⏸ PAUSED' : '● LIVE';
                badge.className = 'az-mode-badge ' + (az.paused ? 'paused' : 'live');
            }
            if(!az.paused) azUpdateAllCharts();
        }
        
        function azToggleStats() {
            az.showStats = !az.showStats;
            document.getElementById('az-stats-btn')?.classList.toggle('active', az.showStats);
            if(az.showStats) azUpdateStats();
            else az.strips.forEach(s => { const el = document.getElementById('az-stats-' + s.id); if(el) el.textContent = ''; });
        }
        
        function azUpdateStats() {
            az.strips.forEach(strip => {
                const statsEl = document.getElementById('az-stats-' + strip.id);
                if(!statsEl) return;
                const isDigital = strip.fields.some(k => AZ_FIELDS[k].type === 'state' || AZ_FIELDS[k].type === 'binary');
                if(isDigital) { statsEl.textContent = ''; return; }
                
                const parts = [];
                strip.fields.forEach(fk => {
                    const d = az.data[fk];
                    const visible = az.xRange ? d.filter(p => p.x >= az.xRange[0] && p.x <= az.xRange[1]) : d;
                    if(visible.length > 0) {
                        const vals = visible.map(p => p.y);
                        const min = Math.min(...vals), max = Math.max(...vals);
                        const avg = vals.reduce((a,b) => a+b, 0) / vals.length;
                        if(strip.fields.length > 1) {
                            const short = AZ_FIELDS[fk].label.split(' ').pop();
                            parts.push(`${short}:${avg.toFixed(1)}`);
                        } else {
                            parts.push(`min:${min.toFixed(1)} avg:${avg.toFixed(1)} max:${max.toFixed(1)}`);
                        }
                    }
                });
                statsEl.textContent = parts.join(' | ');
            });
        }
        
        function azToggleTriggers() {
            az.showTriggers = !az.showTriggers;
            document.getElementById('az-trigger-btn')?.classList.toggle('active', az.showTriggers);
            azRebuildStrips();
        }
        
        function azToggleEvents() {
            az.showEvents = !az.showEvents;
            document.getElementById('az-events-btn')?.classList.toggle('active', az.showEvents);
            document.getElementById('az-events-panel')?.classList.toggle('hidden', !az.showEvents);
            if(az.showEvents) azRenderEvents();
        }
        
        function azToggleTheme() {
            az.isLight = !az.isLight;
            document.getElementById('az-container')?.classList.toggle('light', az.isLight);
            document.getElementById('az-theme-btn').textContent = az.isLight ? '☀' : '🌙';
            azRebuildStrips();
        }
        
        function azToggleFullscreen() {
            az.isFullscreen = !az.isFullscreen;
            document.getElementById('az-container')?.classList.toggle('fullscreen', az.isFullscreen);
            document.getElementById('az-fullscreen-btn').textContent = az.isFullscreen ? '⊗' : '⛶';
            setTimeout(() => window.dispatchEvent(new Event('resize')), 100);
        }
        
        function azCollapseStrip(stripId) {
            document.getElementById('az-strip-' + stripId)?.classList.toggle('collapsed');
        }
        
        function azFullscreenStrip(stripId) {
            const chart = document.getElementById('az-chart-' + stripId);
            if(!chart) return;
            if(chart.style.height === '100vh') {
                chart.style.height = (az.stripHeights[stripId] || 120) + 'px';
            } else {
                chart.style.height = '100vh';
            }
            Plotly.Plots.resize(chart);
        }
        
        // ---- RESIZE HANDLES ----
        let _azResizing = null;
        function azStartResize(e, handle) {
            e.preventDefault();
            const above = handle.dataset.above;
            const chartEl = document.getElementById('az-chart-' + above);
            if(!chartEl) return;
            
            _azResizing = { el: chartEl, startY: e.clientY, startH: chartEl.offsetHeight, stripId: above };
            handle.classList.add('active');
            
            const onMove = (e2) => {
                if(!_azResizing) return;
                const dy = e2.clientY - _azResizing.startY;
                const newH = Math.max(40, _azResizing.startH + dy);
                _azResizing.el.style.height = newH + 'px';
            };
            
            const onUp = () => {
                if(_azResizing) {
                    az.stripHeights[_azResizing.stripId] = _azResizing.el.offsetHeight;
                    Plotly.Plots.resize(_azResizing.el);
                }
                handle.classList.remove('active');
                _azResizing = null;
                document.removeEventListener('mousemove', onMove);
                document.removeEventListener('mouseup', onUp);
            };
            
            document.addEventListener('mousemove', onMove);
            document.addEventListener('mouseup', onUp);
        }
        
        // ---- CSV OFFLINE MODE ----
        function azLoadCSV() {
            document.getElementById('az-csv-input').click();
        }
        
        document.getElementById('az-csv-input')?.addEventListener('change', (e) => {
            const file = e.target.files[0];
            if(!file) return;
            
            az.mode = 'offline';
            az.csvFilename = file.name;
            const badge = document.getElementById('az-mode-badge');
            if(badge) { badge.textContent = '📁 ' + file.name.slice(0, 18); badge.className = 'az-mode-badge offline'; }
            
            // Clear existing data
            Object.keys(az.data).forEach(k => az.data[k] = []);
            az.events = [];
            az.markers = [];
            az.fullRange = null;
            az.xRange = null;
            
            const reader = new FileReader();
            reader.onload = (ev) => {
                azParseCSV(ev.target.result);
                azRebuildStrips();
            };
            reader.readAsText(file);
        });
        
        function azParseCSV(text) {
            const lines = text.split('\\n');
            if(lines.length < 2) return;
            
            const headers = lines[0].split(',').map(h => h.trim());
            const getIdx = (name) => headers.indexOf(name);
            
            // Column indices
            const cols = {
                ts: getIdx('timestamp_iso'), dir: getIdx('direction'), type: getIdx('type'),
                fsm: getIdx('fsm_state'), fault: getIdx('fault_code'), faultName: getIdx('fault_name'),
                prox: getIdx('proximity'), imd: getIdx('imd_state'), socket: getIdx('socket_lock'),
                sc: getIdx('supercap_v'), cl1n: getIdx('contactors_l1n'), cl2l3: getIdx('contactors_l2l3'),
                rcm: getIdx('rcm_value'),
                vl1: getIdx('voltage_l1'), vl2: getIdx('voltage_l2'), vl3: getIdx('voltage_l3'),
                il1: getIdx('current_l1'), il2: getIdx('current_l2'), il3: getIdx('current_l3'),
                pw: getIdx('power_w'), pf: getIdx('power_factor'), freq: getIdx('frequency'),
                t1: getIdx('temp1'), t2: getIdx('temp2'),
            };
            
            let lastFsm = null, lastFault = 0;
            
            for(let i = 1; i < lines.length; i++) {
                const line = lines[i].trim();
                if(!line) continue;
                
                // Simple CSV parse (handles quoted fields)
                const vals = [];
                let inQuote = false, field = '';
                for(let c = 0; c < line.length; c++) {
                    const ch = line[c];
                    if(ch === '"') { inQuote = !inQuote; continue; }
                    if(ch === ',' && !inQuote) { vals.push(field); field = ''; continue; }
                    field += ch;
                }
                vals.push(field);
                
                if(cols.ts < 0 || !vals[cols.ts]) continue;
                const ts = new Date(vals[cols.ts]);
                if(isNaN(ts)) continue;
                
                const num = (idx) => idx >= 0 && vals[idx] ? parseFloat(vals[idx]) || 0 : 0;
                const bool = (idx) => idx >= 0 && (vals[idx] === 'True' || vals[idx] === '1' || vals[idx] === 'true');
                
                // Push all fields
                if(cols.vl1 >= 0) { const v = num(cols.vl1); if(v) azPush('voltage_l1', ts, v); }
                if(cols.vl2 >= 0) { const v = num(cols.vl2); if(v) azPush('voltage_l2', ts, v); }
                if(cols.vl3 >= 0) { const v = num(cols.vl3); if(v) azPush('voltage_l3', ts, v); }
                if(cols.il1 >= 0) azPush('current_l1', ts, num(cols.il1));
                if(cols.il2 >= 0) azPush('current_l2', ts, num(cols.il2));
                if(cols.il3 >= 0) azPush('current_l3', ts, num(cols.il3));
                if(cols.pw >= 0) azPush('active_power', ts, num(cols.pw));
                if(cols.pf >= 0) azPush('power_factor', ts, num(cols.pf));
                if(cols.freq >= 0) { const v = num(cols.freq); if(v) azPush('frequency', ts, v); }
                if(cols.sc >= 0) azPush('supercap', ts, num(cols.sc));
                if(cols.t1 >= 0) azPush('temp1', ts, num(cols.t1));
                if(cols.t2 >= 0) azPush('temp2', ts, num(cols.t2));
                if(cols.rcm >= 0) azPush('rcm', ts, num(cols.rcm));
                if(cols.fsm >= 0) azPush('fsm_state', ts, num(cols.fsm));
                if(cols.cl1n >= 0) azPush('contactor_l1n', ts, bool(cols.cl1n) ? 1 : 0);
                if(cols.cl2l3 >= 0) azPush('contactor_l2l3', ts, bool(cols.cl2l3) ? 1 : 0);
                if(cols.fault >= 0) azPush('fault_code', ts, num(cols.fault));
                if(cols.socket >= 0) azPush('socket_lock', ts, num(cols.socket));
                if(cols.prox >= 0) azPush('proximity', ts, num(cols.prox));
                
                // Events
                const fsmVal = num(cols.fsm);
                if(fsmVal !== lastFsm) {
                    azAddEvent(ts, 'state', azStateName('fsm_state', fsmVal));
                    lastFsm = fsmVal;
                }
                const faultVal = num(cols.fault);
                if(faultVal && faultVal !== lastFault) {
                    const faultName = (cols.faultName >= 0 ? vals[cols.faultName] : null) || azStateName('fault_code', faultVal);
                    azAddEvent(ts, 'fault', faultName + ' (' + faultVal + ')');
                }
                lastFault = faultVal;
            }
        }
        
        function azGoLive() {
            az.mode = 'live';
            const badge = document.getElementById('az-mode-badge');
            if(badge) { badge.textContent = '● LIVE'; badge.className = 'az-mode-badge live'; }
            // Don't clear data - user might want to keep it
        }
        
        // ---- EXPORT ----
        function azExportPNG() {
            const strips = document.getElementById('az-strips');
            if(!strips) return;
            
            // Use Plotly's built-in image export on each chart
            const promises = az.strips.map(strip => {
                const el = az.plotlyCharts[strip.id];
                if(!el) return null;
                return Plotly.toImage(el, { format: 'png', width: 1200, height: az.stripHeights[strip.id] || 120 });
            }).filter(Boolean);
            
            // For single strip, download directly
            if(promises.length === 1) {
                promises[0].then(url => {
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = 'analyzer_' + new Date().toISOString().slice(0,19).replace(/:/g,'-') + '.png';
                    a.click();
                });
            } else {
                // For multiple, just export the first one and note
                Promise.all(promises).then(urls => {
                    urls.forEach((url, i) => {
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `analyzer_strip${i+1}_${new Date().toISOString().slice(0,19).replace(/:/g,'-')}.png`;
                        a.click();
                    });
                });
            }
        }
        
        function azExportCSV() {
            const enabledFields = Object.keys(AZ_FIELDS).filter(k => az.enabled[k]);
            if(enabledFields.length === 0) return;
            
            // Merge all timestamps
            const allTs = new Set();
            enabledFields.forEach(k => az.data[k].forEach(p => allTs.add(p.x.getTime())));
            const sorted = [...allTs].sort((a,b) => a - b);
            
            // Filter to visible range
            const filtered = az.xRange 
                ? sorted.filter(t => t >= new Date(az.xRange[0]).getTime() && t <= new Date(az.xRange[1]).getTime())
                : sorted;
            
            // Build CSV
            let csv = 'timestamp,' + enabledFields.map(k => AZ_FIELDS[k].label).join(',') + '\\n';
            
            const dataMap = {};
            enabledFields.forEach(k => {
                dataMap[k] = {};
                az.data[k].forEach(p => { dataMap[k][p.x.getTime()] = p.y; });
            });
            
            filtered.forEach(t => {
                const ts = new Date(t).toISOString();
                const vals = enabledFields.map(k => dataMap[k][t] !== undefined ? dataMap[k][t] : '');
                csv += ts + ',' + vals.join(',') + '\\n';
            });
            
            const blob = new Blob([csv], { type: 'text/csv' });
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = 'analyzer_export_' + new Date().toISOString().slice(0,19).replace(/:/g,'-') + '.csv';
            a.click();
        }
        
        function azCopyReport() {
            const enabledFields = Object.keys(AZ_FIELDS).filter(k => az.enabled[k]);
            let report = '=== PowerBox Analyzer Report ===\\n';
            report += 'Generated: ' + new Date().toISOString() + '\\n';
            if(az.csvFilename) report += 'Source: ' + az.csvFilename + '\\n';
            report += 'Mode: ' + az.mode + '\\n\\n';
            
            if(az.xRange) {
                report += 'Visible range: ' + new Date(az.xRange[0]).toISOString() + ' → ' + new Date(az.xRange[1]).toISOString() + '\\n\\n';
            }
            
            report += '--- Statistics ---\\n';
            enabledFields.forEach(k => {
                const f = AZ_FIELDS[k];
                const d = az.data[k];
                const visible = az.xRange ? d.filter(p => p.x >= az.xRange[0] && p.x <= az.xRange[1]) : d;
                if(visible.length > 0 && !f.type) {
                    const vals = visible.map(p => p.y);
                    const min = Math.min(...vals), max = Math.max(...vals);
                    const avg = vals.reduce((a,b) => a+b, 0) / vals.length;
                    report += `${f.label}: min=${min.toFixed(2)} avg=${avg.toFixed(2)} max=${max.toFixed(2)} ${f.unit} (${visible.length} samples)\\n`;
                }
            });
            
            if(az.markers.length > 0) {
                report += '\\n--- Markers ---\\n';
                az.markers.forEach(m => {
                    report += `[${new Date(m.x).toISOString()}] ${m.label}\\n`;
                });
            }
            
            if(az.events.length > 0) {
                report += '\\n--- Events (last 50) ---\\n';
                az.events.slice(-50).forEach(e => {
                    report += `[${new Date(e.x).toISOString()}] ${e.type}: ${e.msg}\\n`;
                });
            }
            
            navigator.clipboard.writeText(report).then(() => {
                const btn = event.target;
                const orig = btn.textContent;
                btn.textContent = '✓ Copied';
                setTimeout(() => btn.textContent = orig, 1500);
            });
        }
        
        // ---- KEYBOARD SHORTCUTS ----
        document.addEventListener('keydown', (e) => {
            // Only handle when analyzer is active
            const azView = document.getElementById('view-analyzer');
            if(!azView || !azView.classList.contains('active')) return;
            // Skip if typing in input
            if(e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
            
            switch(e.key) {
                case ' ': e.preventDefault(); azTogglePause(); break;
                case '+': case '=': azZoom(0.5); break;
                case '-': azZoom(2); break;
                case 'Home': azResetZoom(); break;
                case 'ArrowLeft': azPan(-0.2); break;
                case 'ArrowRight': azPan(0.2); break;
                case 'm': case 'M': azToggleMarkerMode(); break;
                case 'd': case 'D': azToggleDeltaMode(); break;
                case 's': case 'S': azToggleStats(); break;
                case 't': case 'T': azToggleTriggers(); break;
                case 'e': case 'E': azToggleEvents(); break;
                case 'l': case 'L': azToggleTheme(); break;
                case 'f': case 'F': azToggleFullscreen(); break;
                case '1': azPreset('electrical'); break;
                case '2': azPreset('thermal'); break;
                case '3': azPreset('digital'); break;
                case '4': azPreset('charging'); break;
                case '5': azPreset('full'); break;
                case 'Escape': 
                    if(az.isFullscreen) azToggleFullscreen();
                    if(az.markerMode) azToggleMarkerMode();
                    if(az.deltaMode) azToggleDeltaMode();
                    azCancelMarker();
                    break;
            }
        });
        
        // Self-initialize when DOM is ready (this script loads after the main script)
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', azInit);
        } else {
            azInit();
        }
    '''
