#!/usr/bin/env python3
"""
PowerBox Measurement Module v20.3 — Unified cross-view measurement system

Key features in v20.3:
  - Quick Delta Mode: 2-click instant Δt measurement (no popups)
  - Draggable delta overlay showing Δt, ΔV, ΔI, ΔP inline
  - Uses DOM click events (works even on empty charts, not just data points)
  - Converts pixel coordinates to data coordinates via Plotly axis internals
  - Clearer visual feedback and instructions
  - Robust initialization
"""


def get_measurement_css():
    return '''
        /* ====== MEASUREMENT TOOLBAR ====== */
        .mt-toolbar {
            position: absolute;
            top: 4px;
            right: 8px;
            z-index: 100;
            display: flex;
            gap: 2px;
            background: var(--bg-card, #161b22);
            border: 1px solid var(--border, #30363d);
            border-radius: 6px;
            padding: 3px 4px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.3);
        }
        .mt-toolbar .mt-btn {
            padding: 4px 10px;
            border: 1px solid transparent;
            border-radius: 4px;
            background: transparent;
            color: var(--text-dim, #8b949e);
            cursor: pointer;
            font-size: 0.75rem;
            white-space: nowrap;
            transition: all 0.15s;
        }
        .mt-toolbar .mt-btn:hover {
            background: var(--bg-hover, #1c2333);
            color: var(--text, #c9d1d9);
        }
        .mt-toolbar .mt-btn.active {
            background: var(--accent, #58a6ff);
            color: #000;
            border-color: var(--accent, #58a6ff);
        }
        .mt-toolbar .mt-sep {
            width: 1px;
            background: var(--border, #30363d);
            margin: 2px 4px;
        }

        /* ====== STATUS INDICATOR ====== */
        .mt-status {
            position: absolute;
            bottom: 8px;
            left: 50%;
            transform: translateX(-50%);
            background: var(--bg-card, #161b22);
            border: 1px solid var(--accent, #58a6ff);
            border-radius: 4px;
            padding: 4px 12px;
            font-size: 0.72rem;
            color: var(--accent, #58a6ff);
            z-index: 100;
            display: none;
            pointer-events: none;
        }
        .mt-status.visible { display: block; }

        /* ====== CURSOR READOUT BAR ====== */
        .mt-cursor-bar {
            position: absolute;
            bottom: 0;
            left: 0;
            right: 0;
            z-index: 99;
            display: none;
            background: var(--bg-card, #161b22);
            border-top: 1px solid var(--border, #30363d);
            padding: 4px 10px;
            font-size: 0.72rem;
            font-family: 'Consolas', 'SF Mono', monospace;
            color: var(--text, #c9d1d9);
            overflow-x: auto;
            white-space: nowrap;
        }
        .mt-cursor-bar.visible { display: flex; gap: 12px; align-items: center; }
        .mt-cursor-time { color: var(--accent, #58a6ff); font-weight: 600; min-width: 90px; }
        .mt-cursor-val { display: inline-flex; align-items: center; gap: 3px; }
        .mt-cursor-val .mt-dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
        .mt-cursor-val .mt-vname { color: var(--text-dim, #8b949e); }
        .mt-cursor-val .mt-vnum { font-weight: 600; }

        /* ====== STATS PANEL ====== */
        .mt-panel {
            position: fixed;
            z-index: 200;
            background: var(--bg-card, #161b22);
            border: 1px solid var(--border, #30363d);
            border-radius: 8px;
            padding: 12px 16px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.5);
            font-size: 0.75rem;
            color: var(--text, #c9d1d9);
            max-height: 70vh;
            overflow-y: auto;
            min-width: 300px;
            max-width: 420px;
            right: 20px;
            top: 80px;
        }
        .mt-panel-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
            padding-bottom: 8px;
            border-bottom: 1px solid var(--border, #30363d);
        }
        .mt-panel-title { font-weight: 700; font-size: 0.85rem; color: var(--accent, #58a6ff); }
        .mt-panel-close {
            background: none; border: none; color: var(--text-dim, #8b949e);
            cursor: pointer; font-size: 1.1rem; padding: 0 4px;
        }
        .mt-panel-close:hover { color: var(--danger, #f85149); }

        .mt-stat-section { margin-bottom: 12px; }
        .mt-stat-section-title {
            font-weight: 600; color: var(--text-dim, #8b949e);
            font-size: 0.72rem; text-transform: uppercase;
            letter-spacing: 0.5px; margin-bottom: 6px;
            padding-bottom: 4px; border-bottom: 1px dashed var(--border, #30363d);
        }
        .mt-stat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px 12px; }
        .mt-stat-item { display: flex; flex-direction: column; }
        .mt-stat-label { font-size: 0.65rem; color: var(--text-dim, #8b949e); }
        .mt-stat-value { font-weight: 600; font-family: 'Consolas', 'SF Mono', monospace; }

        .mt-delta-row {
            display: flex; justify-content: space-between; align-items: center;
            padding: 4px 0; border-bottom: 1px solid var(--border, #30363d);
        }
        .mt-delta-row:last-child { border-bottom: none; }
        .mt-delta-name { color: var(--text-dim, #8b949e); }
        .mt-delta-val { font-weight: 600; font-family: monospace; }
        .mt-delta-val.positive { color: var(--success, #3fb950); }
        .mt-delta-val.negative { color: var(--danger, #f85149); }
        .mt-delta-rate { color: var(--warning, #d29922); font-size: 0.7rem; margin-left: 8px; }

        /* ====== MARKER NOTE POPUP ====== */
        .mt-note-popup {
            position: fixed; z-index: 210;
            background: var(--bg-card, #161b22);
            border: 2px solid var(--accent2, #a855f7);
            border-radius: 8px; padding: 12px 16px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.6);
            font-size: 0.8rem; min-width: 240px;
            display: none;
        }
        .mt-note-popup.visible { display: block; }
        .mt-note-popup h4 { margin: 0 0 8px 0; color: var(--accent2, #a855f7); font-size: 0.85rem; }
        .mt-note-popup input, .mt-note-popup textarea {
            width: 100%; background: var(--bg-dark, #0d1117);
            border: 1px solid var(--border, #30363d);
            color: var(--text, #c9d1d9); padding: 6px 10px;
            border-radius: 4px; font-size: 0.8rem;
            margin-bottom: 8px; box-sizing: border-box;
        }
        .mt-note-popup textarea { resize: vertical; height: 60px; font-family: inherit; }
        .mt-note-btns { display: flex; gap: 8px; justify-content: flex-end; }
        .mt-note-btns button {
            padding: 6px 16px; border: 1px solid var(--border, #30363d);
            border-radius: 4px; background: var(--bg-card, #161b22);
            color: var(--text, #c9d1d9); cursor: pointer; font-size: 0.75rem;
        }
        .mt-note-btns button.primary {
            background: var(--accent2, #a855f7); color: #fff;
            border-color: var(--accent2, #a855f7);
        }
        .mt-note-btns button:hover { filter: brightness(1.1); }

        /* ====== MARKER LIST ====== */
        .mt-marker-list-item {
            display: flex; align-items: center; padding: 4px 0;
            border-bottom: 1px solid var(--border, #30363d);
        }
        .mt-marker-list-item:last-child { border-bottom: none; }
        .mt-marker-list-item .mt-ml-color {
            width: 12px; height: 12px; border-radius: 2px; margin-right: 8px;
        }
        .mt-marker-list-item .mt-ml-label { font-weight: 700; min-width: 30px; }
        .mt-marker-list-item .mt-ml-time { font-family: monospace; font-size: 0.7rem; flex: 1; }
        .mt-marker-list-item .mt-ml-del {
            cursor: pointer; color: var(--text-dim, #8b949e); padding: 2px 6px;
            border-radius: 3px;
        }
        .mt-marker-list-item .mt-ml-del:hover {
            color: var(--danger, #f85149); background: rgba(248,81,73,0.1);
        }

        /* Chart container positioning */
        #view-charts .charts-grid { position: relative; }
        .chart-box { position: relative; }
        #view-phase { position: relative; }
    '''


def get_measurement_html():
    return '''
    <!-- Measurement Toolbar Template -->
    <div id="mt-toolbar-template" style="display:none;">
        <div class="mt-toolbar">
            <button class="mt-btn active" data-mt-mode="cursor" onclick="mtSetMode('cursor')" title="Cursor mode - hover to see values">Cursor</button>
            <button class="mt-btn" data-mt-mode="marker" onclick="mtSetMode('marker')" title="Marker mode - click to place markers">Marker</button>
            <button class="mt-quick-delta-btn" data-mt-mode="quickdelta" onclick="mtStartQuickDelta()" title="Quick Δt: click two points for instant measurement">Δt Measure</button>
            <div class="mt-sep"></div>
            <button class="mt-btn" onclick="mtShowMarkerList()" title="View all markers">List</button>
            <button class="mt-btn" onclick="mtClearAll()" title="Clear all markers">Clear</button>
        </div>
    </div>

    <!-- Status indicator -->
    <div id="mt-status" class="mt-status"></div>

    <!-- Cursor readout bar -->
    <div id="mt-cursor-bar" class="mt-cursor-bar"></div>

    <!-- Stats panel -->
    <div id="mt-stats-panel" class="mt-panel" style="display:none;"></div>

    <!-- Marker note popup -->
    <div id="mt-note-popup" class="mt-note-popup">
        <h4>Place Marker</h4>
        <input type="text" id="mt-note-label" placeholder="Label (A, B, C...)" maxlength="20">
        <textarea id="mt-note-text" placeholder="Notes (optional)"></textarea>
        <div class="mt-note-btns">
            <button onclick="mtCancelNote()">Cancel</button>
            <button class="primary" onclick="mtConfirmNote()">Place Marker</button>
        </div>
    </div>
    '''


def get_measurement_js():
    return r'''
        // =================================================================
        // MEASUREMENT MODULE v20.3
        //
        // Uses DOM click events (works on empty charts) instead of plotly_click
        // =================================================================
        
        const MT = {
            active: false,
            mode: 'cursor',
            markers: [],
            markerIdCounter: 0,
            currentTargets: [],
            currentView: null,
            colors: ['#a855f7','#f59e0b','#06b6d4','#ef4444','#22c55e','#ec4899','#6366f1','#f97316'],
            colorIdx: 0,
            _pendingClick: null,
            _clickHandlers: {},
        };

        // ================================================================
        // mtGetShapes() - Called by doChartUpdate to include marker shapes
        // ================================================================
        function mtGetShapes(chartId) {
            if (!MT.active || MT.markers.length === 0) return [];
            return MT.markers.map(function(m) {
                return {
                    type: 'line', x0: m.x, x1: m.x, y0: 0, y1: 1, yref: 'paper',
                    line: { color: m.color, width: 2, dash: 'dash' }
                };
            });
        }

        // ================================================================
        // mtRebind() - Re-bind hover events after Plotly.react
        // ================================================================
        function mtRebind() {
            if (!MT.active) return;
            MT.currentTargets.forEach(function(id) {
                var el = document.getElementById(id);
                if (!el || !el.data) return;
                
                try { el.removeAllListeners('plotly_hover'); } catch(e) {}
                try { el.removeAllListeners('plotly_unhover'); } catch(e) {}
                
                el.on('plotly_hover', function(evtData) {
                    if (MT.mode === 'cursor') mtHandleHover(evtData);
                });
                el.on('plotly_unhover', function() {
                    var bar = document.getElementById('mt-cursor-bar');
                    if (bar) bar.classList.remove('visible');
                });
            });
        }

        // ================================================================
        // MODE
        // ================================================================
        function mtSetMode(mode) {
            MT.mode = mode;
            
            // Update buttons
            document.querySelectorAll('[data-mt-mode]').forEach(function(btn) {
                btn.classList.toggle('active', btn.getAttribute('data-mt-mode') === mode);
            });
            
            // Show status
            var status = document.getElementById('mt-status');
            if (status) {
                if (mode === 'marker') {
                    status.textContent = 'MARKER MODE: Click on any chart to place a marker';
                    status.classList.add('visible');
                } else {
                    status.classList.remove('visible');
                }
            }
            
            // Cursor bar
            var bar = document.getElementById('mt-cursor-bar');
            if (bar) bar.classList.toggle('visible', mode === 'cursor');
        }

        // ================================================================
        // ATTACH / DETACH
        // ================================================================
        function mtAttach(viewId) {
            mtDetach();
            MT.currentView = viewId;
            
            if (viewId === 'charts') {
                MT.currentTargets = ['ch-v', 'ch-i', 'ch-p', 'ch-sys'];
            } else if (viewId === 'phase') {
                MT.currentTargets = ['ch-radar'];
            } else {
                MT.currentTargets = [];
                MT.active = false;
                return;
            }
            
            MT.active = true;
            mtInjectToolbar(viewId);
            mtBindClickHandlers();
            mtRebind();
            mtSetMode(MT.mode);
        }
        
        function mtDetach() {
            // Remove click handlers
            Object.keys(MT._clickHandlers).forEach(function(id) {
                var el = document.getElementById(id);
                if (el && MT._clickHandlers[id]) {
                    el.removeEventListener('click', MT._clickHandlers[id]);
                }
            });
            MT._clickHandlers = {};
            
            // Remove toolbar
            document.querySelectorAll('.mt-toolbar').forEach(function(tb) {
                if (!tb.closest('#mt-toolbar-template')) tb.remove();
            });
            
            // Remove status
            var status = document.getElementById('mt-status');
            if (status) status.classList.remove('visible');
            
            // Hide cursor bar
            var bar = document.getElementById('mt-cursor-bar');
            if (bar) bar.classList.remove('visible');
            
            MT.currentTargets = [];
            MT.active = false;
        }
        
        function mtInjectToolbar(viewId) {
            var container = null;
            if (viewId === 'charts') {
                container = document.querySelector('#view-charts .charts-grid');
            } else if (viewId === 'phase') {
                container = document.getElementById('view-phase');
            }
            if (!container) return;
            
            if (getComputedStyle(container).position === 'static') {
                container.style.position = 'relative';
            }
            
            var template = document.getElementById('mt-toolbar-template');
            if (!template) return;
            var toolbar = template.querySelector('.mt-toolbar').cloneNode(true);
            container.appendChild(toolbar);
            
            // Also add status indicator
            var status = document.getElementById('mt-status');
            if (status) container.appendChild(status);
        }

        // ================================================================
        // CLICK HANDLING (DOM events, works on empty charts)
        // ================================================================
        function mtBindClickHandlers() {
            MT.currentTargets.forEach(function(id) {
                var el = document.getElementById(id);
                if (!el) return;
                
                var handler = function(evt) {
                    // Quick delta mode takes priority
                    if (QD.active) {
                        if (mtHandleQuickDeltaClick(el, evt)) return;
                    }
                    if (MT.mode !== 'marker') return;
                    
                    // Get click position relative to chart
                    var rect = el.getBoundingClientRect();
                    var clickX = evt.clientX - rect.left;
                    var clickY = evt.clientY - rect.top;
                    
                    // Convert pixel to data coordinate using Plotly internals
                    var xaxis = el._fullLayout && el._fullLayout.xaxis;
                    if (!xaxis) {
                        console.log('MT: No xaxis found');
                        return;
                    }
                    
                    // Check if click is within plot area
                    var plotLeft = xaxis._offset;
                    var plotRight = xaxis._offset + xaxis._length;
                    
                    if (clickX < plotLeft || clickX > plotRight) {
                        return; // Click outside plot area
                    }
                    
                    // Convert pixel X to data X
                    var dataX = xaxis.p2d(clickX - xaxis._offset);
                    
                    if (dataX) {
                        MT._pendingClick = { x: new Date(dataX), clientX: evt.clientX, clientY: evt.clientY };
                        mtShowNotePopup();
                    }
                };
                
                el.addEventListener('click', handler);
                MT._clickHandlers[id] = handler;
            });
        }

        // ================================================================
        // HOVER (cursor mode)
        // ================================================================
        function mtHandleHover(eventData) {
            if (!eventData.points || !eventData.points[0]) return;
            var xVal = eventData.points[0].x;
            
            var bar = document.getElementById('mt-cursor-bar');
            if (!bar) return;
            
            var t = new Date(xVal);
            var ts = t.toLocaleTimeString('en-US', {hour12:false}) + '.' + String(t.getMilliseconds()).padStart(3,'0');
            var html = '<span class="mt-cursor-time">' + ts + '</span>';
            
            // Show all point values from hover
            eventData.points.forEach(function(pt) {
                var color = (pt.data && pt.data.line && pt.data.line.color) || '#888';
                var name = (pt.data && pt.data.name) || '';
                var yVal = typeof pt.y === 'number' ? pt.y.toFixed(2) : pt.y;
                html += '<span class="mt-cursor-val">';
                html += '<span class="mt-dot" style="background:' + color + '"></span>';
                html += '<span class="mt-vname">' + name + ':</span>';
                html += '<span class="mt-vnum">' + yVal + '</span>';
                html += '</span>';
            });
            
            bar.innerHTML = html;
            bar.classList.add('visible');
        }

        // ================================================================
        // MARKER PLACEMENT
        // ================================================================
        function mtShowNotePopup() {
            var popup = document.getElementById('mt-note-popup');
            if (!popup || !MT._pendingClick) return;
            
            // Generate label
            var label = MT.markers.length < 26 
                ? String.fromCharCode(65 + MT.markers.length) 
                : 'M' + (MT.markers.length + 1);
            
            document.getElementById('mt-note-label').value = label;
            document.getElementById('mt-note-text').value = '';
            
            // Position popup
            var x = Math.min(MT._pendingClick.clientX + 10, window.innerWidth - 280);
            var y = Math.min(MT._pendingClick.clientY + 10, window.innerHeight - 220);
            popup.style.left = x + 'px';
            popup.style.top = y + 'px';
            popup.classList.add('visible');
            
            setTimeout(function() {
                document.getElementById('mt-note-label').focus();
            }, 50);
        }
        
        function mtConfirmNote() {
            if (!MT._pendingClick) return;
            
            var labelEl = document.getElementById('mt-note-label');
            var notesEl = document.getElementById('mt-note-text');
            var label = (labelEl && labelEl.value) || String.fromCharCode(65 + MT.markers.length);
            var notes = (notesEl && notesEl.value) || '';
            
            var color = MT.colors[MT.colorIdx % MT.colors.length];
            MT.colorIdx++;
            
            MT.markers.push({
                id: MT.markerIdCounter++,
                x: MT._pendingClick.x,
                label: label,
                notes: notes,
                color: color
            });
            
            document.getElementById('mt-note-popup').classList.remove('visible');
            MT._pendingClick = null;
            
            mtSaveMarkers();
            
            // Force chart refresh
            if (typeof lastChartUpdate !== 'undefined') lastChartUpdate = 0;
            
            // Show delta if 2+ markers
            if (MT.markers.length >= 2) {
                mtShowDeltaStats();
            } else {
                mtShowStatus('Marker ' + label + ' placed. Place another to see delta.');
            }
        }
        
        function mtCancelNote() {
            document.getElementById('mt-note-popup').classList.remove('visible');
            MT._pendingClick = null;
        }
        
        function mtShowStatus(msg) {
            var status = document.getElementById('mt-status');
            if (!status) return;
            status.textContent = msg;
            status.classList.add('visible');
            setTimeout(function() {
                if (MT.mode !== 'marker') status.classList.remove('visible');
            }, 3000);
        }

        // ================================================================
        // DATA HELPERS
        // ================================================================
        function mtGetTraceData() {
            var result = [];
            if (MT.currentView !== 'charts') return result;
            if (typeof buf === 'undefined') return result;
            
            var defs = [
                {name:'V_L1', unit:'V', x:buf.v.x, y:buf.v.l1},
                {name:'V_L2', unit:'V', x:buf.v.x, y:buf.v.l2},
                {name:'V_L3', unit:'V', x:buf.v.x, y:buf.v.l3},
                {name:'I_L1', unit:'A', x:buf.i.x, y:buf.i.l1},
                {name:'I_L2', unit:'A', x:buf.i.x, y:buf.i.l2},
                {name:'I_L3', unit:'A', x:buf.i.x, y:buf.i.l3},
                {name:'P_total', unit:'W', x:buf.p.x, y:buf.p.total},
                {name:'SC_V', unit:'V', x:buf.sc.x, y:buf.sc.v}
            ];
            
            defs.forEach(function(d) {
                if (d.x && d.y) result.push(d);
            });
            return result;
        }
        
        function mtInterpolateAt(trace, time) {
            var t = time.getTime();
            var minDist = Infinity, closest = -1;
            for (var i = 0; i < trace.x.length; i++) {
                var dist = Math.abs(new Date(trace.x[i]).getTime() - t);
                if (dist < minDist) { minDist = dist; closest = i; }
            }
            return (closest >= 0 && minDist < 10000) ? trace.y[closest] : null;
        }

        // ================================================================
        // DELTA STATS
        // ================================================================
        function mtShowDeltaStats() {
            if (MT.markers.length < 2) {
                mtShowMarkerList();
                return;
            }
            
            var sorted = MT.markers.slice().sort(function(a,b) { return a.x.getTime() - b.x.getTime(); });
            var traces = mtGetTraceData();
            
            var html = '<div class="mt-panel-header">';
            html += '<span class="mt-panel-title">Marker Delta Measurements</span>';
            html += '<button class="mt-panel-close" onclick="mtHidePanel()">&times;</button>';
            html += '</div>';
            
            // Show each consecutive pair
            for (var i = 0; i < sorted.length - 1; i++) {
                var mA = sorted[i], mB = sorted[i+1];
                var dt = mB.x.getTime() - mA.x.getTime();
                var dtStr = dt < 1000 ? dt + ' ms' : (dt/1000).toFixed(3) + ' s';
                
                html += '<div class="mt-stat-section">';
                html += '<div class="mt-stat-section-title">' + mA.label + ' &rarr; ' + mB.label + ' &nbsp; &Delta;t = ' + dtStr + '</div>';
                
                traces.forEach(function(tr) {
                    var v1 = mtInterpolateAt(tr, mA.x);
                    var v2 = mtInterpolateAt(tr, mB.x);
                    if (v1 !== null && v2 !== null) {
                        var dv = v2 - v1;
                        var rate = dt > 0 ? (dv / (dt/1000)) : 0;
                        var cls = dv >= 0 ? 'positive' : 'negative';
                        
                        html += '<div class="mt-delta-row">';
                        html += '<span class="mt-delta-name">' + tr.name + '</span>';
                        html += '<span>';
                        html += '<span class="mt-delta-val ' + cls + '">&Delta; ' + (dv>=0?'+':'') + dv.toFixed(3) + ' ' + tr.unit + '</span>';
                        html += '<span class="mt-delta-rate">(' + rate.toFixed(2) + ' ' + tr.unit + '/s)</span>';
                        html += '</span>';
                        html += '</div>';
                    }
                });
                
                html += '</div>';
            }
            
            mtShowPanel(html);
        }

        // ================================================================
        // MARKER LIST
        // ================================================================
        function mtShowMarkerList() {
            var html = '<div class="mt-panel-header">';
            html += '<span class="mt-panel-title">Markers (' + MT.markers.length + ')</span>';
            html += '<button class="mt-panel-close" onclick="mtHidePanel()">&times;</button>';
            html += '</div>';
            
            if (MT.markers.length === 0) {
                html += '<div style="text-align:center;padding:20px;color:var(--text-dim);">';
                html += 'No markers yet.<br><br>';
                html += '1. Click <b>Marker</b> button above<br>';
                html += '2. Click anywhere on a chart<br>';
                html += '3. Enter a label and click Place';
                html += '</div>';
            } else {
                if (MT.markers.length >= 2) {
                    html += '<div style="margin-bottom:12px;">';
                    html += '<button class="mt-btn" onclick="mtShowDeltaStats()" style="padding:6px 16px;">Show Delta Measurements</button>';
                    html += '</div>';
                }
                
                var sorted = MT.markers.slice().sort(function(a,b) { return a.x.getTime() - b.x.getTime(); });
                sorted.forEach(function(m) {
                    var ts = m.x.toLocaleTimeString('en-US', {hour12:false}) + '.' + String(m.x.getMilliseconds()).padStart(3,'0');
                    html += '<div class="mt-marker-list-item">';
                    html += '<div class="mt-ml-color" style="background:' + m.color + '"></div>';
                    html += '<span class="mt-ml-label">' + m.label + '</span>';
                    html += '<span class="mt-ml-time">' + ts + '</span>';
                    html += '<span class="mt-ml-del" onclick="mtDeleteMarker(' + m.id + ')">&times;</span>';
                    html += '</div>';
                });
            }
            
            mtShowPanel(html);
        }
        
        function mtDeleteMarker(id) {
            MT.markers = MT.markers.filter(function(m) { return m.id !== id; });
            mtSaveMarkers();
            if (typeof lastChartUpdate !== 'undefined') lastChartUpdate = 0;
            mtShowMarkerList();
        }

        // ================================================================
        // PANEL
        // ================================================================
        function mtShowPanel(html) {
            var panel = document.getElementById('mt-stats-panel');
            if (panel) {
                panel.innerHTML = html;
                panel.style.display = 'block';
            }
        }
        
        function mtHidePanel() {
            var panel = document.getElementById('mt-stats-panel');
            if (panel) panel.style.display = 'none';
        }

        // ================================================================
        // CLEAR
        // ================================================================
        function mtClearAll() {
            if (MT.markers.length > 0 && !confirm('Clear all ' + MT.markers.length + ' markers?')) return;
            MT.markers = [];
            MT.markerIdCounter = 0;
            MT.colorIdx = 0;
            mtSaveMarkers();
            mtHidePanel();
            if (typeof lastChartUpdate !== 'undefined') lastChartUpdate = 0;
            mtShowStatus('All markers cleared');
        }

        // ================================================================
        // PERSISTENCE
        // ================================================================
        function mtSaveMarkers() {
            try {
                var data = MT.markers.map(function(m) {
                    return {id:m.id, x:m.x.toISOString(), label:m.label, notes:m.notes, color:m.color};
                });
                localStorage.setItem('pb-mt-markers', JSON.stringify(data));
            } catch(e) {}
        }
        
        function mtLoadMarkers() {
            try {
                var saved = localStorage.getItem('pb-mt-markers');
                if (saved) {
                    var data = JSON.parse(saved);
                    MT.markers = data.map(function(m) {
                        return {id:m.id, x:new Date(m.x), label:m.label, notes:m.notes||'', color:m.color};
                    });
                    MT.markerIdCounter = MT.markers.length > 0 ? Math.max.apply(null, MT.markers.map(function(m){return m.id;})) + 1 : 0;
                    MT.colorIdx = MT.markers.length;
                }
            } catch(e) {}
        }

        // ================================================================
        // QUICK DELTA MODE (#28) — 2-click, zero-popup measurement
        // ================================================================
        var QD = { active: false, pointA: null, overlayEl: null };
        
        function mtStartQuickDelta() {
            // Clear any previous quick delta
            mtClearQuickDelta();
            QD.active = true;
            QD.pointA = null;
            // Highlight the button
            document.querySelectorAll('.mt-quick-delta-btn').forEach(function(b) { b.classList.add('active'); });
            document.querySelectorAll('[data-mt-mode]').forEach(function(b) { b.classList.remove('active'); });
            MT.mode = 'quickdelta';
            mtShowStatus('Δt: Click first point on chart...');
        }
        
        function mtHandleQuickDeltaClick(el, evt) {
            if (!QD.active) return false;
            var rect = el.getBoundingClientRect();
            var clickX = evt.clientX - rect.left;
            var xaxis = el._fullLayout && el._fullLayout.xaxis;
            if (!xaxis) return false;
            var plotLeft = xaxis._offset;
            var plotRight = xaxis._offset + xaxis._length;
            if (clickX < plotLeft || clickX > plotRight) return false;
            var dataX = xaxis.p2d(clickX - xaxis._offset);
            if (!dataX) return false;
            var t = new Date(dataX);
            
            if (!QD.pointA) {
                // First click — place A marker
                QD.pointA = { x: t, clientX: evt.clientX, clientY: evt.clientY };
                MT.markers.push({
                    id: MT.markerIdCounter++, x: t,
                    label: 'A', notes: '', color: '#22c55e'
                });
                MT.colorIdx++;
                if (typeof lastChartUpdate !== 'undefined') lastChartUpdate = 0;
                mtShowStatus('Δt: Click second point...');
                return true;
            } else {
                // Second click — place B marker and show overlay
                var pointB = { x: t, clientX: evt.clientX, clientY: evt.clientY };
                MT.markers.push({
                    id: MT.markerIdCounter++, x: t,
                    label: 'B', notes: '', color: '#ef4444'
                });
                MT.colorIdx++;
                mtSaveMarkers();
                if (typeof lastChartUpdate !== 'undefined') lastChartUpdate = 0;
                
                // Calculate deltas
                var dt = pointB.x.getTime() - QD.pointA.x.getTime();
                var dtStr = Math.abs(dt) < 1000 ? Math.abs(dt) + 'ms' : (Math.abs(dt)/1000).toFixed(3) + 's';
                var traces = mtGetTraceData();
                var html = '<span class="dt-label">Δt=' + dtStr + '</span>';
                traces.forEach(function(tr) {
                    var v1 = mtInterpolateAt(tr, QD.pointA.x);
                    var v2 = mtInterpolateAt(tr, pointB.x);
                    if (v1 !== null && v2 !== null) {
                        var dv = v2 - v1;
                        var cls = dv >= 0 ? 'dt-pos' : 'dt-neg';
                        html += '<span class="dt-sep">│</span>';
                        html += '<span class="' + cls + '">Δ' + tr.name.split('_')[0] + '=' + (dv>=0?'+':'') + dv.toFixed(2) + tr.unit + '</span>';
                    }
                });
                
                // Create draggable overlay
                var overlay = document.createElement('div');
                overlay.className = 'mt-delta-overlay';
                overlay.id = 'mt-delta-overlay';
                overlay.innerHTML = html;
                overlay.style.top = Math.max(10, evt.clientY - 40) + 'px';
                overlay.style.left = Math.max(10, evt.clientX - 100) + 'px';
                document.body.appendChild(overlay);
                QD.overlayEl = overlay;
                
                // Make draggable
                var _dx=0, _dy=0;
                overlay.addEventListener('mousedown', function(e) {
                    _dx = e.clientX - overlay.offsetLeft;
                    _dy = e.clientY - overlay.offsetTop;
                    function _mv(e2) { overlay.style.left=(e2.clientX-_dx)+'px'; overlay.style.top=(e2.clientY-_dy)+'px'; }
                    function _up() { document.removeEventListener('mousemove',_mv); document.removeEventListener('mouseup',_up); }
                    document.addEventListener('mousemove',_mv);
                    document.addEventListener('mouseup',_up);
                });
                
                QD.active = false;
                document.querySelectorAll('.mt-quick-delta-btn').forEach(function(b) { b.classList.remove('active'); });
                mtShowStatus('Δt measurement complete. Press Esc to clear.');
                return true;
            }
        }
        
        function mtClearQuickDelta() {
            QD.active = false; QD.pointA = null;
            var overlay = document.getElementById('mt-delta-overlay');
            if (overlay) overlay.remove();
            QD.overlayEl = null;
            document.querySelectorAll('.mt-quick-delta-btn').forEach(function(b) { b.classList.remove('active'); });
        }

        // ================================================================
        // KEYBOARD
        // ================================================================
        document.addEventListener('keydown', function(e) {
            if (!MT.active) return;
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
            
            if (e.key === 'Escape') {
                mtHidePanel();
                mtClearQuickDelta();
                document.getElementById('mt-note-popup').classList.remove('visible');
                MT._pendingClick = null;
            } else if (e.key === 'c' || e.key === 'C') {
                mtSetMode('cursor');
            } else if (e.key === 'm' || e.key === 'M') {
                mtSetMode('marker');
            }
        });

        // ================================================================
        // INIT
        // ================================================================
        mtLoadMarkers();
        
        // Auto-attach when switching to charts view
        console.log('MT: Measurement module loaded');
    '''
