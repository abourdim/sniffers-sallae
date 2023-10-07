#!/usr/bin/env python3
"""
PowerBox Diagnostic Report Generator v20.3

Generates comprehensive diagnostic reports from live dashboard session data.
Dual output: self-contained HTML report + plain-text .log file.

Architecture:
    - Injected into the dashboard via dashboard_html.py assembler
    - Placeholders: %%RPT_CSS%%, %%RPT_JS%%
    - Collects data from existing JS globals (buf.*, live.*, historyEvents, etc.)
    - HTML: Hybrid sidebar + accordion layout, inline SVG charts, print-friendly
    - LOG: Structured plain-text with box-drawing, suitable for archiving/grep/diff

Sections (20):
    1. Session Header           11. Charging Sessions
    2. Executive Summary        12. Fault Sessions
    3. Fault Analysis           13. Anomaly Detection
    4. Electrical Summary       14. Timing Analysis
    5. Power Quality            15. Contactor Health
    6. Temperature Report       16. Supercap & Power Supply
    7. FSM State Analysis       17. Protocol Health
    8. Safety & Protection      18. Comparison Baseline
    9. Communication Integrity  19. Recommendations Engine
   10. Contactor & Timeline     20. Raw Data Appendix
"""


def get_report_css() -> str:
    """Return CSS for the report button in the dashboard header."""
    return """
/* ── Report Button ────────────────────────────────────────── */
.report-btn {
    background: linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 70%, #fff));
    color: #fff;
    border: none;
    padding: 4px 12px;
    border-radius: var(--radius-sm, 4px);
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
    transition: all var(--transition-fast, 0.15s);
    white-space: nowrap;
}
.report-btn:hover {
    filter: brightness(1.15);
    transform: translateY(-1px);
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}
.report-btn:active {
    transform: translateY(0);
}
"""


def get_report_js() -> str:
    """Return the complete diagnostic report generator JavaScript."""
    return r"""
// =====================================================================
// DIAGNOSTIC REPORT GENERATOR v20.3
// Generates HTML + .log from live dashboard session data
// =====================================================================

function generateDiagReport() {
    const now = new Date();
    const sessionDuration = now - sessionStart;

    // ── Collect snapshot of all data ──
    const snap = _rptCollectData(now, sessionDuration);

    // ── Generate both outputs ──
    const htmlContent = _rptBuildHTML(snap);
    const logContent  = _rptBuildLog(snap);

    // ── Open HTML in new tab ──
    const blob = new Blob([htmlContent], {type:'text/html;charset=utf-8'});
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank');

    // ── Download .log file ──
    const logBlob = new Blob([logContent], {type:'text/plain;charset=utf-8'});
    const logUrl = URL.createObjectURL(logBlob);
    const a = document.createElement('a');
    a.href = logUrl;
    a.download = 'powerbox_diag_' + _rptTimestamp(now) + '.log';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => { URL.revokeObjectURL(url); URL.revokeObjectURL(logUrl); }, 60000);

    showToast('success', 'Report Generated', 'HTML report opened + .log downloaded', 4000);
}

// ── Utility helpers ──────────────────────────────────────────

function _rptTimestamp(d) {
    return d.getFullYear() + ('0'+(d.getMonth()+1)).slice(-2) + ('0'+d.getDate()).slice(-2) +
           '_' + ('0'+d.getHours()).slice(-2) + ('0'+d.getMinutes()).slice(-2) + ('0'+d.getSeconds()).slice(-2);
}

function _rptFmtTime(d) {
    if (!(d instanceof Date)) d = new Date(d);
    return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)+':'+('0'+d.getSeconds()).slice(-2)+'.'+('00'+d.getMilliseconds()).slice(-3);
}

function _rptFmtDuration(ms) {
    if (ms < 1000) return ms.toFixed(0) + 'ms';
    if (ms < 60000) return (ms/1000).toFixed(1) + 's';
    if (ms < 3600000) return Math.floor(ms/60000) + 'm ' + Math.floor((ms%60000)/1000) + 's';
    const h = Math.floor(ms/3600000), m = Math.floor((ms%3600000)/60000), s = Math.floor((ms%60000)/1000);
    return h + 'h ' + ('0'+m).slice(-2) + 'm ' + ('0'+s).slice(-2) + 's';
}

function _rptFmtNum(v, dec) { return v != null && !isNaN(v) ? Number(v).toFixed(dec ?? 1) : '---'; }

function _rptVerdict(pass, warn, fail) {
    if (fail) return {icon:'❌', text:'FAIL', cls:'fail'};
    if (warn) return {icon:'⚠️', text:'WARNING', cls:'warn'};
    return {icon:'✅', text:'PASS', cls:'pass'};
}

function _rptStat(arr) {
    if (!arr || arr.length === 0) return {min:0,max:0,avg:0,count:0};
    const nums = arr.filter(v => v != null && !isNaN(v) && isFinite(v));
    if (nums.length === 0) return {min:0,max:0,avg:0,count:0};
    return {
        min: Math.min(...nums),
        max: Math.max(...nums),
        avg: nums.reduce((a,b)=>a+b,0)/nums.length,
        count: nums.length
    };
}

// ── FAULT BIT definitions (must match dashboard faultLeds) ──
const _rptFaultBits = [
    {bit:3,  mask:0x8,      name:'RCM Fault'},
    {bit:4,  mask:0x10,     name:'IMD Fault'},
    {bit:5,  mask:0x20,     name:'Undervoltage'},
    {bit:6,  mask:0x40,     name:'Overvoltage'},
    {bit:7,  mask:0x80,     name:'Overcurrent'},
    {bit:12, mask:0x1000,   name:'Pilot Fault'},
    {bit:13, mask:0x2000,   name:'Ground Fault'},
    {bit:14, mask:0x4000,   name:'PE Error'},
    {bit:15, mask:0x8000,   name:'Contactor Weld'},
    {bit:16, mask:0x10000,  name:'Overtemperature'},
    {bit:20, mask:0x100000, name:'Power Fail'},
    {bit:21, mask:0x200000, name:'MC2 Comm'}
];

// ── IEC 61851 / spec thresholds ──
const _rptSpec = {
    vMin: 207, vMax: 253,       // IEC 61851 voltage range
    fMin: 49.0, fMax: 51.0,     // Frequency range
    pfMin: 0.9,                 // Power factor minimum
    rcmMax: 30,                 // RCM mA threshold
    t1Max: 65, t2Max: 80,       // Board / connector temp
    crcRateMax: 0.01,           // CRC error rate %
    scMin: 18,                  // Supercap minimum V
    scNom: 24,                  // Supercap nominal V
    phaseImbalV: 5,             // Phase imbalance V
    phaseImbalI: 2,             // Phase imbalance A
    vSagPct: 5,                 // Voltage sag %
    currentSpike: 3,            // Current spike A/s
};

// =====================================================================
// DATA COLLECTION
// =====================================================================

function _rptCollectData(now, sessionDuration) {
    const s = {};
    s.now = now;
    s.sessionDuration = sessionDuration;
    s.sessionStart = new Date(sessionStart);

    // Device info
    s.fw = live.fw;
    s.sn = live.sn;
    s.board = live.board;
    s.meter = live.meter;
    s.mode = document.getElementById('footer-mode')?.textContent || '---';

    // Electrical stats from buffers
    s.vL1 = _rptStat(buf.v.l1);
    s.vL2 = _rptStat(buf.v.l2);
    s.vL3 = _rptStat(buf.v.l3);
    s.iL1 = _rptStat(buf.i.l1);
    s.iL2 = _rptStat(buf.i.l2);
    s.iL3 = _rptStat(buf.i.l3);
    s.pTotal = _rptStat(buf.p.total);
    s.pL1 = _rptStat(buf.p.l1);
    s.pL2 = _rptStat(buf.p.l2);
    s.pL3 = _rptStat(buf.p.l3);

    // Temperature
    s.t1 = _rptStat(buf.t.t1);
    s.t2 = _rptStat(buf.t.t2);

    // Supercap
    s.sc = _rptStat(buf.sc.v);

    // Current live values
    s.live = JSON.parse(JSON.stringify(live));

    // Messages
    s.totalMsgs = totalMsgs;
    s.msgRate = sessionDuration > 0 ? (totalMsgs / (sessionDuration / 1000)).toFixed(1) : '0';
    s.faultCount = faultCount;
    s.maxPower = maxPower;

    // CRC
    s.crcOk = crcOk;
    s.crcErrors = crcErrors;
    s.crcRate = (crcOk + crcErrors) > 0 ? (crcErrors / (crcOk + crcErrors) * 100) : 0;

    // Timeline data (deep copy)
    s.timelineFsm = buf.timeline.fsm.map(e => ({...e}));
    s.timelineC1 = buf.timeline.c1.map(e => ({...e}));
    s.timelineC2 = buf.timeline.c2.map(e => ({...e}));

    // FSM buffer
    s.fsmBuf = buf.fsm.map(e => ({x: e.x instanceof Date ? e.x.getTime() : e.x, y: e.y, name: e.name}));

    // Events
    s.events = buf.events.map(e => ({ts: e.ts instanceof Date ? e.ts : new Date(e.ts), type: e.type, text: e.text}));

    // History events (for detailed analysis)
    s.historyEvents = (typeof historyEvents !== 'undefined') ? historyEvents.slice(0, 500) : [];

    // Debug raw log
    s.debugRawLog = (typeof debugRawLog !== 'undefined') ? debugRawLog.slice(0, 200) : [];
    s.debugRawTxCount = (typeof debugRawTxCount !== 'undefined') ? debugRawTxCount : 0;
    s.debugRawRxCount = (typeof debugRawRxCount !== 'undefined') ? debugRawRxCount : 0;

    // Raw buffer arrays for charts (timestamps + values)
    s.bufV = {x: buf.v.x.map(d => d instanceof Date ? d.getTime() : d), l1: [...buf.v.l1], l2: [...buf.v.l2], l3: [...buf.v.l3]};
    s.bufI = {x: buf.i.x.map(d => d instanceof Date ? d.getTime() : d), l1: [...buf.i.l1], l2: [...buf.i.l2], l3: [...buf.i.l3]};
    s.bufP = {x: buf.p.x.map(d => d instanceof Date ? d.getTime() : d), total: [...buf.p.total]};
    s.bufT = {x: buf.t.x.map(d => d instanceof Date ? d.getTime() : d), t1: [...buf.t.t1], t2: [...buf.t.t2]};
    s.bufSC = {x: buf.sc.x.map(d => d instanceof Date ? d.getTime() : d), v: [...buf.sc.v]};

    // ── Derived: Charging sessions ──
    s.chargeSessions = _rptDetectChargingSessions(s);

    // ── Derived: Fault sessions ──
    s.faultSessions = _rptDetectFaultSessions(s);

    // ── Derived: Anomalies ──
    s.anomalies = _rptDetectAnomalies(s);

    // ── Derived: FSM state analysis ──
    s.fsmAnalysis = _rptAnalyzeFSM(s);

    // ── Derived: Contactor health ──
    s.contactorHealth = _rptAnalyzeContactors(s);

    // ── Derived: Protocol health ──
    s.protocolHealth = _rptAnalyzeProtocol(s);

    // ── Derived: Recommendations ──
    s.recommendations = _rptGenerateRecommendations(s);

    // ── Overall verdict ──
    const hasFail = s.faultSessions.some(f => f.severity === 'non-recoverable') ||
                    s.sc.min < _rptSpec.scMin ||
                    s.crcRate > 1;
    const hasWarn = s.faultCount > 0 ||
                    s.t1.max > _rptSpec.t1Max * 0.9 || s.t2.max > _rptSpec.t2Max * 0.9 ||
                    s.crcRate > _rptSpec.crcRateMax ||
                    s.anomalies.length > 0;
    s.verdict = _rptVerdict(true, hasWarn, hasFail);

    return s;
}


// ── Detect charging sessions from FSM timeline ──
function _rptDetectChargingSessions(s) {
    const sessions = [];
    let current = null;
    for (let i = 0; i < s.timelineFsm.length; i++) {
        const e = s.timelineFsm[i];
        const isCharging = (e.state === 4 || e.state === 5); // CHG_M or CHG_A
        if (isCharging && !current) {
            current = {start: e.ts, startState: e.name, faults: 0, peakPower: 0, energyStart: s.live.energy?.[0] || 0};
        } else if (!isCharging && current) {
            current.end = e.ts;
            current.duration = current.end - current.start;
            current.endState = e.name;
            current.result = (e.state === 8 || e.state === 10 || e.state === 11) ? 'INTERRUPTED' : 'COMPLETE';
            // Scan electrical data during session window
            _rptEnrichSession(current, s);
            sessions.push(current);
            current = null;
        }
    }
    // If still charging at end
    if (current) {
        current.end = s.now.getTime();
        current.duration = current.end - current.start;
        current.endState = 'ACTIVE';
        current.result = 'ACTIVE';
        _rptEnrichSession(current, s);
        sessions.push(current);
    }
    return sessions;
}

function _rptEnrichSession(sess, s) {
    // Find data points within session window
    const vInRange = [], iInRange = [], pInRange = [], tInRange = [];
    for (let j = 0; j < s.bufV.x.length; j++) {
        if (s.bufV.x[j] >= sess.start && s.bufV.x[j] <= sess.end) {
            vInRange.push({l1: s.bufV.l1[j], l2: s.bufV.l2[j], l3: s.bufV.l3[j]});
        }
    }
    for (let j = 0; j < s.bufI.x.length; j++) {
        if (s.bufI.x[j] >= sess.start && s.bufI.x[j] <= sess.end) {
            iInRange.push({l1: s.bufI.l1[j], l2: s.bufI.l2[j], l3: s.bufI.l3[j]});
        }
    }
    for (let j = 0; j < s.bufP.x.length; j++) {
        if (s.bufP.x[j] >= sess.start && s.bufP.x[j] <= sess.end) {
            pInRange.push(s.bufP.total[j]);
        }
    }
    for (let j = 0; j < s.bufT.x.length; j++) {
        if (s.bufT.x[j] >= sess.start && s.bufT.x[j] <= sess.end) {
            tInRange.push({t1: s.bufT.t1[j], t2: s.bufT.t2[j]});
        }
    }
    sess.avgV = vInRange.length > 0 ? _rptStat(vInRange.map(v=>v.l1)).avg : 0;
    sess.avgI = iInRange.length > 0 ? _rptStat(iInRange.map(v=>v.l1)).avg : 0;
    sess.peakPower = pInRange.length > 0 ? Math.max(...pInRange) : 0;
    sess.avgPower = pInRange.length > 0 ? pInRange.reduce((a,b)=>a+b,0)/pInRange.length : 0;
    sess.peakTemp = tInRange.length > 0 ? Math.max(...tInRange.map(t => Math.max(t.t1, t.t2))) : 0;
    sess.vRange = vInRange.length > 0 ? {min: Math.min(...vInRange.map(v=>v.l1)), max: Math.max(...vInRange.map(v=>v.l1))} : {min:0, max:0};
    sess.energy = sess.duration > 0 ? (sess.avgPower * sess.duration / 3600000) : 0; // kWh estimate
}


// ── Detect fault sessions ──
function _rptDetectFaultSessions(s) {
    const sessions = [];
    let current = null;
    for (let i = 0; i < s.timelineFsm.length; i++) {
        const e = s.timelineFsm[i];
        const isFault = (e.state === 8 || e.state === 10 || e.state === 11); // FAULT, USR_FAULT, NON_RECOV
        if (isFault && !current) {
            // Look back for context
            const preIdx = Math.max(0, i - 1);
            const preFsm = s.timelineFsm[preIdx];
            current = {
                start: e.ts,
                fsmBefore: preFsm ? preFsm.name : '---',
                fsmState: e.name,
                code: s.live.faultCode,
                codeName: s.live.faultName,
                bits: s.live.faultBits,
                path: [e.name]
            };
            // Try to find electrical context at fault time
            _rptEnrichFault(current, s);
        } else if (!isFault && current) {
            current.end = e.ts;
            current.duration = current.end - current.start;
            current.fsmAfter = e.name;
            current.path.push(e.name);
            current.recovered = true;
            current.severity = current.fsmState.includes('NON') ? 'non-recoverable' :
                               current.fsmState.includes('USER') ? 'user-resettable' : 'transient';
            sessions.push(current);
            current = null;
        } else if (isFault && current) {
            current.path.push(e.name);
        }
    }
    if (current) {
        current.end = s.now.getTime();
        current.duration = current.end - current.start;
        current.fsmAfter = 'ACTIVE';
        current.recovered = false;
        current.severity = current.fsmState.includes('NON') ? 'non-recoverable' :
                           current.fsmState.includes('USER') ? 'user-resettable' : 'transient';
        sessions.push(current);
    }
    return sessions;
}

function _rptEnrichFault(fault, s) {
    // Find nearest electrical data to fault start
    let nearest = {v:[0,0,0], i:[0,0,0], p:0, t1:0, t2:0};
    let minDist = Infinity;
    for (let j = 0; j < s.bufV.x.length; j++) {
        const dist = Math.abs(s.bufV.x[j] - fault.start);
        if (dist < minDist) {
            minDist = dist;
            nearest.v = [s.bufV.l1[j]||0, s.bufV.l2[j]||0, s.bufV.l3[j]||0];
        }
    }
    minDist = Infinity;
    for (let j = 0; j < s.bufI.x.length; j++) {
        const dist = Math.abs(s.bufI.x[j] - fault.start);
        if (dist < minDist) { minDist = dist; nearest.i = [s.bufI.l1[j]||0, s.bufI.l2[j]||0, s.bufI.l3[j]||0]; }
    }
    minDist = Infinity;
    for (let j = 0; j < s.bufP.x.length; j++) {
        const dist = Math.abs(s.bufP.x[j] - fault.start);
        if (dist < minDist) { minDist = dist; nearest.p = s.bufP.total[j]||0; }
    }
    minDist = Infinity;
    for (let j = 0; j < s.bufT.x.length; j++) {
        const dist = Math.abs(s.bufT.x[j] - fault.start);
        if (dist < minDist) { minDist = dist; nearest.t1 = s.bufT.t1[j]||0; nearest.t2 = s.bufT.t2[j]||0; }
    }
    fault.context = nearest;
}


// ── Detect anomalies ──
function _rptDetectAnomalies(s) {
    const anomalies = [];

    // Voltage sags/swells
    for (let j = 1; j < s.bufV.x.length; j++) {
        const v = s.bufV.l1[j];
        const vPrev = s.bufV.l1[j-1];
        if (vPrev > 0) {
            const pctChange = Math.abs(v - vPrev) / vPrev * 100;
            if (pctChange > _rptSpec.vSagPct) {
                anomalies.push({
                    ts: s.bufV.x[j], type: v < vPrev ? 'Voltage Sag' : 'Voltage Swell',
                    severity: pctChange > 10 ? 'high' : 'medium',
                    detail: `L1: ${_rptFmtNum(vPrev)}V → ${_rptFmtNum(v)}V (${pctChange.toFixed(1)}%)`
                });
            }
        }
    }

    // Current spikes
    for (let j = 1; j < s.bufI.x.length; j++) {
        const dt = (s.bufI.x[j] - s.bufI.x[j-1]) / 1000; // seconds
        if (dt > 0 && dt < 5) {
            const di = Math.abs(s.bufI.l1[j] - s.bufI.l1[j-1]);
            if (di > _rptSpec.currentSpike) {
                anomalies.push({
                    ts: s.bufI.x[j], type: 'Current Spike',
                    severity: di > 10 ? 'high' : 'medium',
                    detail: `L1: ΔI=${_rptFmtNum(di)}A in ${dt.toFixed(1)}s`
                });
            }
        }
    }

    // Phase imbalance (if 3-phase data present)
    for (let j = 0; j < s.bufV.x.length; j++) {
        const vs = [s.bufV.l1[j], s.bufV.l2[j], s.bufV.l3[j]].filter(v => v > 0);
        if (vs.length >= 2) {
            const spread = Math.max(...vs) - Math.min(...vs);
            if (spread > _rptSpec.phaseImbalV) {
                anomalies.push({
                    ts: s.bufV.x[j], type: 'Phase Imbalance',
                    severity: spread > 15 ? 'high' : 'medium',
                    detail: `V spread: ${_rptFmtNum(spread)}V (L1=${_rptFmtNum(s.bufV.l1[j])} L2=${_rptFmtNum(s.bufV.l2[j])} L3=${_rptFmtNum(s.bufV.l3[j])})`
                });
            }
        }
    }

    // Supercap droop
    for (let j = 0; j < s.bufSC.x.length; j++) {
        if (s.bufSC.v[j] < _rptSpec.scMin) {
            anomalies.push({
                ts: s.bufSC.x[j], type: 'Supercap Brownout',
                severity: s.bufSC.v[j] < 16 ? 'high' : 'medium',
                detail: `SC voltage: ${_rptFmtNum(s.bufSC.v[j])}V (min ${_rptSpec.scMin}V)`
            });
        }
    }

    // Dedupe close-together anomalies of same type
    const deduped = [];
    for (const a of anomalies) {
        const last = deduped[deduped.length - 1];
        if (last && last.type === a.type && Math.abs(a.ts - last.ts) < 2000) continue;
        deduped.push(a);
    }
    return deduped.slice(0, 100); // Cap at 100
}


// ── FSM state analysis ──
function _rptAnalyzeFSM(s) {
    const result = {timeInState: {}, transitions: [], totalChanges: 0, longestState: null};
    const tl = s.timelineFsm;
    if (tl.length < 2) return result;

    for (let i = 0; i < tl.length - 1; i++) {
        const name = tl[i].name;
        const dur = tl[i+1].ts - tl[i].ts;
        if (!result.timeInState[name]) result.timeInState[name] = {total: 0, count: 0, min: Infinity, max: 0};
        result.timeInState[name].total += dur;
        result.timeInState[name].count++;
        result.timeInState[name].min = Math.min(result.timeInState[name].min, dur);
        result.timeInState[name].max = Math.max(result.timeInState[name].max, dur);
    }
    // Last state: duration from last entry to now
    const lastEntry = tl[tl.length - 1];
    const lastDur = s.now.getTime() - lastEntry.ts;
    if (!result.timeInState[lastEntry.name]) result.timeInState[lastEntry.name] = {total: 0, count: 0, min: Infinity, max: 0};
    result.timeInState[lastEntry.name].total += lastDur;
    result.timeInState[lastEntry.name].count++;

    // Find longest continuous state
    let longest = {name: '', dur: 0};
    for (const [name, data] of Object.entries(result.timeInState)) {
        if (data.max > longest.dur) longest = {name, dur: data.max};
    }
    result.longestState = longest;
    result.totalChanges = tl.length;

    // Transition matrix
    const matrix = {};
    for (let i = 0; i < tl.length - 1; i++) {
        const key = tl[i].name + ' → ' + tl[i+1].name;
        if (!matrix[key]) matrix[key] = 0;
        matrix[key]++;
    }
    result.transitions = Object.entries(matrix).map(([key, count]) => ({key, count})).sort((a,b) => b.count - a.count);

    return result;
}


// ── Contactor health ──
function _rptAnalyzeContactors(s) {
    const result = {c1: {cycles: 0, totalOn: 0, bounces: 0}, c2: {cycles: 0, totalOn: 0, bounces: 0}};

    function analyze(entries, out) {
        for (let i = 0; i < entries.length; i++) {
            if (entries[i].on) out.cycles++;
            if (i > 0) {
                const dur = entries[i].ts - entries[i-1].ts;
                if (entries[i-1].on) out.totalOn += dur;
                if (dur < 500 && entries[i].on !== entries[i-1].on) out.bounces++;
            }
        }
        // If still on at end
        if (entries.length > 0 && entries[entries.length-1].on) {
            out.totalOn += s.now.getTime() - entries[entries.length-1].ts;
        }
    }
    analyze(s.timelineC1, result.c1);
    analyze(s.timelineC2, result.c2);
    return result;
}


// ── Protocol health ──
function _rptAnalyzeProtocol(s) {
    const result = {msgTypes: {}, missingTypes: [], gaps: []};
    const raw = s.debugRawLog;
    for (const entry of raw) {
        const type = entry.type || entry.msgType || 'UNKNOWN';
        if (!result.msgTypes[type]) result.msgTypes[type] = {count: 0, rx: 0, tx: 0, crcErrors: 0};
        result.msgTypes[type].count++;
        if (entry.direction === 'RX' || entry.dir === 'RX') result.msgTypes[type].rx++;
        else result.msgTypes[type].tx++;
        if (entry.crcOk === false || entry.crc === false) result.msgTypes[type].crcErrors++;
    }

    // Check for expected message types
    const expectedTypes = ['STATUS', 'METER_LIVE_DATA', 'TEMPERATURE', 'COMMAND', 'VERSION'];
    for (const t of expectedTypes) {
        if (!result.msgTypes[t]) result.missingTypes.push(t);
    }

    return result;
}


// ── Recommendations engine ──
function _rptGenerateRecommendations(s) {
    const recs = [];

    // Faults
    if (s.faultSessions.length > 0) {
        const counts = {};
        s.faultSessions.forEach(f => { counts[f.codeName] = (counts[f.codeName]||0) + 1; });
        for (const [name, count] of Object.entries(counts)) {
            if (name.includes('ercurrent')) recs.push({severity:'warn', text:`${count}× ${name} — verify current limit setting and CT calibration`});
            else if (name.includes('emp')) recs.push({severity:'warn', text:`${count}× ${name} — inspect thermal paste, fan, ambient conditions`});
            else if (name.includes('oltage')) recs.push({severity:'warn', text:`${count}× ${name} — check grid voltage stability and wiring`});
            else if (name.includes('round')) recs.push({severity:'fail', text:`${count}× ${name} — inspect ground connections, check RCM sensor`});
            else recs.push({severity:'warn', text:`${count}× ${name} detected`});
        }
    }

    // Temperature
    if (s.t1.max > _rptSpec.t1Max) recs.push({severity:'fail', text:`T1 peaked at ${_rptFmtNum(s.t1.max)}°C (limit ${_rptSpec.t1Max}°C) — inspect cooling`});
    else if (s.t1.max > _rptSpec.t1Max * 0.85) recs.push({severity:'warn', text:`T1 approaching limit: ${_rptFmtNum(s.t1.max)}°C / ${_rptSpec.t1Max}°C`});

    if (s.t2.max > _rptSpec.t2Max) recs.push({severity:'fail', text:`T2 peaked at ${_rptFmtNum(s.t2.max)}°C (limit ${_rptSpec.t2Max}°C) — inspect connector`});

    // Supercap
    if (s.sc.min < _rptSpec.scMin) recs.push({severity:'fail', text:`SC voltage dropped to ${_rptFmtNum(s.sc.min)}V — replace supercap or check charging circuit`});
    else if (s.sc.min < _rptSpec.scNom * 0.85) recs.push({severity:'warn', text:`SC voltage dipped to ${_rptFmtNum(s.sc.min)}V — monitor capacitor health`});

    // CRC
    if (s.crcRate > 1) recs.push({severity:'fail', text:`CRC error rate ${s.crcRate.toFixed(2)}% — check serial bus, connectors, shielding`});
    else if (s.crcRate > _rptSpec.crcRateMax) recs.push({severity:'warn', text:`CRC error rate ${s.crcRate.toFixed(3)}% — monitor communication bus`});
    else if (s.totalMsgs > 100) recs.push({severity:'pass', text:`CRC integrity perfect (${s.crcOk}/${s.crcOk+s.crcErrors}) — communication bus healthy`});

    // Voltage
    if (s.vL1.max > _rptSpec.vMax) recs.push({severity:'warn', text:`L1 voltage peaked at ${_rptFmtNum(s.vL1.max)}V (max ${_rptSpec.vMax}V) — check grid supply`});
    if (s.vL1.min > 0 && s.vL1.min < _rptSpec.vMin) recs.push({severity:'warn', text:`L1 voltage dipped to ${_rptFmtNum(s.vL1.min)}V (min ${_rptSpec.vMin}V) — check grid supply`});

    // Contactor health
    if (s.contactorHealth.c1.bounces > 0) recs.push({severity:'warn', text:`${s.contactorHealth.c1.bounces} relay bounces on L1/N — inspect contactor, check for chatter`});
    if (s.contactorHealth.c2.cycles === 0 && s.contactorHealth.c1.cycles > 0) {
        recs.push({severity:'info', text:'L2/L3 contactor never activated — confirm single-phase mode intended'});
    }

    // Anomalies
    if (s.anomalies.filter(a=>a.type==='Phase Imbalance').length > 5) {
        recs.push({severity:'warn', text:'Frequent phase imbalance detected — check 3-phase wiring balance'});
    }

    // No issues
    if (recs.length === 0) {
        recs.push({severity:'pass', text:'No issues detected — system operating within all specifications'});
    }

    return recs;
}


// =====================================================================
// SVG CHART GENERATORS
// =====================================================================

function _rptSvgSparkline(xArr, yArr, w, h, color, label) {
    if (!yArr || yArr.length < 2) return `<svg width="${w}" height="${h}"><text x="${w/2}" y="${h/2}" text-anchor="middle" fill="#666" font-size="10">No data</text></svg>`;

    const vals = yArr.filter(v => v != null && isFinite(v));
    if (vals.length < 2) return '';

    const yMin = Math.min(...vals), yMax = Math.max(...vals);
    const yRange = yMax - yMin || 1;
    const pad = 2;

    const points = vals.map((v, i) => {
        const x = pad + (i / (vals.length - 1)) * (w - 2*pad);
        const y = h - pad - ((v - yMin) / yRange) * (h - 2*pad);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');

    return `<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">
        <polyline points="${points}" fill="none" stroke="${color}" stroke-width="1.5" stroke-linejoin="round"/>
        <text x="2" y="10" fill="#888" font-size="8" font-family="monospace">${label || ''} max:${_rptFmtNum(yMax)}</text>
        <text x="2" y="${h-2}" fill="#888" font-size="8" font-family="monospace">min:${_rptFmtNum(yMin)}</text>
    </svg>`;
}

function _rptSvgFaultBits(bits) {
    const w = 340, h = 24;
    let svg = `<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">`;
    for (let i = 31; i >= 0; i--) {
        const set = (bits >> i) & 1;
        const x = (31 - i) * 10 + 2;
        svg += `<rect x="${x}" y="2" width="8" height="14" rx="1" fill="${set ? '#ef4444' : '#374151'}" stroke="#555" stroke-width="0.5"/>`;
        svg += `<text x="${x+4}" y="12" text-anchor="middle" fill="${set ? '#fff' : '#666'}" font-size="7" font-family="monospace">${i}</text>`;
    }
    svg += '</svg>';
    return svg;
}

function _rptSvgPie(data, w, h) {
    if (!data || data.length === 0) return '';
    const cx = w/2, cy = h/2, r = Math.min(w,h)/2 - 20;
    const total = data.reduce((a,b) => a + b.value, 0);
    if (total === 0) return '';

    const colors = ['#3b82f6','#ef4444','#10b981','#f59e0b','#8b5cf6','#ec4899','#06b6d4','#84cc16','#f97316','#6366f1','#14b8a6','#e11d48','#a855f7','#0ea5e9'];
    let angle = -Math.PI/2;
    let svg = `<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">`;

    data.forEach((d, idx) => {
        const pct = d.value / total;
        const endAngle = angle + pct * 2 * Math.PI;
        const large = pct > 0.5 ? 1 : 0;
        const x1 = cx + r * Math.cos(angle), y1 = cy + r * Math.sin(angle);
        const x2 = cx + r * Math.cos(endAngle), y2 = cy + r * Math.sin(endAngle);
        const col = colors[idx % colors.length];

        if (data.length === 1) {
            svg += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${col}"/>`;
        } else {
            svg += `<path d="M${cx},${cy} L${x1.toFixed(1)},${y1.toFixed(1)} A${r},${r} 0 ${large} 1 ${x2.toFixed(1)},${y2.toFixed(1)} Z" fill="${col}"/>`;
        }

        // Legend
        const ly = 10 + idx * 14;
        svg += `<rect x="${w-130}" y="${ly}" width="8" height="8" rx="1" fill="${col}"/>`;
        svg += `<text x="${w-118}" y="${ly+8}" fill="#ccc" font-size="9" font-family="sans-serif">${d.label} (${(pct*100).toFixed(0)}%)</text>`;

        angle = endAngle;
    });

    svg += '</svg>';
    return svg;
}


// =====================================================================
// HTML REPORT BUILDER
// =====================================================================

function _rptBuildHTML(s) {
    const sections = _rptBuildSections(s);

    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PowerBox Diagnostic Report — ${_rptFmtTime(s.now)}</title>
<style>
${_rptHTMLStyles()}
</style>
</head>
<body>
<div class="rpt-layout">
    <nav class="rpt-sidebar" id="rpt-sidebar">
        <div class="rpt-sidebar-header">
            <span class="rpt-sidebar-logo">⚡</span> Diagnostic Report
        </div>
        <div class="rpt-sidebar-nav">
            ${sections.map((sec, i) => `<a href="#sec-${i}" class="rpt-nav-item" onclick="rptScrollTo(event,'sec-${i}')">${sec.badge} ${sec.title}</a>`).join('\n            ')}
        </div>
        <div class="rpt-sidebar-actions">
            <button onclick="rptExpandAll()">▼ Expand All</button>
            <button onclick="rptCollapseAll()">▶ Collapse All</button>
            <button onclick="window.print()">🖨 Print</button>
        </div>
    </nav>
    <main class="rpt-main">
        <div class="rpt-header">
            <div class="rpt-header-top">
                <div>
                    <h1>⚡ PowerBox Diagnostic Report</h1>
                    <div class="rpt-header-meta">
                        ${s.fw !== '---' ? `FW: ${s.fw}` : ''} ${s.sn !== '---' ? `| SN: ${s.sn}` : ''} ${s.board !== '---' ? `| Board: ${s.board}` : ''}
                        | Meter: ${s.meter} | Mode: ${s.mode}
                    </div>
                </div>
                <div class="rpt-verdict rpt-verdict-${s.verdict.cls}">
                    <span class="rpt-verdict-icon">${s.verdict.icon}</span>
                    <span>${s.verdict.text}</span>
                </div>
            </div>
            <div class="rpt-header-stats">
                <div class="rpt-stat-card"><div class="rpt-stat-label">Session</div><div class="rpt-stat-value">${_rptFmtDuration(s.sessionDuration)}</div></div>
                <div class="rpt-stat-card"><div class="rpt-stat-label">Messages</div><div class="rpt-stat-value">${s.totalMsgs.toLocaleString()}</div></div>
                <div class="rpt-stat-card"><div class="rpt-stat-label">Faults</div><div class="rpt-stat-value ${s.faultCount>0?'rpt-text-red':''}">${s.faultCount}</div></div>
                <div class="rpt-stat-card"><div class="rpt-stat-label">CRC Errors</div><div class="rpt-stat-value ${s.crcErrors>0?'rpt-text-amber':''}">${s.crcErrors}</div></div>
                <div class="rpt-stat-card"><div class="rpt-stat-label">Max Power</div><div class="rpt-stat-value">${(s.maxPower/1000).toFixed(2)} kW</div></div>
                <div class="rpt-stat-card"><div class="rpt-stat-label">Generated</div><div class="rpt-stat-value">${s.now.toLocaleString()}</div></div>
            </div>
        </div>

        ${sections.map((sec, i) => `
        <div class="rpt-section ${i < 2 ? 'open' : ''}" id="sec-${i}">
            <div class="rpt-section-header" onclick="this.parentElement.classList.toggle('open')">
                <span class="rpt-section-arrow">▶</span>
                <span class="rpt-section-num">${i+1}</span>
                <span class="rpt-section-title">${sec.title}</span>
                <span class="rpt-section-badge">${sec.badge}</span>
            </div>
            <div class="rpt-section-body">${sec.html}</div>
        </div>`).join('\n')}

        <div class="rpt-footer">
            PowerBox Diagnostic Sniffer v20.3 — Report generated ${s.now.toISOString()}
        </div>
    </main>
</div>

${'<'+'script>'}
function rptScrollTo(e, id) {
    e.preventDefault();
    const el = document.getElementById(id);
    if (el) {
        el.classList.add('open');
        el.scrollIntoView({behavior:'smooth', block:'start'});
    }
}
function rptExpandAll() { document.querySelectorAll('.rpt-section').forEach(s => s.classList.add('open')); }
function rptCollapseAll() { document.querySelectorAll('.rpt-section').forEach(s => s.classList.remove('open')); }
// Scroll-spy: highlight active nav item
const rptObserver = new IntersectionObserver(entries => {
    entries.forEach(e => {
        if (e.isIntersecting) {
            document.querySelectorAll('.rpt-nav-item').forEach(a => a.classList.remove('active'));
            const link = document.querySelector('.rpt-nav-item[href="#'+e.target.id+'"]');
            if (link) link.classList.add('active');
        }
    });
}, {threshold: 0.2});
document.querySelectorAll('.rpt-section').forEach(s => rptObserver.observe(s));
${'</'+'script>'}
</body>
</html>`;
}


// ── HTML Styles ──
function _rptHTMLStyles() {
    return `
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0d1117; color: #c9d1d9; line-height: 1.5; }

.rpt-layout { display: flex; min-height: 100vh; }

/* Sidebar */
.rpt-sidebar { width: 220px; background: #161b22; border-right: 1px solid #30363d; position: fixed; top: 0; left: 0; height: 100vh; display: flex; flex-direction: column; z-index: 10; }
.rpt-sidebar-header { padding: 16px; font-weight: 700; font-size: 14px; color: #58a6ff; border-bottom: 1px solid #30363d; }
.rpt-sidebar-logo { font-size: 18px; }
.rpt-sidebar-nav { flex: 1; overflow-y: auto; padding: 8px 0; }
.rpt-nav-item { display: block; padding: 6px 16px; color: #8b949e; text-decoration: none; font-size: 12px; border-left: 3px solid transparent; transition: all 0.15s; cursor: pointer; }
.rpt-nav-item:hover { color: #c9d1d9; background: rgba(88,166,255,0.08); }
.rpt-nav-item.active { color: #58a6ff; border-left-color: #58a6ff; background: rgba(88,166,255,0.1); }
.rpt-sidebar-actions { padding: 12px; border-top: 1px solid #30363d; display: flex; flex-direction: column; gap: 6px; }
.rpt-sidebar-actions button { background: #21262d; border: 1px solid #30363d; color: #c9d1d9; padding: 6px; border-radius: 4px; cursor: pointer; font-size: 11px; }
.rpt-sidebar-actions button:hover { background: #30363d; }

/* Main */
.rpt-main { flex: 1; margin-left: 220px; padding: 24px; max-width: 960px; }

/* Header */
.rpt-header { margin-bottom: 24px; }
.rpt-header-top { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px; }
.rpt-header h1 { font-size: 22px; color: #f0f6fc; margin-bottom: 4px; }
.rpt-header-meta { font-size: 11px; color: #8b949e; font-family: monospace; }
.rpt-verdict { padding: 10px 20px; border-radius: 8px; font-weight: 700; font-size: 18px; display: flex; align-items: center; gap: 8px; }
.rpt-verdict-pass { background: rgba(16,185,129,0.15); color: #34d399; border: 1px solid rgba(16,185,129,0.3); }
.rpt-verdict-warn { background: rgba(245,158,11,0.15); color: #fbbf24; border: 1px solid rgba(245,158,11,0.3); }
.rpt-verdict-fail { background: rgba(239,68,68,0.15); color: #f87171; border: 1px solid rgba(239,68,68,0.3); }
.rpt-verdict-icon { font-size: 24px; }

/* Stat cards */
.rpt-header-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; }
.rpt-stat-card { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 10px 14px; }
.rpt-stat-label { font-size: 10px; color: #8b949e; text-transform: uppercase; letter-spacing: 0.5px; }
.rpt-stat-value { font-size: 16px; font-weight: 600; color: #f0f6fc; font-family: 'SF Mono', 'Fira Code', monospace; }
.rpt-text-red { color: #f87171 !important; }
.rpt-text-amber { color: #fbbf24 !important; }
.rpt-text-green { color: #34d399 !important; }

/* Accordion sections */
.rpt-section { background: #161b22; border: 1px solid #30363d; border-radius: 8px; margin-bottom: 8px; overflow: hidden; }
.rpt-section-header { display: flex; align-items: center; gap: 10px; padding: 12px 16px; cursor: pointer; user-select: none; transition: background 0.15s; }
.rpt-section-header:hover { background: rgba(88,166,255,0.05); }
.rpt-section-arrow { font-size: 10px; color: #484f58; transition: transform 0.2s; width: 12px; }
.rpt-section.open .rpt-section-arrow { transform: rotate(90deg); }
.rpt-section-num { background: #21262d; color: #8b949e; font-size: 10px; font-weight: 700; width: 22px; height: 22px; display: flex; align-items: center; justify-content: center; border-radius: 4px; }
.rpt-section-title { flex: 1; font-weight: 600; font-size: 14px; color: #f0f6fc; }
.rpt-section-badge { font-size: 12px; }
.rpt-section-body { display: none; padding: 16px; border-top: 1px solid #30363d; }
.rpt-section.open .rpt-section-body { display: block; }

/* Tables */
.rpt-table { width: 100%; border-collapse: collapse; font-size: 12px; margin: 8px 0; }
.rpt-table th { text-align: left; padding: 6px 10px; background: #21262d; color: #8b949e; font-weight: 600; font-size: 10px; text-transform: uppercase; letter-spacing: 0.5px; border-bottom: 1px solid #30363d; }
.rpt-table td { padding: 6px 10px; border-bottom: 1px solid #21262d; font-family: 'SF Mono', monospace; font-size: 11px; }
.rpt-table tr:hover td { background: rgba(88,166,255,0.04); }
.rpt-table .rpt-pass { color: #34d399; }
.rpt-table .rpt-warn { color: #fbbf24; }
.rpt-table .rpt-fail { color: #f87171; }

/* Misc */
.rpt-subtitle { font-size: 13px; font-weight: 600; color: #c9d1d9; margin: 16px 0 8px; padding-bottom: 4px; border-bottom: 1px solid #21262d; }
.rpt-card-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin: 8px 0; }
.rpt-mini-card { background: #0d1117; border: 1px solid #21262d; border-radius: 6px; padding: 10px; }
.rpt-mini-card .rpt-mc-label { font-size: 10px; color: #8b949e; }
.rpt-mini-card .rpt-mc-value { font-size: 15px; font-weight: 600; font-family: monospace; color: #f0f6fc; }
.rpt-rec { padding: 8px 12px; margin: 4px 0; border-radius: 4px; font-size: 12px; border-left: 3px solid; }
.rpt-rec-pass { background: rgba(16,185,129,0.08); border-color: #34d399; color: #34d399; }
.rpt-rec-warn { background: rgba(245,158,11,0.08); border-color: #fbbf24; color: #fbbf24; }
.rpt-rec-fail { background: rgba(239,68,68,0.08); border-color: #f87171; color: #f87171; }
.rpt-rec-info { background: rgba(88,166,255,0.08); border-color: #58a6ff; color: #58a6ff; }
.rpt-empty { color: #484f58; font-style: italic; font-size: 12px; padding: 12px; }
.rpt-bit-vis { margin: 8px 0; }
.rpt-sparkline { margin: 4px 0; background: #0d1117; border-radius: 4px; padding: 4px; display: inline-block; }
.rpt-footer { text-align: center; color: #484f58; font-size: 11px; padding: 24px; margin-top: 16px; border-top: 1px solid #21262d; }

/* Print */
@media print {
    body { background: #fff; color: #1a1a1a; }
    .rpt-sidebar { display: none !important; }
    .rpt-main { margin-left: 0 !important; padding: 12px; max-width: 100%; }
    .rpt-section { break-inside: avoid; }
    .rpt-section-body { display: block !important; }
    .rpt-section-arrow { display: none; }
    .rpt-header, .rpt-section { border-color: #ddd; background: #fff; }
    .rpt-stat-card, .rpt-mini-card { background: #f8f8f8; border-color: #ddd; }
    .rpt-table th { background: #f0f0f0; }
    .rpt-stat-value, .rpt-section-title, .rpt-header h1 { color: #111; }
    .rpt-verdict-pass { background: #e6f9f0; color: #0a7; border-color: #0a7; }
    .rpt-verdict-warn { background: #fff8e6; color: #b45309; border-color: #b45309; }
    .rpt-verdict-fail { background: #fde8e8; color: #c00; border-color: #c00; }
}
`;
}


// ── Build all sections ──
function _rptBuildSections(s) {
    return [
        _rptSec01SessionHeader(s),
        _rptSec02ExecSummary(s),
        _rptSec03FaultAnalysis(s),
        _rptSec04Electrical(s),
        _rptSec05PowerQuality(s),
        _rptSec06Temperature(s),
        _rptSec07FSM(s),
        _rptSec08Safety(s),
        _rptSec09CommIntegrity(s),
        _rptSec10ContactorTimeline(s),
        _rptSec11ChargingSessions(s),
        _rptSec12FaultSessions(s),
        _rptSec13Anomalies(s),
        _rptSec14Timing(s),
        _rptSec15ContactorHealth(s),
        _rptSec16Supercap(s),
        _rptSec17Protocol(s),
        _rptSec18Baseline(s),
        _rptSec19Recommendations(s),
        _rptSec20Appendix(s),
    ];
}


// ── Section 1: Session Header ──
function _rptSec01SessionHeader(s) {
    return {
        title: 'Session Header', badge: '📋',
        html: `
        <div class="rpt-card-grid">
            <div class="rpt-mini-card"><div class="rpt-mc-label">Start Time</div><div class="rpt-mc-value">${s.sessionStart.toLocaleString()}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">End Time</div><div class="rpt-mc-value">${s.now.toLocaleString()}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Duration</div><div class="rpt-mc-value">${_rptFmtDuration(s.sessionDuration)}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Firmware</div><div class="rpt-mc-value">${s.fw}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Serial #</div><div class="rpt-mc-value">${s.sn}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Board Rev</div><div class="rpt-mc-value">${s.board}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Meter Type</div><div class="rpt-mc-value">${s.meter}</div></div>
            <div class="rpt-mini-card"><div class="rpt-mc-label">Mode</div><div class="rpt-mc-value">${s.mode}</div></div>
        </div>`
    };
}


// ── Section 2: Executive Summary ──
function _rptSec02ExecSummary(s) {
    const items = [
        {label:'Messages', value: s.totalMsgs.toLocaleString() + ` (${s.msgRate} msg/s)`, status: 'pass'},
        {label:'Faults', value: s.faultCount, status: s.faultCount > 0 ? 'fail' : 'pass'},
        {label:'CRC Errors', value: `${s.crcErrors}/${s.crcOk+s.crcErrors} (${s.crcRate.toFixed(3)}%)`, status: s.crcRate > 1 ? 'fail' : s.crcRate > _rptSpec.crcRateMax ? 'warn' : 'pass'},
        {label:'Max Temp', value: `${_rptFmtNum(Math.max(s.t1.max,s.t2.max))}°C`, status: Math.max(s.t1.max,s.t2.max) > _rptSpec.t1Max ? 'fail' : Math.max(s.t1.max,s.t2.max) > _rptSpec.t1Max*0.85 ? 'warn' : 'pass'},
        {label:'Voltage', value: `${_rptFmtNum(s.vL1.min)}–${_rptFmtNum(s.vL1.max)}V`, status: (s.vL1.max > _rptSpec.vMax || (s.vL1.min > 0 && s.vL1.min < _rptSpec.vMin)) ? 'warn' : 'pass'},
        {label:'Peak Power', value: `${(s.maxPower/1000).toFixed(2)} kW`, status: 'pass'},
        {label:'Supercap', value: `${_rptFmtNum(s.sc.min)}–${_rptFmtNum(s.sc.max)}V`, status: s.sc.min < _rptSpec.scMin ? 'fail' : s.sc.min < _rptSpec.scNom*0.85 ? 'warn' : 'pass'},
        {label:'Anomalies', value: s.anomalies.length, status: s.anomalies.length > 10 ? 'warn' : s.anomalies.length > 0 ? 'warn' : 'pass'},
    ];
    const badge = s.verdict.icon;
    const html = `
    <div class="rpt-card-grid">
        ${items.map(it => `<div class="rpt-mini-card"><div class="rpt-mc-label">${it.label}</div><div class="rpt-mc-value rpt-${it.status}">${it.value}</div></div>`).join('')}
    </div>`;
    return {title: 'Executive Summary', badge, html};
}


// ── Section 3: Fault Analysis ──
function _rptSec03FaultAnalysis(s) {
    const badge = s.faultCount > 0 ? '⚠️' : '✅';
    const bitsEverSet = s.faultSessions.reduce((acc, f) => acc | (f.bits || 0), 0) | (s.live.faultBits || 0);
    const activeBits = _rptFaultBits.filter(b => bitsEverSet & b.mask).map(b => b.name).join(', ') || 'None';

    let html = `
    <div class="rpt-subtitle">Fault Register (32-bit)</div>
    <div class="rpt-bit-vis">${_rptSvgFaultBits(bitsEverSet)}</div>
    <p style="font-size:11px;color:#8b949e;">Bits set during session: <strong style="color:#f87171">${activeBits}</strong></p>

    <div class="rpt-subtitle">Fault LED Summary</div>
    <table class="rpt-table">
        <tr><th>Type</th><th>Mask</th><th>Triggered</th></tr>
        ${_rptFaultBits.map(b => `<tr><td>${b.name}</td><td style="font-family:monospace">0x${b.mask.toString(16).toUpperCase()}</td><td class="${(bitsEverSet & b.mask) ? 'rpt-fail' : 'rpt-pass'}">${(bitsEverSet & b.mask) ? '● YES' : '○ No'}</td></tr>`).join('')}
    </table>

    <div class="rpt-subtitle">Current State</div>
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Fault Code</div><div class="rpt-mc-value">${s.live.faultCode ? '0x'+s.live.faultCode.toString(16).toUpperCase() : '0x00'}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Fault Name</div><div class="rpt-mc-value">${s.live.faultName}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Active Bits</div><div class="rpt-mc-value">0x${(s.live.faultBits||0).toString(16).toUpperCase().padStart(8,'0')}</div></div>
    </div>`;
    return {title: 'Fault Analysis', badge, html};
}


// ── Section 4: Electrical Summary ──
function _rptSec04Electrical(s) {
    function row(label, st, unit, specMin, specMax) {
        const vOk = (!specMin || st.min >= specMin) && (!specMax || st.max <= specMax);
        return `<tr><td>${label}</td><td>${_rptFmtNum(st.min)}</td><td>${_rptFmtNum(st.max)}</td><td>${_rptFmtNum(st.avg)}</td><td>${st.count}</td><td>${unit}</td><td class="${vOk?'rpt-pass':'rpt-warn'}">${vOk?'✓':'⚠'}</td></tr>`;
    }
    const html = `
    <table class="rpt-table">
        <tr><th>Metric</th><th>Min</th><th>Max</th><th>Avg</th><th>Samples</th><th>Unit</th><th>Status</th></tr>
        ${row('Voltage L1', s.vL1, 'V', _rptSpec.vMin, _rptSpec.vMax)}
        ${row('Voltage L2', s.vL2, 'V', _rptSpec.vMin, _rptSpec.vMax)}
        ${row('Voltage L3', s.vL3, 'V', _rptSpec.vMin, _rptSpec.vMax)}
        ${row('Current L1', s.iL1, 'A')}
        ${row('Current L2', s.iL2, 'A')}
        ${row('Current L3', s.iL3, 'A')}
        ${row('Power Total', s.pTotal, 'W')}
        ${row('Power L1', s.pL1, 'W')}
        ${row('Power L2', s.pL2, 'W')}
        ${row('Power L3', s.pL3, 'W')}
    </table>
    <div class="rpt-subtitle">Voltage Trend</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufV.x, s.bufV.l1, 700, 60, '#3b82f6', 'V_L1')}</div>
    <div class="rpt-subtitle">Current Trend</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufI.x, s.bufI.l1, 700, 60, '#f59e0b', 'I_L1')}</div>
    <div class="rpt-subtitle">Power Trend</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufP.x, s.bufP.total, 700, 60, '#10b981', 'P_total')}</div>`;
    return {title: 'Electrical Summary', badge: '⚡', html};
}


// ── Section 5: Power Quality ──
function _rptSec05PowerQuality(s) {
    const pf = s.live.pf;
    const freq = s.live.freq;
    const pfOk = pf[0] >= _rptSpec.pfMin || pf[0] === 0;
    const freqOk = freq >= _rptSpec.fMin && freq <= _rptSpec.fMax;

    const html = `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Power Factor (total)</div><div class="rpt-mc-value ${pfOk?'rpt-pass':'rpt-warn'}">${_rptFmtNum(pf[0],3)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">PF L1</div><div class="rpt-mc-value">${_rptFmtNum(pf[1],3)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">PF L2</div><div class="rpt-mc-value">${_rptFmtNum(pf[2],3)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">PF L3</div><div class="rpt-mc-value">${_rptFmtNum(pf[3],3)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Frequency</div><div class="rpt-mc-value ${freqOk?'rpt-pass':'rpt-warn'}">${_rptFmtNum(freq,2)} Hz</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Reactive Power</div><div class="rpt-mc-value">${_rptFmtNum(s.live.q?.[0])} var</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Apparent Power</div><div class="rpt-mc-value">${_rptFmtNum(s.live.s?.[0])} VA</div></div>
    </div>`;
    return {title: 'Power Quality', badge: freqOk && pfOk ? '✅' : '⚠️', html};
}


// ── Section 6: Temperature Report ──
function _rptSec06Temperature(s) {
    const t1Ok = s.t1.max <= _rptSpec.t1Max;
    const t2Ok = s.t2.max <= _rptSpec.t2Max;
    const badge = t1Ok && t2Ok ? '✅' : '🔥';
    const html = `
    <table class="rpt-table">
        <tr><th>Sensor</th><th>Min</th><th>Max</th><th>Avg</th><th>Limit</th><th>Headroom</th><th>Status</th></tr>
        <tr><td>T1 (Board)</td><td>${_rptFmtNum(s.t1.min)}°C</td><td>${_rptFmtNum(s.t1.max)}°C</td><td>${_rptFmtNum(s.t1.avg)}°C</td><td>${_rptSpec.t1Max}°C</td><td>${_rptFmtNum(_rptSpec.t1Max-s.t1.max)}°C</td><td class="${t1Ok?'rpt-pass':'rpt-fail'}">${t1Ok?'✓':'✗'}</td></tr>
        <tr><td>T2 (Connector)</td><td>${_rptFmtNum(s.t2.min)}°C</td><td>${_rptFmtNum(s.t2.max)}°C</td><td>${_rptFmtNum(s.t2.avg)}°C</td><td>${_rptSpec.t2Max}°C</td><td>${_rptFmtNum(_rptSpec.t2Max-s.t2.max)}°C</td><td class="${t2Ok?'rpt-pass':'rpt-fail'}">${t2Ok?'✓':'✗'}</td></tr>
    </table>
    <div class="rpt-subtitle">Temperature Trend</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufT.x, s.bufT.t1, 700, 60, '#ef4444', 'T1')}</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufT.x, s.bufT.t2, 700, 60, '#f97316', 'T2')}</div>`;
    return {title: 'Temperature Report', badge, html};
}


// ── Section 7: FSM State Analysis ──
function _rptSec07FSM(s) {
    const fa = s.fsmAnalysis;
    const totalTime = Object.values(fa.timeInState).reduce((a,b)=>a+b.total, 0) || 1;
    const pieData = Object.entries(fa.timeInState).map(([name, d]) => ({label: name, value: d.total}));

    const html = `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total State Changes</div><div class="rpt-mc-value">${fa.totalChanges}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Longest Continuous</div><div class="rpt-mc-value">${fa.longestState?.name || '---'} (${_rptFmtDuration(fa.longestState?.dur||0)})</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Current State</div><div class="rpt-mc-value">${s.live.fsm}</div></div>
    </div>

    <div class="rpt-subtitle">Time in State</div>
    <div style="display:flex;gap:20px;flex-wrap:wrap;">
        <div>${_rptSvgPie(pieData, 280, 200)}</div>
        <div style="flex:1">
            <table class="rpt-table">
                <tr><th>State</th><th>Time</th><th>%</th><th>Count</th><th>Max</th></tr>
                ${Object.entries(fa.timeInState).sort((a,b)=>b[1].total-a[1].total).map(([name,d]) =>
                    `<tr><td>${name}</td><td>${_rptFmtDuration(d.total)}</td><td>${(d.total/totalTime*100).toFixed(1)}%</td><td>${d.count}</td><td>${_rptFmtDuration(d.max)}</td></tr>`
                ).join('')}
            </table>
        </div>
    </div>

    <div class="rpt-subtitle">Transitions</div>
    <table class="rpt-table">
        <tr><th>Transition</th><th>Count</th></tr>
        ${fa.transitions.slice(0,20).map(t => `<tr><td>${t.key}</td><td>${t.count}</td></tr>`).join('')}
    </table>`;
    return {title: 'FSM State Analysis', badge: '⚙️', html};
}


// ── Section 8: Safety & Protection ──
function _rptSec08Safety(s) {
    const rcmOk = s.live.rcm < _rptSpec.rcmMax;
    const html = `
    <table class="rpt-table">
        <tr><th>System</th><th>Value</th><th>Status</th></tr>
        <tr><td>IMD State</td><td>${s.live.imdName} (${s.live.imd})</td><td class="${s.live.imd<=1?'rpt-pass':'rpt-warn'}">${s.live.imd<=1?'✓':'⚠'}</td></tr>
        <tr><td>RCM Value</td><td>${_rptFmtNum(s.live.rcm)} mA</td><td class="${rcmOk?'rpt-pass':'rpt-fail'}">${rcmOk?'✓':'✗'}</td></tr>
        <tr><td>Proximity</td><td>${s.live.proxName} (${s.live.prox})</td><td>ℹ️</td></tr>
        <tr><td>Socket Lock</td><td>State ${s.live.lockState}</td><td>ℹ️</td></tr>
        <tr><td>Lock Sense</td><td>${s.live.lockSense ? 'Enabled' : 'Disabled'}</td><td>ℹ️</td></tr>
        <tr><td>Relay Weld L1/N</td><td>${s.live.relayWeld[0]?'DETECTED':'Clear'}</td><td class="${s.live.relayWeld[0]?'rpt-fail':'rpt-pass'}">${s.live.relayWeld[0]?'✗':'✓'}</td></tr>
        <tr><td>Relay Weld L2/L3</td><td>${s.live.relayWeld[1]?'DETECTED':'Clear'}</td><td class="${s.live.relayWeld[1]?'rpt-fail':'rpt-pass'}">${s.live.relayWeld[1]?'✗':'✓'}</td></tr>
        <tr><td>Contactor L1/N</td><td>${s.live.contL1?'CLOSED':'Open'}</td><td>ℹ️</td></tr>
        <tr><td>Contactor L2/L3</td><td>${s.live.contL2?'CLOSED':'Open'}</td><td>ℹ️</td></tr>
    </table>`;
    const hasIssue = !rcmOk || s.live.relayWeld[0] || s.live.relayWeld[1];
    return {title: 'Safety & Protection', badge: hasIssue ? '⚠️' : '🛡️', html};
}


// ── Section 9: Communication Integrity ──
function _rptSec09CommIntegrity(s) {
    const crcOk = s.crcRate <= _rptSpec.crcRateMax;
    const html = `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">TX Frames</div><div class="rpt-mc-value">${s.debugRawTxCount}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">RX Frames</div><div class="rpt-mc-value">${s.debugRawRxCount}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">CRC OK</div><div class="rpt-mc-value rpt-pass">${s.crcOk}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">CRC Errors</div><div class="rpt-mc-value ${s.crcErrors>0?'rpt-fail':''}">${s.crcErrors}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Error Rate</div><div class="rpt-mc-value ${crcOk?'rpt-pass':'rpt-fail'}">${s.crcRate.toFixed(4)}%</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Msg Rate</div><div class="rpt-mc-value">${s.msgRate} msg/s</div></div>
    </div>
    <div class="rpt-subtitle">CRC Error Events</div>
    ${s.events.filter(e=>e.text.includes('CRC')).length > 0 ?
        `<table class="rpt-table"><tr><th>Time</th><th>Detail</th></tr>
        ${s.events.filter(e=>e.text.includes('CRC')).slice(0,20).map(e => `<tr><td>${_rptFmtTime(e.ts)}</td><td>${e.text}</td></tr>`).join('')}</table>` :
        '<div class="rpt-empty">No CRC errors recorded</div>'}`;
    return {title: 'Communication Integrity', badge: crcOk ? '✅' : '⚠️', html};
}


// ── Section 10: Contactor & Timeline ──
function _rptSec10ContactorTimeline(s) {
    const ch = s.contactorHealth;
    const html = `
    <table class="rpt-table">
        <tr><th>Contactor</th><th>Cycles</th><th>Total ON</th><th>Bounces</th></tr>
        <tr><td>L1/N</td><td>${ch.c1.cycles}</td><td>${_rptFmtDuration(ch.c1.totalOn)}</td><td class="${ch.c1.bounces>0?'rpt-warn':''}">${ch.c1.bounces}</td></tr>
        <tr><td>L2/L3</td><td>${ch.c2.cycles}</td><td>${_rptFmtDuration(ch.c2.totalOn)}</td><td class="${ch.c2.bounces>0?'rpt-warn':''}">${ch.c2.bounces}</td></tr>
    </table>

    <div class="rpt-subtitle">FSM Timeline (${s.timelineFsm.length} transitions)</div>
    <table class="rpt-table">
        <tr><th>#</th><th>Time</th><th>State</th></tr>
        ${s.timelineFsm.slice(0,50).map((e,i) => `<tr><td>${i+1}</td><td>${_rptFmtTime(e.ts)}</td><td>${e.name}</td></tr>`).join('')}
    </table>
    ${s.timelineFsm.length > 50 ? '<div class="rpt-empty">...truncated (showing first 50)</div>' : ''}`;
    return {title: 'Contactor & Timeline', badge: '📊', html};
}


// ── Section 11: Charging Sessions ──
function _rptSec11ChargingSessions(s) {
    const cs = s.chargeSessions;
    const badge = cs.length > 0 ? '🔌' : '—';
    const totalEnergy = cs.reduce((a,c) => a + (c.energy||0), 0);
    const totalDur = cs.reduce((a,c) => a + (c.duration||0), 0);

    const html = cs.length === 0 ? '<div class="rpt-empty">No charging sessions detected during this session</div>' : `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Sessions</div><div class="rpt-mc-value">${cs.length}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Charge Time</div><div class="rpt-mc-value">${_rptFmtDuration(totalDur)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Energy</div><div class="rpt-mc-value">${totalEnergy.toFixed(2)} kWh</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Interrupted</div><div class="rpt-mc-value ${cs.filter(c=>c.result==='INTERRUPTED').length>0?'rpt-warn':''}">${cs.filter(c=>c.result==='INTERRUPTED').length}</div></div>
    </div>
    <table class="rpt-table">
        <tr><th>#</th><th>Start</th><th>Duration</th><th>Energy</th><th>Peak kW</th><th>Avg kW</th><th>Avg I</th><th>V Range</th><th>Peak T</th><th>Result</th></tr>
        ${cs.map((c,i) => `<tr>
            <td>${i+1}</td>
            <td>${_rptFmtTime(c.start)}</td>
            <td>${_rptFmtDuration(c.duration)}</td>
            <td>${(c.energy||0).toFixed(2)} kWh</td>
            <td>${(c.peakPower/1000).toFixed(2)}</td>
            <td>${(c.avgPower/1000).toFixed(2)}</td>
            <td>${_rptFmtNum(c.avgI)} A</td>
            <td>${_rptFmtNum(c.vRange.min)}–${_rptFmtNum(c.vRange.max)} V</td>
            <td>${_rptFmtNum(c.peakTemp)}°C</td>
            <td class="${c.result==='COMPLETE'||c.result==='ACTIVE'?'rpt-pass':'rpt-fail'}">${c.result}</td>
        </tr>`).join('')}
    </table>`;
    return {title: 'Charging Sessions', badge, html};
}


// ── Section 12: Fault Sessions ──
function _rptSec12FaultSessions(s) {
    const fs = s.faultSessions;
    const badge = fs.length > 0 ? '❌' : '✅';
    const totalDown = fs.reduce((a,f) => a + (f.duration||0), 0);

    const html = fs.length === 0 ? '<div class="rpt-empty">No fault events during this session — system operated fault-free</div>' : `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Faults</div><div class="rpt-mc-value rpt-fail">${fs.length}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Unique Codes</div><div class="rpt-mc-value">${new Set(fs.map(f=>f.codeName)).size}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Downtime</div><div class="rpt-mc-value">${_rptFmtDuration(totalDown)}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">MTBF</div><div class="rpt-mc-value">${fs.length>1 ? _rptFmtDuration((s.sessionDuration-totalDown)/(fs.length)) : '---'}</div></div>
    </div>
    <table class="rpt-table">
        <tr><th>#</th><th>Time</th><th>Code</th><th>Name</th><th>Severity</th><th>Duration</th><th>FSM Path</th><th>Context</th><th>Recovery</th></tr>
        ${fs.map((f,i) => `<tr>
            <td>${i+1}</td>
            <td>${_rptFmtTime(f.start)}</td>
            <td style="font-family:monospace">${f.code ? '0x'+f.code.toString(16).toUpperCase() : '---'}</td>
            <td>${f.codeName || '---'}</td>
            <td class="${f.severity==='non-recoverable'?'rpt-fail':f.severity==='user-resettable'?'rpt-warn':'rpt-pass'}">${f.severity}</td>
            <td>${_rptFmtDuration(f.duration)}</td>
            <td style="font-size:10px">${f.fsmBefore} → ${f.path.join(' → ')}</td>
            <td style="font-size:10px">V=${_rptFmtNum(f.context?.v?.[0])} I=${_rptFmtNum(f.context?.i?.[0])} T=${_rptFmtNum(f.context?.t1)}°C</td>
            <td class="${f.recovered?'rpt-pass':'rpt-fail'}">${f.recovered ? '✓ → '+f.fsmAfter : '✗ Active'}</td>
        </tr>`).join('')}
    </table>`;
    return {title: 'Fault Sessions', badge, html};
}


// ── Section 13: Anomaly Detection ──
function _rptSec13Anomalies(s) {
    const an = s.anomalies;
    const badge = an.length > 0 ? '⚠️' : '✅';
    const html = an.length === 0 ? '<div class="rpt-empty">No anomalies detected during this session</div>' : `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Anomalies</div><div class="rpt-mc-value">${an.length}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">High Severity</div><div class="rpt-mc-value rpt-fail">${an.filter(a=>a.severity==='high').length}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Medium</div><div class="rpt-mc-value rpt-warn">${an.filter(a=>a.severity==='medium').length}</div></div>
    </div>
    <table class="rpt-table">
        <tr><th>#</th><th>Time</th><th>Type</th><th>Severity</th><th>Detail</th></tr>
        ${an.slice(0,50).map((a,i) => `<tr>
            <td>${i+1}</td>
            <td>${_rptFmtTime(a.ts)}</td>
            <td>${a.type}</td>
            <td class="${a.severity==='high'?'rpt-fail':'rpt-warn'}">${a.severity}</td>
            <td style="font-size:10px">${a.detail}</td>
        </tr>`).join('')}
    </table>
    ${an.length > 50 ? '<div class="rpt-empty">...showing first 50 of ' + an.length + '</div>' : ''}`;
    return {title: 'Anomaly Detection', badge, html};
}


// ── Section 14: Timing Analysis ──
function _rptSec14Timing(s) {
    const fa = s.fsmAnalysis;
    // Transitional states timing
    const transitional = ['IMD_I','IMD_T','WELD','W_NRM','IMD_M'];
    const html = `
    <div class="rpt-subtitle">Transitional State Duration</div>
    <table class="rpt-table">
        <tr><th>State</th><th>Count</th><th>Avg</th><th>Min</th><th>Max</th><th>Status</th></tr>
        ${transitional.map(name => {
            const d = fa.timeInState[name];
            if (!d) return `<tr><td>${name}</td><td>0</td><td>---</td><td>---</td><td>---</td><td class="rpt-pass">Not entered</td></tr>`;
            const stuck = d.max > 60000;
            return `<tr><td>${name}</td><td>${d.count}</td><td>${_rptFmtDuration(d.total/d.count)}</td><td>${_rptFmtDuration(d.min)}</td><td>${_rptFmtDuration(d.max)}</td><td class="${stuck?'rpt-warn':'rpt-pass'}">${stuck?'⚠ Possible stuck':'✓'}</td></tr>`;
        }).join('')}
    </table>

    <div class="rpt-subtitle">Message Cadence</div>
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Avg Msg Rate</div><div class="rpt-mc-value">${s.msgRate} msg/s</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Total Messages</div><div class="rpt-mc-value">${s.totalMsgs}</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Session Duration</div><div class="rpt-mc-value">${_rptFmtDuration(s.sessionDuration)}</div></div>
    </div>`;
    return {title: 'Timing Analysis', badge: '⏱️', html};
}


// ── Section 15: Contactor Health ──
function _rptSec15ContactorHealth(s) {
    const ch = s.contactorHealth;
    const hasBounce = ch.c1.bounces > 0 || ch.c2.bounces > 0;
    const html = `
    <table class="rpt-table">
        <tr><th>Metric</th><th>L1/N</th><th>L2/L3</th><th>Status</th></tr>
        <tr><td>ON/OFF Cycles</td><td>${ch.c1.cycles}</td><td>${ch.c2.cycles}</td><td class="rpt-pass">ℹ️</td></tr>
        <tr><td>Total ON Time</td><td>${_rptFmtDuration(ch.c1.totalOn)}</td><td>${_rptFmtDuration(ch.c2.totalOn)}</td><td class="rpt-pass">ℹ️</td></tr>
        <tr><td>Bounces (<500ms)</td><td class="${ch.c1.bounces>0?'rpt-warn':''}">${ch.c1.bounces}</td><td class="${ch.c2.bounces>0?'rpt-warn':''}">${ch.c2.bounces}</td><td class="${hasBounce?'rpt-warn':'rpt-pass'}">${hasBounce?'⚠':'✓'}</td></tr>
        <tr><td>Weld Detected</td><td class="${s.live.relayWeld[0]?'rpt-fail':'rpt-pass'}">${s.live.relayWeld[0]?'YES':'No'}</td><td class="${s.live.relayWeld[1]?'rpt-fail':'rpt-pass'}">${s.live.relayWeld[1]?'YES':'No'}</td><td class="${(s.live.relayWeld[0]||s.live.relayWeld[1])?'rpt-fail':'rpt-pass'}">${(s.live.relayWeld[0]||s.live.relayWeld[1])?'✗':'✓'}</td></tr>
        <tr><td>Asymmetric (C1 vs C2)</td><td colspan="2">${ch.c1.cycles>0&&ch.c2.cycles===0?'Single-phase detected':'Balanced'}</td><td class="${ch.c1.cycles>0&&ch.c2.cycles===0?'rpt-warn':'rpt-pass'}">${ch.c1.cycles>0&&ch.c2.cycles===0?'⚠':'✓'}</td></tr>
    </table>`;
    return {title: 'Contactor Health', badge: hasBounce ? '⚠️' : '✅', html};
}


// ── Section 16: Supercap & Power Supply ──
function _rptSec16Supercap(s) {
    const scOk = s.sc.min >= _rptSpec.scMin;
    const html = `
    <div class="rpt-card-grid">
        <div class="rpt-mini-card"><div class="rpt-mc-label">Min Voltage</div><div class="rpt-mc-value ${scOk?'rpt-pass':'rpt-fail'}">${_rptFmtNum(s.sc.min)} V</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Max Voltage</div><div class="rpt-mc-value">${_rptFmtNum(s.sc.max)} V</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Avg Voltage</div><div class="rpt-mc-value">${_rptFmtNum(s.sc.avg)} V</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Nominal</div><div class="rpt-mc-value">${_rptSpec.scNom} V</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Min Threshold</div><div class="rpt-mc-value">${_rptSpec.scMin} V</div></div>
        <div class="rpt-mini-card"><div class="rpt-mc-label">Brownout Events</div><div class="rpt-mc-value ${s.anomalies.filter(a=>a.type==='Supercap Brownout').length>0?'rpt-fail':''}">${s.anomalies.filter(a=>a.type==='Supercap Brownout').length}</div></div>
    </div>
    <div class="rpt-subtitle">Supercap Voltage Trend</div>
    <div class="rpt-sparkline">${_rptSvgSparkline(s.bufSC.x, s.bufSC.v, 700, 60, '#8b5cf6', 'SC')}</div>`;
    return {title: 'Supercap & Power Supply', badge: scOk ? '🔋' : '⚠️', html};
}


// ── Section 17: Protocol Health ──
function _rptSec17Protocol(s) {
    const ph = s.protocolHealth;
    const typesArr = Object.entries(ph.msgTypes).sort((a,b)=>b[1].count-a[1].count);
    const pieData = typesArr.map(([name, d]) => ({label: name, value: d.count}));
    const html = `
    <div class="rpt-subtitle">Message Type Distribution</div>
    <div style="display:flex;gap:20px;flex-wrap:wrap;">
        <div>${_rptSvgPie(pieData, 250, 200)}</div>
        <div style="flex:1">
            <table class="rpt-table">
                <tr><th>Type</th><th>Count</th><th>RX</th><th>TX</th><th>CRC Err</th></tr>
                ${typesArr.map(([name, d]) => `<tr><td>${name}</td><td>${d.count}</td><td>${d.rx}</td><td>${d.tx}</td><td class="${d.crcErrors>0?'rpt-fail':''}">${d.crcErrors}</td></tr>`).join('')}
            </table>
        </div>
    </div>

    ${ph.missingTypes.length > 0 ? `<div class="rpt-subtitle">Missing Expected Types</div>
    <div class="rpt-rec rpt-rec-warn">${ph.missingTypes.join(', ')} — never received during this session</div>` : ''}`;
    return {title: 'Protocol Health', badge: ph.missingTypes.length > 0 ? '⚠️' : '✅', html};
}


// ── Section 18: Comparison Baseline ──
function _rptSec18Baseline(s) {
    function check(label, val, min, max, unit) {
        const ok = (min == null || val >= min) && (max == null || val <= max);
        const spec = (min != null && max != null) ? `${min}–${max}` : min != null ? `≥${min}` : `≤${max}`;
        return `<tr><td>${label}</td><td>${_rptFmtNum(val)} ${unit}</td><td>${spec} ${unit}</td><td class="${ok?'rpt-pass':'rpt-fail'}">${ok?'✓ PASS':'✗ FAIL'}</td></tr>`;
    }
    const html = `
    <table class="rpt-table">
        <tr><th>Parameter</th><th>Measured</th><th>Spec / Limit</th><th>Verdict</th></tr>
        ${check('Voltage L1 min', s.vL1.min, _rptSpec.vMin, null, 'V')}
        ${check('Voltage L1 max', s.vL1.max, null, _rptSpec.vMax, 'V')}
        ${check('Frequency', s.live.freq, _rptSpec.fMin, _rptSpec.fMax, 'Hz')}
        ${check('Power Factor', s.live.pf[0], _rptSpec.pfMin, null, '')}
        ${check('RCM', s.live.rcm, null, _rptSpec.rcmMax, 'mA')}
        ${check('Temp T1 max', s.t1.max, null, _rptSpec.t1Max, '°C')}
        ${check('Temp T2 max', s.t2.max, null, _rptSpec.t2Max, '°C')}
        ${check('CRC error rate', s.crcRate, null, _rptSpec.crcRateMax, '%')}
        ${check('Supercap min', s.sc.min, _rptSpec.scMin, null, 'V')}
    </table>
    <p style="font-size:10px;color:#8b949e;margin-top:8px;">Thresholds based on IEC 61851-1 and manufacturer specifications.</p>`;
    return {title: 'Comparison Baseline', badge: '📏', html};
}


// ── Section 19: Recommendations ──
function _rptSec19Recommendations(s) {
    const recs = s.recommendations;
    const html = recs.map(r =>
        `<div class="rpt-rec rpt-rec-${r.severity}">${r.severity==='pass'?'✅':r.severity==='fail'?'❌':r.severity==='info'?'ℹ️':'⚠️'} ${r.text}</div>`
    ).join('');
    return {title: 'Recommendations', badge: '💡', html};
}


// ── Section 20: Raw Data Appendix ──
function _rptSec20Appendix(s) {
    const html = `
    <div class="rpt-subtitle">Event Log (${s.events.length} entries)</div>
    ${s.events.length > 0 ? `<table class="rpt-table">
        <tr><th>Time</th><th>Type</th><th>Detail</th></tr>
        ${s.events.slice(0,100).map(e => `<tr><td>${_rptFmtTime(e.ts)}</td><td>${e.type}</td><td style="font-size:10px">${e.text}</td></tr>`).join('')}
    </table>` : '<div class="rpt-empty">No events</div>'}

    <div class="rpt-subtitle">FSM Transitions (${s.timelineFsm.length})</div>
    ${s.timelineFsm.length > 0 ? `<table class="rpt-table">
        <tr><th>#</th><th>Timestamp</th><th>State</th></tr>
        ${s.timelineFsm.map((e,i) => `<tr><td>${i+1}</td><td>${_rptFmtTime(e.ts)}</td><td>${e.name} (${e.state})</td></tr>`).join('')}
    </table>` : '<div class="rpt-empty">No FSM data</div>'}

    <div class="rpt-subtitle">Debug Raw Log (last ${s.debugRawLog.length})</div>
    ${s.debugRawLog.length > 0 ? `<table class="rpt-table">
        <tr><th>Time</th><th>Type</th><th>Dir</th><th>CRC</th></tr>
        ${s.debugRawLog.slice(0,50).map(e => `<tr>
            <td>${e.ts ? _rptFmtTime(e.ts) : '---'}</td>
            <td>${e.type || e.msgType || '---'}</td>
            <td>${e.direction || e.dir || '---'}</td>
            <td class="${e.crcOk === false ? 'rpt-fail':'rpt-pass'}">${e.crcOk === false ? '✗':'✓'}</td>
        </tr>`).join('')}
    </table>` : '<div class="rpt-empty">No raw log entries</div>'}`;
    return {title: 'Raw Data Appendix', badge: '📎', html};
}


// =====================================================================
// LOG FILE BUILDER
// =====================================================================

function _rptBuildLog(s) {
    const W = 72;
    const line = (ch) => ch.repeat(W);
    const header = (title) => `\n${'─'.repeat(2)} ${title} ${'─'.repeat(Math.max(0, W - title.length - 3))}\n`;
    const kv = (k, v, w) => `  ${k.padEnd(w || 20)} ${v}`;

    let log = '';

    // Banner
    log += `${'═'.repeat(W)}\n`;
    log += `  POWERBOX DIAGNOSTIC REPORT — ${s.now.toISOString()}\n`;
    log += `  FW: ${s.fw} | SN: ${s.sn} | Board: ${s.board}\n`;
    log += `  Session: ${_rptFmtDuration(s.sessionDuration)} | Mode: ${s.mode} | Verdict: ${s.verdict.icon} ${s.verdict.text}\n`;
    log += `${'═'.repeat(W)}\n`;

    // Section 2: Executive Summary
    log += header('EXECUTIVE SUMMARY');
    log += kv('Messages:', `${s.totalMsgs.toLocaleString()} (${s.msgRate} msg/s avg)`) + '\n';
    log += kv('Faults:', `${s.faultCount}${s.faultCount>0?' ⚠':'  ✓'}`) + '\n';
    log += kv('CRC Errors:', `${s.crcErrors}/${s.crcOk+s.crcErrors} (${s.crcRate.toFixed(3)}%)${s.crcRate<=_rptSpec.crcRateMax?'  ✓':'  ⚠'}`) + '\n';
    log += kv('Max Temp:', `${_rptFmtNum(Math.max(s.t1.max,s.t2.max))}°C`) + '\n';
    log += kv('Peak Power:', `${(s.maxPower/1000).toFixed(2)} kW`) + '\n';
    log += kv('Supercap:', `${_rptFmtNum(s.sc.min)}–${_rptFmtNum(s.sc.max)}V`) + '\n';
    log += kv('Anomalies:', `${s.anomalies.length}`) + '\n';

    // Section 4: Electrical
    log += header('ELECTRICAL SUMMARY');
    log += '  Metric       Min      Max      Avg      Samples  Status\n';
    log += `  ${line('-')}\n`;
    function erow(label, st, specMin, specMax) {
        const ok = (!specMin || st.min >= specMin) && (!specMax || st.max <= specMax);
        return `  ${label.padEnd(13)} ${_rptFmtNum(st.min).padStart(7)}  ${_rptFmtNum(st.max).padStart(7)}  ${_rptFmtNum(st.avg).padStart(7)}  ${String(st.count).padStart(7)}  ${ok?'✓':'⚠'}\n`;
    }
    log += erow('Voltage L1', s.vL1, _rptSpec.vMin, _rptSpec.vMax);
    log += erow('Voltage L2', s.vL2, _rptSpec.vMin, _rptSpec.vMax);
    log += erow('Voltage L3', s.vL3, _rptSpec.vMin, _rptSpec.vMax);
    log += erow('Current L1', s.iL1);
    log += erow('Current L2', s.iL2);
    log += erow('Current L3', s.iL3);
    log += erow('Power Total', s.pTotal);

    // Section 5: Power Quality
    log += header('POWER QUALITY');
    log += kv('Power Factor:', `${_rptFmtNum(s.live.pf[0],3)} (L1:${_rptFmtNum(s.live.pf[1],3)} L2:${_rptFmtNum(s.live.pf[2],3)} L3:${_rptFmtNum(s.live.pf[3],3)})`) + '\n';
    log += kv('Frequency:', `${_rptFmtNum(s.live.freq,2)} Hz${(s.live.freq>=_rptSpec.fMin&&s.live.freq<=_rptSpec.fMax)?'  ✓':'  ⚠'}`) + '\n';
    log += kv('Reactive Power:', `${_rptFmtNum(s.live.q?.[0])} var`) + '\n';
    log += kv('Apparent Power:', `${_rptFmtNum(s.live.s?.[0])} VA`) + '\n';

    // Section 6: Temperature
    log += header('TEMPERATURE');
    log += `  Sensor    Min      Max      Avg      Limit    Headroom  Status\n`;
    log += `  T1 Board  ${_rptFmtNum(s.t1.min).padStart(7)}  ${_rptFmtNum(s.t1.max).padStart(7)}  ${_rptFmtNum(s.t1.avg).padStart(7)}  ${String(_rptSpec.t1Max).padStart(7)}  ${_rptFmtNum(_rptSpec.t1Max-s.t1.max).padStart(8)}  ${s.t1.max<=_rptSpec.t1Max?'✓':'✗'}\n`;
    log += `  T2 Conn   ${_rptFmtNum(s.t2.min).padStart(7)}  ${_rptFmtNum(s.t2.max).padStart(7)}  ${_rptFmtNum(s.t2.avg).padStart(7)}  ${String(_rptSpec.t2Max).padStart(7)}  ${_rptFmtNum(_rptSpec.t2Max-s.t2.max).padStart(8)}  ${s.t2.max<=_rptSpec.t2Max?'✓':'✗'}\n`;

    // Section 7: FSM
    log += header('FSM STATE ANALYSIS');
    log += kv('Total changes:', String(s.fsmAnalysis.totalChanges)) + '\n';
    log += kv('Current state:', s.live.fsm) + '\n';
    if (s.fsmAnalysis.longestState) {
        log += kv('Longest:', `${s.fsmAnalysis.longestState.name} (${_rptFmtDuration(s.fsmAnalysis.longestState.dur)})`) + '\n';
    }
    log += '\n  State          Time         %      Count\n';
    const totalFsmTime = Object.values(s.fsmAnalysis.timeInState).reduce((a,b)=>a+b.total,0) || 1;
    for (const [name, d] of Object.entries(s.fsmAnalysis.timeInState).sort((a,b)=>b[1].total-a[1].total)) {
        log += `  ${name.padEnd(15)} ${_rptFmtDuration(d.total).padStart(10)}  ${(d.total/totalFsmTime*100).toFixed(1).padStart(5)}%  ${String(d.count).padStart(5)}\n`;
    }

    // Section 8: Safety
    log += header('SAFETY & PROTECTION');
    log += kv('IMD:', `${s.live.imdName} (${s.live.imd})`) + '\n';
    log += kv('RCM:', `${_rptFmtNum(s.live.rcm)} mA${s.live.rcm<_rptSpec.rcmMax?'  ✓':'  ✗'}`) + '\n';
    log += kv('Relay Weld L1/N:', `${s.live.relayWeld[0]?'DETECTED ✗':'Clear ✓'}`) + '\n';
    log += kv('Relay Weld L2/L3:', `${s.live.relayWeld[1]?'DETECTED ✗':'Clear ✓'}`) + '\n';
    log += kv('Socket Lock:', `State ${s.live.lockState}`) + '\n';
    log += kv('Proximity:', `${s.live.proxName} (${s.live.prox})`) + '\n';

    // Section 9: Communication
    log += header('COMMUNICATION INTEGRITY');
    log += kv('TX Frames:', String(s.debugRawTxCount)) + '\n';
    log += kv('RX Frames:', String(s.debugRawRxCount)) + '\n';
    log += kv('CRC OK:', String(s.crcOk)) + '\n';
    log += kv('CRC Errors:', String(s.crcErrors)) + '\n';
    log += kv('Error Rate:', `${s.crcRate.toFixed(4)}%`) + '\n';

    // Section 10: Contactors
    log += header('CONTACTOR & TIMELINE');
    log += `  Contactor   Cycles   Total ON       Bounces\n`;
    log += `  L1/N        ${String(s.contactorHealth.c1.cycles).padStart(6)}   ${_rptFmtDuration(s.contactorHealth.c1.totalOn).padStart(12)}   ${String(s.contactorHealth.c1.bounces).padStart(7)}\n`;
    log += `  L2/L3       ${String(s.contactorHealth.c2.cycles).padStart(6)}   ${_rptFmtDuration(s.contactorHealth.c2.totalOn).padStart(12)}   ${String(s.contactorHealth.c2.bounces).padStart(7)}\n`;

    // Section 11: Charging Sessions
    log += header('CHARGING SESSIONS');
    if (s.chargeSessions.length === 0) {
        log += '  No charging sessions detected\n';
    } else {
        log += `  Sessions detected: ${s.chargeSessions.length}\n\n`;
        s.chargeSessions.forEach((c, i) => {
            log += `  Session #${i+1}\n`;
            log += `    Start:      ${_rptFmtTime(c.start)}   End: ${_rptFmtTime(c.end)}\n`;
            log += `    Duration:   ${_rptFmtDuration(c.duration)}\n`;
            log += `    Energy:     ${(c.energy||0).toFixed(2)} kWh\n`;
            log += `    Peak Power: ${(c.peakPower/1000).toFixed(2)} kW\n`;
            log += `    Avg Power:  ${(c.avgPower/1000).toFixed(2)} kW\n`;
            log += `    Avg I:      ${_rptFmtNum(c.avgI)} A\n`;
            log += `    V Range:    ${_rptFmtNum(c.vRange.min)}–${_rptFmtNum(c.vRange.max)} V\n`;
            log += `    Peak Temp:  ${_rptFmtNum(c.peakTemp)}°C\n`;
            log += `    Result:     ${c.result==='COMPLETE'||c.result==='ACTIVE'?'✓':'✗'} ${c.result}\n\n`;
        });
    }

    // Section 12: Fault Sessions
    log += header('FAULT SESSIONS');
    if (s.faultSessions.length === 0) {
        log += '  No faults — system operated fault-free ✓\n';
    } else {
        const totalDown = s.faultSessions.reduce((a,f) => a + (f.duration||0), 0);
        log += `  Total faults: ${s.faultSessions.length}    Downtime: ${_rptFmtDuration(totalDown)}\n\n`;
        s.faultSessions.forEach((f, i) => {
            log += `  Fault #${i+1}  ${f.codeName || '---'} (${f.code ? '0x'+f.code.toString(16).toUpperCase() : '---'})\n`;
            log += `    Time:       ${_rptFmtTime(f.start)}    Duration: ${_rptFmtDuration(f.duration)}\n`;
            log += `    Severity:   ${f.severity}\n`;
            log += `    FSM Path:   ${f.fsmBefore} → ${f.path.join(' → ')}${f.recovered ? ' → '+f.fsmAfter : ''}\n`;
            log += `    Context:    V=${_rptFmtNum(f.context?.v?.[0])}V  I=${_rptFmtNum(f.context?.i?.[0])}A  P=${_rptFmtNum(f.context?.p)}W  T=${_rptFmtNum(f.context?.t1)}°C\n`;
            log += `    Recovered:  ${f.recovered ? 'Yes' : 'No — still active'}\n\n`;
        });
        if (s.faultSessions.length > 1) {
            const mtbf = (s.sessionDuration - totalDown) / s.faultSessions.length;
            log += `  MTBF:         ${_rptFmtDuration(mtbf)}\n`;
        }
    }

    // Section 13: Anomalies
    log += header('ANOMALY DETECTION');
    if (s.anomalies.length === 0) {
        log += '  No anomalies detected ✓\n';
    } else {
        log += `  Total: ${s.anomalies.length}  (High: ${s.anomalies.filter(a=>a.severity==='high').length}, Medium: ${s.anomalies.filter(a=>a.severity==='medium').length})\n\n`;
        log += '  #   Time          Type                Severity  Detail\n';
        s.anomalies.slice(0,30).forEach((a, i) => {
            log += `  ${String(i+1).padStart(3)}  ${_rptFmtTime(a.ts)}  ${a.type.padEnd(20)} ${a.severity.padEnd(8)}  ${a.detail}\n`;
        });
    }

    // Section 16: Supercap
    log += header('SUPERCAP & POWER SUPPLY');
    log += kv('Min:', `${_rptFmtNum(s.sc.min)}V${s.sc.min>=_rptSpec.scMin?'  ✓':'  ✗'}`) + '\n';
    log += kv('Max:', `${_rptFmtNum(s.sc.max)}V`) + '\n';
    log += kv('Avg:', `${_rptFmtNum(s.sc.avg)}V`) + '\n';
    log += kv('Brownout events:', String(s.anomalies.filter(a=>a.type==='Supercap Brownout').length)) + '\n';

    // Section 18: Baseline
    log += header('COMPARISON BASELINE (IEC 61851)');
    function bcheck(label, val, min, max, unit) {
        const ok = (min == null || val >= min) && (max == null || val <= max);
        const spec = (min != null && max != null) ? `${min}–${max}` : min != null ? `≥${min}` : `≤${max}`;
        return `  ${label.padEnd(22)} ${(_rptFmtNum(val)+' '+unit).padEnd(14)} ${(spec+' '+unit).padEnd(14)} ${ok?'✓ PASS':'✗ FAIL'}\n`;
    }
    log += '  Parameter              Measured       Spec           Verdict\n';
    log += bcheck('Voltage L1 min', s.vL1.min, _rptSpec.vMin, null, 'V');
    log += bcheck('Voltage L1 max', s.vL1.max, null, _rptSpec.vMax, 'V');
    log += bcheck('Frequency', s.live.freq, _rptSpec.fMin, _rptSpec.fMax, 'Hz');
    log += bcheck('Power Factor', s.live.pf[0], _rptSpec.pfMin, null, '');
    log += bcheck('RCM', s.live.rcm, null, _rptSpec.rcmMax, 'mA');
    log += bcheck('Temp T1 max', s.t1.max, null, _rptSpec.t1Max, '°C');
    log += bcheck('Temp T2 max', s.t2.max, null, _rptSpec.t2Max, '°C');
    log += bcheck('CRC error rate', s.crcRate, null, _rptSpec.crcRateMax, '%');
    log += bcheck('Supercap min', s.sc.min, _rptSpec.scMin, null, 'V');

    // Section 19: Recommendations
    log += header('RECOMMENDATIONS');
    s.recommendations.forEach(r => {
        const icon = r.severity==='pass'?'✓':r.severity==='fail'?'✗':r.severity==='info'?'ℹ':'⚠';
        log += `  ${icon} ${r.text}\n`;
    });

    // Footer
    log += `\n${'═'.repeat(W)}\n`;
    log += `  PowerBox Diagnostic Sniffer v20.3\n`;
    log += `  Report generated: ${s.now.toISOString()}\n`;
    log += `${'═'.repeat(W)}\n`;

    return log;
}
"""
