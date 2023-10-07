#!/usr/bin/env python3
"""
PowerBox Log Analyzer
Analyzes CSV log files from PowerBox Diagnostic Sniffer

Usage:
    python log_analyzer.py session.csv
    python log_analyzer.py session.csv --html report.html
    python log_analyzer.py session.csv --find faults
    python log_analyzer.py session.csv --find state-changes
    python log_analyzer.py session.csv --find crc-errors
    python log_analyzer.py session.csv --stats-only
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
import json

# Plotly for HTML reports
try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False


@dataclass
class SessionStats:
    """Statistics for a logging session"""
    # Time
    start_time: datetime = None
    end_time: datetime = None
    duration: timedelta = None
    
    # Message counts
    total_messages: int = 0
    messages_by_type: Dict[str, int] = field(default_factory=dict)
    messages_by_direction: Dict[str, int] = field(default_factory=dict)
    
    # CRC
    crc_errors: int = 0
    crc_error_times: List[datetime] = field(default_factory=list)
    
    # FSM
    fsm_states: List[Tuple[datetime, str]] = field(default_factory=list)
    fsm_state_durations: Dict[str, float] = field(default_factory=dict)
    
    # Faults
    fault_events: List[Tuple[datetime, int, str]] = field(default_factory=list)
    fault_counts: Dict[str, int] = field(default_factory=dict)
    
    # Electrical - lists for statistics
    voltages: List[float] = field(default_factory=list)
    currents: List[float] = field(default_factory=list)
    powers: List[float] = field(default_factory=list)
    frequencies: List[float] = field(default_factory=list)
    
    # Temperature
    temps1: List[float] = field(default_factory=list)
    temps2: List[float] = field(default_factory=list)
    
    # Supercap
    supercaps: List[float] = field(default_factory=list)
    
    # Energy
    energies: List[float] = field(default_factory=list)
    
    # Timeseries data for charts
    ts_voltage: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_current: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_power: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_frequency: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_temp1: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_temp2: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_supercap: List[Tuple[datetime, float]] = field(default_factory=list)
    ts_fsm: List[Tuple[datetime, str]] = field(default_factory=list)
    ts_energy: List[Tuple[datetime, float]] = field(default_factory=list)
    
    # Anomalies
    anomalies: List[Tuple[datetime, str, str]] = field(default_factory=list)  # (time, type, description)
    
    # Charging sessions
    charging_sessions: List[Dict] = field(default_factory=list)


def parse_csv(filepath: str) -> Tuple[List[Dict], SessionStats]:
    """Parse CSV file and compute statistics"""
    rows = []
    stats = SessionStats()
    
    last_fsm_state = None
    last_fsm_time = None
    last_fault_code = 0
    last_ts = None
    
    # For charging session detection
    charging_session_start = None
    charging_session_data = None
    
    # For anomaly detection
    fsm_changes_window = []  # (timestamp, state) for rapid change detection
    
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            rows.append(row)
            stats.total_messages += 1
            
            # Parse timestamp
            try:
                ts = datetime.fromisoformat(row['timestamp_iso'])
            except:
                continue
            
            if stats.start_time is None:
                stats.start_time = ts
            stats.end_time = ts
            
            # === ANOMALY: Data gaps ===
            if last_ts:
                gap = (ts - last_ts).total_seconds()
                if gap > 0.5:  # More than 500ms gap
                    stats.anomalies.append((ts, "DATA_GAP", f"Gap of {gap:.2f}s detected"))
            last_ts = ts
            
            # Message type counts
            msg_type = row.get('type', 'UNKNOWN')
            stats.messages_by_type[msg_type] = stats.messages_by_type.get(msg_type, 0) + 1
            
            # Direction counts
            direction = row.get('direction', 'UNKNOWN')
            stats.messages_by_direction[direction] = stats.messages_by_direction.get(direction, 0) + 1
            
            # CRC errors
            if row.get('crc_valid') == '0':
                stats.crc_errors += 1
                stats.crc_error_times.append(ts)
            
            # FSM state tracking
            fsm_state = row.get('fsm_state', '')
            if fsm_state and fsm_state != last_fsm_state:
                stats.fsm_states.append((ts, fsm_state))
                stats.ts_fsm.append((ts, fsm_state))
                
                # Track for rapid state change detection
                fsm_changes_window.append((ts, fsm_state))
                # Keep only last 10 seconds of changes
                fsm_changes_window = [(t, s) for t, s in fsm_changes_window 
                                       if (ts - t).total_seconds() < 10]
                
                # === ANOMALY: Rapid state changes ===
                if len(fsm_changes_window) > 5:
                    stats.anomalies.append((ts, "RAPID_STATE_CHANGE", 
                        f"{len(fsm_changes_window)} state changes in 10s"))
                
                # Calculate duration in previous state
                if last_fsm_state and last_fsm_time:
                    duration = (ts - last_fsm_time).total_seconds()
                    stats.fsm_state_durations[last_fsm_state] = \
                        stats.fsm_state_durations.get(last_fsm_state, 0) + duration
                
                # === CHARGING SESSION DETECTION ===
                # Session starts when entering CHARGING_MAIN or CHARGING_AUX
                if fsm_state in ('CHARGING_MAIN', 'CHARGING_AUX') and charging_session_start is None:
                    charging_session_start = ts
                    charging_session_data = {
                        'start_time': ts,
                        'end_time': None,
                        'duration': 0,
                        'peak_current': 0,
                        'peak_power': 0,
                        'energy_start': None,
                        'energy_end': None,
                        'energy_delivered': 0,
                        'end_reason': 'unknown',
                        'type': fsm_state
                    }
                
                # Session ends when leaving CHARGING_* states
                elif last_fsm_state in ('CHARGING_MAIN', 'CHARGING_AUX') and \
                     fsm_state not in ('CHARGING_MAIN', 'CHARGING_AUX'):
                    if charging_session_data:
                        charging_session_data['end_time'] = ts
                        charging_session_data['duration'] = (ts - charging_session_start).total_seconds()
                        charging_session_data['end_reason'] = 'fault' if 'FAULT' in fsm_state else 'normal'
                        if charging_session_data['energy_start'] and charging_session_data['energy_end']:
                            charging_session_data['energy_delivered'] = \
                                charging_session_data['energy_end'] - charging_session_data['energy_start']
                        stats.charging_sessions.append(charging_session_data)
                        charging_session_start = None
                        charging_session_data = None
                
                last_fsm_state = fsm_state
                last_fsm_time = ts
            
            # Fault tracking
            fault_code_str = row.get('fault_code', '')
            if fault_code_str:
                try:
                    fault_code = int(fault_code_str)
                    if fault_code != 0 and fault_code != last_fault_code:
                        fault_name = row.get('fault_name', f'FAULT_{fault_code}')
                        stats.fault_events.append((ts, fault_code, fault_name))
                        stats.fault_counts[fault_name] = stats.fault_counts.get(fault_name, 0) + 1
                    last_fault_code = fault_code
                except:
                    pass
            
            # Electrical data
            try:
                v = float(row.get('voltage_l1', ''))
                if v > 0:
                    stats.voltages.append(v)
                    stats.ts_voltage.append((ts, v))
                    # === ANOMALY: Voltage out of range ===
                    if v < 200 or v > 260:
                        stats.anomalies.append((ts, "VOLTAGE_ANOMALY", f"Voltage {v:.1f}V out of range"))
            except:
                pass
            
            try:
                i = float(row.get('current_l1', ''))
                if i >= 0:
                    stats.currents.append(i)
                    stats.ts_current.append((ts, i))
                    # Update charging session peak
                    if charging_session_data and i > charging_session_data['peak_current']:
                        charging_session_data['peak_current'] = i
            except:
                pass
            
            try:
                p = float(row.get('power_w', ''))
                stats.powers.append(p)
                stats.ts_power.append((ts, p))
                # Update charging session peak
                if charging_session_data and p > charging_session_data['peak_power']:
                    charging_session_data['peak_power'] = p
            except:
                pass
            
            try:
                f = float(row.get('frequency', ''))
                if f > 0:
                    stats.frequencies.append(f)
                    stats.ts_frequency.append((ts, f))
                    # === ANOMALY: Frequency out of range ===
                    if f < 49 or f > 51:
                        stats.anomalies.append((ts, "FREQUENCY_ANOMALY", f"Frequency {f:.2f}Hz out of range"))
            except:
                pass
            
            # Energy
            try:
                e = float(row.get('energy_fwd', ''))
                if e >= 0:
                    stats.energies.append(e)
                    stats.ts_energy.append((ts, e))
                    # Track energy for charging session
                    if charging_session_data:
                        if charging_session_data['energy_start'] is None:
                            charging_session_data['energy_start'] = e
                        charging_session_data['energy_end'] = e
            except:
                pass
            
            # Temperature
            try:
                t1 = float(row.get('temp1', ''))
                if t1 > -40 and t1 < 150:
                    stats.temps1.append(t1)
                    stats.ts_temp1.append((ts, t1))
                    # === ANOMALY: Temperature out of range ===
                    if t1 < 0 or t1 > 80:
                        stats.anomalies.append((ts, "TEMP_ANOMALY", f"Temp1 {t1:.1f}°C out of range"))
            except:
                pass
            
            try:
                t2 = float(row.get('temp2', ''))
                if t2 > -40 and t2 < 150:
                    stats.temps2.append(t2)
                    stats.ts_temp2.append((ts, t2))
                    if t2 < 0 or t2 > 80:
                        stats.anomalies.append((ts, "TEMP_ANOMALY", f"Temp2 {t2:.1f}°C out of range"))
            except:
                pass
            
            # Supercap
            try:
                sc = float(row.get('supercap_v', ''))
                if sc > 0:
                    stats.supercaps.append(sc)
                    stats.ts_supercap.append((ts, sc))
            except:
                pass
    
    # Final calculations
    if stats.start_time and stats.end_time:
        stats.duration = stats.end_time - stats.start_time
        
        # Add final state duration
        if last_fsm_state and last_fsm_time:
            duration = (stats.end_time - last_fsm_time).total_seconds()
            stats.fsm_state_durations[last_fsm_state] = \
                stats.fsm_state_durations.get(last_fsm_state, 0) + duration
    
    # Close any open charging session
    if charging_session_data:
        charging_session_data['end_time'] = stats.end_time
        charging_session_data['duration'] = (stats.end_time - charging_session_start).total_seconds()
        charging_session_data['end_reason'] = 'log_end'
        if charging_session_data['energy_start'] and charging_session_data['energy_end']:
            charging_session_data['energy_delivered'] = \
                charging_session_data['energy_end'] - charging_session_data['energy_start']
        stats.charging_sessions.append(charging_session_data)
    
    # === ANOMALY: CRC error bursts ===
    # Detect 3+ errors within 5 seconds
    for i, t1 in enumerate(stats.crc_error_times):
        burst_count = sum(1 for t2 in stats.crc_error_times[i:] 
                         if (t2 - t1).total_seconds() < 5)
        if burst_count >= 3:
            # Only report first occurrence of burst
            if not any(a[1] == "CRC_BURST" and abs((a[0] - t1).total_seconds()) < 5 
                      for a in stats.anomalies):
                stats.anomalies.append((t1, "CRC_BURST", f"{burst_count} CRC errors within 5s"))
    
    # Sort anomalies by time
    stats.anomalies.sort(key=lambda x: x[0])
    
    return rows, stats


def calc_stats(values: List[float]) -> Dict:
    """Calculate min/max/avg/stddev for a list of values"""
    if not values:
        return {"min": None, "max": None, "avg": None, "stddev": None, "count": 0}
    
    return {
        "min": min(values),
        "max": max(values),
        "avg": statistics.mean(values),
        "stddev": statistics.stdev(values) if len(values) > 1 else 0,
        "count": len(values)
    }


def format_duration(td: timedelta) -> str:
    """Format timedelta as human readable string"""
    total_seconds = int(td.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    elif minutes > 0:
        return f"{minutes}m {seconds}s"
    else:
        return f"{seconds}s"


def print_summary(stats: SessionStats, filepath: str):
    """Print summary to console"""
    print("\n" + "=" * 70)
    print(f"  POWERBOX LOG ANALYSIS: {Path(filepath).name}")
    print("=" * 70)
    
    # Session overview
    print("\n📊 SESSION OVERVIEW")
    print("-" * 40)
    if stats.start_time:
        print(f"  Start:      {stats.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  End:        {stats.end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  Duration:   {format_duration(stats.duration)}")
    print(f"  Messages:   {stats.total_messages:,}")
    if stats.duration and stats.duration.total_seconds() > 0:
        rate = stats.total_messages / stats.duration.total_seconds()
        print(f"  Rate:       {rate:.1f} msg/sec")
    
    # Message breakdown
    print("\n📨 MESSAGE TYPES")
    print("-" * 40)
    for msg_type, count in sorted(stats.messages_by_type.items(), key=lambda x: -x[1]):
        pct = 100 * count / stats.total_messages if stats.total_messages > 0 else 0
        print(f"  {msg_type:30s} {count:6,} ({pct:5.1f}%)")
    
    # CRC
    print("\n🔒 CRC STATUS")
    print("-" * 40)
    crc_ok = stats.total_messages - stats.crc_errors
    print(f"  Valid:      {crc_ok:,}")
    print(f"  Errors:     {stats.crc_errors:,}")
    if stats.total_messages > 0:
        error_rate = 100 * stats.crc_errors / stats.total_messages
        print(f"  Error Rate: {error_rate:.3f}%")
    
    # FSM States
    if stats.fsm_states:
        print("\n🔄 FSM STATE TRANSITIONS")
        print("-" * 40)
        print(f"  Total transitions: {len(stats.fsm_states)}")
        print("\n  Time in each state:")
        total_time = sum(stats.fsm_state_durations.values())
        for state, duration in sorted(stats.fsm_state_durations.items(), key=lambda x: -x[1]):
            pct = 100 * duration / total_time if total_time > 0 else 0
            print(f"    {state:25s} {duration:8.1f}s ({pct:5.1f}%)")
    
    # Faults
    print("\n⚠️  FAULTS")
    print("-" * 40)
    if stats.fault_events:
        print(f"  Total fault events: {len(stats.fault_events)}")
        print("\n  Fault counts:")
        for fault, count in sorted(stats.fault_counts.items(), key=lambda x: -x[1]):
            print(f"    {fault:35s} {count:4}")
        print("\n  Fault timeline:")
        for ts, code, name in stats.fault_events[:10]:  # Show first 10
            print(f"    [{ts.strftime('%H:%M:%S')}] {name}")
        if len(stats.fault_events) > 10:
            print(f"    ... and {len(stats.fault_events) - 10} more")
    else:
        print("  No faults detected ✓")
    
    # Electrical stats
    print("\n⚡ ELECTRICAL STATISTICS")
    print("-" * 40)
    
    v_stats = calc_stats(stats.voltages)
    if v_stats['count'] > 0:
        print(f"  Voltage L1:   min={v_stats['min']:.1f}V  max={v_stats['max']:.1f}V  avg={v_stats['avg']:.1f}V  σ={v_stats['stddev']:.2f}")
    
    i_stats = calc_stats(stats.currents)
    if i_stats['count'] > 0:
        print(f"  Current L1:   min={i_stats['min']:.2f}A  max={i_stats['max']:.2f}A  avg={i_stats['avg']:.2f}A  σ={i_stats['stddev']:.3f}")
    
    p_stats = calc_stats(stats.powers)
    if p_stats['count'] > 0:
        print(f"  Power:        min={p_stats['min']:.0f}W  max={p_stats['max']:.0f}W  avg={p_stats['avg']:.0f}W  σ={p_stats['stddev']:.1f}")
    
    f_stats = calc_stats(stats.frequencies)
    if f_stats['count'] > 0:
        print(f"  Frequency:    min={f_stats['min']:.2f}Hz  max={f_stats['max']:.2f}Hz  avg={f_stats['avg']:.2f}Hz  σ={f_stats['stddev']:.3f}")
    
    # Temperature
    print("\n🌡️  TEMPERATURE")
    print("-" * 40)
    t1_stats = calc_stats(stats.temps1)
    t2_stats = calc_stats(stats.temps2)
    if t1_stats['count'] > 0:
        print(f"  Sensor 1:     min={t1_stats['min']:.1f}°C  max={t1_stats['max']:.1f}°C  avg={t1_stats['avg']:.1f}°C")
    if t2_stats['count'] > 0:
        print(f"  Sensor 2:     min={t2_stats['min']:.1f}°C  max={t2_stats['max']:.1f}°C  avg={t2_stats['avg']:.1f}°C")
    
    # Supercap
    sc_stats = calc_stats(stats.supercaps)
    if sc_stats['count'] > 0:
        print(f"\n🔋 SUPERCAP")
        print("-" * 40)
        print(f"  Voltage:      min={sc_stats['min']:.1f}V  max={sc_stats['max']:.1f}V  avg={sc_stats['avg']:.1f}V")
    
    # Charging Sessions
    if stats.charging_sessions:
        print(f"\n🔌 CHARGING SESSIONS")
        print("-" * 40)
        print(f"  Total sessions: {len(stats.charging_sessions)}")
        total_energy = sum(s['energy_delivered'] for s in stats.charging_sessions)
        total_duration = sum(s['duration'] for s in stats.charging_sessions)
        print(f"  Total charging time: {format_duration(timedelta(seconds=total_duration))}")
        if total_energy > 0:
            print(f"  Total energy delivered: {total_energy:.1f} Wh ({total_energy/1000:.2f} kWh)")
        
        print("\n  Session details:")
        for i, session in enumerate(stats.charging_sessions, 1):
            start_str = session['start_time'].strftime('%H:%M:%S')
            dur_str = format_duration(timedelta(seconds=session['duration']))
            reason = session['end_reason']
            reason_icon = '✓' if reason == 'normal' else ('⚠' if reason == 'fault' else '...')
            print(f"    #{i}: [{start_str}] {dur_str:>10s}  peak={session['peak_current']:.1f}A/{session['peak_power']:.0f}W  {reason_icon} {reason}")
            if session['energy_delivered'] > 0:
                print(f"        Energy: {session['energy_delivered']:.1f} Wh")
    
    # Anomalies
    print(f"\n🚨 ANOMALIES")
    print("-" * 40)
    if stats.anomalies:
        # Group anomalies by type
        anomaly_counts = {}
        for ts, atype, desc in stats.anomalies:
            anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1
        
        print(f"  Total anomalies detected: {len(stats.anomalies)}")
        print("\n  By type:")
        for atype, count in sorted(anomaly_counts.items(), key=lambda x: -x[1]):
            icon = {'DATA_GAP': '⏱️', 'VOLTAGE_ANOMALY': '⚡', 'FREQUENCY_ANOMALY': '〰️', 
                    'TEMP_ANOMALY': '🌡️', 'CRC_BURST': '❌', 'RAPID_STATE_CHANGE': '🔄'}.get(atype, '⚠️')
            print(f"    {icon} {atype:25s} {count:4}")
        
        print("\n  Recent anomalies (last 10):")
        for ts, atype, desc in stats.anomalies[-10:]:
            print(f"    [{ts.strftime('%H:%M:%S')}] {atype}: {desc}")
    else:
        print("  No anomalies detected ✓")
    
    print("\n" + "=" * 70 + "\n")


def find_events(rows: List[Dict], stats: SessionStats, event_type: str):
    """Find and print specific events"""
    print(f"\n🔍 FINDING: {event_type.upper()}")
    print("-" * 60)
    
    if event_type == 'faults':
        if not stats.fault_events:
            print("  No faults found.")
            return
        print(f"  Found {len(stats.fault_events)} fault event(s):\n")
        for ts, code, name in stats.fault_events:
            print(f"  [{ts.strftime('%Y-%m-%d %H:%M:%S')}] Code {code}: {name}")
    
    elif event_type == 'state-changes':
        if not stats.fsm_states:
            print("  No state changes found.")
            return
        print(f"  Found {len(stats.fsm_states)} state change(s):\n")
        prev_state = None
        for ts, state in stats.fsm_states:
            if prev_state:
                print(f"  [{ts.strftime('%Y-%m-%d %H:%M:%S')}] {prev_state} → {state}")
            else:
                print(f"  [{ts.strftime('%Y-%m-%d %H:%M:%S')}] Initial: {state}")
            prev_state = state
    
    elif event_type == 'crc-errors':
        if not stats.crc_error_times:
            print("  No CRC errors found. ✓")
            return
        print(f"  Found {len(stats.crc_error_times)} CRC error(s):\n")
        for ts in stats.crc_error_times[:50]:  # Limit to 50
            print(f"  [{ts.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}] CRC ERROR")
        if len(stats.crc_error_times) > 50:
            print(f"  ... and {len(stats.crc_error_times) - 50} more")
    
    elif event_type == 'anomalies':
        if not stats.anomalies:
            print("  No anomalies found. ✓")
            return
        print(f"  Found {len(stats.anomalies)} anomaly(ies):\n")
        for ts, atype, desc in stats.anomalies:
            print(f"  [{ts.strftime('%Y-%m-%d %H:%M:%S')}] {atype}: {desc}")
    
    elif event_type == 'sessions':
        if not stats.charging_sessions:
            print("  No charging sessions found.")
            return
        print(f"  Found {len(stats.charging_sessions)} charging session(s):\n")
        for i, session in enumerate(stats.charging_sessions, 1):
            print(f"  Session #{i}:")
            print(f"    Start:    {session['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"    End:      {session['end_time'].strftime('%Y-%m-%d %H:%M:%S') if session['end_time'] else 'ongoing'}")
            print(f"    Duration: {format_duration(timedelta(seconds=session['duration']))}")
            print(f"    Type:     {session['type']}")
            print(f"    Peak I:   {session['peak_current']:.1f} A")
            print(f"    Peak P:   {session['peak_power']:.0f} W")
            if session['energy_delivered'] > 0:
                print(f"    Energy:   {session['energy_delivered']:.1f} Wh ({session['energy_delivered']/1000:.3f} kWh)")
            print(f"    End:      {session['end_reason']}")
            print()
    
    else:
        print(f"  Unknown event type: {event_type}")
        print("  Valid types: faults, state-changes, crc-errors, anomalies, sessions")
    
    print()


def generate_html_report(stats: SessionStats, filepath: str, output_path: str):
    """Generate interactive HTML report with Plotly charts"""
    if not PLOTLY_AVAILABLE:
        print("ERROR: Plotly not installed. Run: pip install plotly")
        sys.exit(1)
    
    # Create subplots
    fig = make_subplots(
        rows=4, cols=2,
        subplot_titles=(
            'Voltage (V)', 'Current (A)',
            'Power (W)', 'Frequency (Hz)',
            'Temperature (°C)', 'Supercap Voltage (V)',
            'FSM State Timeline', 'Message Rate'
        ),
        vertical_spacing=0.08,
        horizontal_spacing=0.08
    )
    
    # Voltage
    if stats.ts_voltage:
        times, values = zip(*stats.ts_voltage)
        fig.add_trace(go.Scatter(x=times, y=values, name='Voltage L1', 
                                  line=dict(color='#00d4ff', width=1)), row=1, col=1)
    
    # Current
    if stats.ts_current:
        times, values = zip(*stats.ts_current)
        fig.add_trace(go.Scatter(x=times, y=values, name='Current L1',
                                  line=dict(color='#00ff88', width=1)), row=1, col=2)
    
    # Power
    if stats.ts_power:
        times, values = zip(*stats.ts_power)
        fig.add_trace(go.Scatter(x=times, y=values, name='Power',
                                  line=dict(color='#ffaa00', width=1)), row=2, col=1)
    
    # Frequency
    if stats.ts_frequency:
        times, values = zip(*stats.ts_frequency)
        fig.add_trace(go.Scatter(x=times, y=values, name='Frequency',
                                  line=dict(color='#ff66ff', width=1)), row=2, col=2)
    
    # Temperature
    if stats.ts_temp1:
        times, values = zip(*stats.ts_temp1)
        fig.add_trace(go.Scatter(x=times, y=values, name='Temp 1',
                                  line=dict(color='#ff4444', width=1)), row=3, col=1)
    if stats.ts_temp2:
        times, values = zip(*stats.ts_temp2)
        fig.add_trace(go.Scatter(x=times, y=values, name='Temp 2',
                                  line=dict(color='#ff8844', width=1)), row=3, col=1)
    
    # Supercap
    if stats.ts_supercap:
        times, values = zip(*stats.ts_supercap)
        fig.add_trace(go.Scatter(x=times, y=values, name='Supercap',
                                  line=dict(color='#44ff44', width=1)), row=3, col=2)
    
    # FSM State as step chart
    if stats.ts_fsm:
        times, states = zip(*stats.ts_fsm)
        # Convert states to numeric for plotting
        state_names = list(set(states))
        state_map = {s: i for i, s in enumerate(state_names)}
        state_values = [state_map[s] for s in states]
        
        fig.add_trace(go.Scatter(
            x=times, y=state_values, name='FSM State',
            mode='lines+markers',
            line=dict(color='#00ffff', width=2, shape='hv'),
            text=states,
            hovertemplate='%{text}<br>%{x}<extra></extra>'
        ), row=4, col=1)
        
        # Add state name annotations on y-axis
        fig.update_yaxes(
            tickmode='array',
            tickvals=list(range(len(state_names))),
            ticktext=state_names,
            row=4, col=1
        )
    
    # Message rate histogram (messages per second)
    if stats.ts_voltage:  # Use any timeseries
        times = [t for t, _ in stats.ts_voltage]
        if times:
            # Bin by second
            start = min(times)
            bins = defaultdict(int)
            for t in times:
                bin_key = int((t - start).total_seconds())
                bins[bin_key] += 1
            
            bin_times = [start + timedelta(seconds=k) for k in sorted(bins.keys())]
            bin_counts = [bins[k] for k in sorted(bins.keys())]
            
            fig.add_trace(go.Bar(x=bin_times, y=bin_counts, name='Msg/sec',
                                  marker_color='#6666ff'), row=4, col=2)
    
    # Add fault markers
    for ts, code, name in stats.fault_events:
        for row in [1, 2]:
            for col in [1, 2]:
                fig.add_vline(x=ts, line=dict(color='red', width=1, dash='dash'),
                             row=row, col=col)
    
    # Update layout
    fig.update_layout(
        title=dict(
            text=f'<b>PowerBox Log Analysis</b><br><sub>{Path(filepath).name}</sub>',
            x=0.5
        ),
        template='plotly_dark',
        height=1200,
        showlegend=True,
        legend=dict(orientation='h', y=-0.05)
    )
    
    # Generate statistics HTML
    v_stats = calc_stats(stats.voltages)
    i_stats = calc_stats(stats.currents)
    p_stats = calc_stats(stats.powers)
    f_stats = calc_stats(stats.frequencies)
    t1_stats = calc_stats(stats.temps1)
    t2_stats = calc_stats(stats.temps2)
    sc_stats = calc_stats(stats.supercaps)
    
    # Charging sessions HTML
    sessions_html = ""
    if stats.charging_sessions:
        total_energy = sum(s['energy_delivered'] for s in stats.charging_sessions)
        sessions_html = f"""
        <h3 style="color:#00ff88; margin-top:20px;">🔌 Charging Sessions ({len(stats.charging_sessions)})</h3>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr style="background:#2a2a4e;"><th style="padding:8px;">#</th><th>Start</th><th>Duration</th><th>Peak I</th><th>Peak P</th><th>Energy</th><th>End</th></tr>
            {"".join(f"<tr><td style='padding:5px;'>{i}</td><td>{s['start_time'].strftime('%H:%M:%S')}</td><td>{format_duration(timedelta(seconds=s['duration']))}</td><td>{s['peak_current']:.1f}A</td><td>{s['peak_power']:.0f}W</td><td>{s['energy_delivered']:.0f}Wh</td><td style='color:{('#44ff44' if s['end_reason']=='normal' else '#ff4444')};'>{s['end_reason']}</td></tr>" for i, s in enumerate(stats.charging_sessions, 1))}
        </table>
        <p style="color:#00ff88;">Total energy delivered: {total_energy:.0f} Wh ({total_energy/1000:.2f} kWh)</p>
        """
    
    # Anomalies HTML
    anomalies_html = ""
    if stats.anomalies:
        anomaly_counts = {}
        for ts, atype, desc in stats.anomalies:
            anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1
        
        anomalies_html = f"""
        <h3 style="color:#ff4444; margin-top:20px;">🚨 Anomalies ({len(stats.anomalies)})</h3>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr style="background:#2a2a4e;"><th style="padding:8px; text-align:left;">Type</th><th>Count</th></tr>
            {"".join(f"<tr><td style='padding:5px;'>{atype}</td><td>{count}</td></tr>" for atype, count in sorted(anomaly_counts.items(), key=lambda x: -x[1]))}
        </table>
        <details style="margin-top:10px;">
            <summary style="cursor:pointer; color:#ff8888;">Show all anomalies</summary>
            <ul style="color:#ffffff; max-height:200px; overflow-y:auto;">
                {"".join(f"<li>[{ts.strftime('%H:%M:%S')}] {atype}: {desc}</li>" for ts, atype, desc in stats.anomalies)}
            </ul>
        </details>
        """
    
    stats_html = f"""
    <div style="background:#1a1a2e; padding:20px; border-radius:10px; margin:20px 0; font-family:monospace;">
        <h2 style="color:#00d4ff; margin-top:0;">📊 Session Summary</h2>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr><td style="padding:5px;">Start:</td><td>{stats.start_time.strftime('%Y-%m-%d %H:%M:%S') if stats.start_time else 'N/A'}</td></tr>
            <tr><td style="padding:5px;">End:</td><td>{stats.end_time.strftime('%Y-%m-%d %H:%M:%S') if stats.end_time else 'N/A'}</td></tr>
            <tr><td style="padding:5px;">Duration:</td><td>{format_duration(stats.duration) if stats.duration else 'N/A'}</td></tr>
            <tr><td style="padding:5px;">Messages:</td><td>{stats.total_messages:,}</td></tr>
            <tr><td style="padding:5px;">CRC Errors:</td><td style="color:{'#ff4444' if stats.crc_errors else '#44ff44'};">{stats.crc_errors}</td></tr>
            <tr><td style="padding:5px;">Faults:</td><td style="color:{'#ff4444' if stats.fault_events else '#44ff44'};">{len(stats.fault_events)}</td></tr>
            <tr><td style="padding:5px;">Anomalies:</td><td style="color:{'#ff4444' if stats.anomalies else '#44ff44'};">{len(stats.anomalies)}</td></tr>
            <tr><td style="padding:5px;">Charging Sessions:</td><td>{len(stats.charging_sessions)}</td></tr>
        </table>
        
        <h3 style="color:#00ff88; margin-top:20px;">⚡ Electrical Statistics</h3>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr style="background:#2a2a4e;"><th style="padding:8px; text-align:left;">Parameter</th><th>Min</th><th>Max</th><th>Avg</th><th>σ</th></tr>
            <tr><td style="padding:5px;">Voltage L1</td><td>{v_stats['min']:.1f}V</td><td>{v_stats['max']:.1f}V</td><td>{v_stats['avg']:.1f}V</td><td>{v_stats['stddev']:.2f}</td></tr>
            <tr><td style="padding:5px;">Current L1</td><td>{i_stats['min']:.2f}A</td><td>{i_stats['max']:.2f}A</td><td>{i_stats['avg']:.2f}A</td><td>{i_stats['stddev']:.3f}</td></tr>
            <tr><td style="padding:5px;">Power</td><td>{p_stats['min']:.0f}W</td><td>{p_stats['max']:.0f}W</td><td>{p_stats['avg']:.0f}W</td><td>{p_stats['stddev']:.1f}</td></tr>
            <tr><td style="padding:5px;">Frequency</td><td>{f_stats['min']:.2f}Hz</td><td>{f_stats['max']:.2f}Hz</td><td>{f_stats['avg']:.2f}Hz</td><td>{f_stats['stddev']:.3f}</td></tr>
            <tr><td style="padding:5px;">Temp 1</td><td>{t1_stats['min']:.1f}°C</td><td>{t1_stats['max']:.1f}°C</td><td>{t1_stats['avg']:.1f}°C</td><td>-</td></tr>
            <tr><td style="padding:5px;">Temp 2</td><td>{t2_stats['min']:.1f}°C</td><td>{t2_stats['max']:.1f}°C</td><td>{t2_stats['avg']:.1f}°C</td><td>-</td></tr>
            <tr><td style="padding:5px;">Supercap</td><td>{sc_stats['min']:.1f}V</td><td>{sc_stats['max']:.1f}V</td><td>{sc_stats['avg']:.1f}V</td><td>-</td></tr>
        </table>
        
        {"<h3 style='color:#ff4444; margin-top:20px;'>⚠️ Faults</h3><ul style='color:#ffffff;'>" + ''.join(f"<li>{name}: {count}</li>" for name, count in stats.fault_counts.items()) + "</ul>" if stats.fault_counts else ""}
        
        <h3 style="color:#ffaa00; margin-top:20px;">🔄 FSM State Durations</h3>
        <table style="color:#ffffff; width:100%; border-collapse:collapse;">
            <tr style="background:#2a2a4e;"><th style="padding:8px; text-align:left;">State</th><th>Duration</th><th>%</th></tr>
            {"".join(f"<tr><td style='padding:5px;'>{state}</td><td>{duration:.1f}s</td><td>{100*duration/sum(stats.fsm_state_durations.values()):.1f}%</td></tr>" for state, duration in sorted(stats.fsm_state_durations.items(), key=lambda x: -x[1])) if stats.fsm_state_durations else "<tr><td colspan='3'>No state data</td></tr>"}
        </table>
        
        {sessions_html}
        {anomalies_html}
    </div>
    """
    
    # Full HTML
    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>PowerBox Log Analysis - {Path(filepath).name}</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        body {{ background: #0f0f1a; color: #ffffff; font-family: Arial, sans-serif; margin: 0; padding: 20px; }}
        h1 {{ text-align: center; color: #00d4ff; }}
    </style>
</head>
<body>
    <h1>🔌 PowerBox Log Analysis</h1>
    {stats_html}
    {fig.to_html(full_html=False, include_plotlyjs=False)}
    <p style="text-align:center; color:#666; margin-top:20px;">Generated by PowerBox Log Analyzer</p>
</body>
</html>
"""
    
    with open(output_path, 'w') as f:
        f.write(html)
    
    print(f"✅ HTML report saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Analyze PowerBox CSV log files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python log_analyzer.py session.csv                    # Print full summary
  python log_analyzer.py session.csv --html report.html # Generate HTML report
  python log_analyzer.py session.csv --find faults      # Find fault events
  python log_analyzer.py session.csv --find state-changes
  python log_analyzer.py session.csv --find crc-errors
  python log_analyzer.py session.csv --find anomalies   # Find anomalies
  python log_analyzer.py session.csv --find sessions    # Find charging sessions
  python log_analyzer.py session.csv --stats-only       # Quick stats only
        """
    )
    
    parser.add_argument('csvfile', help='CSV log file to analyze')
    parser.add_argument('--html', metavar='OUTPUT', help='Generate HTML report')
    parser.add_argument('--find', choices=['faults', 'state-changes', 'crc-errors', 'anomalies', 'sessions'],
                        help='Find specific events')
    parser.add_argument('--stats-only', action='store_true',
                        help='Print only basic statistics')
    
    args = parser.parse_args()
    
    # Check file exists
    if not Path(args.csvfile).exists():
        print(f"ERROR: File not found: {args.csvfile}")
        sys.exit(1)
    
    # Parse CSV
    print(f"Parsing {args.csvfile}...")
    rows, stats = parse_csv(args.csvfile)
    print(f"Loaded {len(rows):,} rows")
    
    # Handle different modes
    if args.find:
        find_events(rows, stats, args.find)
    elif args.stats_only:
        print(f"\nQuick Stats for {Path(args.csvfile).name}:")
        print(f"  Duration: {format_duration(stats.duration) if stats.duration else 'N/A'}")
        print(f"  Messages: {stats.total_messages:,}")
        print(f"  CRC Errors: {stats.crc_errors}")
        print(f"  Faults: {len(stats.fault_events)}")
        print(f"  Anomalies: {len(stats.anomalies)}")
        print(f"  Charging Sessions: {len(stats.charging_sessions)}")
    else:
        print_summary(stats, args.csvfile)
    
    # Generate HTML if requested
    if args.html:
        generate_html_report(stats, args.csvfile, args.html)


if __name__ == '__main__':
    main()
