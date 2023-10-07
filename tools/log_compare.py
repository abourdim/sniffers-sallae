#!/usr/bin/env python3
"""
PowerBox Log Comparison Tool
Compare two CSV log files from PowerBox Diagnostic Sniffer

Usage:
    python log_compare.py baseline.csv test.csv
    python log_compare.py baseline.csv test.csv --html comparison.html
    python log_compare.py good.csv bad.csv --align relative
    python log_compare.py v1.csv v2.csv --tolerance voltage=2.0 current=0.5
"""

import argparse
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

# Plotly for HTML reports
try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False


@dataclass
class LogData:
    """Parsed data from a log file"""
    name: str
    rows: List[Dict] = field(default_factory=list)
    
    # Time
    start_time: datetime = None
    end_time: datetime = None
    duration: timedelta = None
    
    # Counts
    total_messages: int = 0
    crc_errors: int = 0
    
    # FSM
    fsm_states: List[Tuple[datetime, str]] = field(default_factory=list)
    fsm_state_durations: Dict[str, float] = field(default_factory=dict)
    
    # Faults
    fault_events: List[Tuple[datetime, int, str]] = field(default_factory=list)
    
    # Timeseries (relative time in seconds, value)
    ts_voltage: List[Tuple[float, float]] = field(default_factory=list)
    ts_current: List[Tuple[float, float]] = field(default_factory=list)
    ts_power: List[Tuple[float, float]] = field(default_factory=list)
    ts_frequency: List[Tuple[float, float]] = field(default_factory=list)
    ts_temp1: List[Tuple[float, float]] = field(default_factory=list)
    ts_temp2: List[Tuple[float, float]] = field(default_factory=list)
    
    # Stats
    voltage_stats: Dict = field(default_factory=dict)
    current_stats: Dict = field(default_factory=dict)
    power_stats: Dict = field(default_factory=dict)
    frequency_stats: Dict = field(default_factory=dict)
    temp1_stats: Dict = field(default_factory=dict)
    temp2_stats: Dict = field(default_factory=dict)


@dataclass
class Tolerances:
    """Comparison tolerances"""
    voltage: float = 5.0      # V
    current: float = 1.0      # A
    power: float = 100.0      # W
    frequency: float = 0.1    # Hz
    temperature: float = 5.0  # °C


@dataclass
class ComparisonResult:
    """Result of comparing two logs"""
    log1: LogData
    log2: LogData
    tolerances: Tolerances
    
    # Differences found
    duration_diff: float = 0.0
    message_count_diff: int = 0
    crc_error_diff: int = 0
    
    # FSM differences
    fsm_state_diff: List[str] = field(default_factory=list)
    fsm_missing_in_1: List[str] = field(default_factory=list)
    fsm_missing_in_2: List[str] = field(default_factory=list)
    
    # Fault differences
    faults_only_in_1: List[str] = field(default_factory=list)
    faults_only_in_2: List[str] = field(default_factory=list)
    
    # Electrical differences (exceeding tolerance)
    voltage_out_of_tolerance: bool = False
    current_out_of_tolerance: bool = False
    power_out_of_tolerance: bool = False
    frequency_out_of_tolerance: bool = False
    temp_out_of_tolerance: bool = False


def calc_stats(values: List[float]) -> Dict:
    """Calculate min/max/avg/stddev for a list of values"""
    if not values:
        return {"min": 0, "max": 0, "avg": 0, "stddev": 0, "count": 0}
    
    return {
        "min": min(values),
        "max": max(values),
        "avg": statistics.mean(values),
        "stddev": statistics.stdev(values) if len(values) > 1 else 0,
        "count": len(values)
    }


def parse_csv(filepath: str, name: str) -> LogData:
    """Parse CSV file into LogData structure"""
    data = LogData(name=name)
    
    last_fsm_state = None
    last_fsm_time = None
    last_fault_code = 0
    
    voltages, currents, powers, frequencies, temps1, temps2 = [], [], [], [], [], []
    
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            data.rows.append(row)
            data.total_messages += 1
            
            # Parse timestamp
            try:
                ts = datetime.fromisoformat(row['timestamp_iso'])
            except:
                continue
            
            if data.start_time is None:
                data.start_time = ts
            data.end_time = ts
            
            # Relative time in seconds
            rel_time = (ts - data.start_time).total_seconds() if data.start_time else 0
            
            # CRC errors
            if row.get('crc_valid') == '0':
                data.crc_errors += 1
            
            # FSM state tracking
            fsm_state = row.get('fsm_state', '')
            if fsm_state and fsm_state != last_fsm_state:
                data.fsm_states.append((ts, fsm_state))
                
                if last_fsm_state and last_fsm_time:
                    duration = (ts - last_fsm_time).total_seconds()
                    data.fsm_state_durations[last_fsm_state] = \
                        data.fsm_state_durations.get(last_fsm_state, 0) + duration
                
                last_fsm_state = fsm_state
                last_fsm_time = ts
            
            # Fault tracking
            fault_code_str = row.get('fault_code', '')
            if fault_code_str:
                try:
                    fault_code = int(fault_code_str)
                    if fault_code != 0 and fault_code != last_fault_code:
                        fault_name = row.get('fault_name', f'FAULT_{fault_code}')
                        data.fault_events.append((ts, fault_code, fault_name))
                    last_fault_code = fault_code
                except:
                    pass
            
            # Electrical data
            try:
                v = float(row.get('voltage_l1', ''))
                if v > 0:
                    voltages.append(v)
                    data.ts_voltage.append((rel_time, v))
            except:
                pass
            
            try:
                i = float(row.get('current_l1', ''))
                if i >= 0:
                    currents.append(i)
                    data.ts_current.append((rel_time, i))
            except:
                pass
            
            try:
                p = float(row.get('power_w', ''))
                powers.append(p)
                data.ts_power.append((rel_time, p))
            except:
                pass
            
            try:
                f = float(row.get('frequency', ''))
                if f > 0:
                    frequencies.append(f)
                    data.ts_frequency.append((rel_time, f))
            except:
                pass
            
            try:
                t1 = float(row.get('temp1', ''))
                if t1 > -40 and t1 < 150:
                    temps1.append(t1)
                    data.ts_temp1.append((rel_time, t1))
            except:
                pass
            
            try:
                t2 = float(row.get('temp2', ''))
                if t2 > -40 and t2 < 150:
                    temps2.append(t2)
                    data.ts_temp2.append((rel_time, t2))
            except:
                pass
    
    # Final calculations
    if data.start_time and data.end_time:
        data.duration = data.end_time - data.start_time
        
        if last_fsm_state and last_fsm_time:
            duration = (data.end_time - last_fsm_time).total_seconds()
            data.fsm_state_durations[last_fsm_state] = \
                data.fsm_state_durations.get(last_fsm_state, 0) + duration
    
    # Calculate stats
    data.voltage_stats = calc_stats(voltages)
    data.current_stats = calc_stats(currents)
    data.power_stats = calc_stats(powers)
    data.frequency_stats = calc_stats(frequencies)
    data.temp1_stats = calc_stats(temps1)
    data.temp2_stats = calc_stats(temps2)
    
    return data


def compare_logs(log1: LogData, log2: LogData, tolerances: Tolerances) -> ComparisonResult:
    """Compare two log files"""
    result = ComparisonResult(log1=log1, log2=log2, tolerances=tolerances)
    
    # Duration difference
    if log1.duration and log2.duration:
        result.duration_diff = abs(log1.duration.total_seconds() - log2.duration.total_seconds())
    
    # Message count difference
    result.message_count_diff = abs(log1.total_messages - log2.total_messages)
    
    # CRC error difference
    result.crc_error_diff = abs(log1.crc_errors - log2.crc_errors)
    
    # FSM state differences
    states1 = set(s for _, s in log1.fsm_states)
    states2 = set(s for _, s in log2.fsm_states)
    result.fsm_missing_in_1 = list(states2 - states1)
    result.fsm_missing_in_2 = list(states1 - states2)
    
    # Fault differences
    faults1 = set(name for _, _, name in log1.fault_events)
    faults2 = set(name for _, _, name in log2.fault_events)
    result.faults_only_in_1 = list(faults1 - faults2)
    result.faults_only_in_2 = list(faults2 - faults1)
    
    # Electrical tolerance checks
    def check_tolerance(stats1, stats2, tol):
        if stats1['count'] == 0 or stats2['count'] == 0:
            return False
        return abs(stats1['avg'] - stats2['avg']) > tol
    
    result.voltage_out_of_tolerance = check_tolerance(
        log1.voltage_stats, log2.voltage_stats, tolerances.voltage)
    result.current_out_of_tolerance = check_tolerance(
        log1.current_stats, log2.current_stats, tolerances.current)
    result.power_out_of_tolerance = check_tolerance(
        log1.power_stats, log2.power_stats, tolerances.power)
    result.frequency_out_of_tolerance = check_tolerance(
        log1.frequency_stats, log2.frequency_stats, tolerances.frequency)
    result.temp_out_of_tolerance = check_tolerance(
        log1.temp1_stats, log2.temp1_stats, tolerances.temperature)
    
    return result


def format_duration(td: timedelta) -> str:
    """Format timedelta as human readable string"""
    if td is None:
        return "N/A"
    total_seconds = int(td.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    elif minutes > 0:
        return f"{minutes}m {seconds}s"
    else:
        return f"{seconds}s"


def print_comparison(result: ComparisonResult):
    """Print comparison results to console"""
    log1, log2 = result.log1, result.log2
    
    print("\n" + "=" * 70)
    print("  POWERBOX LOG COMPARISON")
    print("=" * 70)
    
    # File info
    print(f"\n📁 Files:")
    print(f"  [A] {log1.name}")
    print(f"  [B] {log2.name}")
    
    # Session overview
    print("\n📊 SESSION OVERVIEW")
    print("-" * 60)
    print(f"  {'':20s} {'[A]':>15s} {'[B]':>15s} {'Diff':>15s}")
    print(f"  {'Duration':20s} {format_duration(log1.duration):>15s} {format_duration(log2.duration):>15s} {result.duration_diff:>13.1f}s")
    print(f"  {'Messages':20s} {log1.total_messages:>15,} {log2.total_messages:>15,} {result.message_count_diff:>15,}")
    print(f"  {'CRC Errors':20s} {log1.crc_errors:>15,} {log2.crc_errors:>15,} {result.crc_error_diff:>15,}")
    
    # FSM comparison
    print("\n🔄 FSM STATES")
    print("-" * 60)
    
    all_states = set(log1.fsm_state_durations.keys()) | set(log2.fsm_state_durations.keys())
    print(f"  {'State':25s} {'[A] Time':>12s} {'[B] Time':>12s} {'Diff':>12s}")
    for state in sorted(all_states):
        t1 = log1.fsm_state_durations.get(state, 0)
        t2 = log2.fsm_state_durations.get(state, 0)
        diff = t2 - t1
        marker = "⚠️" if abs(diff) > 5 else ""
        print(f"  {state:25s} {t1:>10.1f}s {t2:>10.1f}s {diff:>+10.1f}s {marker}")
    
    if result.fsm_missing_in_1:
        print(f"\n  ⚠️  States only in [B]: {', '.join(result.fsm_missing_in_1)}")
    if result.fsm_missing_in_2:
        print(f"  ⚠️  States only in [A]: {', '.join(result.fsm_missing_in_2)}")
    
    # Faults comparison
    print("\n⚠️  FAULTS")
    print("-" * 60)
    print(f"  [A] Fault events: {len(log1.fault_events)}")
    print(f"  [B] Fault events: {len(log2.fault_events)}")
    
    if result.faults_only_in_1:
        print(f"\n  Faults only in [A]: {', '.join(result.faults_only_in_1)}")
    if result.faults_only_in_2:
        print(f"  Faults only in [B]: {', '.join(result.faults_only_in_2)}")
    if not result.faults_only_in_1 and not result.faults_only_in_2:
        if not log1.fault_events and not log2.fault_events:
            print("  No faults in either log ✓")
        else:
            print("  Same fault types in both logs")
    
    # Electrical comparison
    print("\n⚡ ELECTRICAL COMPARISON")
    print("-" * 60)
    tol = result.tolerances
    
    def compare_stat(name, s1, s2, tol_val, unit, out_of_tol):
        if s1['count'] == 0 and s2['count'] == 0:
            return
        marker = "❌" if out_of_tol else "✓"
        diff = s2['avg'] - s1['avg'] if s1['count'] > 0 and s2['count'] > 0 else 0
        print(f"  {name:15s} [A] avg={s1['avg']:>8.2f}{unit}  [B] avg={s2['avg']:>8.2f}{unit}  diff={diff:>+8.2f}{unit} (tol={tol_val}{unit}) {marker}")
    
    compare_stat("Voltage", log1.voltage_stats, log2.voltage_stats, tol.voltage, "V", result.voltage_out_of_tolerance)
    compare_stat("Current", log1.current_stats, log2.current_stats, tol.current, "A", result.current_out_of_tolerance)
    compare_stat("Power", log1.power_stats, log2.power_stats, tol.power, "W", result.power_out_of_tolerance)
    compare_stat("Frequency", log1.frequency_stats, log2.frequency_stats, tol.frequency, "Hz", result.frequency_out_of_tolerance)
    compare_stat("Temp 1", log1.temp1_stats, log2.temp1_stats, tol.temperature, "°C", result.temp_out_of_tolerance)
    compare_stat("Temp 2", log1.temp2_stats, log2.temp2_stats, tol.temperature, "°C", False)
    
    # Summary
    print("\n📋 SUMMARY")
    print("-" * 60)
    issues = []
    if result.fsm_missing_in_1 or result.fsm_missing_in_2:
        issues.append("FSM state differences")
    if result.faults_only_in_1 or result.faults_only_in_2:
        issues.append("Fault differences")
    if result.voltage_out_of_tolerance:
        issues.append("Voltage out of tolerance")
    if result.current_out_of_tolerance:
        issues.append("Current out of tolerance")
    if result.power_out_of_tolerance:
        issues.append("Power out of tolerance")
    if result.frequency_out_of_tolerance:
        issues.append("Frequency out of tolerance")
    if result.temp_out_of_tolerance:
        issues.append("Temperature out of tolerance")
    if result.crc_error_diff > 0:
        issues.append(f"CRC error difference ({result.crc_error_diff})")
    
    if issues:
        print(f"  ⚠️  {len(issues)} difference(s) found:")
        for issue in issues:
            print(f"     - {issue}")
    else:
        print("  ✅ Logs are similar within tolerances")
    
    print("\n" + "=" * 70 + "\n")


def generate_html_comparison(result: ComparisonResult, output_path: str):
    """Generate HTML comparison report with overlaid charts"""
    if not PLOTLY_AVAILABLE:
        print("ERROR: Plotly not installed. Run: pip install plotly")
        sys.exit(1)
    
    log1, log2 = result.log1, result.log2
    
    # Create subplots
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'Voltage (V)', 'Current (A)',
            'Power (W)', 'Frequency (Hz)',
            'Temperature 1 (°C)', 'Temperature 2 (°C)'
        ),
        vertical_spacing=0.1,
        horizontal_spacing=0.08
    )
    
    # Colors
    color1 = '#00d4ff'  # Cyan for log1
    color2 = '#ff6644'  # Orange for log2
    
    # Voltage
    if log1.ts_voltage:
        times, values = zip(*log1.ts_voltage)
        fig.add_trace(go.Scatter(x=times, y=values, name=f'[A] {log1.name}',
                                  line=dict(color=color1, width=1), legendgroup='A'), row=1, col=1)
    if log2.ts_voltage:
        times, values = zip(*log2.ts_voltage)
        fig.add_trace(go.Scatter(x=times, y=values, name=f'[B] {log2.name}',
                                  line=dict(color=color2, width=1), legendgroup='B'), row=1, col=1)
    
    # Current
    if log1.ts_current:
        times, values = zip(*log1.ts_current)
        fig.add_trace(go.Scatter(x=times, y=values, name='[A]',
                                  line=dict(color=color1, width=1), legendgroup='A', showlegend=False), row=1, col=2)
    if log2.ts_current:
        times, values = zip(*log2.ts_current)
        fig.add_trace(go.Scatter(x=times, y=values, name='[B]',
                                  line=dict(color=color2, width=1), legendgroup='B', showlegend=False), row=1, col=2)
    
    # Power
    if log1.ts_power:
        times, values = zip(*log1.ts_power)
        fig.add_trace(go.Scatter(x=times, y=values, name='[A]',
                                  line=dict(color=color1, width=1), legendgroup='A', showlegend=False), row=2, col=1)
    if log2.ts_power:
        times, values = zip(*log2.ts_power)
        fig.add_trace(go.Scatter(x=times, y=values, name='[B]',
                                  line=dict(color=color2, width=1), legendgroup='B', showlegend=False), row=2, col=1)
    
    # Frequency
    if log1.ts_frequency:
        times, values = zip(*log1.ts_frequency)
        fig.add_trace(go.Scatter(x=times, y=values, name='[A]',
                                  line=dict(color=color1, width=1), legendgroup='A', showlegend=False), row=2, col=2)
    if log2.ts_frequency:
        times, values = zip(*log2.ts_frequency)
        fig.add_trace(go.Scatter(x=times, y=values, name='[B]',
                                  line=dict(color=color2, width=1), legendgroup='B', showlegend=False), row=2, col=2)
    
    # Temperature 1
    if log1.ts_temp1:
        times, values = zip(*log1.ts_temp1)
        fig.add_trace(go.Scatter(x=times, y=values, name='[A]',
                                  line=dict(color=color1, width=1), legendgroup='A', showlegend=False), row=3, col=1)
    if log2.ts_temp1:
        times, values = zip(*log2.ts_temp1)
        fig.add_trace(go.Scatter(x=times, y=values, name='[B]',
                                  line=dict(color=color2, width=1), legendgroup='B', showlegend=False), row=3, col=1)
    
    # Temperature 2
    if log1.ts_temp2:
        times, values = zip(*log1.ts_temp2)
        fig.add_trace(go.Scatter(x=times, y=values, name='[A]',
                                  line=dict(color=color1, width=1), legendgroup='A', showlegend=False), row=3, col=2)
    if log2.ts_temp2:
        times, values = zip(*log2.ts_temp2)
        fig.add_trace(go.Scatter(x=times, y=values, name='[B]',
                                  line=dict(color=color2, width=1), legendgroup='B', showlegend=False), row=3, col=2)
    
    # Update x-axis labels
    fig.update_xaxes(title_text="Time (s)", row=3, col=1)
    fig.update_xaxes(title_text="Time (s)", row=3, col=2)
    
    # Update layout
    fig.update_layout(
        title=dict(
            text=f'<b>PowerBox Log Comparison</b><br><sub>[A] {log1.name} vs [B] {log2.name}</sub>',
            x=0.5
        ),
        template='plotly_dark',
        height=900,
        showlegend=True,
        legend=dict(orientation='h', y=1.05)
    )
    
    # Build comparison summary HTML
    issues = []
    if result.fsm_missing_in_1 or result.fsm_missing_in_2:
        issues.append("FSM state differences")
    if result.faults_only_in_1 or result.faults_only_in_2:
        issues.append("Fault differences")
    if result.voltage_out_of_tolerance:
        issues.append("Voltage out of tolerance")
    if result.current_out_of_tolerance:
        issues.append("Current out of tolerance")
    if result.power_out_of_tolerance:
        issues.append("Power out of tolerance")
    if result.frequency_out_of_tolerance:
        issues.append("Frequency out of tolerance")
    
    status_color = '#ff4444' if issues else '#44ff44'
    status_text = f'{len(issues)} difference(s) found' if issues else 'Logs are similar ✓'
    
    summary_html = f"""
    <div style="background:#1a1a2e; padding:20px; border-radius:10px; margin:20px 0; font-family:monospace;">
        <h2 style="color:#00d4ff; margin-top:0;">📊 Comparison Summary</h2>
        
        <div style="display:flex; gap:40px;">
            <div style="flex:1;">
                <h3 style="color:{color1};">[A] {log1.name}</h3>
                <table style="color:#ffffff;">
                    <tr><td>Duration:</td><td>{format_duration(log1.duration)}</td></tr>
                    <tr><td>Messages:</td><td>{log1.total_messages:,}</td></tr>
                    <tr><td>CRC Errors:</td><td>{log1.crc_errors}</td></tr>
                    <tr><td>Faults:</td><td>{len(log1.fault_events)}</td></tr>
                </table>
            </div>
            <div style="flex:1;">
                <h3 style="color:{color2};">[B] {log2.name}</h3>
                <table style="color:#ffffff;">
                    <tr><td>Duration:</td><td>{format_duration(log2.duration)}</td></tr>
                    <tr><td>Messages:</td><td>{log2.total_messages:,}</td></tr>
                    <tr><td>CRC Errors:</td><td>{log2.crc_errors}</td></tr>
                    <tr><td>Faults:</td><td>{len(log2.fault_events)}</td></tr>
                </table>
            </div>
        </div>
        
        <h3 style="color:{status_color}; margin-top:20px;">Result: {status_text}</h3>
        {"<ul style='color:#ff4444;'>" + "".join(f"<li>{i}</li>" for i in issues) + "</ul>" if issues else ""}
        
        <h3 style="color:#ffaa00; margin-top:20px;">⚡ Electrical Comparison (Averages)</h3>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr style="background:#2a2a4e;">
                <th style="padding:8px; text-align:left;">Parameter</th>
                <th style="color:{color1};">[A]</th>
                <th style="color:{color2};">[B]</th>
                <th>Diff</th>
                <th>Tolerance</th>
                <th>Status</th>
            </tr>
            <tr>
                <td style="padding:5px;">Voltage</td>
                <td>{log1.voltage_stats['avg']:.1f}V</td>
                <td>{log2.voltage_stats['avg']:.1f}V</td>
                <td>{log2.voltage_stats['avg']-log1.voltage_stats['avg']:+.1f}V</td>
                <td>±{result.tolerances.voltage}V</td>
                <td>{'❌' if result.voltage_out_of_tolerance else '✓'}</td>
            </tr>
            <tr>
                <td style="padding:5px;">Current</td>
                <td>{log1.current_stats['avg']:.2f}A</td>
                <td>{log2.current_stats['avg']:.2f}A</td>
                <td>{log2.current_stats['avg']-log1.current_stats['avg']:+.2f}A</td>
                <td>±{result.tolerances.current}A</td>
                <td>{'❌' if result.current_out_of_tolerance else '✓'}</td>
            </tr>
            <tr>
                <td style="padding:5px;">Power</td>
                <td>{log1.power_stats['avg']:.0f}W</td>
                <td>{log2.power_stats['avg']:.0f}W</td>
                <td>{log2.power_stats['avg']-log1.power_stats['avg']:+.0f}W</td>
                <td>±{result.tolerances.power}W</td>
                <td>{'❌' if result.power_out_of_tolerance else '✓'}</td>
            </tr>
            <tr>
                <td style="padding:5px;">Frequency</td>
                <td>{log1.frequency_stats['avg']:.2f}Hz</td>
                <td>{log2.frequency_stats['avg']:.2f}Hz</td>
                <td>{log2.frequency_stats['avg']-log1.frequency_stats['avg']:+.3f}Hz</td>
                <td>±{result.tolerances.frequency}Hz</td>
                <td>{'❌' if result.frequency_out_of_tolerance else '✓'}</td>
            </tr>
        </table>
    </div>
    """
    
    # Full HTML
    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>PowerBox Log Comparison</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        body {{ background: #0f0f1a; color: #ffffff; font-family: Arial, sans-serif; margin: 0; padding: 20px; }}
        h1 {{ text-align: center; color: #00d4ff; }}
    </style>
</head>
<body>
    <h1>🔌 PowerBox Log Comparison</h1>
    {summary_html}
    {fig.to_html(full_html=False, include_plotlyjs=False)}
    <p style="text-align:center; color:#666; margin-top:20px;">Generated by PowerBox Log Compare Tool</p>
</body>
</html>
"""
    
    with open(output_path, 'w') as f:
        f.write(html)
    
    print(f"✅ HTML comparison saved to: {output_path}")


def parse_tolerance_args(tolerance_strs: List[str]) -> Tolerances:
    """Parse tolerance arguments like 'voltage=2.0'"""
    tol = Tolerances()
    
    if not tolerance_strs:
        return tol
    
    for t in tolerance_strs:
        try:
            name, value = t.split('=')
            value = float(value)
            if name == 'voltage':
                tol.voltage = value
            elif name == 'current':
                tol.current = value
            elif name == 'power':
                tol.power = value
            elif name == 'frequency':
                tol.frequency = value
            elif name == 'temperature':
                tol.temperature = value
            else:
                print(f"Warning: Unknown tolerance '{name}'")
        except:
            print(f"Warning: Invalid tolerance format '{t}' (expected name=value)")
    
    return tol


def main():
    parser = argparse.ArgumentParser(
        description='Compare two PowerBox CSV log files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python log_compare.py baseline.csv test.csv
  python log_compare.py good.csv bad.csv --html comparison.html
  python log_compare.py v1.csv v2.csv --tolerance voltage=2.0 current=0.5

Tolerance options (defaults):
  voltage=5.0      Voltage tolerance in V
  current=1.0      Current tolerance in A
  power=100.0      Power tolerance in W
  frequency=0.1    Frequency tolerance in Hz
  temperature=5.0  Temperature tolerance in °C
        """
    )
    
    parser.add_argument('file1', help='First CSV log file (baseline)')
    parser.add_argument('file2', help='Second CSV log file (test)')
    parser.add_argument('--html', metavar='OUTPUT', help='Generate HTML comparison report')
    parser.add_argument('--tolerance', '-t', action='append', metavar='NAME=VALUE',
                        help='Set comparison tolerance (can be used multiple times)')
    parser.add_argument('--align', choices=['relative', 'absolute'], default='relative',
                        help='Time alignment mode (default: relative)')
    
    args = parser.parse_args()
    
    # Check files exist
    for f in [args.file1, args.file2]:
        if not Path(f).exists():
            print(f"ERROR: File not found: {f}")
            sys.exit(1)
    
    # Parse tolerances
    tolerances = parse_tolerance_args(args.tolerance)
    
    # Parse CSV files
    print(f"Parsing {args.file1}...")
    log1 = parse_csv(args.file1, Path(args.file1).name)
    print(f"  Loaded {len(log1.rows):,} rows")
    
    print(f"Parsing {args.file2}...")
    log2 = parse_csv(args.file2, Path(args.file2).name)
    print(f"  Loaded {len(log2.rows):,} rows")
    
    # Compare
    result = compare_logs(log1, log2, tolerances)
    
    # Print results
    print_comparison(result)
    
    # Generate HTML if requested
    if args.html:
        generate_html_comparison(result, args.html)


if __name__ == '__main__':
    main()
