        // ========== THEME MANAGEMENT ==========
        const THEME_CHART_COLORS = {
            '':            { text: '#c9d1d9', grid: '#30363d', plotBg: 'rgba(22,27,34,0.8)', modeBg: 'rgba(0,0,0,0.5)', modeActive: '#58a6ff' },
            'slate':       { text: '#e2e8f0', grid: '#3b4559', plotBg: 'rgba(38,45,58,0.8)', modeBg: 'rgba(0,0,0,0.4)', modeActive: '#60a5fa' },
            'industrial':  { text: '#e8e0d4', grid: '#4a443b', plotBg: 'rgba(42,39,36,0.8)', modeBg: 'rgba(0,0,0,0.4)', modeActive: '#f59e0b' },
            'arctic':      { text: '#edf2f7', grid: '#4a5568', plotBg: 'rgba(50,59,78,0.8)', modeBg: 'rgba(0,0,0,0.4)', modeActive: '#4fc3f7' },
            'light':       { text: '#1e293b', grid: '#cbd5e1', plotBg: 'rgba(241,245,249,0.8)', modeBg: 'rgba(255,255,255,0.7)', modeActive: '#2563eb' },
            'midnight':    { text: '#e0f2fe', grid: '#1e3a5f', plotBg: 'rgba(17,24,39,0.8)', modeBg: 'rgba(0,0,0,0.5)', modeActive: '#22d3ee' }
        };
        
        function applyTheme(name) {
            if (name) {
                document.documentElement.setAttribute('data-theme', name);
            } else {
                document.documentElement.removeAttribute('data-theme');
            }
            // Update swatches
            document.querySelectorAll('.theme-swatch').forEach(s => {
                s.classList.toggle('active', (s.dataset.theme || '') === name);
            });
            // Persist
            try { localStorage.setItem('pb-theme', name); } catch(e) {}
            // Update Plotly charts
            updateChartTheme(name);
        }
        
        function updateChartTheme(name) {
            const c = THEME_CHART_COLORS[name] || THEME_CHART_COLORS[''];
            // Refresh shared layout objects
            chartLayout = getChartLayout();
            dark = getDarkTheme();
            const themeLayout = {
                font: { color: c.text, size: 10 },
                plot_bgcolor: c.plotBg,
                xaxis: { gridcolor: c.grid, linecolor: c.grid, zerolinecolor: c.grid, tickfont: { color: c.text } },
                yaxis: { gridcolor: c.grid, linecolor: c.grid, zerolinecolor: c.grid, tickfont: { color: c.text } },
                modebar: { bgcolor: c.modeBg, color: c.text, activecolor: c.modeActive }
            };
            // Relayout all plotly charts (main + diag + phase)
            ['ch-v','ch-i','ch-p','ch-sys','ch-radar'].forEach(id => {
                const el = document.getElementById(id);
                if (el && el.data) {
                    try { Plotly.relayout(el, themeLayout); } catch(e) {}
                }
            });
            // Update gauges
            document.querySelectorAll('.gauge').forEach(el => {
                if (el.data) {
                    try { Plotly.relayout(el.id, { font: { color: c.text } }); } catch(e) {}
                }
            });
        }
        
        // Load saved theme on startup
        (function() {
            try {
                const saved = localStorage.getItem('pb-theme');
                if (saved) {
                    document.documentElement.setAttribute('data-theme', saved);
                    // Defer swatch update until DOM ready
                    document.addEventListener('DOMContentLoaded', () => {
                        document.querySelectorAll('.theme-swatch').forEach(s => {
                            s.classList.toggle('active', (s.dataset.theme || '') === saved);
                        });
                    });
                }
            } catch(e) {}
        })();
        
        const WS_PORT = %%WS_PORT%%;
        let ws = null;
        let msgCount = 0, totalMsgs = 0, faultCount = 0, maxPower = 0, chargeTime = 0;
        let sessionStart = Date.now();
        const maxPts = 120;
        
        // CRC tracking
        let crcOk = 0, crcErrors = 0, lastCrc = '---';
        
        // Performance: throttle chart updates
        let chartUpdatePending = false;
        let lastChartUpdate = 0;
        let CHART_UPDATE_INTERVAL = 500; // Default 500ms, configurable
        let paused = false;
        let _currentView = 'overview';
        
        // All live data
        const live = {
            // Electrical
            v: [0,0,0], i: [0,0,0], p: [0,0,0,0], q: [0,0,0,0], s: [0,0,0,0], pf: [0,0,0,0],
            freq: 50, energy: [0,0,0,0],
            // Status
            fsm: 'IDLE', fsmId: 1, tick: 0,
            sc: 24.5, t1: 25, t2: 25,
            limH: 32, limS: 32, limA: 0,
            contL1: false, contL2: false, lockState: 0,
            faultCode: 0, faultName: 'None', faultBits: 0,
            // Safety
            imd: 0, imdName: '---', rcm: 0, prox: 0, proxName: '---',
            lockSense: false, relayWeld: [false,false],
            // Device
            fw: '---', sn: '---', board: '---', meter: '---',
            // Raw
            inputs: 0, outputs: 0,
            // CRC
            crcTotal: 0, crcErrors: 0, crcRate: 0, lastCrc: 0, lastCrcValid: true
        };
        
        // Chart options - per-chart zero toggle
        let chartOptions = {
            showZero: { v: true, i: true, p: true, sys: false },
            autoScale: true,
            sysChartMode: 'fsm'  // 'fsm' or 'sys'
        };
        
        // FSM state names for Y-axis labels (short) and hover (full)
        // Must match core/constants.py FSM_STATES
        const FSM_STATES = {
            0: 'INIT',
            1: 'IMD_I',
            2: 'IMD_T',
            3: 'NORM',
            4: 'CHG_M',
            5: 'CHG_A',
            6: 'WELD',
            7: 'W_NRM',
            8: 'FAULT',
            9: 'PAUSE',
            10: 'U_FLT',
            11: 'N_FLT',
            12: 'IMD_M',
            13: 'CALIB'
        };
        const FSM_STATES_FULL = {
            0: 'INIT',
            1: 'IMD_INIT',
            2: 'IMD_SELF_TEST',
            3: 'NORM',
            4: 'CHARGING_MAIN',
            5: 'CHARGING_AUX',
            6: 'WELD_DETECT',
            7: 'WAIT_NORM',
            8: 'FAULT',
            9: 'PAUSE',
            10: 'USER_RESETTABLE_FAULT',
            11: 'NON_RECOVERABLE_FAULT',
            12: 'IMD_METERS_TESTS',
            13: 'RT_CALIBRATION'
        };
        
        function toggleZero(chart) {
            chartOptions.showZero[chart] = !chartOptions.showZero[chart];
            const btn = document.getElementById('zero-' + chart);
            if (btn) {
                btn.classList.toggle('active', chartOptions.showZero[chart]);
            }
            // Save and force immediate chart update
            saveChartOptions();
            lastChartUpdate = 0;
        }
        
        function toggleChartMode(mode) {
            chartOptions.sysChartMode = mode;
            document.getElementById('toggle-fsm').classList.toggle('active', mode === 'fsm');
            document.getElementById('toggle-sys').classList.toggle('active', mode === 'sys');
            saveChartOptions();
            lastChartUpdate = 0;
        }
        
        function saveChartOptions() {
            // Save per-chart zero settings
            localStorage.setItem('chartOptions', JSON.stringify(chartOptions));
        }
        
        function loadChartOptions() {
            try {
                const saved = localStorage.getItem('chartOptions');
                if (saved) {
                    const parsed = JSON.parse(saved);
                    // Handle both old format (boolean) and new format (object)
                    if (typeof parsed.showZero === 'object') {
                        chartOptions.showZero = parsed.showZero;
                    }
                    // Load chart mode
                    if (parsed.sysChartMode) {
                        chartOptions.sysChartMode = parsed.sysChartMode;
                    }
                    // Update button states
                    ['v', 'i', 'p', 'sys'].forEach(chart => {
                        const btn = document.getElementById('zero-' + chart);
                        if (btn) {
                            btn.classList.toggle('active', chartOptions.showZero[chart]);
                        }
                    });
                    // Update chart mode toggle buttons
                    document.getElementById('toggle-fsm')?.classList.toggle('active', chartOptions.sysChartMode === 'fsm');
                    document.getElementById('toggle-sys')?.classList.toggle('active', chartOptions.sysChartMode === 'sys');
                }
            } catch(e) {}
        }
        
        // Data buffers
        const buf = {
            v: {x:[],l1:[],l2:[],l3:[]},
            i: {x:[],l1:[],l2:[],l3:[]},
            p: {x:[],total:[],l1:[],l2:[],l3:[]},
            sc: {x:[],v:[]},
            t: {x:[],t1:[],t2:[]},
            e: {x:[],fwd:[]},
            fsm: [],
            events: [],
            // Timeline tracking
            timeline: {
                fsm: [],      // {ts, state, name}
                c1: [],       // {ts, on}
                c2: []        // {ts, on}
            }
        };
        
        // Buffer and timeline constants
        const MAX_SAMPLES = 500;
        const MAX_TIMELINE_ENTRIES = 500;
        let lastFsmState = null;
        let lastC1State = null;
        let lastC2State = null;
        let timelineStartTime = null;
        
        // Pause/Resume toggle
        function togglePause() {
            paused = !paused;
            const btn = document.getElementById('pause-btn');
            btn.textContent = paused ? '⏸' : '▶';
            btn.classList.toggle('paused', paused);
            btn.title = paused ? 'Resume updates' : 'Pause updates';
        }
        
        // Zoom charts (factor < 1 = zoom in, > 1 = zoom out)
        function zoomCharts(factor) {
            ['ch-v', 'ch-i', 'ch-p', 'ch-sys'].forEach(id => {
                const el = document.getElementById(id);
                if (el && el.layout) {
                    const xaxis = el.layout.xaxis || {};
                    const yaxis = el.layout.yaxis || {};
                    
                    if (xaxis.range) {
                        const xMid = (xaxis.range[0] + xaxis.range[1]) / 2;
                        const xHalf = (xaxis.range[1] - xaxis.range[0]) / 2 * factor;
                        Plotly.relayout(id, {
                            'xaxis.range': [xMid - xHalf, xMid + xHalf]
                        });
                    }
                }
            });
        }
        
        // Reset charts to auto-range
        function resetCharts() {
            ['ch-v', 'ch-i', 'ch-p', 'ch-sys'].forEach(id => {
                Plotly.relayout(id, {
                    'xaxis.autorange': true,
                    'yaxis.autorange': true
                });
            });
        }
        
        // Clear all data buffers
        function clearData() {
            if (!confirm('Clear all chart data?')) return;
            
            // Reset buffers
            buf.v = {x:[],l1:[],l2:[],l3:[]};
            buf.i = {x:[],l1:[],l2:[],l3:[]};
            buf.p = {x:[],total:[],l1:[],l2:[],l3:[]};
            buf.sc = {x:[],v:[]};
            buf.t = {x:[],t1:[],t2:[]};
            buf.e = {x:[],fwd:[]};
            buf.events = [];
            
            // Reset stats
            totalMsgs = 0;
            faultCount = 0;
            maxPower = 0;
            chargeTime = 0;
            sessionStart = Date.now();
            
            // Reset CRC stats
            crcOk = 0;
            crcErrors = 0;
            lastCrc = '---';
            
            // Update display
            doChartUpdate();
            updateEvents();
            updateStats();
            updateCrcStats();
        }
        
        // Clear ALL data across all tabs
        function clearAllData() {
            if (!confirm('Clear ALL data (charts, history, debug logs, timeline)?')) return;
            
            // Clear chart data
            buf.v = {x:[],l1:[],l2:[],l3:[]};
            buf.i = {x:[],l1:[],l2:[],l3:[]};
            buf.p = {x:[],total:[],l1:[],l2:[],l3:[]};
            buf.sc = {x:[],v:[]};
            buf.t = {x:[],t1:[],t2:[]};
            buf.e = {x:[],fwd:[]};
            buf.events = [];
            
            // Clear timeline
            buf.timeline = {fsm:[], c1:[], c2:[]};
            buf.fsm = [];
            timelineStartTime = null;
            lastFsmState = null;
            lastC1State = null;
            lastC2State = null;
            
            // Reset stats
            totalMsgs = 0;
            faultCount = 0;
            maxPower = 0;
            chargeTime = 0;
            sessionStart = Date.now();
            
            // Reset CRC stats
            crcOk = 0;
            crcErrors = 0;
            lastCrc = '---';
            
            // Clear debug raw log
            debugRawLog.length = 0;
            debugRawTxCount = 0;
            debugRawRxCount = 0;
            debugRawCrcErrors = 0;
            _debugRawDirty = false;
            _historyDirty = false;
            
            // Clear debug FSM history
            debugFsmHistory.length = 0;
            
            // Clear debugLastMsg
            Object.keys(debugLastMsg).forEach(k => debugLastMsg[k] = null);
            
            // Clear history tab
            historyEvents.length = 0;
            historyMarkers.length = 0;
            historyStats.changes = 0;
            historyStats.faults = 0;
            historyStats.commands = 0;
            historyStats.markers = 0;
            historyStartTime = null;
            historySelectedEvent = null;
            Object.keys(historyPrevValues).forEach(k => delete historyPrevValues[k]);
            
            // Update all displays
            doChartUpdate();
            updateEvents();
            updateStats();
            updateCrcStats();
            updateTimeline();
            updateDebugRawLog();
            updateHistoryDisplay();
            updateFooter();
            try { mtClearAll(); } catch(e) {}
        }
        
        // Update footer status bar
        function updateFooter() {
            const dur = Math.floor((Date.now() - sessionStart) / 1000);
            const hours = Math.floor(dur / 3600);
            const mins = Math.floor((dur % 3600) / 60);
            const secs = dur % 60;
            const timeStr = hours.toString().padStart(2,'0') + ':' + mins.toString().padStart(2,'0') + ':' + secs.toString().padStart(2,'0');
            
            const footerSession = document.getElementById('footer-session');
            if(footerSession) footerSession.textContent = timeStr;
            
            const footerCrcOk = document.getElementById('footer-crc-ok');
            if(footerCrcOk) footerCrcOk.textContent = crcOk;
            
            const footerCrcErr = document.getElementById('footer-crc-err');
            if(footerCrcErr) {
                footerCrcErr.textContent = crcErrors;
                footerCrcErr.className = 'status-value ' + (crcErrors > 0 ? 'bad' : 'good');
            }
        }
        
        // Update footer periodically
        let _footerInterval = setInterval(updateFooter, 1000);
        
        // Update rate slider handler
        document.getElementById('update-rate').addEventListener('input', function(e) {
            CHART_UPDATE_INTERVAL = parseInt(e.target.value);
            document.getElementById('update-rate-val').textContent = CHART_UPDATE_INTERVAL + 'ms';
            try { localStorage.setItem('pb-update-rate', CHART_UPDATE_INTERVAL); } catch(e) {}
        });
        
        // Load saved update rate (#27)
        function loadUpdateRate() {
            try {
                const saved = localStorage.getItem('pb-update-rate');
                if (saved) {
                    CHART_UPDATE_INTERVAL = parseInt(saved);
                    const slider = document.getElementById('update-rate');
                    if (slider) slider.value = CHART_UPDATE_INTERVAL;
                    document.getElementById('update-rate-val').textContent = CHART_UPDATE_INTERVAL + 'ms';
                }
            } catch(e) {}
        }
        
        // Blink live indicator
        function blinkLive() {
            const el = document.getElementById('live-indicator');
            if (el && !paused) {
                el.classList.add('blink');
                setTimeout(() => el.classList.remove('blink'), 200);
            }
        }
        
        // Chart layout - theme-aware
        function getChartLayout() {
            const theme = document.documentElement.getAttribute('data-theme') || '';
            const c = THEME_CHART_COLORS[theme] || THEME_CHART_COLORS[''];
            return {
                paper_bgcolor: 'rgba(0,0,0,0)',
                plot_bgcolor: c.plotBg,
                font: { color: c.text, size: 10 },
                margin: { l: 50, r: 50, t: 30, b: 30 },
                xaxis: { 
                    gridcolor: c.grid, 
                    tickformat: '%H:%M:%S',
                    linecolor: c.grid,
                    zerolinecolor: c.grid
                },
                yaxis: { 
                    gridcolor: c.grid,
                    linecolor: c.grid,
                    zerolinecolor: c.grid
                },
                showlegend: true,
                legend: { x: 0, y: 1.15, orientation: 'h', bgcolor: 'rgba(0,0,0,0)', font: {size: 10} },
                modebar: { bgcolor: c.modeBg, color: c.text, activecolor: c.modeActive }
            };
        }
        // For backward compat - used via spread in doChartUpdate
        let chartLayout = getChartLayout();
        
        const chartConfig = {
            responsive: true,
            displayModeBar: true,
            modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d'],
            displaylogo: false,
            scrollZoom: true
        };
        
        // Calculate min/max/avg for annotations
        function getStats(arr) {
            if (!arr || arr.length === 0) return { min: 0, max: 0, avg: 0, last: 0 };
            const valid = arr.filter(v => v !== null && v !== undefined && !isNaN(v));
            if (valid.length === 0) return { min: 0, max: 0, avg: 0, last: 0 };
            const min = Math.min(...valid);
            const max = Math.max(...valid);
            const avg = valid.reduce((a,b) => a+b, 0) / valid.length;
            const last = valid[valid.length - 1];
            return { min, max, avg, last };
        }
        
        // Create annotations for min/max
        function makeAnnotations(stats, unit, yref='y') {
            const annotations = [];
            const style = getComputedStyle(document.documentElement);
            const hiColor = style.getPropertyValue('--success').trim() || '#3fb950';
            const loColor = style.getPropertyValue('--danger').trim() || '#f85149';
            if (stats.max !== stats.min) {
                annotations.push({
                    x: 1, y: stats.max, xref: 'paper', yref: yref,
                    text: `▲${stats.max.toFixed(1)}${unit}`, showarrow: false,
                    font: { size: 9, color: hiColor }, xanchor: 'left'
                });
                annotations.push({
                    x: 1, y: stats.min, xref: 'paper', yref: yref,
                    text: `▼${stats.min.toFixed(1)}${unit}`, showarrow: false,
                    font: { size: 9, color: loColor }, xanchor: 'left'
                });
            }
            return annotations;
        }
        
        // Throttled chart update function
        function scheduleChartUpdate() {
            if (paused) return;
            
            const now = Date.now();
            const timeSinceLastUpdate = now - lastChartUpdate;
            
            if (timeSinceLastUpdate >= CHART_UPDATE_INTERVAL) {
                requestAnimationFrame(() => {
                    doChartUpdate();
                    lastChartUpdate = Date.now();
                    chartUpdatePending = false;
                    blinkLive();
                });
            } else if (!chartUpdatePending) {
                chartUpdatePending = true;
                setTimeout(() => {
                    if (!paused) {
                        requestAnimationFrame(() => {
                            doChartUpdate();
                            lastChartUpdate = Date.now();
                            blinkLive();
                        });
                    }
                    chartUpdatePending = false;
                }, CHART_UPDATE_INTERVAL - timeSinceLastUpdate);
            }
        }
        
        // Actual chart update (called by throttle)
        function doChartUpdate() {
            // Only update charts if Charts view is active and charts are initialized
            if (!_chartsReady) return;
            const chartsActive = document.getElementById('view-charts').classList.contains('active');
            const phaseActive = document.getElementById('view-phase').classList.contains('active');
            const overviewActive = document.getElementById('view-overview').classList.contains('active');
            
            if (chartsActive) {
                // Get stats for annotations
                const vStats = getStats(buf.v.l1);
                const iStats = getStats(buf.i.l1);
                const pStats = getStats(buf.p.total);
                const scStats = getStats(buf.sc.v);
                
                // Per-chart zero options
                const showZeroV = chartOptions.showZero.v;
                const showZeroI = chartOptions.showZero.i;
                const showZeroP = chartOptions.showZero.p;
                const showZeroSys = chartOptions.showZero.sys;
                
                // Voltage chart - auto-scale, optionally include 0
                const vAllVals = [...buf.v.l1, ...buf.v.l2, ...buf.v.l3].filter(v => v > 0);
                const vDataMin = vAllVals.length ? Math.min(...vAllVals) : 230;
                const vDataMax = vAllVals.length ? Math.max(...vAllVals) : 240;
                const vRange = showZeroV 
                    ? [0, vDataMax + 20]
                    : [Math.max(0, vDataMin - 10), vDataMax + 10];
                
                Plotly.react('ch-v', [
                    {x:buf.v.x, y:buf.v.l1, name:'L1', line:{color:'#f85149', width:2}},
                    {x:buf.v.x, y:buf.v.l2, name:'L2', line:{color:'#3fb950', width:2}},
                    {x:buf.v.x, y:buf.v.l3, name:'L3', line:{color:'#58a6ff', width:2}}
                ], {
                    ...chartLayout,
                    yaxis: { ...chartLayout.yaxis, title: 'Voltage (V)', range: vRange },
                    annotations: makeAnnotations(vStats, 'V'),
                    shapes: [
                        ...(showZeroV ? [{type:'line', y0:0, y1:0, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'#666', width:1, dash:'dot'}}] : []),
                        ...getMTShapes('ch-v')
                    ]
                }, chartConfig);
                
                // Current chart - auto-scale, optionally include 0
                const iAllVals = [...buf.i.l1, ...buf.i.l2, ...buf.i.l3];
                const iDataMin = iAllVals.length ? Math.min(...iAllVals) : 0;
                const iDataMax = iAllVals.length ? Math.max(...iAllVals) : 1;
                const iRange = showZeroI 
                    ? [Math.min(0, iDataMin - 0.5), Math.max(1, iDataMax + 0.5)]
                    : [iDataMin - 0.5, iDataMax + 0.5];
                
                Plotly.react('ch-i', [
                    {x:buf.i.x, y:buf.i.l1, name:'L1', line:{color:'#f85149', width:2}},
                    {x:buf.i.x, y:buf.i.l2, name:'L2', line:{color:'#3fb950', width:2}},
                    {x:buf.i.x, y:buf.i.l3, name:'L3', line:{color:'#58a6ff', width:2}}
                ], {
                    ...chartLayout,
                    yaxis: { ...chartLayout.yaxis, title: 'Current (A)', range: iRange },
                    annotations: makeAnnotations(iStats, 'A'),
                    shapes: [
                        ...(showZeroI ? [{type:'line', y0:0, y1:0, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'#666', width:1, dash:'dot'}}] : []),
                        ...getMTShapes('ch-i')
                    ]
                }, chartConfig);
                
                // Power/Energy chart
                const pVals = buf.p.total.filter(v => v !== undefined);
                const pMin = pVals.length ? Math.min(...pVals) : 0;
                const pMax = pVals.length ? Math.max(...pVals) : 100;
                const pRange = showZeroP ? [Math.min(0, pMin - 10), pMax + 10] : null;
                
                Plotly.react('ch-p', [
                    {x:buf.p.x, y:buf.p.total, name:'Power (W)', line:{color:'#a371f7', width:2}, fill:'tozeroy', fillcolor:'rgba(163,113,247,0.1)'},
                    {x:buf.e.x, y:buf.e.fwd, name:'Energy (Wh)', line:{color:'#f78166', width:2}, yaxis:'y2'}
                ], {
                    ...chartLayout,
                    yaxis: { ...chartLayout.yaxis, title: 'Power (W)', side: 'left', range: pRange },
                    yaxis2: { title: 'Energy (Wh)', overlaying: 'y', side: 'right', gridcolor: 'transparent', linecolor: '#30363d' },
                    annotations: makeAnnotations(pStats, 'W'),
                    shapes: [
                        ...(showZeroP ? [{type:'line', y0:0, y1:0, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'#666', width:1, dash:'dot'}}] : []),
                        ...getMTShapes('ch-p')
                    ]
                }, chartConfig);
                
                // System/FSM chart - toggle between modes
                if (chartOptions.sysChartMode === 'fsm') {
                    // FSM State Timeline
                    const fsmX = buf.fsm.map(d => d.x);
                    const fsmY = buf.fsm.map(d => d.y);
                    const fsmNames = buf.fsm.map(d => d.name);
                    
                    // Create tick values and labels for Y-axis (14 states: 0-13)
                    const tickVals = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13];
                    const tickText = tickVals.map(v => FSM_STATES[v] || 'UNK');
                    
                    // Dynamic Y range based on actual data
                    const maxState = fsmY.length > 0 ? Math.max(...fsmY, 4) : 8;
                    const yRange = [-0.5, Math.min(maxState + 1.5, 14)];
                    
                    Plotly.react('ch-sys', [{
                        x: fsmX,
                        y: fsmY,
                        mode: 'lines',
                        line: { shape: 'hv', color: '#58a6ff', width: 2 },
                        fill: 'tozeroy',
                        fillcolor: 'rgba(88,166,255,0.1)',
                        name: 'FSM State',
                        text: fsmNames,
                        hovertemplate: '<b>%{text}</b><br>%{x}<extra></extra>'
                    }], {
                        ...chartLayout,
                        yaxis: {
                            ...chartLayout.yaxis,
                            title: 'FSM',
                            tickmode: 'array',
                            tickvals: tickVals,
                            ticktext: tickText,
                            range: yRange,
                            dtick: 1,
                            tickfont: { size: 9 }
                        },
                        shapes: getMTShapes('ch-sys')
                    }, chartConfig);
                } else {
                    // System chart (Supercap + Temp) - original code
                    const scVals = buf.sc.v.filter(v => v > 0);
                    const scDataMin = scVals.length ? Math.min(...scVals) : 13;
                    const scDataMax = scVals.length ? Math.max(...scVals) : 25;
                    const scRange = showZeroSys 
                        ? [0, Math.max(scDataMax + 5, 30)]
                        : [Math.max(0, scDataMin - 2), scDataMax + 2];
                    
                    const t1Vals = buf.t.t1.filter(v => v > 0);
                    const t2Vals = buf.t.t2.filter(v => v > 0);
                    const allTempVals = [...t1Vals, ...t2Vals];
                    
                    let tempDataMin, tempDataMax;
                    if (allTempVals.length > 0) {
                        tempDataMin = Math.min(...allTempVals);
                        tempDataMax = Math.max(...allTempVals);
                    } else {
                        tempDataMin = 20;
                        tempDataMax = 80;
                    }
                    
                    const tempRange = showZeroSys 
                        ? [0, Math.max(tempDataMax + 10, 100)]
                        : [Math.max(0, tempDataMin - 5), tempDataMax + 5];
                    
                    Plotly.react('ch-sys', [
                        {x:buf.sc.x, y:buf.sc.v, name:'Supercap (V)', line:{color:'#d29922', width:2}, fill:'tozeroy', fillcolor:'rgba(210,153,34,0.1)'},
                        {x:buf.t.x, y:buf.t.t1, name:'Temp1 (°C)', line:{color:'#ff6b6b', width:3}, yaxis:'y2'},
                        {x:buf.t.x, y:buf.t.t2, name:'Temp2 (°C)', line:{color:'#4ecdc4', width:3}, yaxis:'y2'}
                    ], {
                        ...chartLayout,
                        yaxis: { ...chartLayout.yaxis, title: 'Supercap (V)', range: scRange, side: 'left' },
                        yaxis2: { title: 'Temp (°C)', range: tempRange, overlaying: 'y', side: 'right', gridcolor: 'transparent', linecolor: '#30363d' },
                        annotations: makeAnnotations(scStats, 'V'),
                        shapes: [
                            {type:'line', y0:22, y1:22, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'orange', width:1, dash:'dash'}},
                            {type:'line', y0:18, y1:18, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'red', width:1, dash:'dash'}},
                            ...(showZeroSys ? [{type:'line', y0:0, y1:0, x0:0, x1:1, xref:'paper', yref:'y', line:{color:'#666', width:1, dash:'dot'}}] : []),
                            ...getMTShapes('ch-sys')
                        ]
                    }, chartConfig);
                }
            }
            
            // Sparklines - only if Overview active (lighter)
            if (overviewActive) {
                const spLayout = {margin:{l:0,r:0,t:0,b:0}, xaxis:{visible:false}, yaxis:{visible:false}, paper_bgcolor:'transparent', plot_bgcolor:'transparent'};
                const spConfig = {responsive:true, displayModeBar:false, staticPlot:true};
                
                Plotly.react('sp-v', [{y:buf.v.l1.slice(-30), mode:'lines', line:{color:'#58a6ff',width:1.5}, fill:'tozeroy', fillcolor:'rgba(88,166,255,0.2)'}], spLayout, spConfig);
                Plotly.react('sp-i', [{y:buf.i.l1.slice(-30), mode:'lines', line:{color:'#58a6ff',width:1.5}, fill:'tozeroy', fillcolor:'rgba(88,166,255,0.2)'}], spLayout, spConfig);
                Plotly.react('sp-p', [{y:buf.p.total.slice(-30), mode:'lines', line:{color:'#58a6ff',width:1.5}, fill:'tozeroy', fillcolor:'rgba(88,166,255,0.2)'}], spLayout, spConfig);
                Plotly.react('sp-sc', [{y:buf.sc.v.slice(-30), mode:'lines', line:{color:'#58a6ff',width:1.5}, fill:'tozeroy', fillcolor:'rgba(88,166,255,0.2)'}], spLayout, spConfig);
            }
            
            // Radar - only if 3-phase view is active
            if (phaseActive) {
                const _tc = THEME_CHART_COLORS[document.documentElement.getAttribute('data-theme') || ''] || THEME_CHART_COLORS[''];
                Plotly.react('ch-radar', [{
                    type:'scatterpolar', r:[live.v[0],live.v[1],live.v[2],live.v[0]], theta:['L1','L2','L3','L1'],
                    fill:'toself', fillcolor:'rgba(88,166,255,0.3)', line:{color:'#58a6ff', width:2}
                }], {
                    polar:{radialaxis:{visible:true, range:[0,260], gridcolor:_tc.grid}, angularaxis:{gridcolor:_tc.grid}, bgcolor:_tc.plotBg},
                    paper_bgcolor:'transparent', font:{color:_tc.text}, margin:{l:40,r:40,t:20,b:20}, showlegend:false
                }, {responsive:true, displayModeBar:false});
            }
            
            // Re-bind measurement tool event listeners after Plotly.react()
            if (typeof mtRebind === 'function') { try { mtRebind(); } catch(e) {} }
        }
        
        // Safe wrapper for measurement tool shapes (prevents init errors)
        function getMTShapes(chartId) {
            try {
                if (typeof mtGetShapes === 'function') return mtGetShapes(chartId);
            } catch(e) {}
            return [];
        }
        
        // Field visibility config
        const fields = {
            sidebar: ['voltage','current','power','frequency','pf','energy','supercap','temp','limits','fault'],
            charts: ['voltage','current','power','energy','supercap','temp'],
            diag: ['faultReg','safety','gauges','powerQuality','io']
        };
        
        // Plotly theme helper (for diag/phase charts)
        function getDarkTheme() {
            const c = THEME_CHART_COLORS[document.documentElement.getAttribute('data-theme') || ''] || THEME_CHART_COLORS[''];
            return {
                paper_bgcolor:'transparent', plot_bgcolor: c.plotBg,
                font:{color: c.text, size:10},
                margin:{l:40,r:10,t:5,b:25},
                xaxis:{gridcolor: c.grid, tickformat:'%H:%M:%S'},
                yaxis:{gridcolor: c.grid},
                showlegend:true,
                legend:{x:0,y:1,bgcolor:'rgba(0,0,0,0.3)',font:{size:9}}
            };
        }
        let dark = getDarkTheme();
        const cfg = {responsive:true,displayModeBar:false};
        
        // Status LEDs config
        const statusLeds = [
            ['charging','Charging'],['ready','Ready'],['connected','Connected'],['fault','Fault'],
            ['contL1','Cont L1'],['contL2','Cont L2'],['locked','Locked'],['grid','Grid OK'],
            ['imd','IMD OK'],['temp','Temp OK'],['sc','Supercap'],['crc','CRC OK']
        ];
        
        // Fault LEDs config
        const faultLeds = [
            ['overcurrent','Overcurrent',0x80],['overvoltage','Overvolt',0x40],['undervoltage','Undervolt',0x20],
            ['ground','Ground',0x2000],['overtemp','Overtemp',0x10000],['contWeld','Cont Weld',0x8000],
            ['powerFail','Power Fail',0x100000],['rcmFault','RCM',0x8],['imdFault','IMD',0x10],
            ['mc2Comm','MC2 Comm',0x200000],['peError','PE Error',0x4000],['pilotFault','Pilot',0x1000]
        ];
        
        // I/O LEDs config
        const ioLeds = [
            ['relayL1','Relay L1','out'],['relayL2','Relay L2','out'],['rcmTest','RCM Test','out'],
            ['chpOut','CHP Out','out'],['weldOut','Weld Out','out'],['dsOut','DS Out','out'],
            ['inChp','IN CHP','in'],['dayNight','Day/Night','in'],['fuseSense','Fuse','in'],
            ['plugSense','Plug','in'],['keySwitch','Key','in'],['userBtn','User Btn','in']
        ];
        
        // Initialize
        const _intervals = [];
        let _gaugesReady = false;
        let _chartsReady = false;
        function init() {
            // Clear any existing intervals (safe re-init)
            _intervals.forEach(id => clearInterval(id));
            _intervals.length = 0;
            
            initLeds();
            // Defer Plotly init — gauges and charts are created lazily on first view show
            // to avoid NaN SVG paths when containers are hidden (display:none = 0 width)
            _gaugesReady = false;
            _chartsReady = false;
            initFieldSelector();
            initDropdowns();
            layoutDisplayControls();
            // Re-layout on resize (debounced)
            let _dispT; window.addEventListener('resize', () => { clearTimeout(_dispT); _dispT = setTimeout(layoutDisplayControls, 120); });
            loadChartOptions();  // Load saved chart options
            loadFieldVisibility();  // Load saved field visibility (#27)
            loadUpdateRate();  // Load saved update rate (#27)
            connect();
            _intervals.push(setInterval(updateRate, 2000));
            _intervals.push(setInterval(updateStats, 1000));
            _intervals.push(setInterval(updateTimeline, 1000));  // Update timeline every second
            
            // Restore last view from localStorage (or default to overview)
            // This triggers lazy Plotly init for the active view
            try {
                const lastView = localStorage.getItem('pb-last-view') || 'overview';
                switchView(lastView);
            } catch(e) {
                switchView('overview');
            }
            
            // Global keyboard shortcuts for view navigation
            document.addEventListener('keydown', (e) => {
                // Don't trigger if typing in an input/textarea
                if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) return;
                if (e.ctrlKey || e.metaKey || e.altKey) return;
                if (e.key === 'Escape') { closeAllDropdowns(); return; }
                const keyMap = {
                    'a': 'analyzer', '1': 'overview', '2': 'charts', '3': 'phase',
                    '4': 'timeline', '5': 'diag', 'h': 'help'
                };
                const view = keyMap[e.key.toLowerCase()];
                if (view) switchView(view);
            });
            
            // Handle tab visibility changes — reset rate counter and refresh on return
            document.addEventListener('visibilitychange', () => {
                if (!document.hidden) {
                    // Tab became visible again: reset rate counter to avoid stale/spike readings
                    msgCount = 0;
                    // Refresh current view in case timers were throttled while backgrounded
                    updateStats();
                    updateFooter();
                    if (ws && ws.readyState !== WebSocket.OPEN) {
                        // WS may have died while backgrounded — trigger reconnect
                        reconnectAttempts = 0;
                        connect();
                    }
                }
            });
        }
        
        function initLeds() {
            // Status LEDs
            const sl = document.getElementById('status-leds');
            sl.innerHTML = statusLeds.map(([id,name]) => 
                `<div class="led-item"><div id="led-${id}" class="led off"></div><div class="led-name">${name}</div></div>`
            ).join('');
            
            // Fault LEDs
            const fl = document.getElementById('fault-leds');
            fl.innerHTML = faultLeds.map(([id,name]) => 
                `<div class="led-item"><div id="flt-${id}" class="led off"></div><div class="led-name">${name}</div></div>`
            ).join('');
            
            // I/O LEDs
            const io = document.getElementById('io-leds');
            io.innerHTML = ioLeds.map(([id,name,type]) => 
                `<div class="led-item"><div id="io-${id}" class="led off"></div><div class="led-name">${name}<br><small>${type}</small></div></div>`
            ).join('');
            
            // Fault bits display
            const fb = document.getElementById('fault-bits');
            fb.innerHTML = Array(32).fill(0).map((_,i) => `<div class="fault-bit" id="fbit-${31-i}">${31-i}</div>`).join('');
        }
        
        function initGauges() {
            const gaugeOpts = (val,unit,min,max,colors) => ({
                type:'indicator', mode:'gauge+number', value:val,
                number:{suffix:unit,font:{size:16}},
                gauge:{
                    axis:{range:[min,max],tickcolor:'#c9d1d9'},
                    bar:{color:'#58a6ff'},
                    bgcolor:'rgba(0,0,0,0.3)',
                    steps:colors.map(c=>({range:c.slice(0,2),color:c[2]==='g'?'rgba(63,185,80,0.3)':c[2]==='y'?'rgba(210,153,34,0.3)':'rgba(248,81,73,0.3)'}))
                }
            });
            const _gc = THEME_CHART_COLORS[document.documentElement.getAttribute('data-theme') || ''] || THEME_CHART_COLORS[''];
            const gLayout = {margin:{l:15,r:15,t:5,b:5},paper_bgcolor:'transparent',font:{color:_gc.text,size:9}};
            
            Plotly.newPlot('g-volt',[gaugeOpts(230,'V',200,260,[[200,220,'r'],[220,250,'g'],[250,260,'r']])],gLayout,cfg);
            Plotly.newPlot('g-curr',[gaugeOpts(0,'A',0,40,[[0,25,'g'],[25,35,'y'],[35,40,'r']])],gLayout,cfg);
            Plotly.newPlot('g-pwr',[gaugeOpts(0,'kW',0,10,[[0,6,'g'],[6,8,'y'],[8,10,'r']])],gLayout,cfg);
            Plotly.newPlot('g-sc',[gaugeOpts(24.5,'V',15,30,[[15,18,'r'],[18,22,'y'],[22,30,'g']])],gLayout,cfg);
            Plotly.newPlot('g-t1',[gaugeOpts(25,'°C',20,80,[[20,50,'g'],[50,65,'y'],[65,80,'r']])],gLayout,cfg);
            Plotly.newPlot('g-freq',[gaugeOpts(50,'Hz',49,51,[[49,49.5,'r'],[49.5,50.5,'g'],[50.5,51,'r']])],gLayout,cfg);
            
            // Diagnostic gauges
            Plotly.newPlot('dg-sc',[gaugeOpts(24.5,'V',15,30,[[15,18,'r'],[18,22,'y'],[22,30,'g']])],gLayout,cfg);
            Plotly.newPlot('dg-t1',[gaugeOpts(25,'°C',20,80,[[20,50,'g'],[50,65,'y'],[65,80,'r']])],gLayout,cfg);
            Plotly.newPlot('dg-t2',[gaugeOpts(25,'°C',20,80,[[20,50,'g'],[50,65,'y'],[65,80,'r']])],gLayout,cfg);
            Plotly.newPlot('dg-freq',[gaugeOpts(50,'Hz',49,51,[[49,49.5,'r'],[49.5,50.5,'g'],[50.5,51,'r']])],gLayout,cfg);
            
            // Sparklines
            const spLayout = {margin:{l:0,r:0,t:0,b:0},xaxis:{visible:false},yaxis:{visible:false},paper_bgcolor:'transparent',plot_bgcolor:'transparent'};
            ['sp-v','sp-i','sp-p','sp-sc'].forEach(id => 
                Plotly.newPlot(id,[{y:[],mode:'lines',line:{color:'#58a6ff',width:1},fill:'tozeroy'}],spLayout,cfg)
            );
        }
        
        function initCharts() {
            // Voltage - start with range that includes 0
            Plotly.newPlot('ch-v',[
                {x:[],y:[],name:'L1',line:{color:'#f85149'}},
                {x:[],y:[],name:'L2',line:{color:'#3fb950'}},
                {x:[],y:[],name:'L3',line:{color:'#58a6ff'}}
            ],{...dark,yaxis:{...dark.yaxis,title:'V',range:[0,260]}},cfg);
            
            // Current - start with range that includes 0
            Plotly.newPlot('ch-i',[
                {x:[],y:[],name:'L1',line:{color:'#f85149'}},
                {x:[],y:[],name:'L2',line:{color:'#3fb950'}},
                {x:[],y:[],name:'L3',line:{color:'#58a6ff'}}
            ],{...dark,yaxis:{...dark.yaxis,title:'A',range:[0,32]}},cfg);
            
            // Power/Energy
            Plotly.newPlot('ch-p',[
                {x:[],y:[],name:'Power',line:{color:'#a371f7'},yaxis:'y'},
                {x:[],y:[],name:'Energy',line:{color:'#f78166'},yaxis:'y2'}
            ],{...dark,
                yaxis:{...dark.yaxis,title:'W'},
                yaxis2:{title:'Wh',overlaying:'y',side:'right',gridcolor:'transparent'}
            },cfg);
            
            // System/FSM chart - initialized as FSM by default
            const fsmTickVals = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13];
            const fsmTickText = fsmTickVals.map(v => FSM_STATES[v] || 'UNK');
            Plotly.newPlot('ch-sys',[
                {x:[],y:[],name:'FSM State',line:{shape:'hv',color:'#58a6ff'},fill:'tozeroy'}
            ],{...dark,
                yaxis:{...dark.yaxis,title:'FSM',tickmode:'array',tickvals:fsmTickVals,ticktext:fsmTickText,range:[-0.5,9],tickfont:{size:9}}
            },cfg);
            
            // Radar
            const _rc = THEME_CHART_COLORS[document.documentElement.getAttribute('data-theme') || ''] || THEME_CHART_COLORS[''];
            Plotly.newPlot('ch-radar',[{
                type:'scatterpolar',r:[0,0,0,0],theta:['L1','L2','L3','L1'],
                fill:'toself',fillcolor:'rgba(88,166,255,0.3)',line:{color:'#58a6ff'}
            }],{
                polar:{radialaxis:{visible:true,range:[0,260],gridcolor:_rc.grid},angularaxis:{gridcolor:_rc.grid},bgcolor:_rc.plotBg},
                paper_bgcolor:'transparent',font:{color:_rc.text},margin:{l:40,r:40,t:20,b:20},showlegend:false
            },cfg);
        }
        
        function initFieldSelector() {
            const sidebarFields = [
                ['voltage','Voltage'],['current','Current'],['power','Power'],['frequency','Frequency'],
                ['pf','Power Factor'],['energy','Energy'],['supercap','Supercap'],['temp','Temperature'],
                ['limits','Current Limits'],['fault','Fault Status'],['device','Device Info']
            ];
            const chartFields = [
                ['voltage','Voltage'],['current','Current'],['power','Power'],['energy','Energy'],
                ['supercap','Supercap'],['temp','Temperature'],['freq','Frequency'],['pf','Power Factor']
            ];
            const diagFields = [
                ['faultReg','Fault Register'],['safety','Safety Status'],['gauges','System Gauges'],
                ['powerQuality','Power Quality'],['io','I/O Status']
            ];
            
            document.getElementById('fields-sidebar').innerHTML = sidebarFields.map(([id,name]) =>
                `<label class="field-opt"><input type="checkbox" checked data-field="${id}" data-group="sidebar" onchange="applyFieldVisibility()"> ${name}</label>`
            ).join('');
            document.getElementById('fields-charts').innerHTML = chartFields.map(([id,name]) =>
                `<label class="field-opt"><input type="checkbox" checked data-field="${id}" data-group="charts" onchange="applyFieldVisibility()"> ${name}</label>`
            ).join('');
            document.getElementById('fields-diag').innerHTML = diagFields.map(([id,name]) =>
                `<label class="field-opt"><input type="checkbox" checked data-field="${id}" data-group="diag" onchange="applyFieldVisibility()"> ${name}</label>`
            ).join('');
        }
        
        // Field to element mapping
        const fieldElements = {
            // Sidebar fields
            'sidebar-voltage': ['v-v1'],
            'sidebar-current': ['v-i1'],
            'sidebar-power': ['v-p'],
            'sidebar-frequency': ['v-f'],
            'sidebar-pf': ['v-pf'],
            'sidebar-energy': ['v-e'],
            'sidebar-supercap': ['v-sc'],
            'sidebar-temp': ['v-t1', 'v-t2'],
            'sidebar-limits': ['v-lim-h', 'v-lim-s', 'v-lim-a'],
            'sidebar-fault': ['v-fc', 'v-fn', 'fault-list'],
            'sidebar-device': ['d-fw', 'd-sn', 'd-board'],
            // Chart fields
            'charts-voltage': ['ch-v'],
            'charts-current': ['ch-i'],
            'charts-power': ['ch-p'],
            'charts-supercap': ['ch-sys'],
            'charts-temp': ['ch-sys'],
            // Diag fields
            'diag-faultReg': ['fault-hex', 'fault-bits', 'fault-leds'],
            'diag-safety': ['saf-imd', 'saf-rcm', 'saf-prox', 'saf-lock', 'saf-relay', 'saf-pe'],
            'diag-gauges': ['dg-sc', 'dg-t1', 'dg-t2', 'dg-freq'],
            'diag-powerQuality': ['pq-p', 'pq-q', 'pq-s', 'pq-pf', 'pq-f', 'pq-thd'],
            'diag-io': ['io-leds']
        };
        
        // Apply field visibility based on checkboxes
        function applyFieldVisibility() {
            const state = {};
            document.querySelectorAll('#settings-modal input[type="checkbox"]').forEach(cb => {
                const field = cb.dataset.field;
                const group = cb.dataset.group;
                if (!field || !group) return;
                const key = group + '-' + field;
                state[key] = cb.checked;
                const elements = fieldElements[key] || [];
                
                elements.forEach(elId => {
                    const el = document.getElementById(elId);
                    if (el) {
                        let parent = el.closest('.val-item') || el.closest('.diag-section') || el.closest('.chart-box') || el.closest('.diag-gauge') || el.closest('.safety-item') || el;
                        if (parent) {
                            parent.style.display = cb.checked ? '' : 'none';
                        }
                    }
                });
            });
            // Persist field visibility (#27)
            try { localStorage.setItem('pb-field-vis', JSON.stringify(state)); } catch(e) {}
        }
        
        // Load saved field visibility
        function loadFieldVisibility() {
            try {
                const saved = localStorage.getItem('pb-field-vis');
                if (saved) {
                    const state = JSON.parse(saved);
                    Object.keys(state).forEach(key => {
                        const [group, field] = key.split('-');
                        const cb = document.querySelector(`#settings-modal input[data-group="${group}"][data-field="${field}"]`);
                        if (cb) cb.checked = state[key];
                    });
                    applyFieldVisibility();
                }
            } catch(e) {}
        }
        
        // Select all fields in a group
        function selectAllFields(group) {
            document.querySelectorAll(`#settings-modal input[data-group="${group}"]`).forEach(cb => {
                cb.checked = true;
            });
            applyFieldVisibility();
        }
        
        // Clear all fields in a group
        function clearAllFields(group) {
            document.querySelectorAll(`#settings-modal input[data-group="${group}"]`).forEach(cb => {
                cb.checked = false;
            });
            applyFieldVisibility();
        }
        
        // Dropdown menu functions
        function toggleDropdown(id) {
            const dropdown = document.getElementById(id);
            const btn = dropdown?.querySelector('.nav-dropdown-btn');
            const wasOpen = dropdown.classList.contains('open');
            closeAllDropdowns();
            if (!wasOpen) {
                dropdown.classList.add('open');
                if (btn) btn.setAttribute('aria-expanded', 'true');
                // Focus first actionable item for keyboard users
                const first = dropdown.querySelector('.nav-dropdown-item, button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
                first?.focus?.();
            } else {
                if (btn) btn.setAttribute('aria-expanded', 'false');
            }
        }
        
        function closeAllDropdowns() {
            document.querySelectorAll('.nav-dropdown').forEach(d => {
                d.classList.remove('open');
                const btn = d.querySelector('.nav-dropdown-btn');
                if (btn) btn.setAttribute('aria-expanded', 'false');
            });
        }
        
        // Dropdown button default labels (id → [emoji + group name])
        const _dropdownDefaults = [
            ['nav-monitor', '📊 Monitor'],
            ['nav-debug',   '🔧 Debug'],
            ['nav-control', '🎛️ Control']
        ];
        
        // View switching - handles both dropdown items and help button
        function switchView(viewId) {
            _currentView = viewId;
            // Remove active from all items
            document.querySelectorAll('.nav-dropdown-item').forEach(x => x.classList.remove('active'));
            document.querySelectorAll('.nav-dropdown-btn').forEach(x => x.classList.remove('active'));
            document.querySelector('.nav-help-btn')?.classList.remove('active');
            document.getElementById('nav-analyzer-btn')?.classList.remove('active');
            document.querySelectorAll('.view').forEach(x => x.classList.remove('active'));
            
            // Reset all dropdown button labels to defaults
            _dropdownDefaults.forEach(([id, label]) => {
                const btn = document.querySelector(`#${id} .nav-dropdown-btn`);
                if (btn) {
                    const arrow = btn.querySelector('.arrow');
                    const badge = btn.querySelector('.nav-badge');
                    btn.textContent = '';
                    btn.appendChild(document.createTextNode(label + ' '));
                    const newArrow = document.createElement('span');
                    newArrow.className = 'arrow';
                    newArrow.textContent = '▼';
                    btn.appendChild(newArrow);
                    if (badge) btn.appendChild(badge);
                }
            });
            
            // Find and activate the clicked item
            const item = document.querySelector(`.nav-dropdown-item[data-view="${viewId}"]`);
            if (item) {
                item.classList.add('active');
                
                // Activate parent dropdown button and show selected sub-view name
                const dropdown = item.closest('.nav-dropdown');
                if (dropdown) {
                    const btn = dropdown.querySelector('.nav-dropdown-btn');
                    btn.classList.add('active');
                    
                    // Update button text to show selected view
                    const defaultEntry = _dropdownDefaults.find(([id]) => id === dropdown.id);
                    if (defaultEntry) {
                        // Strip leading emoji from sub-item text
                        const itemText = item.textContent.trim().replace(/^[\u{1F300}-\u{1F9FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}⚠️]\s*/u, '');
                        const badge = btn.querySelector('.nav-badge');
                        btn.textContent = '';
                        btn.appendChild(document.createTextNode(defaultEntry[1] + ' › ' + itemText + ' '));
                        const newArrow = document.createElement('span');
                        newArrow.className = 'arrow';
                        newArrow.textContent = '▼';
                        btn.appendChild(newArrow);
                        if (badge) btn.appendChild(badge);
                    }
                }
            }
            
            // Activate analyzer top-level button
            if (viewId === 'analyzer') {
                document.getElementById('nav-analyzer-btn')?.classList.add('active');
            }
            
            // Show the view
            const view = document.getElementById('view-' + viewId);
            if (view) {
                view.classList.add('active');
            }
            
            // Persist last view
            try { localStorage.setItem('pb-last-view', viewId); } catch(e) {}
            
            closeAllDropdowns();
            setTimeout(() => window.dispatchEvent(new Event('resize')), 50);
            
            // Refresh view-specific content that may have gone stale while hidden
            if (viewId === 'analyzer') {
                // Plotly charts created in hidden divs (display:none) get 0x0 dimensions
                setTimeout(() => { try {
                    if (!az._hasBeenShown) {
                        // First time showing: full rebuild so Plotly gets real dimensions
                        az._hasBeenShown = true;
                        azRebuildStrips();
                    } else {
                        // Subsequent shows: resize existing charts + update data
                        Object.values(az.plotlyCharts).forEach(el => {
                            try { Plotly.Plots.resize(el); } catch(e) {}
                        });
                        azUpdateAllCharts();
                    }
                } catch(e) {} }, 100);
                // Attach measurement tools after charts are ready
                setTimeout(() => { try { mtAttach('analyzer'); } catch(e) {} }, 200);
            } else if (viewId === 'charts' || viewId === 'overview' || viewId === 'phase') {
                // Lazy init: create Plotly charts on first show (avoids NaN in hidden containers)
                if (!_chartsReady) { _chartsReady = true; initCharts(); }
                if (!_gaugesReady && viewId === 'overview') { _gaugesReady = true; initGauges(); }
                scheduleChartUpdate();
                // Overview gauges are created hidden (Plotly.newPlot at 0x0) and only
                // updated with Plotly.update (no resize). Force resize on first show.
                if (viewId === 'overview') {
                    if (!_gaugesReady) { _gaugesReady = true; initGauges(); }
                    setTimeout(() => {
                        ['g-volt','g-curr','g-pwr','g-sc','g-t1','g-freq'].forEach(id => {
                            const el = document.getElementById(id);
                            if (el && el.data) { try { Plotly.Plots.resize(el); } catch(e) {} }
                        });
                    }, 100);
                }
                // Attach measurement tools to chart views
                if (viewId === 'charts' || viewId === 'phase') {
                    setTimeout(() => { try { mtAttach(viewId); } catch(e) {} }, 100);
                } else {
                    try { mtDetach(); } catch(e) {}
                }
            } else if (viewId === 'diag') {
                // Lazy init gauges if not yet created
                if (!_gaugesReady) { _gaugesReady = true; initGauges(); }
                // Diag gauges are created hidden — force resize so they render correctly
                setTimeout(() => {
                    ['dg-sc','dg-t1','dg-t2','dg-freq'].forEach(id => {
                        const el = document.getElementById(id);
                        if (el && el.data) { try { Plotly.Plots.resize(el); } catch(e) {} }
                    });
                }, 100);
                try { mtDetach(); } catch(e) {}
            } else if (viewId === 'debug-live') {
                // Refresh parsed debug field panels from cached last messages
                refreshDiagPanels();
                try { mtDetach(); } catch(e) {}
            } else if (viewId === 'debug-raw') {
                // Flush deferred raw log entries accumulated while view was hidden
                if (_debugRawDirty) {
                    updateDebugRawLog();
                    _debugRawDirty = false;
                }
                try { mtDetach(); } catch(e) {}
            } else if (viewId === 'history') {
                // Flush deferred history display accumulated while view was hidden
                if (_historyDirty) {
                    updateHistoryDisplay();
                    _historyDirty = false;
                }
                try { mtDetach(); } catch(e) {}
            } else {
                try { mtDetach(); } catch(e) {}
            }
        }
        
        // Initialize dropdown handlers (called from init)
        
        // Responsive: move Display controls into dropdown on smaller screens
        function layoutDisplayControls() {
            const controls = document.getElementById('display-controls');
            const inlineSlot = document.getElementById('display-inline-slot');
            const dropdownSlot = document.getElementById('display-dropdown-slot');
            const displayDropdown = document.getElementById('nav-display');
            if (!controls || !inlineSlot || !dropdownSlot || !displayDropdown) return;

            const compact = window.innerWidth <= 1100;
            if (compact) {
                if (!dropdownSlot.contains(controls)) dropdownSlot.appendChild(controls);
                displayDropdown.style.display = 'inline-block';
            } else {
                if (!inlineSlot.contains(controls)) inlineSlot.appendChild(controls);
                displayDropdown.style.display = 'none';
            }
        }
function initDropdowns() {
            // Close dropdowns when clicking outside
            document.addEventListener('click', (e) => {
                if (!e.target.closest('.nav-dropdown')) {
                    closeAllDropdowns();
                }
            });
            
            // Attach click handlers to dropdown items
            document.querySelectorAll('.nav-dropdown-item[data-view]').forEach(item => {
                item.addEventListener('click', () => {
                    switchView(item.dataset.view);
                });
            });
            
            // Help button
            document.querySelector('.nav-help-btn[data-view]')?.addEventListener('click', function() {
                switchView(this.dataset.view);
            });
        }
        
        // Settings modal
        function showSettings() { document.getElementById('settings-modal').classList.add('show'); }
        function hideSettings() { document.getElementById('settings-modal').classList.remove('show'); }
        
        // WebSocket
        let reconnectAttempts = 0;
        const MAX_RECONNECT_ATTEMPTS = 100;
        
        function connect() {
            ws = new WebSocket(`ws://${window.location.hostname || 'localhost'}:${WS_PORT}`);
            ws.onopen = () => {
                document.getElementById('conn').textContent = 'Online';
                document.getElementById('conn').className = 'conn-badge conn-on';
                document.getElementById('az-live-dot')?.classList.add('live');
                document.getElementById('live-indicator')?.classList.add('connected');
                const fc = document.getElementById('footer-conn');
                if(fc) { fc.textContent = 'Connected'; fc.className = 'status-value good'; }
                reconnectAttempts = 0;
                showToast('success', 'Connected', 'Live data stream active', 3000);
            };
            ws.onclose = (e) => {
                document.getElementById('conn').textContent = 'Offline';
                document.getElementById('conn').className = 'conn-badge conn-off';
                document.getElementById('az-live-dot')?.classList.remove('live');
                document.getElementById('live-indicator')?.classList.remove('connected');
                const fc = document.getElementById('footer-conn');
                if(fc) { fc.textContent = 'Disconnected'; fc.className = 'status-value bad'; }
                reconnectAttempts++;
                if(reconnectAttempts < MAX_RECONNECT_ATTEMPTS) {
                    const delay = Math.min(2000 * reconnectAttempts, 10000);
                    if (reconnectAttempts === 1) showToast('warn', 'Disconnected', 'Reconnecting...', 4000);
                    setTimeout(connect, delay);
                } else {
                    showToast('error', 'Connection lost', 'Max reconnection attempts reached', 0);
                    console.error('Max reconnection attempts reached');
                }
            };
            ws.onerror = (e) => {
                console.error('WebSocket error:', e);
                ws.close();
            };
            ws.onmessage = e => {
                try {
                    const _m = JSON.parse(e.data);
                    if(_m.type === 'initial') {
                        handleInitialConfig(_m);
                    } else {
                        msgCount++; totalMsgs++;
                    }
                    handleMsg(_m);
                    azFeedData(_m);
                } catch(err) {
                    console.warn('Malformed WS message:', err.message);
                }
            };
        }
        
        function handleInitialConfig(msg) {
            const cfg = msg.config;
            if(!cfg) return;
            
            // Mode
            const modeSection = document.getElementById('footer-mode-section');
            const modeEl = document.getElementById('footer-mode');
            if(modeSection && modeEl) {
                modeSection.style.display = '';
                if(cfg.mode === 'simulation') {
                    modeEl.textContent = 'SIM';
                    modeEl.className = 'status-value';
                    modeEl.style.color = '#f59e0b';
                } else {
                    modeEl.textContent = 'HW';
                    modeEl.className = 'status-value good';
                }
                if(cfg.scenario) {
                    modeEl.textContent += ' (' + cfg.scenario + ')';
                }
            }
            
            // Ports
            const portsSection = document.getElementById('footer-ports-section');
            const pbEl = document.getElementById('footer-pb-port');
            const evicEl = document.getElementById('footer-evic-port');
            if(portsSection && pbEl && evicEl) {
                portsSection.style.display = '';
                if(cfg.mode === 'simulation') {
                    pbEl.textContent = 'SIM';
                    evicEl.textContent = 'SIM';
                } else {
                    pbEl.textContent = cfg.pb_port || '—';
                    evicEl.textContent = cfg.evic_port || '—';
                }
            }
            
            // --- Hydrate from server-side snapshot ---
            const data = msg.data;
            if (!data) return;
            
            // Hydrate last STATUS
            const ls = data.last_status;
            if (ls) {
                live.fsm = ls.fsm_state_name || live.fsm;
                live.fsmId = ls.fsm_state ?? live.fsmId;
                live.tick = ls.tick || live.tick;
                live.sc = ls.supercap_voltage ?? live.sc;
                live.limH = ls.hard_current_limit ?? live.limH;
                live.limS = ls.soft_current_limit ?? live.limS;
                live.limA = ls.aux_current_limit ?? live.limA;
                live.contL1 = ls.contactors_l1_n ?? live.contL1;
                live.contL2 = ls.contactors_l2_l3 ?? live.contL2;
                live.lockState = ls.socket_lock_state ?? live.lockState;
                live.faultCode = ls.fault_code ?? live.faultCode;
                live.faultName = ls.fault_code_name || live.faultName;
                live.faultBits = ls.faults_raw ?? live.faultBits;
                live.imd = ls.imd_state ?? live.imd;
                live.imdName = ls.imd_state_name || live.imdName;
                live.rcm = ls.rcm_value ?? live.rcm;
                live.prox = ls.proximity ?? live.prox;
                live.proxName = ls.proximity_name || live.proxName;
                live.lockSense = ls.socket_lock_sense_enable ?? live.lockSense;
                live.relayWeld = [ls.relay_weld_l1_n||false, ls.relay_weld_l2_l3||false];
                live.inputs = ls.host_command_inputs ?? live.inputs;
                live.outputs = 0;
                if(ls.contactors_l1_n) live.outputs |= 1;
                if(ls.contactors_l2_l3) live.outputs |= 2;
                if(ls.rcm_test) live.outputs |= 4;
                updateStatus();
            }
            
            // Hydrate last METER
            const lm = data.last_meter;
            if (lm) {
                live.v = [lm.voltage_l1||0, lm.voltage_l2||0, lm.voltage_l3||0];
                live.i = [lm.current_l1||0, lm.current_l2||0, lm.current_l3||0];
                live.p = [lm.active_power_total||0, lm.active_power_l1||0, lm.active_power_l2||0, lm.active_power_l3||0];
                live.q = [lm.reactive_power_total||0, lm.reactive_power_l1||0, lm.reactive_power_l2||0, lm.reactive_power_l3||0];
                live.s = [lm.apparent_power_total||0, lm.apparent_power_l1||0, lm.apparent_power_l2||0, lm.apparent_power_l3||0];
                live.pf = [lm.power_factor_total||0, lm.power_factor_l1||0, lm.power_factor_l2||0, lm.power_factor_l3||0];
                live.freq = lm.frequency || 50;
                live.energy = [lm.energy_active_forward||0, lm.energy_active_reverse||0, lm.energy_reactive_forward||0, lm.energy_reactive_reverse||0];
                const pv = lm.protocol_version || 0;
                const meterTypes = {2: 'ATM90E32AS v2', 3: 'ATM90E32AS v3', 4: 'SDM72D'};
                live.meter = meterTypes[pv] || live.meter;
                updateMeter();
                updateDevice();
            }
            
            // Hydrate last TEMPERATURE
            const lt = data.last_temperature;
            if (lt) {
                live.t1 = lt.temp1_celsius ?? live.t1;
                live.t2 = lt.temp2_celsius ?? live.t2;
                updateTemp();
            }
            
            // Hydrate last VERSION
            const lv = data.last_version;
            if (lv) {
                live.fw = lv.git_version_hex || live.fw;
                live.sn = lv.serial_number || live.sn;
                live.board = lv.board_revision || live.board;
                updateDevice();
            }
            
            // Hydrate chart history buffers
            const hist = data.history;
            if (hist) {
                if (hist.voltage) hist.voltage.forEach(h => {
                    const ts = new Date(h.t);
                    addBuf(buf.v, ts, {l1: h.l1||0, l2: h.l2||0, l3: h.l3||0});
                });
                if (hist.current) hist.current.forEach(h => {
                    const ts = new Date(h.t);
                    addBuf(buf.i, ts, {l1: h.l1||0, l2: h.l2||0, l3: h.l3||0});
                });
                if (hist.power) hist.power.forEach(h => {
                    const ts = new Date(h.t);
                    addBuf(buf.p, ts, {total: h.p||0, l1: h.p1||0, l2: h.p2||0, l3: h.p3||0});
                });
                if (hist.supercap) hist.supercap.forEach(h => {
                    addBuf(buf.sc, new Date(h.t), {v: h.v||0});
                });
                if (hist.temperature) hist.temperature.forEach(h => {
                    addBuf(buf.t, new Date(h.t), {t1: h.t1||0, t2: h.t2||0});
                });
                scheduleChartUpdate();
            }
            
            // Hydrate CRC stats
            const cs = data.crc_stats;
            if (cs) {
                crcOk = (cs.valid_frames || 0);
                crcErrors = (cs.error_frames || 0);
                updateCrcStats();
            }
        }
        
        function handleMsg(msg) {
            const d = msg.data, ts = new Date(msg.timestamp);
            
            // Track CRC stats from msg.crc object
            if (msg.crc) {
                const crcValid = msg.crc.valid !== false;
                const crcRx = msg.crc.received || 0;
                const crcCalc = msg.crc.calculated || crcRx;
                
                if (crcValid) {
                    crcOk++;
                    lastCrc = '0x' + crcRx.toString(16).toUpperCase().padStart(2, '0') + ' ✓';
                } else {
                    crcErrors++;
                    lastCrc = '0x' + crcRx.toString(16).toUpperCase().padStart(2, '0') + ' ✗';
                    addEvent(ts, 'fault', 'CRC Error: rx=0x' + crcRx.toString(16).padStart(2,'0') + ' calc=0x' + crcCalc.toString(16).padStart(2,'0'));
                }
                updateCrcStats();
            }
            
            if (msg.type === 'STATUS') {
                live.fsm = d.fsm_state_name || 'UNKNOWN';
                live.fsmId = d.fsm_state || 0;
                live.tick = d.tick || 0;
                live.sc = d.supercap_voltage || 0;
                live.limH = d.hard_current_limit || 0;
                live.limS = d.soft_current_limit || 0;
                live.limA = d.aux_current_limit || 0;
                live.contL1 = d.contactors_l1_n || false;
                live.contL2 = d.contactors_l2_l3 || false;
                live.lockState = d.socket_lock_state || 0;
                live.faultCode = d.fault_code || 0;
                live.faultName = d.fault_code_name || 'None';
                live.faultBits = d.faults_raw || 0;
                live.imd = d.imd_state || 0;
                live.imdName = d.imd_state_name || '---';
                live.rcm = d.rcm_value || 0;
                live.prox = d.proximity || 0;
                live.proxName = d.proximity_name || '---';
                live.lockSense = d.socket_lock_sense_enable || false;
                live.relayWeld = [d.relay_weld_l1_n||false, d.relay_weld_l2_l3||false];
                live.inputs = d.host_command_inputs || 0;
                live.outputs = 0;
                if(d.contactors_l1_n) live.outputs |= 1;
                if(d.contactors_l2_l3) live.outputs |= 2;
                if(d.rcm_test) live.outputs |= 4;
                
                addBuf(buf.sc, ts, {v:live.sc});
                
                // Track FSM state for chart (every message, not just changes)
                buf.fsm.push({x: ts, y: live.fsmId, name: live.fsm});
                if(buf.fsm.length > MAX_SAMPLES) buf.fsm.shift();
                
                if(live.faultCode) { addEvent(ts,'fault',live.faultName); faultCount++; updateFaultBadge(); showToast('error', 'Fault Detected', live.faultName + ' (0x' + live.faultCode.toString(16).toUpperCase() + ')', 8000); }
                if(live.fsm==='CHARGING') chargeTime++;
                
                // Timeline tracking - only record state changes
                if(!timelineStartTime) timelineStartTime = ts;
                
                if(live.fsmId !== lastFsmState) {
                    buf.timeline.fsm.push({ts: ts.getTime(), state: live.fsmId, name: live.fsm});
                    if(buf.timeline.fsm.length > MAX_TIMELINE_ENTRIES) buf.timeline.fsm.shift();
                    lastFsmState = live.fsmId;
                    updateTimeline();
                }
                
                if(live.contL1 !== lastC1State) {
                    buf.timeline.c1.push({ts: ts.getTime(), on: live.contL1});
                    if(buf.timeline.c1.length > MAX_TIMELINE_ENTRIES) buf.timeline.c1.shift();
                    lastC1State = live.contL1;
                    updateTimeline();
                }
                
                if(live.contL2 !== lastC2State) {
                    buf.timeline.c2.push({ts: ts.getTime(), on: live.contL2});
                    if(buf.timeline.c2.length > MAX_TIMELINE_ENTRIES) buf.timeline.c2.shift();
                    lastC2State = live.contL2;
                    updateTimeline();
                }
                
                updateStatus();
                debugLastMsg.status = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugStatus(d, ts);
                historyTrackStatus(d, ts);
                addDebugRawEntry('STATUS', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'METER_LIVE_DATA') {
                live.v = [d.voltage_l1||0, d.voltage_l2||0, d.voltage_l3||0];
                live.i = [d.current_l1||0, d.current_l2||0, d.current_l3||0];
                live.p = [d.active_power_total||0, d.active_power_l1||0, d.active_power_l2||0, d.active_power_l3||0];
                live.q = [d.reactive_power_total||0, d.reactive_power_l1||0, d.reactive_power_l2||0, d.reactive_power_l3||0];
                live.s = [d.apparent_power_total||0, d.apparent_power_l1||0, d.apparent_power_l2||0, d.apparent_power_l3||0];
                live.pf = [d.power_factor_total||0, d.power_factor_l1||0, d.power_factor_l2||0, d.power_factor_l3||0];
                live.freq = d.frequency || 50;
                live.energy = [d.energy_active_forward||0, d.energy_active_reverse||0, d.energy_reactive_forward||0, d.energy_reactive_reverse||0];
                
                // Detect meter type from protocol version
                const pv = d.protocol_version || 0;
                const meterTypes = {2: 'ATM90E32AS v2', 3: 'ATM90E32AS v3', 4: 'SDM72D'};
                live.meter = meterTypes[pv] || 'Unknown';
                updateDevice();
                
                if(live.p[0] > maxPower) maxPower = live.p[0];
                
                addBuf(buf.v, ts, {l1:live.v[0],l2:live.v[1],l3:live.v[2]});
                addBuf(buf.i, ts, {l1:live.i[0],l2:live.i[1],l3:live.i[2]});
                addBuf(buf.p, ts, {total:live.p[0],l1:live.p[1],l2:live.p[2],l3:live.p[3]});
                addBuf(buf.e, ts, {fwd:live.energy[0]});
                
                updateMeter();
                debugLastMsg.meter = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugMeter(d, ts);
                historyTrackMeter(d, ts);
                addDebugRawEntry('METER_LIVE_DATA', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'TEMPERATURE') {
                live.t1 = d.temp1_celsius || 0;
                live.t2 = d.temp2_celsius || 0;
                addBuf(buf.t, ts, {t1:live.t1,t2:live.t2});
                updateTemp();
                debugLastMsg.temperature = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugTemperature(d, ts);
                historyTrackTemperature(d, ts);
                addDebugRawEntry('TEMPERATURE', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'VERSION') {
                live.fw = d.git_version_hex || '---';
                live.sn = d.serial_number || '---';
                live.board = d.board_revision || '---';
                updateDevice();
                debugLastMsg.version = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugVersion(d, ts);
                addDebugRawEntry('VERSION', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'COMMAND') {
                debugLastMsg.command = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugCommand(d, ts);
                historyTrackCommand(d, ts);
                addDebugRawEntry('COMMAND', 'TX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'METER_INFO') {
                debugLastMsg.meterInfo = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-meterinfo', d, ts);
                addDebugRawEntry('METER_INFO', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'METER_COEFS') {
                debugLastMsg.meterCoefs = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-metercoefs', d, ts);
                addDebugRawEntry('METER_COEFS', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'DEBUG') {
                debugLastMsg.debug = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-debug', d, ts);
                addDebugRawEntry('DEBUG', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'RT_CONFIG') {
                debugLastMsg.rtConfig = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-rtconfig', d, ts);
                addDebugRawEntry('RT_CONFIG', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'NVM_INFO') {
                debugLastMsg.nvmInfo = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-nvminfo', d, ts);
                addDebugRawEntry('NVM_INFO', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'PEN_INFO') {
                debugLastMsg.penInfo = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-peninfo', d, ts);
                addDebugRawEntry('PEN_INFO', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'TIC_DATA') {
                debugLastMsg.ticData = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-ticdata', d, ts);
                addDebugRawEntry('TIC_DATA', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'CALIBRATION_COMMAND') {
                debugLastMsg.calCmd = {data: d, ts};
                if (_currentView === 'debug-live') {
                    updateDebugGeneric('dbg-cal-cmd', d, ts);
                    document.getElementById('dbg-calibration-time').textContent = fmtDbgTime(ts);
                }
                addDebugRawEntry('CAL_CMD', 'TX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'CALIBRATION_STATUS') {
                debugLastMsg.calStatus = {data: d, ts};
                if (_currentView === 'debug-live') {
                    updateDebugGeneric('dbg-cal-status', d, ts);
                    document.getElementById('dbg-calibration-time').textContent = fmtDbgTime(ts);
                }
                addDebugRawEntry('CAL_STATUS', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'CALIBRATION_AVERAGE_DATA') {
                debugLastMsg.calAvg = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-cal-avg', d, ts);
                addDebugRawEntry('CAL_AVG', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'CALIBRATION_SAVED_COEFS') {
                debugLastMsg.calCoefs = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-cal-coefs', d, ts);
                addDebugRawEntry('CAL_COEFS', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'CALIBRATION_NEW_COEFS') {
                debugLastMsg.calNew = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-cal-new', d, ts);
                addDebugRawEntry('CAL_NEW', 'TX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'GRIDCODES_PARAMETERS') {
                debugLastMsg.gridcodesParams = {data: d, ts};
                if (_currentView === 'debug-live') {
                    updateDebugGeneric('dbg-gridcodes-params', d, ts);
                    document.getElementById('dbg-gridcodes-time').textContent = fmtDbgTime(ts);
                }
                addDebugRawEntry('GRIDCODES', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'GRIDCODES_DISCONNECT') {
                debugLastMsg.gridcodesDisc = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-gridcodes-disc', d, ts);
                addDebugRawEntry('GRID_DISC', 'RX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'MB_WATCHDOG') {
                debugLastMsg.watchdog = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-watchdog', d, ts);
                addDebugRawEntry('WATCHDOG', 'TX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            else if (msg.type === 'SERVICE_COMMAND') {
                debugLastMsg.service = {data: d, ts};
                if (_currentView === 'debug-live') updateDebugGeneric('dbg-service', d, ts);
                addDebugRawEntry('SERVICE', 'TX', d.raw_hex || '', msg.crc?.valid !== false, ts);
            }
            
            scheduleChartUpdate();
        }
        
        function addBuf(b, ts, vals) {
            b.x.push(ts);
            for(const k in vals) b[k].push(vals[k]);
            while(b.x.length > maxPts) { b.x.shift(); for(const k in vals) b[k].shift(); }
        }
        
        function addEvent(ts, type, text) {
            buf.events.unshift({ts,type,text});
            if(buf.events.length > 50) buf.events.pop();
            updateEvents();
        }
        
        function updateStatus() {
            // FSM
            document.getElementById('fsm-state').textContent = live.fsm;
            const fb = document.getElementById('fsm-box');
            fb.className = 'fsm-display ' + (live.fsm==='CHARGING'?'charging':live.fsm==='FAULT'?'fault':'idle');
            
            // Contactors
            document.getElementById('c-l1n').className = 'cont-led ' + (live.contL1?'on':'off');
            document.getElementById('c-l2l3').className = 'cont-led ' + (live.contL2?'on':'off');
            document.getElementById('c-lock').className = 'cont-led ' + (live.lockState===2?'on':'off');
            
            // Values
            setVal('v-sc', live.sc.toFixed(1)+'V', live.sc>=22?'good':live.sc>=18?'warn':'bad');
            setVal('v-tick', formatTime(live.tick/1000), 'info');
            setVal('v-lim-h', live.limH+'A', 'info');
            setVal('v-lim-s', live.limS+'A', 'info');
            setVal('v-lim-a', live.limA+'A', 'info');
            setVal('v-fc', live.faultCode.toString(), live.faultCode?'bad':'good');
            setVal('v-fn', live.faultName, live.faultCode?'bad':'good');
            
            // Status LEDs
            setLed('led-charging', live.fsm==='CHARGING'?'green':'off');
            setLed('led-ready', live.fsm==='READY'?'green':'off');
            setLed('led-connected', live.fsmId>=2?'green':'off');
            setLed('led-fault', live.faultCode?'red':'off');
            setLed('led-contL1', live.contL1?'green':'off');
            setLed('led-contL2', live.contL2?'green':'off');
            setLed('led-locked', live.lockState===2?'green':'off');
            setLed('led-grid', live.v[0]>200?'green':'off');
            setLed('led-imd', live.imd===0x81?'green':live.imd?'yellow':'off');
            setLed('led-temp', live.t1<50?'green':live.t1<65?'yellow':'red');
            setLed('led-sc', live.sc>=22?'green':live.sc>=18?'yellow':'red');
            setLed('led-crc', crcErrors > 0 ? 'red' : 'green');
            
            // Fault bits
            document.getElementById('fault-hex').textContent = '0x'+live.faultBits.toString(16).padStart(8,'0').toUpperCase();
            for(let i=0;i<32;i++) document.getElementById('fbit-'+i).className = 'fault-bit'+((live.faultBits>>i)&1?' set':'');
            
            // Fault LEDs
            faultLeds.forEach(([id,,mask]) => setLed('flt-'+id, (live.faultBits&mask)?'red':'off'));
            
            // Safety
            // IMD: 2=OK is good
            setVal('saf-imd', live.imdName, live.imd===2?'good':'warn');
            setVal('saf-rcm', live.rcm+'mA', live.rcm<30?'good':'bad');
            setVal('saf-prox', live.proxName, 'info');
            // Socket Lock: 0=LOCKED, 1=UNLOCKED, 2=LOCKING, 3=UNLOCKING, 4=UNKNOWN
            const lockNames = ['LOCKED','UNLOCKED','LOCKING','UNLOCKING','UNKNOWN','ERROR','TEST'];
            const lockName = lockNames[live.lockState] || 'UNKNOWN';
            const lockOk = live.lockState === 0; // LOCKED is good when charging
            setVal('saf-lock', lockName, lockOk?'good':(live.lockState===1?'warn':'info'));
            // Relay weld sense: these are contactor state sensors, not fault indicators
            // When contactors are ON, sense reads 1. Show contactor state, not "WELD!"
            const contState = live.relayWeld[0] ? (live.relayWeld[1] ? 'L1+L2' : 'L1') : (live.relayWeld[1] ? 'L2' : 'OFF');
            setVal('saf-relay', contState, (live.relayWeld[0]||live.relayWeld[1])?'info':'off');
            setVal('saf-pe', 'OK', 'good');
            
            // I/O LEDs
            setLed('io-relayL1', live.contL1?'green':'off');
            setLed('io-relayL2', live.contL2?'green':'off');
            
            // Gauges (only update if created)
            if (_gaugesReady) {
                Plotly.update('g-sc',{value:[live.sc]});
                Plotly.update('dg-sc',{value:[live.sc]});
            }
        }
        
        function updateMeter() {
            setVal('v-v1', live.v[0].toFixed(1)+'V', live.v[0]>210&&live.v[0]<250?'good':'warn');
            setVal('v-i1', live.i[0].toFixed(1)+'A', 'good');
            setVal('v-p', (live.p[0]/1000).toFixed(2)+'kW', 'good');
            setVal('v-f', live.freq.toFixed(2)+'Hz', live.freq>49.5&&live.freq<50.5?'good':'warn');
            setVal('v-pf', live.pf[0].toFixed(3), live.pf[0]>0.9?'good':'warn');
            setVal('v-e', (live.energy[0]/1000).toFixed(2)+'kWh', 'info');
            
            // Gauges (only update if created)
            if (_gaugesReady) {
                Plotly.update('g-volt',{value:[live.v[0]]});
                Plotly.update('g-curr',{value:[live.i[0]]});
                Plotly.update('g-pwr',{value:[live.p[0]/1000]});
                Plotly.update('g-freq',{value:[live.freq]});
                Plotly.update('dg-freq',{value:[live.freq]});
            }
            
            // Sparklines - text labels always update, but Plotly.update only when overview visible
            // (doChartUpdate already uses Plotly.react for sparklines when overview is active)
            document.getElementById('sp-v-val').textContent = live.v[0].toFixed(0)+'V';
            document.getElementById('sp-i-val').textContent = live.i[0].toFixed(1)+'A';
            document.getElementById('sp-p-val').textContent = (live.p[0]/1000).toFixed(1)+'kW';
            document.getElementById('sp-sc-val').textContent = live.sc.toFixed(1)+'V';
            
            // Phase bars
            updateBar('pb-v', live.v, 260);
            updateBar('pb-i', live.i, 40);
            updateBar('pb-p', live.p.slice(1), 3000);
            
            // Radar - updated via Plotly.react in doChartUpdate() when phase view is active
            
            // Power quality
            setVal('pq-p', live.p[0].toFixed(0)+'W', 'good');
            setVal('pq-q', live.q[0].toFixed(0)+'VAR', 'info');
            setVal('pq-s', live.s[0].toFixed(0)+'VA', 'info');
            setVal('pq-pf', live.pf[0].toFixed(3), live.pf[0]>0.9?'good':'warn');
            setVal('pq-f', live.freq.toFixed(2)+'Hz', live.freq>49.5&&live.freq<50.5?'good':'warn');
            setVal('pq-thd', '---', 'info');
        }
        
        function updateTemp() {
            setVal('v-t1', live.t1.toFixed(1)+'°C', live.t1<50?'good':live.t1<65?'warn':'bad');
            setVal('v-t2', live.t2.toFixed(1)+'°C', live.t2<50?'good':live.t2<65?'warn':'bad');
            if (_gaugesReady) {
                Plotly.update('g-t1',{value:[live.t1]});
                Plotly.update('dg-t1',{value:[live.t1]});
                Plotly.update('dg-t2',{value:[live.t2]});
            }
        }
        
        function updateDevice() {
            document.getElementById('d-fw').textContent = live.fw;
            document.getElementById('d-sn').textContent = live.sn;
            document.getElementById('d-board').textContent = live.board;
            document.getElementById('d-meter').textContent = live.meter;
        }
        
        // updateCharts removed - now using throttled doChartUpdate()
        
        function updateEvents() {
            const el = document.getElementById('events-list');
            el.innerHTML = buf.events.slice(0,30).map(e =>
                `<div class="event-item ${e.type}"><span class="event-time">${e.ts.toLocaleTimeString()}</span><span class="event-type ${e.type}">${e.type.toUpperCase()}</span>${escHtml(e.text)}</div>`
            ).join('');
        }
        
        function updateStats() {
            const dur = Math.floor((Date.now()-sessionStart)/1000);
            document.getElementById('st-dur').textContent = formatTime(dur);
            document.getElementById('st-msg').textContent = totalMsgs;
            setVal('st-flt', faultCount.toString(), faultCount?'bad':'good');
            document.getElementById('st-maxp').textContent = maxPower+'W';
            document.getElementById('st-energy').textContent = (live.energy[0]/1000).toFixed(2)+'kWh';
            document.getElementById('st-chg').textContent = formatTime(chargeTime);
        }
        
        function updateCrcStats() {
            const total = crcOk + crcErrors;
            document.getElementById('crc-total').textContent = total;
            setVal('crc-errors', crcErrors.toString(), crcErrors?'bad':'good');
            document.getElementById('crc-last').textContent = lastCrc;
            const rate = total > 0 ? ((crcErrors / total) * 100).toFixed(3) : 0;
            setVal('crc-rate', rate + '%', crcErrors > 0 ? 'bad' : 'good');
            // Update badge
            const badge = document.getElementById('crc-badge');
            if (badge) {
                badge.textContent = crcErrors > 0 ? 'ERR' : 'OK';
                badge.style.background = crcErrors > 0 ? 'var(--danger)' : 'var(--primary)';
            }
        }
        
        function updateRate() {
            document.getElementById('msg-rate').textContent = (msgCount/2).toFixed(1)+' msg/s';
            msgCount = 0;
        }
        
        // Timeline rendering - improved with labels and better colors
        const FSM_STATE_NAMES = {
            0: 'INIT',
            1: 'IMD_INIT', 
            2: 'IMD_TEST',
            3: 'NORM',
            4: 'CHARGING',
            5: 'CHARGE_AUX',
            6: 'WELD_DET',
            7: 'WAIT_NORM',
            8: 'FAULT',
            9: 'PAUSE',
            10: 'USR_FAULT',
            11: 'NON_RECOV',
            12: 'IMD_METERS',
            13: 'CALIB'
        };
        
        function updateTimeline() {
            if(!timelineStartTime) return;
            
            const now = Date.now();
            const duration = now - timelineStartTime.getTime();
            if(duration <= 0) return;
            
            // Render FSM timeline with labels
            const tlFsm = document.getElementById('tl-fsm');
            if(tlFsm && buf.timeline.fsm.length > 0) {
                let html = '';
                const entries = buf.timeline.fsm;
                for(let i = 0; i < entries.length; i++) {
                    const entry = entries[i];
                    const nextTs = (i < entries.length - 1) ? entries[i+1].ts : now;
                    const startPct = ((entry.ts - timelineStartTime.getTime()) / duration) * 100;
                    const widthPct = ((nextTs - entry.ts) / duration) * 100;
                    const durationSec = ((nextTs - entry.ts) / 1000).toFixed(1);
                    const label = FSM_STATE_NAMES[entry.state] || entry.name || 'UNK';
                    const showLabel = widthPct > 5; // Only show label if segment is wide enough
                    html += `<div class="tl-seg-v2 tl-fsm-${entry.state}" style="left:${startPct}%;width:${widthPct}%;" title="${entry.name} (${durationSec}s)">
                        ${showLabel ? `<span class="seg-label">${label}</span>` : ''}
                    </div>`;
                }
                tlFsm.innerHTML = html;
            }
            
            // Render L1/N contactor timeline with labels
            const tlC1 = document.getElementById('tl-c1');
            if(tlC1 && buf.timeline.c1.length > 0) {
                let html = '';
                const entries = buf.timeline.c1;
                for(let i = 0; i < entries.length; i++) {
                    const entry = entries[i];
                    const nextTs = (i < entries.length - 1) ? entries[i+1].ts : now;
                    const startPct = ((entry.ts - timelineStartTime.getTime()) / duration) * 100;
                    const widthPct = ((nextTs - entry.ts) / duration) * 100;
                    const durationSec = ((nextTs - entry.ts) / 1000).toFixed(1);
                    const label = entry.on ? 'ON' : 'OFF';
                    const showLabel = widthPct > 4;
                    const cls = entry.on ? 'tl-cont-on' : 'tl-cont-off';
                    html += `<div class="tl-seg-v2 ${cls}" style="left:${startPct}%;width:${widthPct}%;" title="L1/N ${label} (${durationSec}s)">
                        ${showLabel ? `<span class="seg-label">${label}</span>` : ''}
                    </div>`;
                }
                tlC1.innerHTML = html;
            }
            
            // Render L2/L3 contactor timeline with labels
            const tlC2 = document.getElementById('tl-c2');
            if(tlC2 && buf.timeline.c2.length > 0) {
                let html = '';
                const entries = buf.timeline.c2;
                for(let i = 0; i < entries.length; i++) {
                    const entry = entries[i];
                    const nextTs = (i < entries.length - 1) ? entries[i+1].ts : now;
                    const startPct = ((entry.ts - timelineStartTime.getTime()) / duration) * 100;
                    const widthPct = ((nextTs - entry.ts) / duration) * 100;
                    const durationSec = ((nextTs - entry.ts) / 1000).toFixed(1);
                    const label = entry.on ? 'ON' : 'OFF';
                    const showLabel = widthPct > 4;
                    const cls = entry.on ? 'tl-cont-on' : 'tl-cont-off';
                    html += `<div class="tl-seg-v2 ${cls}" style="left:${startPct}%;width:${widthPct}%;" title="L2/L3 ${label} (${durationSec}s)">
                        ${showLabel ? `<span class="seg-label">${label}</span>` : ''}
                    </div>`;
                }
                tlC2.innerHTML = html;
            }
            
            // Attach hover listeners to segments
            attachTimelineHoverListeners();
        }
        
        // Timeline zoom state
        let timelineZoomLevel = 1;
        
        function timelineZoom(factor) {
            timelineZoomLevel = Math.max(0.25, Math.min(10, timelineZoomLevel / factor));
            const wrapper = document.getElementById('tl-wrapper');
            if(wrapper) {
                wrapper.style.minWidth = (100 * timelineZoomLevel) + '%';
            }
            document.getElementById('tl-zoom-level').textContent = Math.round(timelineZoomLevel * 100) + '%';
            updateTimeline();
        }
        
        function timelineReset() {
            timelineZoomLevel = 1;
            const wrapper = document.getElementById('tl-wrapper');
            if(wrapper) {
                wrapper.style.minWidth = '100%';
            }
            document.getElementById('tl-zoom-level').textContent = '100%';
            const container = document.getElementById('tl-scroll-container');
            if(container) container.scrollLeft = 0;
            updateTimeline();
        }
        
        // Timeline hover popup
        function attachTimelineHoverListeners() {
            const popup = document.getElementById('tl-popup');
            if(!popup) return;
            
            document.querySelectorAll('.tl-seg-v2').forEach(seg => {
                seg.addEventListener('mouseenter', (e) => {
                    const title = seg.getAttribute('title') || '';
                    const parts = title.match(/^(.+?)\s*\(([\d.]+)s\)$/);
                    if(parts) {
                        document.getElementById('tl-popup-state').textContent = parts[1];
                        document.getElementById('tl-popup-duration').textContent = 'Duration: ' + parts[2] + 's';
                    } else {
                        document.getElementById('tl-popup-state').textContent = title;
                        document.getElementById('tl-popup-duration').textContent = '';
                    }
                    
                    // Get timestamp from data if available
                    const rect = seg.getBoundingClientRect();
                    popup.style.left = (rect.left + rect.width/2 - 90) + 'px';
                    popup.style.top = (rect.bottom + 10) + 'px';
                    popup.classList.add('visible');
                });
                
                seg.addEventListener('mouseleave', () => {
                    popup.classList.remove('visible');
                });
                
                seg.addEventListener('mousemove', (e) => {
                    popup.style.left = (e.clientX - 90) + 'px';
                    popup.style.top = (e.clientY + 20) + 'px';
                });
            });
        }
        
        function updateBar(prefix, vals, max) {
            for(let i=0;i<3;i++) {
                const pct = Math.min(100, (vals[i]/max)*100);
                document.getElementById(prefix+(i+1)).style.width = pct+'%';
                document.getElementById(prefix+(i+1)+'-val').textContent = vals[i].toFixed(1);
            }
        }
        
        function setVal(id, val, cls) {
            const el = document.getElementById(id);
            if(el) { el.textContent = val; el.className = 'val-data '+cls; }
        }
        function setLed(id, state) {
            const el = document.getElementById(id);
            if(el) el.className = 'led '+state;
        }
        function formatTime(s) {
            const m = Math.floor(s/60), sec = Math.floor(s%60);
            return m.toString().padStart(2,'0')+':'+sec.toString().padStart(2,'0');
        }
        
        // =====================================================================
        // History Tab Functions - Complete Field Change Tracking
        // =====================================================================
        
        // History data store
        const historyEvents = [];
        const MAX_HISTORY_EVENTS = 2000;
        let historyStartTime = null;
        let historyView = 'unified';
        let historyTimeRange = 'all';
        let historyPlaying = false;
        let historyPlaybackSpeed = 1;
        let historySelectedEvent = null;
        let _historyDirty = false;
        
        // Previous values for change detection
        const historyPrevValues = {};
        
        // Markers
        const historyMarkers = [];
        
        // Statistics
        const historyStats = {
            changes: 0,
            faults: 0,
            commands: 0,
            markers: 0
        };
        
        // Field groups for categorization
        const HISTORY_FIELD_GROUPS = {
            state: ['fsm_state', 'fsm_state_name', 'ready'],
            contactors: ['contactors_l1_n', 'contactors_l2_l3', 'contactors_ds', 'contactors_hold', 'chp_out', 'weld_out', 'rcm_test'],
            socket: ['socket_lock_state', 'socket_lock_command', 'socket_lock_sense_enable'],
            fault: ['fault_code', 'fault_code_name', 'fault_severity', 'faults_raw', 'relay_weld_l1_n', 'relay_weld_l2_l3'],
            imd: ['imd_state', 'imd_state_name', 'imd_test_state', 'ct_rcm_used', 'rcm_value'],
            limits: ['hard_current_limit', 'soft_current_limit', 'aux_current_limit', 'proximity', 'proximity_name', 'current_limit_switch'],
            inputs: ['user_fault_reset', 'contactors_main_enable', 'contactors_aux_enable', 'factory_reset', 'user_button', 'user_button_depression_time', 'host_command_inputs', 'host_command_cont_en'],
            phase: ['phase_map', 'phase_map_name', 'grid_3_phase_mode', 'signal_grid_3_phase_mode'],
            signals: ['in_chp', 'in_day_night', 'ds_fuse_sense', 'ds_plug_sense', 'ds_key_switch'],
            command: ['cont_en', 'cont_en_name', 'socket', 'socket_name', 'max_current_A', 'weld_forcetrip', 'start_bootloader'],
            meter: ['voltage_l1', 'voltage_l2', 'voltage_l3', 'current_l1', 'current_l2', 'current_l3', 'current_n', 'active_power_total', 'frequency', 'power_factor_total', 'temperature'],
            energy: ['energy_active_forward', 'energy_active_reverse', 'energy_reactive_forward', 'energy_reactive_reverse'],
            temp: ['temp1_celsius', 'temp2_celsius'],
            config: ['protocol_version', 'supercap_voltage']
        };
        
        // Thresholds for high-frequency fields
        const HISTORY_THRESHOLDS = {
            voltage_l1: 5, voltage_l2: 5, voltage_l3: 5,
            current_l1: 0.5, current_l2: 0.5, current_l3: 0.5, current_n: 0.5,
            active_power_total: 100, active_power_l1: 50, active_power_l2: 50, active_power_l3: 50,
            frequency: 0.2,
            power_factor_total: 0.05,
            temperature: 2,
            temp1_celsius: 1, temp2_celsius: 1,
            supercap_voltage: 0.5,
            rcm_value: 1,
            energy_active_forward: 0.01, energy_active_reverse: 0.01
        };
        
        // Get field category
        function getFieldCategory(field) {
            for(const [cat, fields] of Object.entries(HISTORY_FIELD_GROUPS)) {
                if(fields.includes(field)) return cat;
            }
            return 'other';
        }
        
        // Check if field should be tracked based on threshold
        function shouldTrackChange(field, oldVal, newVal) {
            if(oldVal === undefined) return true;
            if(oldVal === newVal) return false;
            
            const threshold = HISTORY_THRESHOLDS[field];
            if(threshold !== undefined && typeof oldVal === 'number' && typeof newVal === 'number') {
                return Math.abs(newVal - oldVal) >= threshold;
            }
            return true;
        }
        
        // Format timestamp for history
        function fmtHistTime(ts) {
            if(!ts) return '--:--:--.---';
            const d = new Date(ts);
            return d.toLocaleTimeString('en-GB', {hour12:false}) + '.' + d.getMilliseconds().toString().padStart(3,'0');
        }
        
        // Format duration
        function fmtHistDuration(ms) {
            if(ms < 1000) return ms + 'ms';
            if(ms < 60000) return (ms/1000).toFixed(1) + 's';
            const min = Math.floor(ms/60000);
            const sec = ((ms % 60000)/1000).toFixed(0);
            return min + 'm' + sec + 's';
        }
        
        // Track changes from STATUS message
        function historyTrackStatus(data, ts) {
            if(!historyStartTime) historyStartTime = ts;
            
            const changes = [];
            const fieldsToTrack = [
                'fsm_state', 'fsm_state_name', 'ready',
                'contactors_l1_n', 'contactors_l2_l3', 'contactors_ds', 'contactors_hold',
                'socket_lock_state', 'socket_lock_state_name', 'socket_lock_command', 'socket_lock_sense_enable',
                'fault_code', 'fault_code_name', 'fault_severity', 'faults_raw',
                'imd_state', 'imd_state_name', 'imd_test_state', 'ct_rcm_used', 'rcm_value',
                'hard_current_limit', 'soft_current_limit', 'aux_current_limit',
                'proximity', 'proximity_name', 'current_limit_switch',
                'user_fault_reset', 'contactors_main_enable', 'contactors_aux_enable',
                'factory_reset', 'user_button', 'host_command_inputs', 'host_command_cont_en',
                'phase_map', 'phase_map_name', 'grid_3_phase_mode', 'signal_grid_3_phase_mode',
                'in_chp', 'in_day_night', 'ds_fuse_sense', 'ds_plug_sense', 'ds_key_switch',
                'relay_weld_l1_n', 'relay_weld_l2_l3', 'chp_out', 'weld_out', 'rcm_test',
                'supercap_voltage'
            ];
            
            for(const field of fieldsToTrack) {
                const newVal = data[field];
                const oldVal = historyPrevValues['status_' + field];
                
                if(shouldTrackChange(field, oldVal, newVal)) {
                    changes.push({
                        field: field,
                        oldVal: oldVal,
                        newVal: newVal,
                        category: getFieldCategory(field)
                    });
                    historyPrevValues['status_' + field] = newVal;
                }
            }
            
            if(changes.length > 0) {
                addHistoryEvent(ts, 'status', changes, data.raw_hex);
            }
        }
        
        // Track changes from COMMAND message
        function historyTrackCommand(data, ts) {
            if(!historyStartTime) historyStartTime = ts;
            
            const changes = [];
            const fieldsToTrack = [
                'cont_en', 'cont_en_name', 'socket', 'socket_name',
                'max_current_A', 'phase_map', 'phase_map_name',
                'inputs', 'weld_forcetrip', 'chp_out', 'start_bootloader'
            ];
            
            for(const field of fieldsToTrack) {
                const newVal = data[field];
                const oldVal = historyPrevValues['cmd_' + field];
                
                if(shouldTrackChange(field, oldVal, newVal)) {
                    changes.push({
                        field: field,
                        oldVal: oldVal,
                        newVal: newVal,
                        category: 'command'
                    });
                    historyPrevValues['cmd_' + field] = newVal;
                }
            }
            
            if(changes.length > 0) {
                addHistoryEvent(ts, 'command', changes, data.raw_hex);
                historyStats.commands++;
            }
        }
        
        // Track changes from METER message
        function historyTrackMeter(data, ts) {
            if(!historyStartTime) historyStartTime = ts;
            
            const changes = [];
            const fieldsToTrack = [
                'voltage_l1', 'voltage_l2', 'voltage_l3',
                'current_l1', 'current_l2', 'current_l3', 'current_n',
                'active_power_total', 'frequency', 'power_factor_total', 'temperature',
                'energy_active_forward', 'energy_active_reverse',
                'protocol_version'
            ];
            
            for(const field of fieldsToTrack) {
                const newVal = data[field];
                const oldVal = historyPrevValues['meter_' + field];
                
                if(shouldTrackChange(field, oldVal, newVal)) {
                    changes.push({
                        field: field,
                        oldVal: oldVal,
                        newVal: newVal,
                        category: 'meter'
                    });
                    historyPrevValues['meter_' + field] = newVal;
                }
            }
            
            if(changes.length > 0) {
                addHistoryEvent(ts, 'meter', changes, data.raw_hex);
            }
        }
        
        // Track changes from TEMPERATURE message
        function historyTrackTemperature(data, ts) {
            if(!historyStartTime) historyStartTime = ts;
            
            const changes = [];
            const fieldsToTrack = ['temp1_celsius', 'temp2_celsius'];
            
            for(const field of fieldsToTrack) {
                const newVal = data[field];
                const oldVal = historyPrevValues['temp_' + field];
                
                if(shouldTrackChange(field, oldVal, newVal)) {
                    changes.push({
                        field: field,
                        oldVal: oldVal,
                        newVal: newVal,
                        category: 'temp'
                    });
                    historyPrevValues['temp_' + field] = newVal;
                }
            }
            
            if(changes.length > 0) {
                addHistoryEvent(ts, 'temperature', changes, data.raw_hex);
            }
        }
        
        // Add event to history
        function addHistoryEvent(ts, type, changes, rawHex) {
            // Check for fault
            const hasFault = changes.some(c => c.field === 'fault_code' && c.newVal > 0);
            if(hasFault) historyStats.faults++;
            
            const event = {
                id: historyEvents.length,
                ts: ts.getTime ? ts.getTime() : ts,
                type: type,
                changes: changes,
                rawHex: rawHex || '',
                isFault: hasFault,
                duration: 0 // Will be calculated
            };
            
            // Calculate duration of previous event
            if(historyEvents.length > 0) {
                const prevEvent = historyEvents[historyEvents.length - 1];
                prevEvent.duration = event.ts - prevEvent.ts;
            }
            
            historyEvents.push(event);
            historyStats.changes += changes.length;
            
            // Limit history size
            while(historyEvents.length > MAX_HISTORY_EVENTS) {
                historyEvents.shift();
            }
            
            // Defer DOM update when not viewing history — mark dirty for flush on switch
            if (_currentView === 'history') {
                updateHistoryDisplay();
            } else {
                _historyDirty = true;
            }
        }
        
        // Add marker
        function saveMarker() {
            const text = document.getElementById('hist-marker-text').value.trim();
            if(!text) return;
            
            const marker = {
                id: 'marker_' + Date.now(),
                ts: Date.now(),
                type: 'marker',
                text: text,
                changes: [],
                isFault: false
            };
            
            historyEvents.push(marker);
            historyMarkers.push(marker);
            historyStats.markers++;
            
            hideMarkerInput();
            updateHistoryDisplay();
        }
        
        function showMarkerInput() {
            document.getElementById('hist-marker-input').classList.add('visible');
            document.getElementById('hist-marker-text').value = '';
            document.getElementById('hist-marker-text').focus();
        }
        
        function hideMarkerInput() {
            document.getElementById('hist-marker-input').classList.remove('visible');
        }
        
        // Set history view mode
        function setHistoryView(view) {
            historyView = view;
            document.querySelectorAll('.history-view-btn').forEach(b => b.classList.remove('active'));
            document.querySelector(`.history-view-btn[data-view="${view}"]`)?.classList.add('active');
            updateHistoryDisplay();
        }
        
        // Set time range
        function setHistoryTimeRange(range) {
            historyTimeRange = range;
            document.querySelectorAll('.history-time-btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
            updateHistoryDisplay();
        }
        
        // Filter history
        function filterHistory() {
            updateHistoryDisplay();
        }
        
        // Get filtered events
        function getFilteredEvents() {
            const search = (document.getElementById('hist-search')?.value || '').toLowerCase();
            const showState = document.getElementById('hist-f-state')?.checked ?? true;
            const showFault = document.getElementById('hist-f-fault')?.checked ?? true;
            const showCmd = document.getElementById('hist-f-cmd')?.checked ?? true;
            const showMeter = document.getElementById('hist-f-meter')?.checked ?? true;
            const showTemp = document.getElementById('hist-f-temp')?.checked ?? true;
            const showConfig = document.getElementById('hist-f-config')?.checked ?? true;
            const showMarker = document.getElementById('hist-f-marker')?.checked ?? true;
            
            let events = historyEvents.filter(e => {
                // Time range filter
                if(historyTimeRange !== 'all') {
                    const now = Date.now();
                    const mins = parseInt(historyTimeRange);
                    if(e.ts < now - mins * 60000) return false;
                }
                
                // Type filter
                if(e.type === 'marker') return showMarker;
                if(e.type === 'command') return showCmd;
                if(e.type === 'meter') return showMeter;
                if(e.type === 'temperature') return showTemp;
                
                // Category filter for status events
                if(e.type === 'status') {
                    const cats = e.changes.map(c => c.category);
                    if(cats.includes('state') || cats.includes('contactors') || cats.includes('socket')) {
                        if(!showState) return false;
                    }
                    if(cats.includes('fault')) {
                        if(!showFault) return false;
                    }
                    if(cats.includes('config')) {
                        if(!showConfig) return false;
                    }
                }
                
                // Search filter
                if(search) {
                    const text = JSON.stringify(e).toLowerCase();
                    if(!text.includes(search)) return false;
                }
                
                return true;
            });
            
            // View-specific filtering
            if(historyView === 'faults') {
                events = events.filter(e => e.isFault);
            } else if(historyView === 'correlation') {
                events = events.filter(e => e.changes && e.changes.length > 1);
            }
            
            return events;
        }
        
        // Update history display
        function updateHistoryDisplay() {
            const events = getFilteredEvents();
            const container = document.getElementById('hist-events-list');
            const countEl = document.getElementById('hist-event-count');
            
            if(countEl) countEl.textContent = events.length + ' events';
            
            if(!container) return;
            
            if(events.length === 0) {
                container.innerHTML = '<div style="color:var(--text-dim);text-align:center;padding:40px;">No events matching filters</div>';
                return;
            }
            
            // Calculate max duration for bar scaling
            const maxDuration = Math.max(...events.map(e => e.duration || 0), 1000);
            
            let html = '';
            
            if(historyView === 'grouped') {
                // Group by category
                const groups = {};
                events.forEach(e => {
                    if(e.type === 'marker') {
                        groups['markers'] = groups['markers'] || [];
                        groups['markers'].push(e);
                    } else {
                        const cat = e.changes?.[0]?.category || e.type;
                        groups[cat] = groups[cat] || [];
                        groups[cat].push(e);
                    }
                });
                
                for(const [group, groupEvents] of Object.entries(groups)) {
                    html += `<div style="margin-bottom:15px;">`;
                    html += `<div style="font-weight:600;color:var(--accent);margin-bottom:8px;text-transform:uppercase;font-size:0.8rem;">▼ ${group} (${groupEvents.length})</div>`;
                    // Show newest first
                    groupEvents.slice(-50).reverse().forEach(e => {
                        html += renderHistoryEvent(e, maxDuration);
                    });
                    html += `</div>`;
                }
            } else {
                // Unified or correlation view - reverse chronological (newest first)
                const displayEvents = events.slice(-100).reverse();
                displayEvents.forEach(e => {
                    html += renderHistoryEvent(e, maxDuration);
                });
            }
            
            container.innerHTML = html;
            updateHistoryStats();
            updateHistoryMiniTimeline();
        }
        
        // Render single history event
        function renderHistoryEvent(e, maxDuration) {
            const isSelected = historySelectedEvent === e.id;
            const isFault = e.isFault;
            const isMarker = e.type === 'marker';
            
            let cls = 'history-event';
            if(isSelected) cls += ' selected';
            if(isFault) cls += ' fault';
            if(isMarker) cls += ' marker';
            
            let icon = '📝';
            if(isFault) icon = '⚠️';
            else if(isMarker) icon = '🚩';
            else if(e.type === 'command') icon = '📤';
            else if(e.type === 'meter') icon = '⚡';
            else if(e.type === 'temperature') icon = '🌡️';
            
            let title = '';
            if(isMarker) {
                title = e.text;
            } else if(e.changes && e.changes.length > 0) {
                const mainChange = e.changes[0];
                if(mainChange.field === 'fsm_state_name' || mainChange.field === 'fsm_state') {
                    title = `FSM: ${mainChange.oldVal || '?'} → ${mainChange.newVal}`;
                } else if(mainChange.field === 'fault_code' && mainChange.newVal > 0) {
                    const faultName = e.changes.find(c => c.field === 'fault_code_name')?.newVal || 'FAULT';
                    title = `FAULT: ${faultName}`;
                } else {
                    title = `${mainChange.field}: ${mainChange.newVal}`;
                }
            }
            
            // Duration bar
            const barWidth = e.duration ? Math.max(5, (e.duration / maxDuration) * 60) : 0;
            const barClass = isFault ? 'fault' : '';
            
            let html = `<div class="${cls}" onclick="selectHistoryEvent(${e.id})">`;
            html += `<span class="history-event-time">${fmtHistTime(e.ts)}</span>`;
            html += `<div class="history-event-content">`;
            html += `<div class="history-event-main">`;
            html += `<span class="history-event-icon">${icon}</span>`;
            html += `<span class="history-event-title ${isFault?'fault':''} ${isMarker?'marker':''}">${escHtml(title)}</span>`;
            html += `</div>`;
            
            // Show changes (correlation view shows all, others show first 3)
            if(e.changes && e.changes.length > 0) {
                const showCount = historyView === 'correlation' ? e.changes.length : Math.min(3, e.changes.length);
                html += `<div class="history-event-changes">`;
                for(let i = 0; i < showCount; i++) {
                    const c = e.changes[i];
                    if(i === 0 && (c.field === 'fsm_state_name' || c.field === 'fsm_state')) continue; // Already in title
                    html += renderChange(c);
                }
                if(e.changes.length > showCount) {
                    html += `<div class="history-event-change" style="color:var(--text-dim);font-style:italic;">+${e.changes.length - showCount} more changes</div>`;
                }
                html += `</div>`;
            }
            
            html += `</div>`; // content
            
            // Duration bar
            if(e.duration) {
                html += `<div class="history-event-bar">`;
                html += `<div class="history-event-bar-fill ${barClass}" style="width:${barWidth}px;"></div>`;
                html += `<span class="history-event-duration">${fmtHistDuration(e.duration)}</span>`;
                html += `</div>`;
            }
            
            html += `</div>`;
            return html;
        }
        
        // Render a single change
        function renderChange(c) {
            let oldVal = c.oldVal;
            let newVal = c.newVal;
            
            // Format values
            if(typeof oldVal === 'boolean') oldVal = oldVal ? 'true' : 'false';
            if(typeof newVal === 'boolean') newVal = newVal ? 'true' : 'false';
            if(typeof oldVal === 'number' && !Number.isInteger(oldVal)) oldVal = oldVal.toFixed(2);
            if(typeof newVal === 'number' && !Number.isInteger(newVal)) newVal = newVal.toFixed(2);
            if(oldVal === undefined) oldVal = '---';
            
            let newClass = 'new';
            if(newVal === 'true') newClass = 'new bool-true';
            else if(newVal === 'false') newClass = 'new bool-false';
            else if(c.field.includes('fault') && newVal !== '0' && newVal !== 'NO_FAULT') newClass = 'new fault';
            
            return `<div class="history-event-change">
                <span class="field">${escHtml(String(c.field))}:</span>
                <span class="old">${escHtml(String(oldVal))}</span>
                <span class="arrow">→</span>
                <span class="${newClass}">${escHtml(String(newVal))}</span>
            </div>`;
        }
        
        // Select event and show details
        function selectHistoryEvent(id) {
            historySelectedEvent = id;
            const event = historyEvents.find(e => e.id === id);
            if(!event) return;
            
            showHistoryDetails(event);
            updateHistoryDisplay();
        }
        
        // Show event details
        function showHistoryDetails(event) {
            const panel = document.getElementById('hist-details');
            if(!panel) return;
            
            panel.classList.remove('hidden');
            
            document.getElementById('hist-details-title').textContent = 
                event.type === 'marker' ? '🚩 Marker' : 
                event.isFault ? '⚠️ Fault Event' : 
                '📝 Event Details';
            
            // Before context - find events in 5 seconds before
            const beforeEvents = historyEvents.filter(e => 
                e.ts >= event.ts - 5000 && e.ts < event.ts
            );
            
            let beforeHtml = '';
            beforeEvents.forEach(e => {
                if(e.changes) {
                    e.changes.forEach(c => {
                        beforeHtml += `<div class="history-details-item"><span>${c.field}</span><span>${c.newVal}</span></div>`;
                    });
                }
            });
            document.getElementById('hist-details-before').innerHTML = beforeHtml || '<div style="color:var(--text-dim)">No changes</div>';
            
            // After - show all changes in this event
            let afterHtml = '';
            if(event.changes) {
                event.changes.forEach(c => {
                    afterHtml += `<div class="history-details-item"><span>${c.field}</span><span style="color:var(--success)">${c.newVal}</span></div>`;
                });
            } else if(event.text) {
                afterHtml = `<div>${event.text}</div>`;
            }
            document.getElementById('hist-details-after').innerHTML = afterHtml || '<div style="color:var(--text-dim)">No data</div>';
            
            // Raw hex
            document.getElementById('hist-details-raw').textContent = event.rawHex || '(no raw data)';
        }
        
        function hideHistoryDetails() {
            document.getElementById('hist-details')?.classList.add('hidden');
            historySelectedEvent = null;
            updateHistoryDisplay();
        }
        
        // Update mini timeline
        function updateHistoryMiniTimeline() {
            if(!historyStartTime) return;
            
            const now = Date.now();
            const duration = now - (historyStartTime.getTime ? historyStartTime.getTime() : historyStartTime);
            if(duration <= 0) return;
            
            // FSM timeline
            const fsmTrack = document.getElementById('hist-mini-fsm');
            if(fsmTrack) {
                const fsmEvents = historyEvents.filter(e => 
                    e.changes?.some(c => c.field === 'fsm_state' || c.field === 'fsm_state_name')
                );
                fsmTrack.innerHTML = renderMiniTimeline(fsmEvents, duration, 'fsm_state_name');
            }
            
            // Contactor timeline
            const c1Track = document.getElementById('hist-mini-c1');
            if(c1Track) {
                const c1Events = historyEvents.filter(e => 
                    e.changes?.some(c => c.field === 'contactors_l1_n')
                );
                c1Track.innerHTML = renderMiniTimelineBoolean(c1Events, duration, 'contactors_l1_n');
            }
            
            // Fault timeline
            const faultTrack = document.getElementById('hist-mini-fault');
            if(faultTrack) {
                const faultEvents = historyEvents.filter(e => e.isFault);
                faultTrack.innerHTML = renderMiniTimelineFaults(faultEvents, duration);
            }
        }
        
        function renderMiniTimeline(events, duration, field) {
            if(events.length === 0) return '';
            
            const startTime = historyStartTime.getTime ? historyStartTime.getTime() : historyStartTime;
            const now = Date.now();
            let html = '';
            
            const colors = {
                'INIT': '#78909c', 'IMD_INIT': '#5c6bc0', 'IMD_SELF_TEST': '#7e57c2',
                'NORM': '#26a69a', 'CHARGING_MAIN': '#4caf50', 'CHARGING_AUX': '#00e676',
                'WELD_DETECT': '#ffb300', 'WAIT_NORM': '#29b6f6', 'FAULT': '#ef5350',
                'PAUSE': '#fdd835', 'USER_RESETTABLE_FAULT': '#ff7043', 'NON_RECOVERABLE_FAULT': '#d32f2f'
            };
            
            for(let i = 0; i < events.length; i++) {
                const e = events[i];
                const change = e.changes.find(c => c.field === field);
                if(!change) continue;
                
                const nextTs = (i < events.length - 1) ? events[i+1].ts : now;
                const startPct = ((e.ts - startTime) / duration) * 100;
                const widthPct = ((nextTs - e.ts) / duration) * 100;
                const color = colors[change.newVal] || '#666';
                const label = widthPct > 8 ? change.newVal : '';
                
                html += `<div class="history-mini-seg" style="left:${startPct}%;width:${widthPct}%;background:${color};">${label}</div>`;
            }
            
            return html;
        }
        
        function renderMiniTimelineBoolean(events, duration, field) {
            if(events.length === 0) return '';
            
            const startTime = historyStartTime.getTime ? historyStartTime.getTime() : historyStartTime;
            const now = Date.now();
            let html = '';
            
            for(let i = 0; i < events.length; i++) {
                const e = events[i];
                const change = e.changes.find(c => c.field === field);
                if(!change) continue;
                
                const nextTs = (i < events.length - 1) ? events[i+1].ts : now;
                const startPct = ((e.ts - startTime) / duration) * 100;
                const widthPct = ((nextTs - e.ts) / duration) * 100;
                const isOn = change.newVal === true || change.newVal === 'true';
                const color = isOn ? '#4caf50' : '#37474f';
                const label = widthPct > 6 ? (isOn ? 'ON' : 'OFF') : '';
                
                html += `<div class="history-mini-seg" style="left:${startPct}%;width:${widthPct}%;background:${color};">${label}</div>`;
            }
            
            return html;
        }
        
        function renderMiniTimelineFaults(events, duration) {
            if(events.length === 0) return '<div style="color:var(--text-dim);font-size:0.7rem;padding:4px;">No faults</div>';
            
            const startTime = historyStartTime.getTime ? historyStartTime.getTime() : historyStartTime;
            let html = '';
            
            events.forEach(e => {
                const pct = ((e.ts - startTime) / duration) * 100;
                html += `<div style="position:absolute;left:${pct}%;top:0;bottom:0;width:3px;background:var(--danger);" title="Fault @ ${fmtHistTime(e.ts)}"></div>`;
            });
            
            return html;
        }
        
        // Update statistics
        function updateHistoryStats() {
            const dur = historyStartTime ? Math.floor((Date.now() - (historyStartTime.getTime ? historyStartTime.getTime() : historyStartTime)) / 1000) : 0;
            
            document.getElementById('hist-stat-duration').textContent = formatTime(dur);
            document.getElementById('hist-stat-changes').textContent = historyStats.changes;
            document.getElementById('hist-stat-faults').textContent = historyStats.faults;
            document.getElementById('hist-stat-faults').className = 'value' + (historyStats.faults > 0 ? ' fault' : '');
            document.getElementById('hist-stat-commands').textContent = historyStats.commands;
            document.getElementById('hist-stat-markers').textContent = historyStats.markers;
        }
        
        // Playback controls
        function historyPlayback(action) {
            // Simplified playback - just jump to events
            const events = getFilteredEvents();
            if(events.length === 0) return;
            
            const currentIdx = historySelectedEvent !== null ? 
                events.findIndex(e => e.id === historySelectedEvent) : -1;
            
            switch(action) {
                case 'start':
                    selectHistoryEvent(events[0].id);
                    break;
                case 'end':
                    selectHistoryEvent(events[events.length - 1].id);
                    break;
                case 'prev':
                    if(currentIdx > 0) selectHistoryEvent(events[currentIdx - 1].id);
                    break;
                case 'next':
                    if(currentIdx < events.length - 1) selectHistoryEvent(events[currentIdx + 1].id);
                    break;
                case 'play':
                    // Toggle auto-advance
                    historyPlaying = !historyPlaying;
                    document.getElementById('hist-play-btn').textContent = historyPlaying ? '⏸' : '▶';
                    if(historyPlaying) historyAutoAdvance();
                    break;
            }
        }
        
        function historyAutoAdvance() {
            if(!historyPlaying) return;
            
            const events = getFilteredEvents();
            const currentIdx = historySelectedEvent !== null ? 
                events.findIndex(e => e.id === historySelectedEvent) : -1;
            
            if(currentIdx < events.length - 1) {
                selectHistoryEvent(events[currentIdx + 1].id);
                setTimeout(historyAutoAdvance, 1000 / historyPlaybackSpeed);
            } else {
                historyPlaying = false;
                document.getElementById('hist-play-btn').textContent = '▶';
            }
        }
        
        function historySeek(value) {
            const events = getFilteredEvents();
            if(events.length === 0) return;
            
            const idx = Math.floor((value / 100) * (events.length - 1));
            selectHistoryEvent(events[idx].id);
        }
        
        function setHistorySpeed(speed) {
            historyPlaybackSpeed = parseFloat(speed);
        }
        
        // Export functions
        function exportHistory(format) {
            const events = getFilteredEvents();
            
            if(format === 'json') {
                const data = {
                    exported: new Date().toISOString(),
                    duration: historyStartTime ? Date.now() - historyStartTime : 0,
                    stats: historyStats,
                    events: events,
                    markers: historyMarkers
                };
                downloadFile(JSON.stringify(data, null, 2), 'powerbox_history.json', 'application/json');
            } else if(format === 'csv') {
                let csv = 'Timestamp,Type,Field,OldValue,NewValue,Duration\n';
                events.forEach(e => {
                    if(e.type === 'marker') {
                        csv += `"${fmtHistTime(e.ts)}",marker,,"","${e.text}",\n`;
                    } else if(e.changes) {
                        e.changes.forEach(c => {
                            csv += `"${fmtHistTime(e.ts)}",${e.type},${c.field},"${c.oldVal}","${c.newVal}",${e.duration||''}\n`;
                        });
                    }
                });
                downloadFile(csv, 'powerbox_history.csv', 'text/csv');
            }
        }
        
        function downloadFile(content, filename, type) {
            const blob = new Blob([content], {type: type});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.click();
            URL.revokeObjectURL(url);
        }
        
        function copyHistoryEvent() {
            const event = historyEvents.find(e => e.id === historySelectedEvent);
            if(event) {
                navigator.clipboard.writeText(JSON.stringify(event, null, 2));
            }
        }
        
        function copyHistoryRaw() {
            const event = historyEvents.find(e => e.id === historySelectedEvent);
            if(event?.rawHex) {
                navigator.clipboard.writeText(event.rawHex);
            }
        }
        
        function addMarkerAtEvent() {
            const event = historyEvents.find(e => e.id === historySelectedEvent);
            if(event) {
                const text = prompt('Enter marker note:');
                if(text) {
                    historyMarkers.push({
                        id: 'marker_' + Date.now(),
                        ts: event.ts,
                        type: 'marker',
                        text: text,
                        changes: [],
                        isFault: false
                    });
                    historyStats.markers++;
                    updateHistoryDisplay();
                }
            }
        }
        
        function clearHistory() {
            if(!confirm('Clear all history?')) return;
            historyEvents.length = 0;
            historyMarkers.length = 0;
            historyStats.changes = 0;
            historyStats.faults = 0;
            historyStats.commands = 0;
            historyStats.markers = 0;
            historyStartTime = null;
            historySelectedEvent = null;
            Object.keys(historyPrevValues).forEach(k => delete historyPrevValues[k]);
            updateHistoryDisplay();
        }
        
        function toggleHistoryStats() {
            // Placeholder for expanded stats view
            alert('Full statistics:\n\nDuration: ' + document.getElementById('hist-stat-duration').textContent + 
                '\nChanges: ' + historyStats.changes +
                '\nFaults: ' + historyStats.faults +
                '\nCommands: ' + historyStats.commands +
                '\nMarkers: ' + historyStats.markers);
        }
        
        // =====================================================================
        // Debug Tab Functions
        // =====================================================================
        
        // Raw message log buffer
        const debugRawLog = [];
        const MAX_DEBUG_RAW_ENTRIES = 100;
        let debugRawTxCount = 0;
        let debugRawRxCount = 0;
        let debugRawCrcErrors = 0;
        let _debugRawDirty = false;
        
        // FSM history for debug
        const debugFsmHistory = [];
        const MAX_FSM_HISTORY = 20;
        
        // Last received messages (all fields)
        const debugLastMsg = {
            status: null,
            command: null,
            meter: null,
            temperature: null,
            version: null,
            meterInfo: null,
            meterCoefs: null,
            debug: null,
            rtConfig: null,
            nvmInfo: null,
            penInfo: null,
            ticData: null,
            calCmd: null,
            calStatus: null,
            calAvg: null,
            calCoefs: null,
            calNew: null,
            gridcodesParams: null,
            gridcodesDisc: null,
            watchdog: null,
            service: null
        };
        
        // Toggle debug section collapse
        function toggleDebugSection(id) {
            const section = document.getElementById(id);
            if(section) section.classList.toggle('collapsed');
        }
        
        // HTML-escape untrusted strings to prevent XSS via innerHTML
        function escHtml(s) {
            if (typeof s !== 'string') return s;
            return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
        }
        
        // Format debug field value
        function fmtDbgVal(val) {
            if(val === true) return '<span class="debug-field-value true">true</span>';
            if(val === false) return '<span class="debug-field-value false">false</span>';
            if(typeof val === 'number') {
                if(Number.isInteger(val)) return `<span class="debug-field-value">${val}</span>`;
                return `<span class="debug-field-value">${val.toFixed(3)}</span>`;
            }
            if(val === null || val === undefined) return '<span class="debug-field-value false">---</span>';
            return `<span class="debug-field-value">${escHtml(String(val))}</span>`;
        }
        
        // Create debug field HTML
        function dbgField(name, val) {
            return `<div class="debug-field"><span class="debug-field-name">${escHtml(name)}</span>${fmtDbgVal(val)}</div>`;
        }
        
        // Format timestamp for debug display
        function fmtDbgTime(ts) {
            if(!ts) return '--:--:--';
            const d = new Date(ts);
            return d.toLocaleTimeString('en-GB', {hour12:false}) + '.' + d.getMilliseconds().toString().padStart(3,'0');
        }
        
        // Update debug STATUS section
        function updateDebugStatus(data, ts) {
            debugLastMsg.status = {data, ts};
            
            // Update time
            const timeEl = document.getElementById('dbg-status-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            // FSM Box
            const fsmBox = document.getElementById('dbg-fsm-box');
            if(fsmBox) {
                const fsmName = data.fsm_state_name || 'UNKNOWN';
                fsmBox.textContent = `${fsmName} (${data.fsm_state || 0})`;
                fsmBox.className = 'debug-fsm-box ' + (
                    fsmName.includes('CHARGING') ? 'charging' :
                    fsmName.includes('FAULT') ? 'fault' :
                    fsmName.includes('PRE') ? 'pre' : 'idle'
                );
            }
            document.getElementById('dbg-fsm-time').textContent = fmtDbgTime(ts);
            document.getElementById('dbg-faults-time').textContent = fmtDbgTime(ts);
            
            // FSM Inputs
            const fsmInputs = document.getElementById('dbg-fsm-inputs');
            if(fsmInputs) {
                fsmInputs.innerHTML = [
                    dbgField('user_fault_reset', data.user_fault_reset),
                    dbgField('contactors_main_enable', data.contactors_main_enable),
                    dbgField('contactors_aux_enable', data.contactors_aux_enable),
                    dbgField('factory_reset', data.factory_reset),
                    dbgField('user_button', data.user_button),
                    dbgField('phase_map', `${data.phase_map} (${data.phase_map_name||''})`),
                    dbgField('host_command_inputs', '0x'+((data.host_command_inputs||0).toString(16).padStart(2,'0'))),
                    dbgField('host_command_cont_en', `${data.host_command_cont_en} (${data.host_command_cont_en_name||''})`),
                ].join('');
            }
            
            // FSM Outputs
            const fsmOutputs = document.getElementById('dbg-fsm-outputs');
            if(fsmOutputs) {
                fsmOutputs.innerHTML = [
                    dbgField('contactors_l1_n', data.contactors_l1_n),
                    dbgField('contactors_l2_l3', data.contactors_l2_l3),
                    dbgField('contactors_ds', data.contactors_ds),
                    dbgField('contactors_hold', data.contactors_hold),
                    dbgField('rcm_test', data.rcm_test),
                    dbgField('chp_out', data.chp_out),
                    dbgField('weld_out', data.weld_out),
                ].join('');
            }
            
            // FSM Signals
            const fsmSignals = document.getElementById('dbg-fsm-signals');
            if(fsmSignals) {
                fsmSignals.innerHTML = [
                    dbgField('in_chp', data.in_chp),
                    dbgField('in_day_night', data.in_day_night),
                    dbgField('ds_fuse_sense', data.ds_fuse_sense),
                    dbgField('ds_plug_sense', data.ds_plug_sense),
                    dbgField('ds_key_switch', data.ds_key_switch),
                    dbgField('grid_3_phase_mode', data.grid_3_phase_mode),
                    dbgField('signal_grid_3_phase_mode', data.signal_grid_3_phase_mode),
                ].join('');
            }
            
            // FSM History
            const fsmName = data.fsm_state_name || 'UNKNOWN';
            if(debugFsmHistory.length === 0 || debugFsmHistory[0].state !== fsmName) {
                debugFsmHistory.unshift({ts, state: fsmName});
                if(debugFsmHistory.length > MAX_FSM_HISTORY) debugFsmHistory.pop();
                
                const fsmHist = document.getElementById('dbg-fsm-history');
                if(fsmHist) {
                    fsmHist.innerHTML = debugFsmHistory.map(e => {
                        const cls = e.state.includes('CHARGING') ? 'charging' : e.state.includes('FAULT') ? 'fault' : '';
                        return `<div class="fsm-history-entry ${cls}"><span class="time">${fmtDbgTime(e.ts)}</span>${e.state}</div>`;
                    }).join('');
                }
            }
            
            // Fault Current
            const faultCurrent = document.getElementById('dbg-fault-current');
            if(faultCurrent) {
                faultCurrent.innerHTML = [
                    dbgField('fault_code', data.fault_code || 0),
                    dbgField('fault_code_name', data.fault_code_name || 'NO_FAULT'),
                    dbgField('fault_severity', data.fault_severity || 'NONE'),
                ].join('');
            }
            
            // IMD/RCM
            const faultImd = document.getElementById('dbg-fault-imd');
            if(faultImd) {
                faultImd.innerHTML = [
                    dbgField('imd_state', `${data.imd_state} (${data.imd_state_name||''})`),
                    dbgField('imd_test_state', data.imd_test_state),
                    dbgField('ct_rcm_used', data.ct_rcm_used),
                    dbgField('rcm_value', `${data.rcm_value||0} mA`),
                    dbgField('ready', data.ready),
                ].join('');
            }
            
            // Relay Weld
            const faultWeld = document.getElementById('dbg-fault-weld');
            if(faultWeld) {
                faultWeld.innerHTML = [
                    dbgField('relay_weld_l1_n', data.relay_weld_l1_n),
                    dbgField('relay_weld_l2_l3', data.relay_weld_l2_l3),
                    dbgField('weld_out', data.weld_out),
                ].join('');
            }
            
            // Fault bits raw
            const faultRaw = document.getElementById('dbg-fault-raw');
            if(faultRaw) faultRaw.textContent = '0x' + ((data.faults_raw||0).toString(16).padStart(8,'0'));
            
            // Fault bits grid
            const faultBits = document.getElementById('dbg-fault-bits');
            if(faultBits) {
                const bits = data.faults_raw || 0;
                // From constants.py FAULT_BITS - full names
                const faultNames = [
                    'rcm_error', 'rcm_fault_1', 'rcm_fault_2', 'ct_rcm_fault',
                    'meter_fault', 'meter_undervoltage', 'meter_overvoltage', 'meter_hard_overcurrent',
                    'meter_soft_overcurrent', 'meter_idle_current', 'meter_grid_freq_high', 'meter_grid_freq_low',
                    'phase_sequence_error', 'earth_fault', 'power_cycle', 'fuse_fault',
                    'overtemperature1', 'overtemperature2', 'host_command_timeout', 'power_fail_warning',
                    'power_fail_fault', 'phase_b_loss', 'phase_c_loss', 'switch_error',
                    'low_temp_fault1', 'low_temp_fault2', 'user_button_stuck', 'rt_config',
                    'pen_fault', 'ne_fault', 'pen_error', 'reserved1'
                ];
                faultBits.innerHTML = faultNames.map((name, i) => {
                    const active = (bits >> i) & 1;
                    return `<div class="dbg-fault-item ${active?'active':''}"><span class="indicator"></span>${name}</div>`;
                }).join('');
            }
            
            // CRC Status
            const crcStatus = document.getElementById('dbg-crc-status');
            if(crcStatus) {
                crcStatus.innerHTML = [
                    dbgField('crc_ok_count', crcOk),
                    dbgField('crc_error_count', crcErrors),
                    dbgField('crc_error_rate', ((crcErrors/(crcOk+crcErrors||1))*100).toFixed(3) + '%'),
                    dbgField('last_crc', lastCrc),
                ].join('');
            }
            
            // All STATUS fields
            const statusFields = document.getElementById('dbg-status-fields');
            if(statusFields) {
                statusFields.innerHTML = [
                    dbgField('tick', data.tick),
                    dbgField('tick_seconds', data.tick_seconds),
                    dbgField('fsm_state', `${data.fsm_state} (${data.fsm_state_name||''})`),
                    dbgField('hard_current_limit', `${data.hard_current_limit||0}A`),
                    dbgField('soft_current_limit', `${data.soft_current_limit||0}A`),
                    dbgField('aux_current_limit', `${data.aux_current_limit||0}A`),
                    dbgField('supercap_voltage', `${(data.supercap_voltage||0).toFixed(2)}V`),
                    dbgField('socket_lock_state', `${data.socket_lock_state} (${data.socket_lock_state_name||''})`),
                    dbgField('socket_lock_command', `${data.socket_lock_command} (${data.socket_lock_command_name||''})`),
                    dbgField('socket_lock_sense_enable', data.socket_lock_sense_enable),
                    dbgField('proximity', `${data.proximity} (${data.proximity_name||''})`),
                    dbgField('current_limit_switch', data.current_limit_switch),
                    dbgField('user_button_depression_time', data.user_button_depression_time),
                    dbgField('raw_hex', data.raw_hex ? data.raw_hex.substring(0,40)+'...' : '---'),
                ].join('');
            }
        }
        
        // Update debug COMMAND section
        function updateDebugCommand(data, ts) {
            debugLastMsg.command = {data, ts};
            
            const timeEl = document.getElementById('dbg-command-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            const fields = document.getElementById('dbg-command-fields');
            if(fields) {
                fields.innerHTML = [
                    dbgField('cont_en', `${data.cont_en} (${data.cont_en_name||''})`),
                    dbgField('socket', `${data.socket} (${data.socket_name||''})`),
                    dbgField('max_current_A', `${data.max_current_A||0}A`),
                    dbgField('phase_map', `${data.phase_map} (${data.phase_map_name||''})`),
                    dbgField('inputs', '0x'+((data.inputs||0).toString(16).padStart(2,'0'))),
                    dbgField('weld_forcetrip', data.weld_forcetrip),
                    dbgField('chp_out', data.chp_out),
                    dbgField('start_bootloader', data.start_bootloader),
                    dbgField('raw_hex', data.raw_hex || '---'),
                ].join('');
            }
        }
        
        // Update debug METER section
        function updateDebugMeter(data, ts) {
            debugLastMsg.meter = {data, ts};
            
            const timeEl = document.getElementById('dbg-meter-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            // Voltage
            const voltage = document.getElementById('dbg-meter-voltage');
            if(voltage) {
                voltage.innerHTML = [
                    dbgField('L1', `${(data.voltage_l1||0).toFixed(1)}V`),
                    dbgField('L2', `${(data.voltage_l2||0).toFixed(1)}V`),
                    dbgField('L3', `${(data.voltage_l3||0).toFixed(1)}V`),
                ].join('');
            }
            
            // Current
            const current = document.getElementById('dbg-meter-current');
            if(current) {
                current.innerHTML = [
                    dbgField('L1', `${(data.current_l1||0).toFixed(3)}A`),
                    dbgField('L2', `${(data.current_l2||0).toFixed(3)}A`),
                    dbgField('L3', `${(data.current_l3||0).toFixed(3)}A`),
                    dbgField('N', `${(data.current_n||0).toFixed(3)}A`),
                ].join('');
            }
            
            // Active Power
            const active = document.getElementById('dbg-meter-active');
            if(active) {
                active.innerHTML = [
                    dbgField('Total', `${(data.active_power_total||0).toFixed(1)}W`),
                    dbgField('L1', `${(data.active_power_l1||0).toFixed(1)}W`),
                    dbgField('L2', `${(data.active_power_l2||0).toFixed(1)}W`),
                    dbgField('L3', `${(data.active_power_l3||0).toFixed(1)}W`),
                ].join('');
            }
            
            // Reactive Power
            const reactive = document.getElementById('dbg-meter-reactive');
            if(reactive) {
                reactive.innerHTML = [
                    dbgField('Total', `${(data.reactive_power_total||0).toFixed(1)}VAR`),
                    dbgField('L1', `${(data.reactive_power_l1||0).toFixed(1)}VAR`),
                    dbgField('L2', `${(data.reactive_power_l2||0).toFixed(1)}VAR`),
                    dbgField('L3', `${(data.reactive_power_l3||0).toFixed(1)}VAR`),
                ].join('');
            }
            
            // Apparent Power
            const apparent = document.getElementById('dbg-meter-apparent');
            if(apparent) {
                apparent.innerHTML = [
                    dbgField('Total', `${(data.apparent_power_total||0).toFixed(1)}VA`),
                    dbgField('L1', `${(data.apparent_power_l1||0).toFixed(1)}VA`),
                    dbgField('L2', `${(data.apparent_power_l2||0).toFixed(1)}VA`),
                    dbgField('L3', `${(data.apparent_power_l3||0).toFixed(1)}VA`),
                ].join('');
            }
            
            // Power Factor
            const pf = document.getElementById('dbg-meter-pf');
            if(pf) {
                pf.innerHTML = [
                    dbgField('Total', (data.power_factor_total||0).toFixed(3)),
                    dbgField('L1', (data.power_factor_l1||0).toFixed(3)),
                    dbgField('L2', (data.power_factor_l2||0).toFixed(3)),
                    dbgField('L3', (data.power_factor_l3||0).toFixed(3)),
                ].join('');
            }
            
            // Energy
            const energy = document.getElementById('dbg-meter-energy');
            if(energy) {
                energy.innerHTML = [
                    dbgField('Active Fwd', `${(data.energy_active_forward||0).toFixed(3)}kWh`),
                    dbgField('Active Rev', `${(data.energy_active_reverse||0).toFixed(3)}kWh`),
                    dbgField('React Fwd', `${(data.energy_reactive_forward||0).toFixed(3)}kVARh`),
                    dbgField('React Rev', `${(data.energy_reactive_reverse||0).toFixed(3)}kVARh`),
                ].join('');
            }
            
            // Other
            const other = document.getElementById('dbg-meter-other');
            if(other) {
                other.innerHTML = [
                    dbgField('Frequency', `${(data.frequency||0).toFixed(2)}Hz`),
                    dbgField('Temperature', `${(data.temperature||0).toFixed(1)}°C`),
                    dbgField('Protocol', data.protocol_version),
                ].join('');
            }
        }
        
        // Update debug TEMPERATURE section
        function updateDebugTemperature(data, ts) {
            debugLastMsg.temperature = {data, ts};
            
            const timeEl = document.getElementById('dbg-temp-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            const fields = document.getElementById('dbg-temp-fields');
            if(fields) {
                let html = [
                    dbgField('temp1_celsius', `${data.temp1_celsius||0}°C`),
                    dbgField('temp2_celsius', `${data.temp2_celsius||0}°C`),
                    dbgField('temp1_raw', '0x'+((data.temp1_raw||0).toString(16).padStart(4,'0'))),
                    dbgField('temp2_raw', '0x'+((data.temp2_raw||0).toString(16).padStart(4,'0'))),
                    dbgField('temp_extended_count', data.temp_extended_count||0),
                ];
                if(data.temp_extended_celsius && data.temp_extended_celsius.length > 0) {
                    data.temp_extended_celsius.forEach((t, i) => {
                        html.push(dbgField(`temp_ext_${i}`, `${t}°C`));
                    });
                }
                html.push(dbgField('raw_hex', data.raw_hex || '---'));
                fields.innerHTML = html.join('');
            }
        }
        
        // Update debug VERSION section
        function updateDebugVersion(data, ts) {
            debugLastMsg.version = {data, ts};
            
            const timeEl = document.getElementById('dbg-version-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            const fields = document.getElementById('dbg-version-fields');
            if(fields) {
                fields.innerHTML = [
                    dbgField('target_name', data.target_name || '---'),
                    dbgField('serial_number', data.serial_number || '---'),
                    dbgField('ct_serial_number', data.ct_serial_number || '---'),
                    dbgField('git_version_hex', data.git_version_hex || '---'),
                    dbgField('git_version', data.git_version),
                    dbgField('board_revision', data.board_revision || '---'),
                    dbgField('build_number', data.build_number),
                    dbgField('build_info', data.build_info || '---'),
                    dbgField('swap_relays', data.swap_relays),
                    dbgField('data_ok', data.data_ok),
                    dbgField('board_valid', data.board_valid),
                    dbgField('board_testing', data.board_testing),
                    dbgField('board_3p_build', data.board_3p_build),
                    dbgField('board_3p_config', data.board_3p_config),
                    dbgField('board_socketed', data.board_socketed),
                    dbgField('board_onboard_meter', data.board_onboard_meter),
                    dbgField('board_ul', data.board_ul),
                    dbgField('board_lock_driver', data.board_lock_driver),
                    dbgField('raw_hex', data.raw_hex ? data.raw_hex.substring(0,40)+'...' : '---'),
                ].join('');
            }
        }
        
        // Update debug generic section (for less common message types)
        function updateDebugGeneric(sectionId, data, ts) {
            const timeEl = document.getElementById(sectionId + '-time');
            if(timeEl) timeEl.textContent = fmtDbgTime(ts);
            
            const fields = document.getElementById(sectionId + '-fields');
            if(fields && data) {
                const html = Object.entries(data).map(([k, v]) => {
                    if(k === 'raw_hex' && v && v.length > 40) v = v.substring(0,40) + '...';
                    return dbgField(k, v);
                }).join('');
                fields.innerHTML = html || '<span style="color:var(--text-dim)">No data</span>';
            }
        }
        
        // Refresh all debug panels from stored data (called when switching to diag view)
        function refreshDiagPanels() {
            if (debugLastMsg.status) updateDebugStatus(debugLastMsg.status.data, debugLastMsg.status.ts);
            if (debugLastMsg.meter) updateDebugMeter(debugLastMsg.meter.data, debugLastMsg.meter.ts);
            if (debugLastMsg.temperature) updateDebugTemperature(debugLastMsg.temperature.data, debugLastMsg.temperature.ts);
            if (debugLastMsg.version) updateDebugVersion(debugLastMsg.version.data, debugLastMsg.version.ts);
            if (debugLastMsg.command) updateDebugCommand(debugLastMsg.command.data, debugLastMsg.command.ts);
            if (debugLastMsg.meterInfo) updateDebugGeneric('dbg-meterinfo', debugLastMsg.meterInfo.data, debugLastMsg.meterInfo.ts);
            if (debugLastMsg.meterCoefs) updateDebugGeneric('dbg-metercoefs', debugLastMsg.meterCoefs.data, debugLastMsg.meterCoefs.ts);
            if (debugLastMsg.debug) updateDebugGeneric('dbg-debug', debugLastMsg.debug.data, debugLastMsg.debug.ts);
            if (debugLastMsg.rtConfig) updateDebugGeneric('dbg-rtconfig', debugLastMsg.rtConfig.data, debugLastMsg.rtConfig.ts);
            if (debugLastMsg.nvmInfo) updateDebugGeneric('dbg-nvminfo', debugLastMsg.nvmInfo.data, debugLastMsg.nvmInfo.ts);
            if (debugLastMsg.penInfo) updateDebugGeneric('dbg-peninfo', debugLastMsg.penInfo.data, debugLastMsg.penInfo.ts);
            if (debugLastMsg.ticData) updateDebugGeneric('dbg-ticdata', debugLastMsg.ticData.data, debugLastMsg.ticData.ts);
            if (debugLastMsg.calCmd) {
                updateDebugGeneric('dbg-cal-cmd', debugLastMsg.calCmd.data, debugLastMsg.calCmd.ts);
                document.getElementById('dbg-calibration-time').textContent = fmtDbgTime(debugLastMsg.calCmd.ts);
            }
            if (debugLastMsg.calStatus) {
                updateDebugGeneric('dbg-cal-status', debugLastMsg.calStatus.data, debugLastMsg.calStatus.ts);
                document.getElementById('dbg-calibration-time').textContent = fmtDbgTime(debugLastMsg.calStatus.ts);
            }
            if (debugLastMsg.calAvg) updateDebugGeneric('dbg-cal-avg', debugLastMsg.calAvg.data, debugLastMsg.calAvg.ts);
            if (debugLastMsg.calCoefs) updateDebugGeneric('dbg-cal-coefs', debugLastMsg.calCoefs.data, debugLastMsg.calCoefs.ts);
            if (debugLastMsg.calNew) updateDebugGeneric('dbg-cal-new', debugLastMsg.calNew.data, debugLastMsg.calNew.ts);
            if (debugLastMsg.gridcodesParams) {
                updateDebugGeneric('dbg-gridcodes-params', debugLastMsg.gridcodesParams.data, debugLastMsg.gridcodesParams.ts);
                document.getElementById('dbg-gridcodes-time').textContent = fmtDbgTime(debugLastMsg.gridcodesParams.ts);
            }
            if (debugLastMsg.gridcodesDisc) updateDebugGeneric('dbg-gridcodes-disc', debugLastMsg.gridcodesDisc.data, debugLastMsg.gridcodesDisc.ts);
            if (debugLastMsg.watchdog) updateDebugGeneric('dbg-watchdog', debugLastMsg.watchdog.data, debugLastMsg.watchdog.ts);
            if (debugLastMsg.service) updateDebugGeneric('dbg-service', debugLastMsg.service.data, debugLastMsg.service.ts);
        }
        
        // Add entry to raw debug log
        function addDebugRawEntry(msgType, direction, rawHex, crcOk, ts) {
            debugRawLog.unshift({
                ts: ts || new Date(),
                type: msgType,
                dir: direction,
                hex: rawHex || '',
                crc: crcOk
            });
            
            if(debugRawLog.length > MAX_DEBUG_RAW_ENTRIES) debugRawLog.pop();
            
            if(direction === 'TX') debugRawTxCount++;
            else debugRawRxCount++;
            if(!crcOk) debugRawCrcErrors++;
            
            // Defer DOM update when not on raw log view — mark dirty for flush on switch
            if (_currentView === 'debug-raw') {
                updateDebugRawLog();
            } else {
                _debugRawDirty = true;
            }
        }
        
        // Update raw log display
        function updateDebugRawLog() {
            const log = document.getElementById('dbg-raw-log');
            if(!log) return;
            
            // Get filter states
            const showTx = document.getElementById('dbg-filter-tx')?.checked ?? true;
            const showRx = document.getElementById('dbg-filter-rx')?.checked ?? true;
            const showStatus = document.getElementById('dbg-filter-status')?.checked ?? true;
            const showCommand = document.getElementById('dbg-filter-command')?.checked ?? true;
            const showMeter = document.getElementById('dbg-filter-meter')?.checked ?? true;
            const showTemp = document.getElementById('dbg-filter-temp')?.checked ?? true;
            const showOther = document.getElementById('dbg-filter-other')?.checked ?? true;
            
            const filtered = debugRawLog.filter(e => {
                if(e.dir === 'TX' && !showTx) return false;
                if(e.dir === 'RX' && !showRx) return false;
                if(e.type === 'STATUS' && !showStatus) return false;
                if(e.type === 'COMMAND' && !showCommand) return false;
                if(e.type === 'METER_LIVE_DATA' && !showMeter) return false;
                if(e.type === 'TEMPERATURE' && !showTemp) return false;
                if(!['STATUS','COMMAND','METER_LIVE_DATA','TEMPERATURE'].includes(e.type) && !showOther) return false;
                return true;
            });
            
            if(filtered.length === 0) {
                log.innerHTML = '<div style="color:#666;text-align:center;padding:40px;">No messages matching filters</div>';
            } else {
                log.innerHTML = filtered.map(e => {
                    const dirCls = e.dir === 'TX' ? 'tx' : 'rx';
                    const crcCls = e.crc ? 'ok' : 'err';
                    const crcTxt = e.crc ? '✓' : '✗';
                    const typeShort = e.type.replace('METER_LIVE_DATA','METER').replace('TEMPERATURE','TEMP').substring(0,6);
                    return `<div class="debug-raw-entry">
                        <span class="debug-raw-time">${fmtDbgTime(e.ts)}</span>
                        <span class="debug-raw-dir ${dirCls}">${e.dir}${e.dir==='TX'?'→':'←'}</span>
                        <span class="debug-raw-type">${typeShort}</span>
                        <span class="debug-raw-hex">${escHtml(e.hex)}</span>
                        <span class="debug-raw-crc ${crcCls}">${crcTxt}</span>
                    </div>`;
                }).join('');
            }
            
            // Update stats
            const total = document.getElementById('dbg-raw-total');
            const tx = document.getElementById('dbg-raw-tx');
            const rx = document.getElementById('dbg-raw-rx');
            const crcErr = document.getElementById('dbg-raw-crc-err');
            if(total) total.textContent = debugRawLog.length;
            if(tx) tx.textContent = debugRawTxCount;
            if(rx) rx.textContent = debugRawRxCount;
            if(crcErr) crcErr.textContent = debugRawCrcErrors;
        }
        
        // Copy raw log to clipboard
        function copyDebugRawLog() {
            const text = debugRawLog.map(e => 
                `${fmtDbgTime(e.ts)} ${e.dir}${e.dir==='TX'?'→':'←'} ${e.type} ${e.hex} CRC:${e.crc?'OK':'ERR'}`
            ).join('\n');
            navigator.clipboard.writeText(text).then(() => alert('Copied to clipboard!'));
        }
        
        // Export as JSON
        function exportDebugJSON() {
            const data = {
                exported: new Date().toISOString(),
                lastMessages: debugLastMsg,
                rawLog: debugRawLog,
                fsmHistory: debugFsmHistory
            };
            const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `powerbox_debug_${new Date().toISOString().replace(/[:.]/g,'-')}.json`;
            a.click();
            URL.revokeObjectURL(url);
        }
        
        // Export as CSV
        function exportDebugCSV() {
            const header = 'Timestamp,Direction,Type,RawHex,CRC\n';
            const rows = debugRawLog.map(e => 
                `"${fmtDbgTime(e.ts)}",${e.dir},${e.type},"${e.hex}",${e.crc?'OK':'ERR'}`
            ).join('\n');
            const blob = new Blob([header + rows], {type: 'text/csv'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `powerbox_debug_${new Date().toISOString().replace(/[:.]/g,'-')}.csv`;
            a.click();
            URL.revokeObjectURL(url);
        }
        
        // Clear raw log
        function clearDebugRawLog() {
            debugRawLog.length = 0;
            debugRawTxCount = 0;
            debugRawRxCount = 0;
            debugRawCrcErrors = 0;
            _debugRawDirty = false;
            updateDebugRawLog();
        }
        
        // =====================================================================
        // v10.1 ENHANCEMENTS
        // =====================================================================
        
        // --- Fullscreen Mode (#22) ---
        function toggleFullscreenMode() {
            document.body.classList.toggle('fullscreen-mode');
            if (document.body.classList.contains('fullscreen-mode')) {
                showToast('info', 'Fullscreen', 'Press F11 or click hint to exit', 3000);
            }
        }
        document.addEventListener('keydown', (e) => {
            if (e.key === 'F11') {
                e.preventDefault();
                toggleFullscreenMode();
            }
        });
        
        // --- Data Export (#23) ---
        function exportSessionData() {
            const ts = new Date().toISOString().replace(/[:.]/g,'-');
            // Build CSV from chart buffers
            const rows = ['Timestamp,V_L1,V_L2,V_L3,I_L1,I_L2,I_L3,P_Total,SC_V,T1,T2,FSM'];
            const len = buf.v.x.length;
            for (let i = 0; i < len; i++) {
                const t = buf.v.x[i] ? new Date(buf.v.x[i]).toISOString() : '';
                rows.push([
                    t,
                    buf.v.l1[i]||'', buf.v.l2[i]||'', buf.v.l3[i]||'',
                    buf.i.l1[i]||'', buf.i.l2[i]||'', buf.i.l3[i]||'',
                    buf.p.total[i]||'',
                    buf.sc.v[i]||'',
                    buf.t.t1[i]||'', buf.t.t2[i]||'',
                    buf.fsm[i] ? buf.fsm[i].name : ''
                ].join(','));
            }
            const blob = new Blob([rows.join('\n')], {type:'text/csv'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url; a.download = `powerbox_session_${ts}.csv`; a.click();
            URL.revokeObjectURL(url);
            showToast('success', 'Exported', `${len} data points saved`, 3000);
        }
        
        // --- Clear Cache & Reload (#26) ---
        function clearCacheReload() {
            if (!confirm('Clear all cached settings and reload the page?')) return;
            try {
                const keys = ['pb-theme','chartOptions','pb-last-view','pb-field-vis','pb-update-rate',
                    'pb-mt-markers','pipPosition','pipFlipH','pipFlipV','pipCameraId'];
                keys.forEach(k => localStorage.removeItem(k));
            } catch(e) {}
            window.location.reload(true);
        }
        
        // --- Fault Badge (#25) ---
        function updateFaultBadge() {
            const badge = document.getElementById('fault-badge');
            if (!badge) return;
            const count = faultCount;
            badge.textContent = count > 0 ? (count > 99 ? '99+' : count) : '';
            badge.setAttribute('data-count', count);
        }
        
        // --- Enhanced Toast with Progress Bar (#10) ---
        const _origShowToast = typeof showToast === 'function' ? showToast : null;
        
        // =====================================================================
        // PiP Camera Widget
        // =====================================================================
        
        let cameraStream = null;
        let cameraDevices = [];
        let currentCameraId = null;
        let isRecording = false;
        let mediaRecorder = null;
        let recordedChunks = [];
        let isDragging = false;
        let dragOffsetX = 0;
        let dragOffsetY = 0;
        
        // Toggle camera PiP visibility
        function toggleCamera() {
            const pipEl = document.getElementById('pip-camera');
            const btn = document.getElementById('camera-btn');
            if (!pipEl) return;
            
            if (pipEl.classList.contains('visible')) {
                pipEl.classList.remove('visible');
                btn.classList.remove('active');
                stopCamera();
            } else {
                pipEl.classList.add('visible');
                btn.classList.add('active');
                loadCameraPosition();
                enumerateCameras();
            }
        }
        
        // Enumerate available cameras
        async function enumerateCameras() {
            const pipCamSelect = document.getElementById('pip-cam-select');
            try {
                const tempStream = await navigator.mediaDevices.getUserMedia({ video: true });
                tempStream.getTracks().forEach(t => t.stop());
                
                const devices = await navigator.mediaDevices.enumerateDevices();
                cameraDevices = devices.filter(d => d.kind === 'videoinput');
                
                pipCamSelect.innerHTML = cameraDevices.map((d, i) => 
                    `<option value="${d.deviceId}">${d.label || 'Camera ' + (i+1)}</option>`
                ).join('');
                
                if (cameraDevices.length > 0) {
                    const savedCamId = localStorage.getItem('pipCameraId');
                    if (savedCamId && cameraDevices.find(d => d.deviceId === savedCamId)) {
                        pipCamSelect.value = savedCamId;
                        startCamera(savedCamId);
                    } else {
                        startCamera(cameraDevices[0].deviceId);
                    }
                } else {
                    showCameraError('No cameras found');
                }
            } catch (err) {
                console.error('Camera error:', err);
                showCameraError(err.name === 'NotAllowedError' ? 'Camera access denied' : err.message);
            }
        }
        
        // Start camera stream
        async function startCamera(deviceId) {
            const pipVideo = document.getElementById('pip-video');
            const pipPlaceholder = document.getElementById('pip-placeholder');
            const pipStatus = document.getElementById('pip-status');
            try {
                if (cameraStream) {
                    cameraStream.getTracks().forEach(t => t.stop());
                }
                
                cameraStream = await navigator.mediaDevices.getUserMedia({
                    video: { deviceId: deviceId ? { exact: deviceId } : undefined, width: { ideal: 640 }, height: { ideal: 480 } }
                });
                
                pipVideo.srcObject = cameraStream;
                currentCameraId = deviceId;
                localStorage.setItem('pipCameraId', deviceId);
                
                pipVideo.style.display = 'block';
                pipPlaceholder.style.display = 'none';
                pipStatus.innerHTML = '<span style="color:var(--success)">● LIVE</span>';
            } catch (err) {
                console.error('Camera start error:', err);
                showCameraError(err.message);
            }
        }
        
        // Stop camera
        function stopCamera() {
            const pipVideo = document.getElementById('pip-video');
            const pipPlaceholder = document.getElementById('pip-placeholder');
            if (cameraStream) {
                cameraStream.getTracks().forEach(t => t.stop());
                cameraStream = null;
            }
            if (pipVideo) {
                pipVideo.srcObject = null;
                pipVideo.style.display = 'none';
            }
            if (pipPlaceholder) pipPlaceholder.style.display = 'flex';
            if (isRecording) stopRecording();
        }
        
        // Show camera error
        function showCameraError(msg) {
            const pipVideo = document.getElementById('pip-video');
            const pipPlaceholder = document.getElementById('pip-placeholder');
            const pipStatus = document.getElementById('pip-status');
            if (pipVideo) pipVideo.style.display = 'none';
            if (pipPlaceholder) pipPlaceholder.style.display = 'flex';
            const txt = document.getElementById('pip-placeholder-text');
            if (txt) txt.textContent = msg;
            if (pipStatus) pipStatus.innerHTML = '<span style="color:var(--danger)">● ERROR</span>';
        }
        
        // Flip horizontal
        function flipCameraH() {
            const pipVideo = document.getElementById('pip-video');
            if (pipVideo) {
                pipVideo.classList.toggle('flip-h');
                localStorage.setItem('pipFlipH', pipVideo.classList.contains('flip-h'));
            }
        }
        
        // Flip vertical
        function flipCameraV() {
            const pipVideo = document.getElementById('pip-video');
            if (pipVideo) {
                pipVideo.classList.toggle('flip-v');
                localStorage.setItem('pipFlipV', pipVideo.classList.contains('flip-v'));
            }
        }
        
        // Take snapshot
        function takeSnapshot() {
            const pipVideo = document.getElementById('pip-video');
            if (!cameraStream || !pipVideo) return;
            
            const canvas = document.createElement('canvas');
            canvas.width = pipVideo.videoWidth;
            canvas.height = pipVideo.videoHeight;
            const ctx = canvas.getContext('2d');
            
            if (pipVideo.classList.contains('flip-h')) { ctx.translate(canvas.width, 0); ctx.scale(-1, 1); }
            if (pipVideo.classList.contains('flip-v')) { ctx.translate(0, canvas.height); ctx.scale(1, -1); }
            
            ctx.drawImage(pipVideo, 0, 0);
            
            const link = document.createElement('a');
            link.download = `powerbox_snapshot_${new Date().toISOString().slice(0,19).replace(/:/g,'-')}.png`;
            link.href = canvas.toDataURL('image/png');
            link.click();
        }
        
        // Toggle recording
        function toggleRecording() {
            if (isRecording) stopRecording();
            else startRecording();
        }
        
        // Start recording
        function startRecording() {
            const pipStatus = document.getElementById('pip-status');
            if (!cameraStream) return;
            
            recordedChunks = [];
            try {
                mediaRecorder = new MediaRecorder(cameraStream, { mimeType: 'video/webm;codecs=vp9' });
            } catch (e) {
                try { mediaRecorder = new MediaRecorder(cameraStream, { mimeType: 'video/webm' }); }
                catch (e2) { console.error('MediaRecorder not supported'); return; }
            }
            
            mediaRecorder.ondataavailable = (e) => { if (e.data.size > 0) recordedChunks.push(e.data); };
            mediaRecorder.onstop = () => {
                const blob = new Blob(recordedChunks, { type: 'video/webm' });
                const link = document.createElement('a');
                link.download = `powerbox_recording_${new Date().toISOString().slice(0,19).replace(/:/g,'-')}.webm`;
                link.href = URL.createObjectURL(blob);
                link.click();
            };
            
            mediaRecorder.start();
            isRecording = true;
            document.getElementById('pip-rec-btn').classList.add('active');
            if (pipStatus) pipStatus.innerHTML = '<span class="pip-rec-dot"></span> REC';
        }
        
        // Stop recording
        function stopRecording() {
            const pipStatus = document.getElementById('pip-status');
            if (mediaRecorder && isRecording) {
                mediaRecorder.stop();
                isRecording = false;
                document.getElementById('pip-rec-btn').classList.remove('active');
                if (pipStatus) pipStatus.innerHTML = '<span style="color:var(--success)">● LIVE</span>';
            }
        }
        
        // Minimize/Restore PiP
        function minimizePip() {
            const pipEl = document.getElementById('pip-camera');
            if (pipEl) pipEl.classList.toggle('minimized');
        }
        
        // Close PiP
        function closePip() {
            const pipEl = document.getElementById('pip-camera');
            if (pipEl) pipEl.classList.remove('visible');
            document.getElementById('camera-btn').classList.remove('active');
            stopCamera();
        }
        
        // Fullscreen toggle
        function toggleFullscreen() {
            const pipVideo = document.getElementById('pip-video');
            if (document.fullscreenElement) document.exitFullscreen();
            else if (pipVideo) pipVideo.requestFullscreen().catch(() => {});
        }
        
        // Save/Load position
        function saveCameraPosition() {
            const pipEl = document.getElementById('pip-camera');
            if (pipEl) {
                localStorage.setItem('pipPosition', JSON.stringify({
                    left: pipEl.style.left, top: pipEl.style.top,
                    width: pipEl.style.width, height: pipEl.style.height
                }));
            }
        }
        
        function loadCameraPosition() {
            const pipEl = document.getElementById('pip-camera');
            const pipVideo = document.getElementById('pip-video');
            const saved = localStorage.getItem('pipPosition');
            if (saved && pipEl) {
                const pos = JSON.parse(saved);
                if (pos.left) pipEl.style.left = pos.left;
                if (pos.top) pipEl.style.top = pos.top;
                if (pos.width) pipEl.style.width = pos.width;
                if (pos.height) pipEl.style.height = pos.height;
                if (pos.left || pos.top) { pipEl.style.right = 'auto'; pipEl.style.bottom = 'auto'; }
            }
            if (pipVideo) {
                if (localStorage.getItem('pipFlipH') === 'true') pipVideo.classList.add('flip-h');
                if (localStorage.getItem('pipFlipV') === 'true') pipVideo.classList.add('flip-v');
            }
        }
        
        // Setup drag and resize after DOM ready
        function setupPipDrag() {
            const pipEl = document.getElementById('pip-camera');
            const pipHeader = document.getElementById('pip-header');
            const pipCamSelect = document.getElementById('pip-cam-select');
            
            if (pipHeader) {
                pipHeader.addEventListener('mousedown', (e) => {
                    if (pipEl.classList.contains('minimized')) return;
                    isDragging = true;
                    dragOffsetX = e.clientX - pipEl.offsetLeft;
                    dragOffsetY = e.clientY - pipEl.offsetTop;
                    pipEl.style.transition = 'none';
                });
            }
            
            document.addEventListener('mousemove', (e) => {
                if (!isDragging || !pipEl) return;
                const x = Math.max(0, Math.min(window.innerWidth - pipEl.offsetWidth, e.clientX - dragOffsetX));
                const y = Math.max(0, Math.min(window.innerHeight - pipEl.offsetHeight, e.clientY - dragOffsetY));
                pipEl.style.left = x + 'px';
                pipEl.style.top = y + 'px';
                pipEl.style.right = 'auto';
                pipEl.style.bottom = 'auto';
            });
            
            document.addEventListener('mouseup', () => {
                if (isDragging) { isDragging = false; if (pipEl) pipEl.style.transition = ''; saveCameraPosition(); }
            });
            
            if (pipCamSelect) {
                pipCamSelect.addEventListener('change', (e) => startCamera(e.target.value));
            }
            
            if (pipEl) {
                new ResizeObserver(() => {
                    if (pipEl.classList.contains('visible') && !pipEl.classList.contains('minimized')) saveCameraPosition();
                }).observe(pipEl);
            }
        }
        
        // Init PiP when DOM ready
        document.addEventListener('DOMContentLoaded', setupPipDrag);
        
        // =====================================================================
        // I/O Controller (Arduino Firmata via WebSerial)
        // =====================================================================
        
        let ioPort = null;
        let ioReader = null;
        let ioWriter = null;
        let ioConnected = false;
        const ioRelayPins = [7, 6, 5, 4];  // D7, D6, D5, D4 for relays K1-K4
        const ioInputPins = [8, 9, 10, 11]; // D8-D11 for inputs
        const ioAnalogPins = [0, 1, 2, 3];  // A0-A3
        let ioRelayState = [false, false, false, false];
        let ioInputState = [false, false, false, false];
        let ioAnalogValues = [0, 0, 0, 0];
        let ioInvertRelays = true;  // Active LOW relay modules (default)
        
        // Pulse generator state
        let pulseInterval = null;
        let pulseTimeout = null;
        let pulseRunning = false;
        let pulsePaused = false;
        let pulseCount = 0;
        let pulseTargetCount = 0;
        let pulseStartTime = 0;
        let pulseCurrentState = false;
        
        // Sequence state
        let seqRunning = false;
        let seqLoop = false;
        let seqIndex = 0;
        let seqTimeout = null;
        
        // Check WebSerial support
        const webSerialSupported = 'serial' in navigator;
        
        // Initialize I/O Controller UI based on browser support
        function initIOController() {
            const notSupported = document.getElementById('io-not-supported');
            const mainUI = document.getElementById('io-controller-main');
            const connectBtn = document.getElementById('io-connect-btn');
            
            if (!webSerialSupported) {
                if (notSupported) notSupported.style.display = 'block';
                if (mainUI) mainUI.style.display = 'none';
                if (connectBtn) connectBtn.disabled = true;
                
            } else {
                if (notSupported) notSupported.style.display = 'none';
                if (mainUI) mainUI.style.display = 'grid';
                
            }
        }
        
        // Call on page load
        document.addEventListener('DOMContentLoaded', initIOController);
        
        // Refresh available ports (not really possible with WebSerial)
        async function ioRefreshPorts() {
            if (!webSerialSupported) {
                alert('WebSerial not supported. Use Chrome or Edge.');
                return;
            }
            alert('Click "Connect Arduino" to select a port.\nWebSerial shows available ports in the browser dialog.');
        }
        
        // Connect to Arduino
        async function ioConnect() {
            if (!webSerialSupported) {
                alert('WebSerial not supported in this browser.\n\nPlease use:\n• Google Chrome 89+\n• Microsoft Edge 89+\n• Opera 76+');
                return;
            }
            
            const btn = document.getElementById('io-connect-btn');
            const status = document.getElementById('io-status');
            const portInfo = document.getElementById('io-port-info');
            
            if (ioConnected) {
                // Disconnect
                try {
                    if (ioReader) { 
                        await ioReader.cancel(); 
                        ioReader.releaseLock();
                        ioReader = null; 
                    }
                    if (ioWriter) { 
                        ioWriter.releaseLock(); 
                        ioWriter = null; 
                    }
                    if (ioPort) { 
                        await ioPort.close(); 
                        ioPort = null; 
                    }
                } catch(e) { 
                    
                }
                
                ioConnected = false;
                btn.textContent = '🔌 Connect Arduino';
                btn.classList.remove('disconnect');
                btn.classList.add('connect');
                status.textContent = '● Disconnected';
                status.classList.remove('online');
                status.classList.add('offline');
                if (portInfo) portInfo.textContent = '';
                return;
            }
            
            try {
                // Request port from user - this shows browser's port picker dialog
                ioPort = await navigator.serial.requestPort();
                
                // Get port info if available
                const info = ioPort.getInfo();
                const vendorId = info.usbVendorId ? info.usbVendorId.toString(16).toUpperCase() : '?';
                const productId = info.usbProductId ? info.usbProductId.toString(16).toUpperCase() : '?';
                
                // Open connection at Firmata default baud rate
                await ioPort.open({ baudRate: 57600 });
                
                ioWriter = ioPort.writable.getWriter();
                ioReader = ioPort.readable.getReader();
                
                ioConnected = true;
                btn.textContent = '⏏ Disconnect';
                btn.classList.remove('connect');
                btn.classList.add('disconnect');
                status.textContent = '● Connected';
                status.classList.remove('offline');
                status.classList.add('online');
                if (portInfo) portInfo.textContent = `(VID:${vendorId} PID:${productId})`;
                
                // Small delay for Arduino to reset after connection
                await new Promise(r => setTimeout(r, 2000));
                
                // Initialize Firmata
                await ioInitFirmata();
                
                // Start reading responses
                ioReadLoop();
                
            } catch(e) {
                console.error('Connection error:', e);
                if (e.name === 'NotFoundError') {
                    // User cancelled the port selection
                    
                } else {
                    alert('Failed to connect: ' + e.message + '\n\nMake sure:\n• Arduino is plugged in\n• StandardFirmata is uploaded\n• No other app is using the port');
                }
            }
        }
        
        // Initialize Firmata protocol
        async function ioInitFirmata() {
            if (!ioWriter) return;
            
            // Set relay pins as OUTPUT
            for (const pin of ioRelayPins) {
                await ioSendFirmata([0xF4, pin, 1]); // SET_PIN_MODE pin OUTPUT
            }
            
            // Set input pins as INPUT with pullup
            for (const pin of ioInputPins) {
                await ioSendFirmata([0xF4, pin, 0x0B]); // SET_PIN_MODE pin INPUT_PULLUP
            }
            
            // Enable analog reporting
            for (let i = 0; i < 4; i++) {
                await ioSendFirmata([0xC0 | i, 1]); // REPORT_ANALOG pin enable
            }
            
            // Enable digital port reporting
            await ioSendFirmata([0xD1, 1]); // REPORT_DIGITAL port1 enable (pins 8-15)
        }
        
        // Send Firmata command
        async function ioSendFirmata(data) {
            if (!ioWriter) return;
            try {
                await ioWriter.write(new Uint8Array(data));
            } catch(e) {
                console.error('Firmata write error:', e);
            }
        }
        
        // Read loop for Firmata responses
        async function ioReadLoop() {
            if (!ioReader) return;
            
            try {
                while (ioConnected) {
                    const { value, done } = await ioReader.read();
                    if (done) break;
                    
                    // Parse Firmata messages
                    for (const byte of value) {
                        ioProcessFirmata(byte);
                    }
                }
            } catch(e) {
                
            }
        }
        
        // Firmata parser state
        let firmataCmd = 0;
        let firmataData = [];
        
        function ioProcessFirmata(byte) {
            if (byte >= 0x80) {
                // Command byte
                firmataCmd = byte & 0xF0;
                const channel = byte & 0x0F;
                firmataData = [channel];
            } else {
                firmataData.push(byte);
                
                // Analog message: 0xE0 | pin, LSB, MSB
                if (firmataCmd === 0xE0 && firmataData.length === 3) {
                    const pin = firmataData[0];
                    const value = firmataData[1] | (firmataData[2] << 7);
                    if (pin < 4) {
                        ioAnalogValues[pin] = value;
                        ioUpdateAnalogDisplay(pin, value);
                    }
                }
                
                // Digital port message: 0x90 | port, LSB, MSB
                if (firmataCmd === 0x90 && firmataData.length === 3) {
                    const port = firmataData[0];
                    const value = firmataData[1] | (firmataData[2] << 7);
                    if (port === 1) { // Port 1 = pins 8-15
                        for (let i = 0; i < 4; i++) {
                            ioInputState[i] = !((value >> i) & 1); // Inverted for pullup
                            ioUpdateInputDisplay(i, ioInputState[i]);
                        }
                    }
                }
            }
        }
        
        // Poll inputs (request digital port state)
        async function ioPollInputs() {
            if (!ioConnected) return;
            // Firmata auto-reports, but we can request if needed
        }
        
        // Update analog display
        function ioUpdateAnalogDisplay(pin, value) {
            const voltage = (value / 1023 * 5).toFixed(2);
            const percent = (value / 1023 * 100).toFixed(0);
            const el = document.getElementById('analog-' + pin);
            const bar = document.getElementById('analog-bar-' + pin);
            if (el) el.textContent = voltage + 'V';
            if (bar) bar.style.width = percent + '%';
        }
        
        // Update input display
        function ioUpdateInputDisplay(pin, state) {
            const el = document.getElementById('input-' + pin);
            if (el) {
                el.classList.toggle('on', state);
            }
        }
        
        // Toggle relay
        async function ioToggleRelay(index) {
            if (!ioConnected) { alert('Not connected'); return; }
            
            ioRelayState[index] = !ioRelayState[index];
            await ioSetRelay(index, ioRelayState[index]);
        }
        
        // Set relay state
        async function ioSetRelay(index, state) {
            if (!ioConnected) return;
            
            const pin = ioRelayPins[index];
            // Apply inversion if Active LOW mode (send LOW to turn ON)
            const pinValue = ioInvertRelays ? (state ? 0 : 1) : (state ? 1 : 0);
            await ioSendFirmata([0xF5, pin, pinValue]); // SET_DIGITAL_PIN_VALUE
            
            ioRelayState[index] = state;
            const el = document.getElementById('relay-k' + (index + 1));
            if (el) el.classList.toggle('active', state);
        }
        
        // Toggle relay inversion mode
        function ioToggleInvert() {
            ioInvertRelays = document.getElementById('io-invert-toggle').checked;
            const label = document.getElementById('io-invert-label');
            if (label) {
                label.textContent = ioInvertRelays ? 'ON = LOW signal' : 'ON = HIGH signal';
                label.style.color = ioInvertRelays ? 'var(--accent)' : 'var(--success)';
            }
            
            // Re-apply current states with new logic
            if (ioConnected) {
                for (let i = 0; i < 4; i++) {
                    ioSetRelay(i, ioRelayState[i]);
                }
            }
        }
        
        // All relays on/off
        async function ioAllRelays(state) {
            for (let i = 0; i < 4; i++) {
                await ioSetRelay(i, state);
            }
        }
        
        // Pulse mode change
        function ioPulseModeChange() {
            const mode = document.getElementById('pulse-mode').value;
            document.getElementById('pulse-count-row').style.display = mode === 'repeat' ? 'flex' : 'none';
            ioUpdatePulsePreview();
        }
        
        // Toggle infinite repeat
        function ioToggleInfinite() {
            const inf = document.getElementById('pulse-infinite').checked;
            document.getElementById('pulse-count').disabled = inf;
        }
        
        // Update slider from input
        function ioUpdateTimeInput(type) {
            const input = document.getElementById('pulse-' + type + '-input');
            const slider = document.getElementById('pulse-' + type);
            let val = parseInt(input.value) || 10;
            val = Math.max(10, Math.min(60000, val));
            slider.value = val;
            ioUpdatePulsePreview();
        }
        
        // Update input from slider
        function ioUpdateTimeSlider(type) {
            const input = document.getElementById('pulse-' + type + '-input');
            const slider = document.getElementById('pulse-' + type);
            input.value = slider.value;
            ioUpdatePulsePreview();
        }
        
        // Set preset for both ON and OFF
        function ioSetPreset(ms) {
            document.getElementById('pulse-on').value = ms;
            document.getElementById('pulse-on-input').value = ms;
            document.getElementById('pulse-off').value = ms;
            document.getElementById('pulse-off-input').value = ms;
            ioUpdatePulsePreview();
        }
        
        // Format time for display
        function formatTimeMs(ms) {
            if (ms >= 60000) return (ms / 60000).toFixed(1) + 'm';
            if (ms >= 1000) return (ms / 1000).toFixed(1) + 's';
            return ms + 'ms';
        }
        
        // Update waveform preview
        function ioUpdatePulsePreview() {
            const onTime = parseInt(document.getElementById('pulse-on').value);
            const offTime = parseInt(document.getElementById('pulse-off').value);
            
            const preview = document.getElementById('waveform-preview');
            const total = onTime + offTime;
            const bars = 40;
            let html = '';
            for (let i = 0; i < bars; i++) {
                const t = (i / bars) * total * 2; // Show 2 cycles
                const inOnPhase = (t % total) < onTime;
                const height = inOnPhase ? 40 : 10;
                html += `<div class="waveform-bar ${inOnPhase ? '' : 'off'}" style="height:${height}px"></div>`;
            }
            // Add time info
            html += `<div style="font-size:0.7rem;color:var(--text-dim);margin-top:5px;">Cycle: ${formatTimeMs(onTime)} ON + ${formatTimeMs(offTime)} OFF = ${formatTimeMs(total)} total</div>`;
            preview.innerHTML = html;
        }
        
        // Start pulse
        async function ioStartPulse() {
            if (!ioConnected) { alert('Not connected'); return; }
            if (pulseRunning) return;
            
            const target = document.getElementById('pulse-target').value;
            const mode = document.getElementById('pulse-mode').value;
            const onTime = parseInt(document.getElementById('pulse-on').value);
            const offTime = parseInt(document.getElementById('pulse-off').value);
            const count = document.getElementById('pulse-infinite').checked ? Infinity : parseInt(document.getElementById('pulse-count').value);
            
            pulseRunning = true;
            pulsePaused = false;
            pulseCount = 0;
            pulseTargetCount = count;
            pulseStartTime = Date.now();
            pulseCurrentState = false;
            
            document.getElementById('pulse-start-btn').disabled = true;
            document.getElementById('pulse-pause-btn').disabled = false;
            document.getElementById('pulse-stop-btn').disabled = false;
            document.getElementById('pulse-progress').style.display = 'block';
            
            if (mode === 'single') {
                pulseTargetCount = 1;
            } else if (mode === 'toggle') {
                // Just toggle once
                const targets = target === 'all' ? [0,1,2,3] : [parseInt(target)];
                for (const t of targets) {
                    await ioSetRelay(t, !ioRelayState[t]);
                }
                ioStopPulse();
                return;
            }
            
            // Pulse function
            const doPulse = async () => {
                if (!pulseRunning || pulsePaused) return;
                
                const targets = target === 'all' ? [0,1,2,3] : [parseInt(target)];
                
                pulseCurrentState = !pulseCurrentState;
                for (const t of targets) {
                    await ioSetRelay(t, pulseCurrentState);
                }
                
                document.getElementById('pulse-state').textContent = pulseCurrentState ? 'ON' : 'OFF';
                
                if (!pulseCurrentState) {
                    pulseCount++;
                    document.getElementById('pulse-current').textContent = pulseCount;
                    document.getElementById('pulse-total').textContent = pulseTargetCount === Infinity ? '∞' : pulseTargetCount;
                    
                    if (pulseCount >= pulseTargetCount) {
                        ioStopPulse();
                        return;
                    }
                }
                
                const elapsed = (Date.now() - pulseStartTime) / 1000;
                document.getElementById('pulse-elapsed').textContent = elapsed.toFixed(1) + 's';
                
                if (pulseTargetCount !== Infinity) {
                    const progress = (pulseCount / pulseTargetCount) * 100;
                    document.getElementById('pulse-progress-fill').style.width = progress + '%';
                }
                
                const nextDelay = pulseCurrentState ? onTime : offTime;
                pulseTimeout = setTimeout(doPulse, nextDelay);
            };
            
            doPulse();
        }
        
        // Pause pulse
        function ioPausePulse() {
            if (pulsePaused) {
                pulsePaused = false;
                document.getElementById('pulse-pause-btn').textContent = '⏸ Pause';
                // Resume would need to restart the timeout
            } else {
                pulsePaused = true;
                document.getElementById('pulse-pause-btn').textContent = '▶ Resume';
                if (pulseTimeout) clearTimeout(pulseTimeout);
            }
        }
        
        // Stop pulse
        async function ioStopPulse() {
            pulseRunning = false;
            pulsePaused = false;
            if (pulseTimeout) clearTimeout(pulseTimeout);
            
            // Turn off all relays
            await ioAllRelays(false);
            
            document.getElementById('pulse-start-btn').disabled = false;
            document.getElementById('pulse-pause-btn').disabled = true;
            document.getElementById('pulse-stop-btn').disabled = true;
            document.getElementById('pulse-pause-btn').textContent = '⏸ Pause';
        }
        
        // Sequence functions
        function ioGetSequenceSteps() {
            const timeline = document.getElementById('seq-timeline');
            const steps = [];
            for (const el of timeline.children) {
                if (el.classList.contains('seq-step')) {
                    const type = el.dataset.type;
                    if (type === 'relay') {
                        steps.push({ type: 'relay', relay: parseInt(el.dataset.relay), action: el.dataset.action });
                    } else if (type === 'delay') {
                        steps.push({ type: 'delay', delay: parseInt(el.dataset.delay) });
                    } else if (type === 'alloff') {
                        steps.push({ type: 'alloff' });
                    } else if (type === 'allon') {
                        steps.push({ type: 'allon' });
                    }
                }
            }
            return steps;
        }
        
        async function ioRunSequence(loop = false) {
            if (!ioConnected) { alert('Not connected'); return; }
            if (seqRunning) return;
            
            const steps = ioGetSequenceSteps();
            if (steps.length === 0) return;
            
            seqRunning = true;
            seqLoop = loop;
            seqIndex = 0;
            
            const runStep = async () => {
                if (!seqRunning) return;
                
                // Update UI
                const timeline = document.getElementById('seq-timeline');
                let stepEls = Array.from(timeline.querySelectorAll('.seq-step'));
                stepEls.forEach((el, i) => {
                    el.classList.toggle('running', i === seqIndex);
                });
                
                const step = steps[seqIndex];
                
                if (step.type === 'relay') {
                    await ioSetRelay(step.relay, step.action === 'on');
                } else if (step.type === 'delay') {
                    await new Promise(r => seqTimeout = setTimeout(r, step.delay));
                } else if (step.type === 'alloff') {
                    await ioAllRelays(false);
                } else if (step.type === 'allon') {
                    await ioAllRelays(true);
                }
                
                seqIndex++;
                if (seqIndex >= steps.length) {
                    if (seqLoop) {
                        seqIndex = 0;
                        setTimeout(runStep, 100);
                    } else {
                        ioStopSequence();
                    }
                } else {
                    setTimeout(runStep, 50);
                }
            };
            
            runStep();
        }
        
        function ioStopSequence() {
            seqRunning = false;
            if (seqTimeout) clearTimeout(seqTimeout);
            
            // Remove running class
            const timeline = document.getElementById('seq-timeline');
            timeline.querySelectorAll('.seq-step').forEach(el => el.classList.remove('running'));
        }
        
        function ioClearSequence() {
            ioStopSequence();
            const timeline = document.getElementById('seq-timeline');
            timeline.innerHTML = '<button class="seq-add" onclick="ioAddSeqStep()">+</button>';
        }
        
        function ioAddSeqStep() {
            const type = prompt('Step type: relay, delay, alloff, allon');
            if (!type) return;
            
            const timeline = document.getElementById('seq-timeline');
            const addBtn = timeline.querySelector('.seq-add');
            
            let html = '';
            if (type === 'relay') {
                const relay = prompt('Relay (1-4):', '1');
                const action = prompt('Action (on/off):', 'on');
                if (!relay || !action) return;
                html = `<div class="seq-step" data-type="relay" data-relay="${parseInt(relay)-1}" data-action="${action}">
                    <span class="seq-step-icon">⚡</span>
                    <span class="seq-step-label">K${relay} ${action.toUpperCase()}</span>
                </div><span class="seq-arrow">→</span>`;
            } else if (type === 'delay') {
                const delay = prompt('Delay (ms):', '500');
                if (!delay) return;
                html = `<div class="seq-step" data-type="delay" data-delay="${delay}">
                    <span class="seq-step-icon">⏱</span>
                    <span class="seq-step-label">${delay}ms</span>
                </div><span class="seq-arrow">→</span>`;
            } else if (type === 'alloff') {
                html = `<div class="seq-step" data-type="alloff">
                    <span class="seq-step-icon">🔴</span>
                    <span class="seq-step-label">All OFF</span>
                </div><span class="seq-arrow">→</span>`;
            } else if (type === 'allon') {
                html = `<div class="seq-step" data-type="allon">
                    <span class="seq-step-icon">🟢</span>
                    <span class="seq-step-label">All ON</span>
                </div><span class="seq-arrow">→</span>`;
            }
            
            addBtn.insertAdjacentHTML('beforebegin', html);
        }
        
        // Quick macros
        async function ioRunMacro(name) {
            if (!ioConnected) { alert('Not connected'); return; }
            
            if (name === 'contactor') {
                await ioSetRelay(0, true);
                await new Promise(r => setTimeout(r, 500));
                await ioSetRelay(1, true);
                await new Promise(r => setTimeout(r, 1000));
                await ioAllRelays(false);
            } else if (name === 'lock') {
                await ioSetRelay(2, true);
                await new Promise(r => setTimeout(r, 2000));
                await ioSetRelay(2, false);
            } else if (name === 'blink') {
                for (let i = 0; i < 5; i++) {
                    await ioAllRelays(true);
                    await new Promise(r => setTimeout(r, 200));
                    await ioAllRelays(false);
                    await new Promise(r => setTimeout(r, 200));
                }
            } else if (name === 'cascade') {
                for (let i = 0; i < 4; i++) {
                    await ioSetRelay(i, true);
                    await new Promise(r => setTimeout(r, 200));
                }
                await new Promise(r => setTimeout(r, 500));
                for (let i = 3; i >= 0; i--) {
                    await ioSetRelay(i, false);
                    await new Promise(r => setTimeout(r, 200));
                }
            }
        }
        
        // Initialize pulse preview
        document.addEventListener('DOMContentLoaded', () => {
            ioUpdatePulsePreview();
            ioPulseModeChange();
        });
        
        // =====================================================================
        // Help Tab Navigation
        // =====================================================================
        
        function showHelpSection(sectionId) {
            // Hide all sections
            document.querySelectorAll('.help-section').forEach(s => s.style.display = 'none');
            
            // Show selected section
            const section = document.getElementById('help-' + sectionId);
            if (section) {
                section.style.display = 'block';
            }
            
            // Update nav active state
            document.querySelectorAll('.help-nav-item').forEach(item => {
                item.classList.remove('active');
                if (item.getAttribute('onclick')?.includes(sectionId)) {
                    item.classList.add('active');
                }
            });
        }
        
        // ========== Toast Notification System (#14) ==========
        const _toastIcons = { info: 'ℹ️', warn: '⚠️', error: '🔴', success: '✅' };
        function showToast(type, title, msg, durationMs = 5000) {
            const container = document.getElementById('toast-container');
            if (!container) return;
            const el = document.createElement('div');
            el.className = 'toast toast-' + type;
            el.innerHTML = '<span class="toast-icon">' + (_toastIcons[type]||'') + '</span><div class="toast-body"><div class="toast-title">' + title + '</div>' + (msg ? '<div class="toast-msg">' + msg + '</div>' : '') + '</div>';
            // Progress bar (#10)
            if (durationMs > 0) {
                const prog = document.createElement('div');
                prog.className = 'toast-progress';
                prog.style.animationDuration = durationMs + 'ms';
                el.appendChild(prog);
            }
            el.onclick = () => { el.classList.add('removing'); setTimeout(() => el.remove(), 300); };
            container.appendChild(el);
            if (durationMs > 0) {
                setTimeout(() => { if (el.parentNode) { el.classList.add('removing'); setTimeout(() => el.remove(), 300); } }, durationMs);
            }
            // Browser notification (if permitted)
            if (type === 'error' && Notification.permission === 'granted') {
                try { new Notification('PowerBox Alert', { body: title + (msg ? ' — ' + msg : ''), icon: '⚡' }); } catch(e) {}
            }
        }
        // Request notification permission on first interaction
        document.addEventListener('click', function _reqNotif() {
            if ('Notification' in window && Notification.permission === 'default') {
                Notification.requestPermission();
            }
            document.removeEventListener('click', _reqNotif);
        }, { once: true });

        // ========== Chart Data CSV Export (#13) ==========
        function exportChartCSV() {
            const headers = ['Timestamp', 'V_L1', 'V_L2', 'V_L3', 'I_L1', 'I_L2', 'I_L3', 'P_Total', 'P_L1', 'P_L2', 'P_L3', 'Freq', 'Temp1', 'Temp2', 'Supercap'];
            let csv = headers.join(',') + '\n';
            const len = buf.v.x.length;
            for (let i = 0; i < len; i++) {
                const ts = buf.v.x[i] ? new Date(buf.v.x[i]).toISOString() : '';
                csv += [
                    ts,
                    buf.v.l1[i]||'', buf.v.l2[i]||'', buf.v.l3[i]||'',
                    buf.i.l1[i]||'', buf.i.l2[i]||'', buf.i.l3[i]||'',
                    buf.p.total[i]||'', buf.p.l1[i]||'', buf.p.l2[i]||'', buf.p.l3[i]||'',
                    buf.f.x[i] ? (buf.f.v[Math.min(i, buf.f.v.length-1)]||'') : '',
                    buf.t.t1[i]||'', buf.t.t2[i]||'',
                    buf.sc.v[i]||''
                ].join(',') + '\n';
            }
            const blob = new Blob([csv], {type:'text/csv'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url; a.download = 'powerbox_chart_' + new Date().toISOString().slice(0,19).replace(/:/g,'-') + '.csv';
            a.click(); URL.revokeObjectURL(url);
            showToast('success', 'Export complete', len + ' data points saved to CSV');
        }

        // Init
        init();
