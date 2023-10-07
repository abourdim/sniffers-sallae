"""
PowerBox Diagnostic Sniffer - HTML Report Generator
Generates standalone HTML reports with interactive charts using Plotly.js
"""

import json
from datetime import datetime
from typing import Dict, List
from core.constants import FAULT_CODES, LIMITS, get_fault_severity


class ReportGenerator:
    """
    Generates standalone HTML diagnostic reports with embedded charts
    """
    
    def __init__(self, stats_engine):
        self.stats = stats_engine
    
    def generate(self, output_path: str = None) -> str:
        """
        Generate HTML report
        
        Args:
            output_path: Path for output file. If None, auto-generates name.
        
        Returns:
            Path to generated report
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            output_path = f"powerbox_report_{timestamp}.html"
        
        summary = self.stats.get_summary()
        meter_data = self.stats.get_meter_data_for_charts()
        temp_data = self.stats.get_temperature_data_for_charts()
        supercap_data = self.stats.get_supercap_data_for_charts()
        fault_events = self.stats.get_fault_events()
        
        html = self._build_html(summary, meter_data, temp_data, supercap_data, fault_events)
        
        with open(output_path, 'w') as f:
            f.write(html)
        
        return output_path
    
    def _build_html(self, summary: Dict, meter_data: Dict, temp_data: Dict, 
                    supercap_data: Dict, fault_events: List) -> str:
        """Build complete HTML document"""
        
        # Health score calculation
        health_score = self._calculate_health_score(summary)
        health_color = "#4caf50" if health_score >= 90 else "#ff9800" if health_score >= 70 else "#f44336"
        
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PowerBox Diagnostic Report - {summary["session"]["start_time"].strftime("%Y-%m-%d %H:%M") if summary["session"]["start_time"] else "Unknown"}</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }}
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        
        header {{
            background: linear-gradient(135deg, #1a237e, #283593);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }}
        header h1 {{ font-size: 1.8rem; margin-bottom: 10px; }}
        header .subtitle {{ opacity: 0.9; }}
        
        .health-score {{
            display: inline-block;
            background: {health_color};
            color: white;
            padding: 10px 20px;
            border-radius: 30px;
            font-size: 1.2rem;
            font-weight: bold;
            margin-top: 15px;
        }}
        
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-bottom: 20px; }}
        
        .card {{
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .card h2 {{
            font-size: 1.1rem;
            color: #1a237e;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #e0e0e0;
        }}
        
        .stat-row {{
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #f0f0f0;
        }}
        .stat-row:last-child {{ border-bottom: none; }}
        .stat-label {{ color: #666; }}
        .stat-value {{ font-weight: 600; }}
        .stat-value.good {{ color: #4caf50; }}
        .stat-value.warning {{ color: #ff9800; }}
        .stat-value.error {{ color: #f44336; }}
        
        .chart-container {{
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .chart-container h2 {{
            font-size: 1.1rem;
            color: #1a237e;
            margin-bottom: 15px;
        }}
        
        .fault-list {{
            max-height: 400px;
            overflow-y: auto;
        }}
        .fault-item {{
            padding: 12px;
            margin-bottom: 10px;
            border-radius: 8px;
            border-left: 4px solid;
        }}
        .fault-item.critical {{ background: #ffebee; border-color: #c62828; }}
        .fault-item.high {{ background: #fff3e0; border-color: #ef6c00; }}
        .fault-item.medium {{ background: #fff8e1; border-color: #f9a825; }}
        .fault-item.low {{ background: #e3f2fd; border-color: #1976d2; }}
        
        .fault-time {{ font-size: 0.85rem; color: #666; }}
        .fault-code {{ font-weight: bold; margin: 5px 0; }}
        .fault-context {{ font-size: 0.85rem; color: #888; }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.9rem;
        }}
        th, td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
        }}
        th {{ background: #f5f5f5; font-weight: 600; }}
        tr:hover {{ background: #fafafa; }}
        
        .badge {{
            display: inline-block;
            padding: 3px 8px;
            border-radius: 12px;
            font-size: 0.75rem;
            font-weight: 600;
        }}
        .badge-critical {{ background: #ffcdd2; color: #c62828; }}
        .badge-high {{ background: #ffe0b2; color: #e65100; }}
        .badge-medium {{ background: #fff9c4; color: #f57f17; }}
        .badge-low {{ background: #bbdefb; color: #1565c0; }}
        
        footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 0.85rem;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>⚡ PowerBox Diagnostic Report</h1>
            <p class="subtitle">EVIC ↔ Power Board Communication Analysis</p>
            <div class="health-score">Health Score: {health_score}%</div>
        </header>
        
        <!-- Summary Cards -->
        <div class="grid">
            {self._build_session_card(summary)}
            {self._build_communication_card(summary)}
            {self._build_fault_summary_card(summary)}
            {self._build_state_card(summary)}
        </div>
        
        <!-- Electrical Charts -->
        <div class="chart-container">
            <h2>📊 Voltage Trend</h2>
            <div id="voltage-chart" style="height: 300px;"></div>
        </div>
        
        <div class="chart-container">
            <h2>📊 Current & Power</h2>
            <div id="power-chart" style="height: 300px;"></div>
        </div>
        
        <div class="chart-container">
            <h2>📊 Frequency</h2>
            <div id="frequency-chart" style="height: 250px;"></div>
        </div>
        
        <div class="chart-container">
            <h2>🌡️ Temperature</h2>
            <div id="temperature-chart" style="height: 250px;"></div>
        </div>
        
        <div class="chart-container">
            <h2>🔋 Supercap Voltage</h2>
            <div id="supercap-chart" style="height: 250px;"></div>
        </div>
        
        <!-- Fault Events -->
        <div class="card">
            <h2>⚠️ Fault Events ({len(fault_events)})</h2>
            {self._build_fault_list(fault_events)}
        </div>
        
        <!-- Electrical Statistics Table -->
        <div class="card" style="margin-top: 20px;">
            <h2>📈 Electrical Statistics</h2>
            {self._build_electrical_table(summary)}
        </div>
        
        <footer>
            <p>Generated by PowerBox Diagnostic Sniffer</p>
            <p>{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </footer>
    </div>
    
    <script>
        // Chart data
        const meterData = {json.dumps(meter_data)};
        const tempData = {json.dumps(temp_data)};
        const supercapData = {json.dumps(supercap_data)};
        const limits = {json.dumps(LIMITS)};
        
        // Common layout options
        const commonLayout = {{
            margin: {{ t: 30, r: 30, b: 50, l: 60 }},
            showlegend: true,
            legend: {{ orientation: 'h', y: -0.15 }},
            hovermode: 'x unified',
        }};
        
        // Voltage Chart
        if (meterData.timestamps.length > 0) {{
            const voltageTraces = [
                {{ x: meterData.timestamps, y: meterData.voltage_l1, name: 'L1', type: 'scatter', line: {{ color: '#e53935' }} }},
                {{ x: meterData.timestamps, y: meterData.voltage_l2, name: 'L2', type: 'scatter', line: {{ color: '#43a047' }} }},
                {{ x: meterData.timestamps, y: meterData.voltage_l3, name: 'L3', type: 'scatter', line: {{ color: '#1e88e5' }} }},
            ];
            
            const voltageLayout = {{
                ...commonLayout,
                yaxis: {{ title: 'Voltage (V)', range: [200, 260] }},
                shapes: [
                    {{ type: 'line', y0: limits.voltage_max, y1: limits.voltage_max, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                    {{ type: 'line', y0: limits.voltage_min, y1: limits.voltage_min, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                ]
            }};
            
            Plotly.newPlot('voltage-chart', voltageTraces, voltageLayout, {{ responsive: true }});
        }} else {{
            document.getElementById('voltage-chart').innerHTML = '<p style="text-align:center;color:#999;padding:50px;">No voltage data available</p>';
        }}
        
        // Power Chart
        if (meterData.timestamps.length > 0) {{
            const powerTraces = [
                {{ x: meterData.timestamps, y: meterData.current_l1, name: 'Current L1 (A)', type: 'scatter', yaxis: 'y', line: {{ color: '#ff7043' }} }},
                {{ x: meterData.timestamps, y: meterData.active_power.map(p => p/1000), name: 'Power (kW)', type: 'scatter', yaxis: 'y2', line: {{ color: '#7e57c2' }} }},
            ];
            
            const powerLayout = {{
                ...commonLayout,
                yaxis: {{ title: 'Current (A)', side: 'left' }},
                yaxis2: {{ title: 'Power (kW)', side: 'right', overlaying: 'y' }},
            }};
            
            Plotly.newPlot('power-chart', powerTraces, powerLayout, {{ responsive: true }});
        }} else {{
            document.getElementById('power-chart').innerHTML = '<p style="text-align:center;color:#999;padding:50px;">No power data available</p>';
        }}
        
        // Frequency Chart
        if (meterData.timestamps.length > 0) {{
            const freqTraces = [
                {{ x: meterData.timestamps, y: meterData.frequency, name: 'Frequency', type: 'scatter', fill: 'tozeroy', line: {{ color: '#26a69a' }} }},
            ];
            
            const freqLayout = {{
                ...commonLayout,
                yaxis: {{ title: 'Frequency (Hz)', range: [49, 51] }},
                shapes: [
                    {{ type: 'line', y0: limits.frequency_max, y1: limits.frequency_max, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                    {{ type: 'line', y0: limits.frequency_min, y1: limits.frequency_min, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                    {{ type: 'line', y0: 50, y1: 50, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'green', dash: 'dot', width: 1 }} }},
                ]
            }};
            
            Plotly.newPlot('frequency-chart', freqTraces, freqLayout, {{ responsive: true }});
        }} else {{
            document.getElementById('frequency-chart').innerHTML = '<p style="text-align:center;color:#999;padding:50px;">No frequency data available</p>';
        }}
        
        // Temperature Chart
        if (tempData.timestamps.length > 0) {{
            const tempTraces = [
                {{ x: tempData.timestamps, y: tempData.temp1, name: 'Sensor 1', type: 'scatter', line: {{ color: '#ef5350' }} }},
                {{ x: tempData.timestamps, y: tempData.temp2, name: 'Sensor 2', type: 'scatter', line: {{ color: '#42a5f5' }} }},
            ];
            
            const tempLayout = {{
                ...commonLayout,
                yaxis: {{ title: 'Temperature (°C)' }},
                shapes: [
                    {{ type: 'line', y0: limits.temp_warning, y1: limits.temp_warning, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'orange', dash: 'dash', width: 1 }} }},
                    {{ type: 'line', y0: limits.temp_max, y1: limits.temp_max, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                ]
            }};
            
            Plotly.newPlot('temperature-chart', tempTraces, tempLayout, {{ responsive: true }});
        }} else {{
            document.getElementById('temperature-chart').innerHTML = '<p style="text-align:center;color:#999;padding:50px;">No temperature data available</p>';
        }}
        
        // Supercap Chart
        if (supercapData.timestamps.length > 0) {{
            const supercapTraces = [
                {{ x: supercapData.timestamps, y: supercapData.voltage, name: 'Supercap', type: 'scatter', fill: 'tozeroy', line: {{ color: '#ffa726' }} }},
            ];
            
            const supercapLayout = {{
                ...commonLayout,
                yaxis: {{ title: 'Voltage (V)', range: [15, 28] }},
                shapes: [
                    {{ type: 'line', y0: limits.supercap_warning, y1: limits.supercap_warning, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'orange', dash: 'dash', width: 1 }} }},
                    {{ type: 'line', y0: limits.supercap_min, y1: limits.supercap_min, x0: 0, x1: 1, xref: 'paper', line: {{ color: 'red', dash: 'dash', width: 1 }} }},
                ]
            }};
            
            Plotly.newPlot('supercap-chart', supercapTraces, supercapLayout, {{ responsive: true }});
        }} else {{
            document.getElementById('supercap-chart').innerHTML = '<p style="text-align:center;color:#999;padding:50px;">No supercap data available</p>';
        }}
    </script>
</body>
</html>'''
    
    def _calculate_health_score(self, summary: Dict) -> int:
        """Calculate overall health score (0-100)"""
        score = 100
        
        # Deduct for faults
        fault_count = summary["faults"]["total_events"]
        score -= min(fault_count * 10, 40)
        
        # Deduct for CRC errors
        crc_errors = summary["communication"]["crc_errors"]
        score -= min(crc_errors * 5, 20)
        
        # Deduct for anomalies
        anomaly_count = summary["anomalies"]["total"]
        score -= min(anomaly_count * 2, 20)
        
        return max(0, score)
    
    def _build_session_card(self, summary: Dict) -> str:
        """Build session summary card"""
        start = summary["session"]["start_time"]
        start_str = start.strftime("%Y-%m-%d %H:%M:%S") if start else "Unknown"
        
        return f'''
        <div class="card">
            <h2>📋 Session Summary</h2>
            <div class="stat-row">
                <span class="stat-label">Start Time</span>
                <span class="stat-value">{start_str}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Duration</span>
                <span class="stat-value">{summary["session"]["duration_str"]}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Total Messages</span>
                <span class="stat-value">{summary["messages"]["total"]:,}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Message Rate</span>
                <span class="stat-value">{summary["messages"]["rate_per_sec"]}/sec</span>
            </div>
        </div>'''
    
    def _build_communication_card(self, summary: Dict) -> str:
        """Build communication quality card"""
        quality = summary["communication"]["quality_percent"]
        quality_class = "good" if quality >= 99 else "warning" if quality >= 95 else "error"
        
        return f'''
        <div class="card">
            <h2>📡 Communication</h2>
            <div class="stat-row">
                <span class="stat-label">Quality</span>
                <span class="stat-value {quality_class}">{quality}%</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">CRC Errors</span>
                <span class="stat-value">{summary["communication"]["crc_errors"]}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">PB → EVIC</span>
                <span class="stat-value">{summary["messages"]["by_direction"].get("PB_TO_EVIC", 0):,}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">EVIC → PB</span>
                <span class="stat-value">{summary["messages"]["by_direction"].get("EVIC_TO_PB", 0):,}</span>
            </div>
        </div>'''
    
    def _build_fault_summary_card(self, summary: Dict) -> str:
        """Build fault summary card"""
        fault_count = summary["faults"]["total_events"]
        fault_class = "good" if fault_count == 0 else "warning" if fault_count < 3 else "error"
        active = summary["faults"]["active_fault"]
        
        return f'''
        <div class="card">
            <h2>⚠️ Faults</h2>
            <div class="stat-row">
                <span class="stat-label">Total Events</span>
                <span class="stat-value {fault_class}">{fault_count}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Active Fault</span>
                <span class="stat-value {"error" if active else "good"}">{active or "None"}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Anomalies</span>
                <span class="stat-value">{summary["anomalies"]["total"]}</span>
            </div>
        </div>'''
    
    def _build_state_card(self, summary: Dict) -> str:
        """Build state machine card"""
        return f'''
        <div class="card">
            <h2>🔄 State Machine</h2>
            <div class="stat-row">
                <span class="stat-label">Current State</span>
                <span class="stat-value">{summary["states"]["current"] or "Unknown"}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Transitions</span>
                <span class="stat-value">{summary["states"]["transitions"]}</span>
            </div>
        </div>'''
    
    def _build_fault_list(self, fault_events: List) -> str:
        """Build fault events list"""
        if not fault_events:
            return '<p style="color: #4caf50; padding: 20px; text-align: center;">✓ No faults recorded</p>'
        
        items = []
        for fault in fault_events[-20:]:  # Show last 20 faults
            severity = fault.severity.lower()
            time_str = fault.timestamp.strftime("%H:%M:%S.") + f"{fault.timestamp.microsecond // 1000:03d}"
            duration = f" ({fault.duration_ms:.0f}ms)" if fault.duration_ms else " (ongoing)"
            
            items.append(f'''
            <div class="fault-item {severity}">
                <div class="fault-time">{time_str}{duration}</div>
                <div class="fault-code">
                    <span class="badge badge-{severity}">{severity.upper()}</span>
                    {fault.fault_code}: {fault.fault_name}
                </div>
                <div class="fault-context">State: {fault.fsm_state_at_fault} | Supercap: {fault.supercap_at_fault:.1f}V</div>
            </div>''')
        
        return f'<div class="fault-list">{"".join(items)}</div>'
    
    def _build_electrical_table(self, summary: Dict) -> str:
        """Build electrical statistics table"""
        rows = []
        
        params = [
            ("Voltage L1", "voltage_l1", "V"),
            ("Voltage L2", "voltage_l2", "V"),
            ("Voltage L3", "voltage_l3", "V"),
            ("Current L1", "current_l1", "A"),
            ("Frequency", "frequency", "Hz"),
            ("Active Power", "active_power", "W"),
        ]
        
        for label, key, unit in params:
            data = summary["electrical"].get(key, {})
            if data.get("min") is not None:
                rows.append(f'''
                <tr>
                    <td>{label}</td>
                    <td>{data["min"]} {unit}</td>
                    <td>{data["max"]} {unit}</td>
                    <td>{data["avg"]} {unit}</td>
                </tr>''')
        
        if not rows:
            return '<p style="color: #999; text-align: center; padding: 20px;">No electrical data available</p>'
        
        return f'''
        <table>
            <thead>
                <tr><th>Parameter</th><th>Min</th><th>Max</th><th>Average</th></tr>
            </thead>
            <tbody>
                {"".join(rows)}
            </tbody>
        </table>'''
