#!/usr/bin/env python3
"""
PowerBox Diagnostic Suite - Web Launcher
A web-based interface for the PowerBox diagnostic tools.

Usage:
    python launcher_server.py
    # Opens http://0.0.0.0:8080 automatically

Features:
    - Visual file browser for CSV logs
    - Run log analysis with inline results
    - Compare two logs side-by-side
    - Start/stop sniffer simulation
    - Embedded real-time dashboard
    - Persistent settings
"""

import os
import sys
import json
import subprocess
import threading
import webbrowser
import signal
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List

try:
    from flask import Flask, jsonify, request, Response, send_file
except ImportError:
    print("Flask not installed. Installing...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "flask", "--break-system-packages"])
    from flask import Flask, jsonify, request, Response, send_file

# Get script directory
SCRIPT_DIR = Path(__file__).parent.absolute()
CONFIG_FILE = SCRIPT_DIR / "launcher_config.json"

# Flask app
app = Flask(__name__)

# Global state
sniffer_process: Optional[subprocess.Popen] = None
sniffer_output: List[str] = []

# Default settings
DEFAULT_SETTINGS = {
    "pb_port": "/dev/ttyUSB0",
    "evic_port": "/dev/ttyUSB1",
    "ws_port": 8765,
    "http_port": 8766,
    "verbosity": 1,
    "log_dir": str(SCRIPT_DIR),
    "auto_open_reports": True
}


def load_settings() -> Dict:
    """Load settings from config file"""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r') as f:
                settings = json.load(f)
                # Merge with defaults
                return {**DEFAULT_SETTINGS, **settings}
        except:
            pass
    return DEFAULT_SETTINGS.copy()


def save_settings(settings: Dict):
    """Save settings to config file"""
    with open(CONFIG_FILE, 'w') as f:
        json.dump(settings, f, indent=2)


def get_csv_files() -> List[Dict]:
    """List CSV files in log directory"""
    settings = load_settings()
    log_dir = Path(settings['log_dir'])
    files = []
    
    for csv_file in sorted(log_dir.glob("*.csv"), key=lambda x: x.stat().st_mtime, reverse=True):
        stat = csv_file.stat()
        files.append({
            "name": csv_file.name,
            "path": str(csv_file),
            "size": stat.st_size,
            "size_human": f"{stat.st_size / 1024:.1f} KB" if stat.st_size < 1024*1024 else f"{stat.st_size / 1024/1024:.1f} MB",
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "modified_human": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        })
    
    return files[:20]  # Limit to 20 most recent


def get_html_reports() -> List[Dict]:
    """List HTML report files"""
    settings = load_settings()
    log_dir = Path(settings['log_dir'])
    files = []
    
    for html_file in sorted(log_dir.glob("*analysis*.html"), key=lambda x: x.stat().st_mtime, reverse=True):
        stat = html_file.stat()
        files.append({
            "name": html_file.name,
            "path": str(html_file),
            "modified_human": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        })
    
    for html_file in sorted(log_dir.glob("comparison*.html"), key=lambda x: x.stat().st_mtime, reverse=True):
        stat = html_file.stat()
        files.append({
            "name": html_file.name,
            "path": str(html_file),
            "modified_human": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        })
    
    return files[:10]


# =============================================================================
# API Endpoints
# =============================================================================

@app.route('/api/files')
def api_files():
    """List CSV files"""
    return jsonify({
        "csv_files": get_csv_files(),
        "html_reports": get_html_reports()
    })


@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    """Get or save settings"""
    if request.method == 'POST':
        settings = request.json
        save_settings(settings)
        return jsonify({"status": "ok"})
    else:
        return jsonify(load_settings())


@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    """Run log analyzer on a CSV file"""
    data = request.json
    csv_file = data.get('file')
    
    if not csv_file or not Path(csv_file).exists():
        return jsonify({"error": "File not found"}), 400
    
    # Generate HTML output path
    html_file = csv_file.replace('.csv', '_analysis.html')
    
    # Run analyzer
    try:
        result = subprocess.run(
            [sys.executable, str(SCRIPT_DIR / "tools" / "log_analyzer.py"), csv_file, "--html", html_file],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        return jsonify({
            "status": "ok",
            "stdout": result.stdout,
            "stderr": result.stderr,
            "html_report": html_file if Path(html_file).exists() else None
        })
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Analysis timed out"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/compare', methods=['POST'])
def api_compare():
    """Compare two CSV files"""
    data = request.json
    file1 = data.get('file1')
    file2 = data.get('file2')
    
    if not file1 or not Path(file1).exists():
        return jsonify({"error": "File 1 not found"}), 400
    if not file2 or not Path(file2).exists():
        return jsonify({"error": "File 2 not found"}), 400
    
    # Generate HTML output path
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    settings = load_settings()
    html_file = str(Path(settings['log_dir']) / f"comparison_{timestamp}.html")
    
    # Run comparison
    try:
        result = subprocess.run(
            [sys.executable, str(SCRIPT_DIR / "tools" / "log_compare.py"), file1, file2, "--html", html_file],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        return jsonify({
            "status": "ok",
            "stdout": result.stdout,
            "stderr": result.stderr,
            "html_report": html_file if Path(html_file).exists() else None
        })
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Comparison timed out"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sniffer/start', methods=['POST'])
def api_sniffer_start():
    """Start the sniffer"""
    global sniffer_process, sniffer_output
    
    if sniffer_process and sniffer_process.poll() is None:
        return jsonify({"error": "Sniffer already running"}), 400
    
    data = request.json
    mode = data.get('mode', 'simulate')
    scenario = data.get('scenario', 'normal')
    settings = load_settings()
    
    # Build command
    cmd = [sys.executable, str(SCRIPT_DIR / "core" / "sniffer.py")]
    
    if mode == 'simulate':
        cmd.extend(["--simulate"])
        if scenario:
            cmd.extend(["--scenario", scenario])
    else:
        cmd.extend(["--pb-port", settings['pb_port']])
        cmd.extend(["--evic-port", settings['evic_port']])
    
    cmd.extend(["--websocket"])
    cmd.extend(["--ws-port", str(settings['ws_port'])])
    cmd.extend(["-v", str(settings['verbosity'])])
    
    # Start process
    try:
        sniffer_output = []
        sniffer_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        # Start output reader thread
        def read_output():
            for line in sniffer_process.stdout:
                sniffer_output.append(line.rstrip())
                if len(sniffer_output) > 100:
                    sniffer_output.pop(0)
        
        threading.Thread(target=read_output, daemon=True).start()
        
        return jsonify({
            "status": "ok",
            "pid": sniffer_process.pid,
            "dashboard_url": f"http://0.0.0.0:{settings['http_port']}"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sniffer/stop', methods=['POST'])
def api_sniffer_stop():
    """Stop the sniffer"""
    global sniffer_process
    
    if not sniffer_process or sniffer_process.poll() is not None:
        return jsonify({"status": "ok", "message": "Sniffer not running"})
    
    try:
        sniffer_process.terminate()
        sniffer_process.wait(timeout=5)
        return jsonify({"status": "ok"})
    except subprocess.TimeoutExpired:
        sniffer_process.kill()
        return jsonify({"status": "ok", "message": "Force killed"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sniffer/status')
def api_sniffer_status():
    """Get sniffer status"""
    global sniffer_process, sniffer_output
    
    running = sniffer_process and sniffer_process.poll() is None
    settings = load_settings()
    
    return jsonify({
        "running": running,
        "pid": sniffer_process.pid if running else None,
        "dashboard_url": f"http://0.0.0.0:{settings['http_port']}" if running else None,
        "output": sniffer_output[-20:] if sniffer_output else []
    })


@app.route('/api/scenarios')
def api_scenarios():
    """List available scenarios"""
    scenarios = [
        {"id": "normal", "name": "Normal Charge", "duration": "43s", "description": "Complete charge cycle"},
        {"id": "power_failure", "name": "Power Failure", "duration": "16s", "description": "AC mains loss"},
        {"id": "ground_fault", "name": "Ground Fault", "duration": "20s", "description": "RCD trip"},
        {"id": "overcurrent", "name": "Overcurrent", "duration": "15s", "description": "Current limit exceeded"},
        {"id": "overvoltage", "name": "Overvoltage", "duration": "14s", "description": "Grid voltage high"},
        {"id": "undervoltage", "name": "Undervoltage", "duration": "14s", "description": "Grid voltage low"},
        {"id": "contactor_weld", "name": "Contactor Weld", "duration": "18s", "description": "Welded contactor"},
        {"id": "temperature", "name": "Temperature", "duration": "31s", "description": "Thermal rise"},
        {"id": "mc2_comm", "name": "MC2 Comm Failure", "duration": "20s", "description": "MC2 communication failure"},
        {"id": "phase_imbalance", "name": "Phase Imbalance", "duration": "16s", "description": "3-phase imbalance"},
    ]
    return jsonify(scenarios)


@app.route('/api/report/<path:filename>')
def api_report(filename):
    """Serve an HTML report file"""
    settings = load_settings()
    file_path = Path(settings['log_dir']) / filename
    if file_path.exists():
        return send_file(file_path)
    return jsonify({"error": "File not found"}), 404


# =============================================================================
# Health / Serial / Cleanup API Endpoints
# =============================================================================

@app.route('/api/health')
def api_health():
    """System health check"""
    import shutil
    
    health = {}
    
    # Python
    health['python'] = {
        'version': f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        'executable': sys.executable,
        'ok': sys.version_info >= (3, 8)
    }
    
    # Packages
    packages = {}
    for pkg, imp in [('pyserial', 'serial'), ('websockets', 'websockets'), ('flask', 'flask'), ('plotly', 'plotly')]:
        try:
            __import__(imp)
            packages[pkg] = True
        except ImportError:
            packages[pkg] = False
    health['packages'] = packages
    
    # Dialout group
    try:
        import grp
        groups = [g.gr_name for g in grp.getgrall() if os.getlogin() in g.gr_mem]
        health['dialout'] = 'dialout' in groups or os.geteuid() == 0
    except:
        health['dialout'] = None
    
    # Network ports
    settings = load_settings()
    port_status = {}
    for name, port in [('ws', settings['ws_port']), ('http', settings['http_port']), ('web', 8080)]:
        try:
            result = subprocess.run(['ss', '-tlnp'], capture_output=True, text=True, timeout=5)
            in_use = f":{port} " in result.stdout
            pid = None
            if in_use:
                for line in result.stdout.split('\n'):
                    if f":{port} " in line:
                        import re
                        m = re.search(r'pid=(\d+)', line)
                        if m:
                            pid = int(m.group(1))
                            try:
                                pname = subprocess.run(['ps', '-p', str(pid), '-o', 'comm='], 
                                    capture_output=True, text=True, timeout=2).stdout.strip()
                            except:
                                pname = 'unknown'
                            port_status[name] = {'port': port, 'in_use': True, 'pid': pid, 'process': pname}
                            break
            if name not in port_status:
                port_status[name] = {'port': port, 'in_use': in_use}
        except:
            port_status[name] = {'port': port, 'in_use': None}
    health['ports'] = port_status
    
    # Disk space
    try:
        usage = shutil.disk_usage(str(SCRIPT_DIR))
        health['disk'] = {
            'free_mb': usage.free // (1024 * 1024),
            'total_mb': usage.total // (1024 * 1024),
            'percent_used': round((usage.used / usage.total) * 100, 1)
        }
    except:
        health['disk'] = {'free_mb': 0, 'total_mb': 0, 'percent_used': 0}
    
    # LAN IP
    try:
        result = subprocess.run(['hostname', '-I'], capture_output=True, text=True, timeout=2)
        health['lan_ip'] = result.stdout.strip().split()[0] if result.stdout.strip() else 'unknown'
    except:
        health['lan_ip'] = 'unknown'
    
    # Last session
    log_dir = Path(settings.get('log_dir', str(SCRIPT_DIR)))
    csvs = sorted(log_dir.glob('*.csv'), key=lambda f: f.stat().st_mtime, reverse=True)
    if csvs:
        latest = csvs[0]
        stat = latest.stat()
        age_sec = int(datetime.now().timestamp() - stat.st_mtime)
        if age_sec < 60: age_str = f"{age_sec}s ago"
        elif age_sec < 3600: age_str = f"{age_sec // 60}m ago"
        elif age_sec < 86400: age_str = f"{age_sec // 3600}h ago"
        else: age_str = f"{age_sec // 86400}d ago"
        
        lines = sum(1 for _ in open(latest)) - 1
        health['last_session'] = {
            'file': latest.name,
            'size': f"{stat.st_size / 1024:.1f} KB" if stat.st_size < 1048576 else f"{stat.st_size / 1048576:.1f} MB",
            'messages': max(0, lines),
            'age': age_str
        }
    else:
        health['last_session'] = None
    
    # Sniffer status
    health['sniffer_running'] = sniffer_process is not None and sniffer_process.poll() is None
    
    # Log stats
    log_count = len(csvs)
    log_total_size = sum(f.stat().st_size for f in csvs) if csvs else 0
    health['logs'] = {
        'count': log_count,
        'total_size': f"{log_total_size / 1024:.1f} KB" if log_total_size < 1048576 else f"{log_total_size / 1048576:.1f} MB"
    }
    
    return jsonify(health)


@app.route('/api/serial')
def api_serial():
    """Enumerate serial ports with diagnostics"""
    ports = []
    
    import glob
    candidates = sorted(set(
        glob.glob('/dev/ttyUSB*') + glob.glob('/dev/ttyACM*')
    ))
    
    for dev in candidates:
        info = {'device': dev, 'description': '', 'manufacturer': '', 'by_id': '',
                'readable': False, 'writable': False, 'locked': False, 'lock_info': '',
                'openable': False}
        
        # udevadm info
        try:
            result = subprocess.run(['udevadm', 'info', '--query=property', dev],
                capture_output=True, text=True, timeout=3)
            for line in result.stdout.split('\n'):
                if line.startswith('ID_MODEL='):
                    info['description'] = line.split('=', 1)[1]
                elif line.startswith('ID_VENDOR='):
                    info['manufacturer'] = line.split('=', 1)[1]
        except:
            pass
        
        # by-id symlink
        try:
            for link in glob.glob('/dev/serial/by-id/*'):
                if os.path.realpath(link) == os.path.realpath(dev):
                    info['by_id'] = os.path.basename(link)
                    break
        except:
            pass
        
        # Permissions
        info['readable'] = os.access(dev, os.R_OK)
        info['writable'] = os.access(dev, os.W_OK)
        
        # Lock check
        try:
            result = subprocess.run(['fuser', dev], capture_output=True, text=True, timeout=3)
            if result.stdout.strip():
                pid = result.stdout.strip()
                info['locked'] = True
                try:
                    pname = subprocess.run(['ps', '-p', pid, '-o', 'comm='],
                        capture_output=True, text=True, timeout=2).stdout.strip()
                    info['lock_info'] = f"PID {pid} ({pname})"
                except:
                    info['lock_info'] = f"PID {pid}"
        except:
            pass
        
        # Open test
        if info['readable'] and info['writable'] and not info['locked']:
            try:
                import serial
                s = serial.Serial(dev, 9600, timeout=0.5)
                s.close()
                info['openable'] = True
            except:
                pass
        
        ports.append(info)
    
    # ModemManager
    mm_active = False
    try:
        result = subprocess.run(['systemctl', 'is-active', 'ModemManager'],
            capture_output=True, text=True, timeout=3)
        mm_active = result.stdout.strip() == 'active'
    except:
        pass
    
    return jsonify({
        'ports': ports,
        'modem_manager_active': mm_active,
        'total': len(ports),
        'free': sum(1 for p in ports if p['openable'])
    })


@app.route('/api/cleanup/scan')
def api_cleanup_scan():
    """Scan for cleanable items"""
    settings = load_settings()
    log_dir = Path(settings.get('log_dir', str(SCRIPT_DIR)))
    
    import time
    now = time.time()
    seven_days = 7 * 86400
    
    # Old logs (>7 days)
    old_logs = []
    for f in log_dir.glob('*.csv'):
        if now - f.stat().st_mtime > seven_days:
            old_logs.append({'name': f.name, 'size': f.stat().st_size, 'path': str(f)})
    
    # Empty logs
    empty_logs = [{'name': f.name, 'path': str(f)} for f in log_dir.glob('*.csv') if f.stat().st_size == 0]
    
    # Orphan HTML reports
    csv_stems = {f.stem for f in log_dir.glob('*.csv')}
    orphan_reports = []
    for f in log_dir.glob('*.html'):
        stem = f.stem
        # Check common naming patterns
        if stem not in csv_stems and stem.replace('_report', '') not in csv_stems and stem.replace('_analysis', '') not in csv_stems:
            orphan_reports.append({'name': f.name, 'size': f.stat().st_size, 'path': str(f)})
    
    # Pycache
    cache_size = 0
    cache_dirs = []
    for d in SCRIPT_DIR.rglob('__pycache__'):
        if d.is_dir():
            dir_size = sum(f.stat().st_size for f in d.rglob('*') if f.is_file())
            cache_size += dir_size
            cache_dirs.append(str(d))
    
    # Orphaned processes
    orphans = []
    try:
        for pattern in ['sniffer.py', 'launcher_server', 'websocket_server']:
            result = subprocess.run(['pgrep', '-af', pattern], capture_output=True, text=True, timeout=3)
            for line in result.stdout.strip().split('\n'):
                if line and str(os.getpid()) not in line:
                    parts = line.split(None, 1)
                    if len(parts) >= 2:
                        orphans.append({'pid': int(parts[0]), 'command': parts[1][:100]})
    except:
        pass
    
    return jsonify({
        'old_logs': {'count': len(old_logs), 'items': old_logs, 
                     'total_size': sum(f['size'] for f in old_logs)},
        'empty_logs': {'count': len(empty_logs), 'items': empty_logs},
        'orphan_reports': {'count': len(orphan_reports), 'items': orphan_reports,
                          'total_size': sum(f['size'] for f in orphan_reports)},
        'cache': {'size': cache_size, 'dirs': cache_dirs},
        'orphaned_processes': {'count': len(orphans), 'items': orphans}
    })


@app.route('/api/cleanup/run', methods=['POST'])
def api_cleanup_run():
    """Execute cleanup action"""
    data = request.json
    action = data.get('action')
    results = {'deleted': 0, 'errors': []}
    
    settings = load_settings()
    log_dir = Path(settings.get('log_dir', str(SCRIPT_DIR)))
    
    import time
    now = time.time()
    seven_days = 7 * 86400
    
    try:
        if action == 'old_logs':
            for f in log_dir.glob('*.csv'):
                if now - f.stat().st_mtime > seven_days:
                    f.unlink()
                    results['deleted'] += 1
                    # Also remove matching reports
                    for suffix in ['', '_report', '_analysis']:
                        rpt = f.with_stem(f.stem + suffix).with_suffix('.html')
                        if rpt.exists():
                            rpt.unlink()
                            results['deleted'] += 1
        
        elif action == 'compress_logs':
            import tarfile
            old_files = [f for f in log_dir.glob('*.csv') if now - f.stat().st_mtime > seven_days]
            if old_files:
                archive_dir = log_dir / 'archive'
                archive_dir.mkdir(exist_ok=True)
                archive_path = archive_dir / f"logs_{datetime.now().strftime('%Y-%m')}.tar.gz"
                with tarfile.open(str(archive_path), 'w:gz') as tar:
                    for f in old_files:
                        tar.add(str(f), arcname=f.name)
                for f in old_files:
                    f.unlink()
                    results['deleted'] += 1
                results['archive'] = str(archive_path)
        
        elif action == 'empty_logs':
            for f in log_dir.glob('*.csv'):
                if f.stat().st_size == 0:
                    f.unlink()
                    results['deleted'] += 1
        
        elif action == 'orphan_reports':
            csv_stems = {f.stem for f in log_dir.glob('*.csv')}
            for f in log_dir.glob('*.html'):
                stem = f.stem
                if stem not in csv_stems and stem.replace('_report', '') not in csv_stems and stem.replace('_analysis', '') not in csv_stems:
                    f.unlink()
                    results['deleted'] += 1
        
        elif action == 'cache':
            import shutil
            for d in SCRIPT_DIR.rglob('__pycache__'):
                if d.is_dir():
                    shutil.rmtree(str(d))
                    results['deleted'] += 1
            for f in SCRIPT_DIR.rglob('*.pyc'):
                f.unlink()
                results['deleted'] += 1
        
        elif action == 'kill_orphans':
            for pattern in ['sniffer.py', 'launcher_server', 'websocket_server']:
                try:
                    result = subprocess.run(['pgrep', '-af', pattern], capture_output=True, text=True, timeout=3)
                    for line in result.stdout.strip().split('\n'):
                        if line and str(os.getpid()) not in line:
                            pid = int(line.split()[0])
                            os.kill(pid, signal.SIGTERM)
                            results['deleted'] += 1
                except:
                    pass
        
        elif action == 'all':
            # Run all cleanup actions
            for sub_action in ['old_logs', 'empty_logs', 'orphan_reports', 'cache']:
                sub_data = {'action': sub_action}
                # Inline execution
                with app.test_request_context(json=sub_data):
                    pass  # We'll just do it directly
            # Actually just do it directly here
            # Old logs -> compress
            old_files = [f for f in log_dir.glob('*.csv') if now - f.stat().st_mtime > seven_days]
            if old_files:
                import tarfile
                archive_dir = log_dir / 'archive'
                archive_dir.mkdir(exist_ok=True)
                archive_path = archive_dir / f"logs_{datetime.now().strftime('%Y-%m')}.tar.gz"
                with tarfile.open(str(archive_path), 'w:gz') as tar:
                    for f in old_files:
                        tar.add(str(f), arcname=f.name)
                for f in old_files:
                    f.unlink()
                    results['deleted'] += 1
            # Empty logs
            for f in log_dir.glob('*.csv'):
                if f.stat().st_size == 0:
                    f.unlink()
                    results['deleted'] += 1
            # Orphan reports
            csv_stems = {f.stem for f in log_dir.glob('*.csv')}
            for f in log_dir.glob('*.html'):
                stem = f.stem
                if stem not in csv_stems and stem.replace('_report', '') not in csv_stems and stem.replace('_analysis', '') not in csv_stems:
                    f.unlink()
                    results['deleted'] += 1
            # Cache
            import shutil
            for d in SCRIPT_DIR.rglob('__pycache__'):
                if d.is_dir():
                    shutil.rmtree(str(d))
                    results['deleted'] += 1
        
        elif action == 'delete_all':
            for f in log_dir.glob('*.csv'):
                f.unlink()
                results['deleted'] += 1
            for f in log_dir.glob('*.html'):
                f.unlink()
                results['deleted'] += 1
            archive_dir = log_dir / 'archive'
            if archive_dir.exists():
                import shutil
                shutil.rmtree(str(archive_dir))
                results['deleted'] += 1
    
    except Exception as e:
        results['errors'].append(str(e))
    
    return jsonify(results)


# =============================================================================
# Main HTML Page
# =============================================================================

LAUNCHER_HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PowerBox Diagnostic Suite v20.3 — E2-CAD</title>
    <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><text y='28' font-size='28'>⚡</text></svg>">
    <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-primary: #0a0e17;
            --bg-secondary: #111827;
            --bg-card: #151d2e;
            --bg-card-hover: #1a2540;
            --border: #1e293b;
            --border-accent: #00b4d8;
            --accent: #00b4d8;
            --accent-bright: #48cae4;
            --accent-dim: #0077b6;
            --success: #22c55e;
            --warning: #f59e0b;
            --danger: #ef4444;
            --text: #e2e8f0;
            --text-dim: #64748b;
            --text-muted: #475569;
            --e2cad-blue: #0077b3;
            --e2cad-light: #e8f4fc;
            --radius: 10px;
            --font: 'DM Sans', -apple-system, sans-serif;
            --mono: 'JetBrains Mono', monospace;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }

        body {
            font-family: var(--font);
            background: var(--bg-primary);
            color: var(--text);
            min-height: 100vh;
        }

        /* ── Header ── */
        .header {
            background: linear-gradient(135deg, #0d1525 0%, #111d35 50%, #0d1525 100%);
            padding: 0 24px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            height: 64px;
            border-bottom: 1px solid var(--border);
            position: sticky;
            top: 0;
            z-index: 100;
            backdrop-filter: blur(12px);
        }

        .header-left {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .logo-bolt { font-size: 1.6em; filter: drop-shadow(0 0 8px rgba(0,180,216,0.5)); }

        .logo-text {
            font-weight: 700;
            font-size: 1.15em;
            color: var(--accent);
            letter-spacing: -0.3px;
        }

        .logo-text .ver {
            font-weight: 400;
            font-size: 0.7em;
            color: var(--text-dim);
            margin-left: 6px;
        }

        .header-right {
            display: flex;
            align-items: center;
            gap: 14px;
        }

        .status-pill {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 6px 14px;
            background: var(--bg-secondary);
            border-radius: 20px;
            font-size: 0.82em;
            border: 1px solid var(--border);
        }

        .status-dot {
            width: 8px; height: 8px;
            border-radius: 50%;
            background: var(--danger);
        }
        .status-dot.running { background: var(--success); box-shadow: 0 0 8px rgba(34,197,94,0.5); animation: pulse 2s infinite; }

        @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }

        .e2cad-badge {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 7px 16px;
            background: linear-gradient(135deg, #ffffff 0%, var(--e2cad-light) 100%);
            border-radius: 8px;
            text-decoration: none;
            border: 1.5px solid var(--e2cad-blue);
            transition: all 0.25s;
        }

        .e2cad-badge:hover {
            box-shadow: 0 0 24px rgba(0,119,179,0.45);
            transform: translateY(-1px);
        }

        .e2cad-badge img { height: 26px; width: auto; }
        .e2cad-badge span { font-weight: 800; font-size: 0.95em; color: var(--e2cad-blue); letter-spacing: 0.5px; }

        /* ── Tabs ── */
        .tabs {
            display: flex;
            background: var(--bg-secondary);
            border-bottom: 1px solid var(--border);
            overflow-x: auto;
            scrollbar-width: none;
        }
        .tabs::-webkit-scrollbar { display: none; }

        .tab {
            padding: 14px 22px;
            cursor: pointer;
            border-bottom: 2.5px solid transparent;
            transition: all 0.15s;
            color: var(--text-dim);
            font-weight: 500;
            font-size: 0.88em;
            white-space: nowrap;
            user-select: none;
        }

        .tab:hover { color: var(--text); background: rgba(255,255,255,0.03); }
        .tab.active { color: var(--accent); border-bottom-color: var(--accent); }

        /* ── Main ── */
        .main { padding: 20px; max-width: 1440px; margin: 0 auto; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }

        /* ── Cards ── */
        .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; margin-bottom: 16px; }
        .cards-3 { grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }

        .card {
            background: var(--bg-card);
            border-radius: var(--radius);
            padding: 20px;
            border: 1px solid var(--border);
            transition: border-color 0.2s;
        }
        .card:hover { border-color: #2a3a5a; }

        .card-header {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 16px;
            font-weight: 600;
            font-size: 1em;
        }
        .card-header .icon { font-size: 1.2em; }

        /* ── Form ── */
        .form-group { margin-bottom: 14px; }
        .form-group label { display: block; font-size: 0.8em; color: var(--text-dim); margin-bottom: 5px; font-weight: 500; }

        select, input[type="text"], input[type="number"] {
            width: 100%;
            padding: 9px 12px;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 6px;
            color: var(--text);
            font-family: var(--font);
            font-size: 0.88em;
            outline: none;
            transition: border-color 0.2s;
        }
        select:focus, input:focus { border-color: var(--accent); }

        /* ── Buttons ── */
        .btn {
            padding: 9px 18px;
            border: none;
            border-radius: 6px;
            font-family: var(--font);
            font-weight: 600;
            font-size: 0.85em;
            cursor: pointer;
            transition: all 0.15s;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        .btn-primary { background: var(--accent); color: #000; }
        .btn-primary:hover { background: var(--accent-bright); }
        .btn-primary:disabled { background: var(--text-muted); cursor: not-allowed; }
        .btn-danger { background: transparent; color: var(--danger); border: 1px solid var(--danger); }
        .btn-danger:hover { background: rgba(239,68,68,0.1); }
        .btn-secondary { background: var(--bg-secondary); color: var(--text); border: 1px solid var(--border); }
        .btn-secondary:hover { background: var(--bg-card-hover); }
        .btn-warning { background: transparent; color: var(--warning); border: 1px solid var(--warning); }
        .btn-warning:hover { background: rgba(245,158,11,0.1); }
        .btn-sm { padding: 5px 10px; font-size: 0.78em; }
        .btn-group { display: flex; gap: 8px; flex-wrap: wrap; }

        /* ── Health indicators ── */
        .health-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }

        .health-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 12px 14px;
            background: var(--bg-secondary);
            border-radius: 8px;
            border: 1px solid var(--border);
        }
        .health-item .h-icon { font-size: 1.3em; flex-shrink: 0; }
        .health-item .h-label { font-size: 0.78em; color: var(--text-dim); }
        .health-item .h-value { font-size: 0.92em; font-weight: 600; }
        .h-ok { color: var(--success); }
        .h-warn { color: var(--warning); }
        .h-fail { color: var(--danger); }
        .h-neutral { color: var(--text); }

        /* ── Serial ports table ── */
        .port-table { width: 100%; border-collapse: collapse; margin-top: 12px; }
        .port-table th, .port-table td { padding: 10px 12px; text-align: left; border-bottom: 1px solid var(--border); font-size: 0.85em; }
        .port-table th { color: var(--text-dim); font-weight: 500; font-size: 0.78em; text-transform: uppercase; letter-spacing: 0.5px; }
        .port-table tr:hover td { background: rgba(255,255,255,0.02); }
        .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 0.75em; font-weight: 600; }
        .badge-ok { background: rgba(34,197,94,0.15); color: var(--success); }
        .badge-warn { background: rgba(245,158,11,0.15); color: var(--warning); }
        .badge-fail { background: rgba(239,68,68,0.15); color: var(--danger); }

        /* ── Cleanup ── */
        .cleanup-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 14px 16px;
            background: var(--bg-secondary);
            border-radius: 8px;
            border: 1px solid var(--border);
            margin-bottom: 8px;
        }
        .cleanup-row .cr-info { display: flex; align-items: center; gap: 12px; }
        .cleanup-row .cr-icon { font-size: 1.3em; }
        .cleanup-row .cr-label { font-weight: 500; }
        .cleanup-row .cr-detail { font-size: 0.8em; color: var(--text-dim); }

        /* ── File list ── */
        .file-list { max-height: 260px; overflow-y: auto; }
        .file-item {
            padding: 10px 12px;
            border-radius: 6px;
            cursor: pointer;
            transition: background 0.15s;
            border: 1px solid transparent;
        }
        .file-item:hover { background: var(--bg-secondary); }
        .file-item.selected { border-color: var(--accent); background: rgba(0,180,216,0.06); }
        .file-name { font-size: 0.88em; font-weight: 500; }
        .file-meta { font-size: 0.75em; color: var(--text-dim); margin-top: 2px; }

        /* ── Console ── */
        .console {
            background: #000;
            color: #0f0;
            font-family: var(--mono);
            font-size: 0.8em;
            padding: 14px;
            border-radius: 6px;
            max-height: 200px;
            overflow-y: auto;
            white-space: pre-wrap;
            margin-top: 12px;
        }

        /* ── Frames ── */
        .dashboard-frame, .results-frame {
            width: 100%;
            height: calc(100vh - 140px);
            border: none;
            border-radius: var(--radius);
            background: var(--bg-card);
        }

        /* ── Toast ── */
        .toast-container { position: fixed; top: 74px; right: 20px; z-index: 999; display: flex; flex-direction: column; gap: 8px; }
        .toast {
            padding: 12px 18px;
            border-radius: 8px;
            font-size: 0.85em;
            font-weight: 500;
            animation: slideIn 0.3s;
            backdrop-filter: blur(8px);
        }
        .toast.success { background: rgba(34,197,94,0.15); color: var(--success); border: 1px solid rgba(34,197,94,0.3); }
        .toast.error { background: rgba(239,68,68,0.15); color: var(--danger); border: 1px solid rgba(239,68,68,0.3); }
        .toast.info { background: rgba(0,180,216,0.15); color: var(--accent); border: 1px solid rgba(0,180,216,0.3); }
        @keyframes slideIn { from{opacity:0;transform:translateX(20px)} to{opacity:1;transform:translateX(0)} }

        /* ── Spinner ── */
        .spinner { width: 16px; height: 16px; border: 2px solid transparent; border-top: 2px solid currentColor; border-radius: 50%; animation: spin 0.6s linear infinite; display: inline-block; }
        @keyframes spin { to{transform:rotate(360deg)} }

        /* ── Settings grid ── */
        .settings-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px; }
        @media (max-width: 640px) { .settings-grid { grid-template-columns: 1fr; } }

        /* ── Report tabs ── */
        .report-tabs { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
        .report-tab {
            padding: 6px 14px;
            background: var(--bg-secondary);
            border-radius: 16px;
            cursor: pointer;
            font-size: 0.82em;
            transition: all 0.15s;
            border: 1px solid var(--border);
        }
        .report-tab:hover { background: var(--bg-card-hover); }
        .report-tab.active { background: var(--accent); color: #000; border-color: var(--accent); }

        /* ── Footer ── */
        .footer {
            text-align: center;
            padding: 24px;
            color: var(--text-muted);
            font-size: 0.78em;
            border-top: 1px solid var(--border);
            margin-top: 40px;
        }
        .footer a { color: var(--e2cad-blue); text-decoration: none; }
        .footer a:hover { text-decoration: underline; }

        .placeholder-box { text-align: center; padding: 50px 20px; color: var(--text-dim); }
        .placeholder-box .big-icon { font-size: 3em; margin-bottom: 16px; }

        /* ── Alert box ── */
        .alert {
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 0.85em;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .alert-warn { background: rgba(245,158,11,0.1); border: 1px solid rgba(245,158,11,0.25); color: var(--warning); }
        .alert-info { background: rgba(0,180,216,0.08); border: 1px solid rgba(0,180,216,0.2); color: var(--accent-bright); }
    </style>
</head>
<body>
    <!-- HEADER -->
    <header class="header">
        <div class="header-left">
            <span class="logo-bolt">⚡</span>
            <span class="logo-text">PowerBox Diagnostic Suite <span class="ver">v20.3</span></span>
        </div>
        <div class="header-right">
            <div class="status-pill">
                <div class="status-dot" id="snifferStatusDot"></div>
                <span id="snifferStatusText">Stopped</span>
            </div>
            <a href="https://e2-cad.com/recrutement" target="_blank" class="e2cad-badge" title="E2-CAD — Smart and Efficient Solutions">
                <img src="https://e2-cad.com/wp-content/uploads/2023/03/e2-cad-logo.svg" alt="E2-CAD" onerror="this.style.display='none'">
                <span>E2-CAD</span>
            </a>
        </div>
    </header>

    <!-- TABS -->
    <nav class="tabs">
        <div class="tab active" data-tab="health">💚 Health</div>
        <div class="tab" data-tab="launcher">🚀 Launcher</div>
        <div class="tab" data-tab="serial">🔌 Serial Ports</div>
        <div class="tab" data-tab="dashboard">📊 Dashboard</div>
        <div class="tab" data-tab="results">📄 Results</div>
        <div class="tab" data-tab="cleanup">🧹 Cleanup</div>
        <div class="tab" data-tab="settings">⚙️ Settings</div>
    </nav>

    <main class="main">

        <!-- ════════ HEALTH TAB ════════ -->
        <div class="tab-content active" id="tab-health">
            <div id="healthLoading" style="text-align:center;padding:40px;color:var(--text-dim)">
                <div class="spinner" style="width:28px;height:28px;border-width:3px;margin:0 auto 12px"></div>
                Running system checks...
            </div>
            <div id="healthContent" style="display:none">
                <div class="health-grid" id="healthGrid"></div>

                <div id="healthAlerts" style="margin-top:16px"></div>

                <div class="card" style="margin-top:16px">
                    <div class="card-header"><span class="icon">📋</span> Last Session</div>
                    <div id="lastSessionInfo" style="color:var(--text-dim);font-size:0.9em">No previous sessions</div>
                </div>
            </div>
        </div>

        <!-- ════════ LAUNCHER TAB ════════ -->
        <div class="tab-content" id="tab-launcher">
            <div class="cards">
                <!-- Sniffer Control -->
                <div class="card">
                    <div class="card-header"><span class="icon">🔴</span> Live Sniffer</div>
                    <div class="form-group">
                        <label>Mode</label>
                        <select id="snifferMode">
                            <option value="simulate">Simulation</option>
                            <option value="hardware">Hardware</option>
                        </select>
                    </div>
                    <div class="form-group" id="scenarioGroup">
                        <label>Scenario</label>
                        <select id="scenarioSelect"><option value="normal">Normal Charge (43s)</option></select>
                    </div>
                    <div class="btn-group">
                        <button class="btn btn-primary" id="btnStartSniffer" onclick="startSniffer()">▶ Start</button>
                        <button class="btn btn-danger" id="btnStopSniffer" onclick="stopSniffer()" disabled>⏹ Stop</button>
                        <button class="btn btn-secondary" onclick="openDashboard()">📊 Dashboard</button>
                    </div>
                </div>

                <!-- Analyze -->
                <div class="card">
                    <div class="card-header"><span class="icon">📊</span> Analyze Log</div>
                    <div class="form-group">
                        <label>Select CSV File</label>
                        <div class="file-list" id="analyzeFileList">
                            <div class="file-item" style="color:var(--text-dim)">Loading...</div>
                        </div>
                    </div>
                    <button class="btn btn-primary" id="btnAnalyze" onclick="analyzeLog()" disabled>📊 Analyze</button>
                </div>

                <!-- Compare -->
                <div class="card">
                    <div class="card-header"><span class="icon">⚖️</span> Compare Logs</div>
                    <div class="form-group"><label>Baseline (A)</label><select id="compareFile1"><option value="">Select file...</option></select></div>
                    <div class="form-group"><label>Test (B)</label><select id="compareFile2"><option value="">Select file...</option></select></div>
                    <button class="btn btn-primary" id="btnCompare" onclick="compareLogs()">⚖️ Compare</button>
                </div>

                <!-- Recent Reports -->
                <div class="card">
                    <div class="card-header"><span class="icon">📁</span> Recent Reports</div>
                    <div class="file-list" id="recentReports">
                        <div class="file-item" style="color:var(--text-dim)">No reports yet</div>
                    </div>
                </div>
            </div>

            <!-- Console -->
            <div class="card">
                <div class="card-header">
                    <span class="icon">💻</span> Console
                    <button class="btn btn-secondary btn-sm" style="margin-left:auto" onclick="clearConsole()">Clear</button>
                </div>
                <div class="console" id="consoleOutput"></div>
            </div>
        </div>

        <!-- ════════ SERIAL PORTS TAB ════════ -->
        <div class="tab-content" id="tab-serial">
            <div class="card">
                <div class="card-header">
                    <span class="icon">🔌</span> Serial Port Diagnostics
                    <button class="btn btn-secondary btn-sm" style="margin-left:auto" onclick="loadSerial()">↻ Refresh</button>
                </div>
                <div id="serialAlerts"></div>
                <div id="serialContent">
                    <div style="text-align:center;padding:30px;color:var(--text-dim)">
                        <div class="spinner" style="width:24px;height:24px;border-width:2px;margin:0 auto 10px"></div>
                        Scanning ports...
                    </div>
                </div>
            </div>
        </div>

        <!-- ════════ DASHBOARD TAB ════════ -->
        <div class="tab-content" id="tab-dashboard">
            <div id="dashboardPlaceholder" class="placeholder-box">
                <div class="big-icon">📊</div>
                <p>Start the sniffer to view the dashboard</p>
                <button class="btn btn-primary" style="margin-top:16px" onclick="document.querySelector('[data-tab=launcher]').click(); startSniffer();">▶ Start Sniffer</button>
            </div>
            <iframe id="dashboardFrame" class="dashboard-frame" style="display:none"></iframe>
        </div>

        <!-- ════════ RESULTS TAB ════════ -->
        <div class="tab-content" id="tab-results">
            <div class="report-tabs" id="reportTabs"><span style="color:var(--text-dim);padding:8px">No reports loaded</span></div>
            <div id="resultsPlaceholder" class="placeholder-box">
                <div class="big-icon">📄</div>
                <p>Run an analysis or comparison to view results here</p>
            </div>
            <iframe id="resultsFrame" class="results-frame" style="display:none"></iframe>
        </div>

        <!-- ════════ CLEANUP TAB ════════ -->
        <div class="tab-content" id="tab-cleanup">
            <div class="card">
                <div class="card-header">
                    <span class="icon">🧹</span> System Cleanup
                    <button class="btn btn-secondary btn-sm" style="margin-left:auto" onclick="loadCleanup()">↻ Scan</button>
                </div>
                <div id="cleanupContent">
                    <div style="text-align:center;padding:30px;color:var(--text-dim)">
                        <div class="spinner" style="width:24px;height:24px;border-width:2px;margin:0 auto 10px"></div>
                        Scanning...
                    </div>
                </div>
            </div>
        </div>

        <!-- ════════ SETTINGS TAB ════════ -->
        <div class="tab-content" id="tab-settings">
            <div class="card">
                <div class="card-header"><span class="icon">⚙️</span> Settings</div>
                <div class="settings-grid">
                    <div class="form-group"><label>Power Board Port</label><input type="text" id="settingPbPort" value="/dev/ttyUSB0"></div>
                    <div class="form-group"><label>EVIC Port</label><input type="text" id="settingEvicPort" value="/dev/ttyUSB1"></div>
                    <div class="form-group"><label>WebSocket Port</label><input type="number" id="settingWsPort" value="8765"></div>
                    <div class="form-group"><label>HTTP Port</label><input type="number" id="settingHttpPort" value="8766"></div>
                    <div class="form-group">
                        <label>Verbosity</label>
                        <select id="settingVerbosity">
                            <option value="0">0 — Quiet (faults only)</option>
                            <option value="1" selected>1 — Normal</option>
                            <option value="2">2 — Verbose</option>
                            <option value="3">3 — Debug</option>
                        </select>
                    </div>
                    <div class="form-group"><label>Log Directory</label><input type="text" id="settingLogDir"></div>
                </div>
                <button class="btn btn-primary" onclick="saveSettings()">💾 Save Settings</button>
            </div>
        </div>

    </main>

    <!-- FOOTER -->
    <div class="footer">
        <a href="https://e2-cad.com" target="_blank">
            <img src="https://e2-cad.com/wp-content/uploads/2023/03/e2-cad-logo.svg" alt="E2-CAD" style="height:22px;vertical-align:middle;margin-right:8px" onerror="this.style.display='none'">
            E2-CAD
        </a>
        — PowerBox Diagnostic Suite v20.3 — Smart and Efficient Solutions
    </div>

    <div class="toast-container" id="toastContainer"></div>

    <script>
        // ── State ──
        let selectedAnalyzeFile = null;
        let csvFiles = [];
        let reportTabs = [];
        let settings = {};

        // ── Tabs ──
        document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                tab.classList.add('active');
                document.getElementById('tab-' + tab.dataset.tab).classList.add('active');
            });
        });

        // ── Toast ──
        function showToast(message, type = 'info') {
            const c = document.getElementById('toastContainer');
            const t = document.createElement('div');
            t.className = 'toast ' + type;
            t.innerHTML = message;
            c.appendChild(t);
            setTimeout(() => t.remove(), 4500);
        }

        // ── Console ──
        function appendConsole(text) {
            const el = document.getElementById('consoleOutput');
            el.textContent += text + '\\n';
            el.scrollTop = el.scrollHeight;
        }
        function clearConsole() { document.getElementById('consoleOutput').textContent = ''; }

        // ── Health ──
        async function loadHealth() {
            try {
                const res = await fetch('/api/health');
                const h = await res.json();
                document.getElementById('healthLoading').style.display = 'none';
                document.getElementById('healthContent').style.display = 'block';

                const items = [
                    {icon:'🐍', label:'Python', value: h.python.version, cls: h.python.ok ? 'h-ok' : 'h-fail'},
                    {icon:'📦', label:'Packages', value: Object.values(h.packages).every(v=>v) ? 'All OK' : Object.entries(h.packages).filter(([,v])=>!v).map(([k])=>k).join(', ') + ' missing', cls: Object.values(h.packages).every(v=>v) ? 'h-ok' : 'h-warn'},
                    {icon:'🔑', label:'Dialout', value: h.dialout === true ? 'Member' : h.dialout === false ? 'Not member' : 'N/A', cls: h.dialout === true ? 'h-ok' : h.dialout === false ? 'h-warn' : 'h-neutral'},
                    {icon:'🌐', label:'LAN IP', value: h.lan_ip, cls: 'h-neutral'},
                    {icon:'💾', label:'Disk Free', value: h.disk.free_mb + ' MB', cls: h.disk.free_mb < 500 ? 'h-fail' : h.disk.free_mb < 2000 ? 'h-warn' : 'h-ok'},
                    {icon:'📂', label:'Log Files', value: h.logs.count + ' files (' + h.logs.total_size + ')', cls: 'h-neutral'},
                ];

                // Port status
                for (const [name, p] of Object.entries(h.ports)) {
                    items.push({
                        icon: '🔗',
                        label: name.toUpperCase() + ' :' + p.port,
                        value: p.in_use ? 'In use' + (p.process ? ' (' + p.process + ')' : '') : 'Free',
                        cls: p.in_use ? 'h-warn' : 'h-ok'
                    });
                }

                document.getElementById('healthGrid').innerHTML = items.map(i => `
                    <div class="health-item">
                        <span class="h-icon">${i.icon}</span>
                        <div>
                            <div class="h-label">${i.label}</div>
                            <div class="h-value ${i.cls}">${i.value}</div>
                        </div>
                    </div>
                `).join('');

                // Alerts
                const alerts = [];
                if (!h.python.ok) alerts.push({t:'warn', m:'Python 3.8+ required. Current: ' + h.python.version});
                if (!Object.values(h.packages).every(v=>v)) {
                    const missing = Object.entries(h.packages).filter(([,v])=>!v).map(([k])=>k).join(', ');
                    alerts.push({t:'warn', m:'Missing packages: ' + missing + ' — run Install/Repair'});
                }
                if (h.disk.free_mb < 500) alerts.push({t:'warn', m:'Low disk space: ' + h.disk.free_mb + ' MB free'});
                document.getElementById('healthAlerts').innerHTML = alerts.map(a =>
                    `<div class="alert alert-warn">⚠ ${a.m}</div>`
                ).join('');

                // Last session
                if (h.last_session) {
                    const s = h.last_session;
                    document.getElementById('lastSessionInfo').innerHTML =
                        `<strong>${s.file}</strong> — ${s.size}, ${s.messages.toLocaleString()} messages, ${s.age}`;
                }
            } catch(e) {
                document.getElementById('healthLoading').innerHTML = '<span style="color:var(--danger)">Failed to load health data</span>';
            }
        }

        // ── Serial ──
        async function loadSerial() {
            document.getElementById('serialContent').innerHTML = '<div style="text-align:center;padding:30px;color:var(--text-dim)"><div class="spinner" style="width:24px;height:24px;border-width:2px;margin:0 auto 10px"></div>Scanning ports...</div>';
            try {
                const res = await fetch('/api/serial');
                const data = await res.json();
                let html = '';

                // Alerts
                let alertsHtml = '';
                if (data.modem_manager_active) {
                    alertsHtml += '<div class="alert alert-warn">⚠ ModemManager is ACTIVE — may interfere with serial ports. Stop it with: <code>sudo systemctl stop ModemManager</code></div>';
                }
                document.getElementById('serialAlerts').innerHTML = alertsHtml;

                if (data.ports.length === 0) {
                    html = '<div style="padding:30px;text-align:center;color:var(--text-dim)">No serial ports detected. Connect a USB-serial adapter and refresh.</div>';
                } else {
                    html = '<div style="font-size:0.85em;color:var(--text-dim);margin-bottom:8px">' + data.total + ' port(s) found, ' + data.free + ' free & openable</div>';
                    html += '<table class="port-table"><thead><tr><th>Device</th><th>Description</th><th>Read</th><th>Write</th><th>Status</th></tr></thead><tbody>';
                    for (const p of data.ports) {
                        const desc = [p.description, p.manufacturer].filter(Boolean).join(' — ') || 'Unknown';
                        let statusBadge;
                        if (p.locked) statusBadge = '<span class="badge badge-fail">🔒 ' + p.lock_info + '</span>';
                        else if (p.openable) statusBadge = '<span class="badge badge-ok">✓ Free & openable</span>';
                        else statusBadge = '<span class="badge badge-warn">Cannot open</span>';

                        html += '<tr>';
                        html += '<td><strong>' + p.device + '</strong>' + (p.by_id ? '<br><span style="font-size:0.78em;color:var(--text-dim)">' + p.by_id + '</span>' : '') + '</td>';
                        html += '<td>' + desc + '</td>';
                        html += '<td>' + (p.readable ? '<span class="badge badge-ok">✓</span>' : '<span class="badge badge-fail">✗</span>') + '</td>';
                        html += '<td>' + (p.writable ? '<span class="badge badge-ok">✓</span>' : '<span class="badge badge-fail">✗</span>') + '</td>';
                        html += '<td>' + statusBadge + '</td>';
                        html += '</tr>';
                    }
                    html += '</tbody></table>';
                }
                document.getElementById('serialContent').innerHTML = html;
            } catch(e) {
                document.getElementById('serialContent').innerHTML = '<div style="color:var(--danger);padding:20px">Failed to scan serial ports: ' + e.message + '</div>';
            }
        }

        // ── Cleanup ──
        async function loadCleanup() {
            document.getElementById('cleanupContent').innerHTML = '<div style="text-align:center;padding:30px;color:var(--text-dim)"><div class="spinner" style="width:24px;height:24px;border-width:2px;margin:0 auto 10px"></div>Scanning...</div>';
            try {
                const res = await fetch('/api/cleanup/scan');
                const d = await res.json();

                const fmtSize = (b) => b < 1048576 ? (b/1024).toFixed(1) + ' KB' : (b/1048576).toFixed(1) + ' MB';

                let html = '';

                const rows = [
                    {icon:'📅', label:'Old logs (>7 days)', detail: d.old_logs.count + ' files, ' + fmtSize(d.old_logs.total_size), action:'old_logs', count:d.old_logs.count, btnLabel:'Delete', btnCls:'btn-danger'},
                    {icon:'📦', label:'Compress old logs', detail: d.old_logs.count + ' files → archive', action:'compress_logs', count:d.old_logs.count, btnLabel:'Compress', btnCls:'btn-warning'},
                    {icon:'📄', label:'Empty logs', detail: d.empty_logs.count + ' zero-byte files', action:'empty_logs', count:d.empty_logs.count, btnLabel:'Delete', btnCls:'btn-danger'},
                    {icon:'🗑️', label:'Orphan HTML reports', detail: d.orphan_reports.count + ' files, ' + fmtSize(d.orphan_reports.total_size), action:'orphan_reports', count:d.orphan_reports.count, btnLabel:'Delete', btnCls:'btn-danger'},
                    {icon:'🐍', label:'Python cache', detail: fmtSize(d.cache.size) + ' in __pycache__', action:'cache', count: d.cache.dirs.length, btnLabel:'Clear', btnCls:'btn-warning'},
                    {icon:'👻', label:'Orphaned processes', detail: d.orphaned_processes.count + ' processes', action:'kill_orphans', count:d.orphaned_processes.count, btnLabel:'Kill', btnCls:'btn-danger'},
                ];

                for (const r of rows) {
                    html += `<div class="cleanup-row">
                        <div class="cr-info">
                            <span class="cr-icon">${r.icon}</span>
                            <div>
                                <div class="cr-label">${r.label}</div>
                                <div class="cr-detail">${r.detail}</div>
                            </div>
                        </div>
                        <button class="btn ${r.btnCls} btn-sm" onclick="runCleanup('${r.action}')" ${r.count === 0 ? 'disabled' : ''}>${r.btnLabel}</button>
                    </div>`;
                }

                html += '<div style="margin-top:16px;display:flex;gap:10px">';
                html += '<button class="btn btn-warning" onclick="runCleanup(\'all\')">🧹 Clean All</button>';
                html += '<button class="btn btn-danger" onclick="if(confirm(\'DELETE ALL logs and reports? This cannot be undone.\'))runCleanup(\'delete_all\')">🗑️ Delete ALL Logs</button>';
                html += '</div>';

                document.getElementById('cleanupContent').innerHTML = html;
            } catch(e) {
                document.getElementById('cleanupContent').innerHTML = '<div style="color:var(--danger);padding:20px">Failed to scan: ' + e.message + '</div>';
            }
        }

        async function runCleanup(action) {
            try {
                const res = await fetch('/api/cleanup/run', {
                    method:'POST', headers:{'Content-Type':'application/json'},
                    body: JSON.stringify({action})
                });
                const data = await res.json();
                if (data.errors && data.errors.length > 0) {
                    showToast('Cleanup errors: ' + data.errors.join(', '), 'error');
                } else {
                    showToast('Cleaned up ' + data.deleted + ' item(s)', 'success');
                }
                loadCleanup();
                loadFiles();
            } catch(e) {
                showToast('Cleanup failed: ' + e.message, 'error');
            }
        }

        // ── Files ──
        async function loadFiles() {
            try {
                const res = await fetch('/api/files');
                const data = await res.json();
                csvFiles = data.csv_files;

                const analyzeList = document.getElementById('analyzeFileList');
                if (csvFiles.length === 0) {
                    analyzeList.innerHTML = '<div class="file-item" style="color:var(--text-dim)">No CSV files found</div>';
                } else {
                    analyzeList.innerHTML = csvFiles.map(f => `
                        <div class="file-item" data-path="${f.path}" onclick="selectAnalyzeFile(this, '${f.path}')">
                            <div class="file-name">${f.name}</div>
                            <div class="file-meta">${f.modified_human} · ${f.size_human}</div>
                        </div>
                    `).join('');
                }

                const opts = '<option value="">Select file...</option>' +
                    csvFiles.map(f => '<option value="' + f.path + '">' + f.name + '</option>').join('');
                document.getElementById('compareFile1').innerHTML = opts;
                document.getElementById('compareFile2').innerHTML = opts;

                const rDiv = document.getElementById('recentReports');
                if (data.html_reports.length === 0) {
                    rDiv.innerHTML = '<div class="file-item" style="color:var(--text-dim)">No reports yet</div>';
                } else {
                    rDiv.innerHTML = data.html_reports.map(f => `
                        <div class="file-item" onclick="openReport('${f.path}')">
                            <div class="file-name">${f.name}</div>
                            <div class="file-meta">${f.modified_human}</div>
                        </div>
                    `).join('');
                }
            } catch(e) { showToast('Failed to load files', 'error'); }
        }

        // ── Scenarios ──
        async function loadScenarios() {
            try {
                const res = await fetch('/api/scenarios');
                const sc = await res.json();
                document.getElementById('scenarioSelect').innerHTML = sc.map(s =>
                    '<option value="' + s.id + '">' + s.name + ' (' + s.duration + ')</option>'
                ).join('');
            } catch(e) {}
        }

        // ── Settings ──
        async function loadSettings() {
            try {
                const res = await fetch('/api/settings');
                settings = await res.json();
                document.getElementById('settingPbPort').value = settings.pb_port;
                document.getElementById('settingEvicPort').value = settings.evic_port;
                document.getElementById('settingWsPort').value = settings.ws_port;
                document.getElementById('settingHttpPort').value = settings.http_port;
                document.getElementById('settingVerbosity').value = settings.verbosity;
                document.getElementById('settingLogDir').value = settings.log_dir;
            } catch(e) {}
        }

        async function saveSettings() {
            const s = {
                pb_port: document.getElementById('settingPbPort').value,
                evic_port: document.getElementById('settingEvicPort').value,
                ws_port: parseInt(document.getElementById('settingWsPort').value),
                http_port: parseInt(document.getElementById('settingHttpPort').value),
                verbosity: parseInt(document.getElementById('settingVerbosity').value),
                log_dir: document.getElementById('settingLogDir').value
            };
            try {
                await fetch('/api/settings', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(s)});
                settings = s;
                showToast('Settings saved', 'success');
            } catch(e) { showToast('Save failed', 'error'); }
        }

        function selectAnalyzeFile(el, path) {
            document.querySelectorAll('#analyzeFileList .file-item').forEach(f => f.classList.remove('selected'));
            el.classList.add('selected');
            selectedAnalyzeFile = path;
            document.getElementById('btnAnalyze').disabled = false;
        }

        // ── Sniffer ──
        async function startSniffer() {
            const mode = document.getElementById('snifferMode').value;
            const scenario = document.getElementById('scenarioSelect').value;
            document.getElementById('btnStartSniffer').disabled = true;
            appendConsole('Starting sniffer...');
            try {
                const res = await fetch('/api/sniffer/start', {
                    method:'POST', headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({mode, scenario})
                });
                const data = await res.json();
                if (data.error) {
                    showToast(data.error, 'error');
                    document.getElementById('btnStartSniffer').disabled = false;
                } else {
                    showToast('Sniffer started', 'success');
                    appendConsole('PID ' + data.pid + ' — Dashboard: ' + data.dashboard_url);
                    updateSnifferStatus(true, data.dashboard_url);
                    setTimeout(() => {
                        document.getElementById('dashboardFrame').src = data.dashboard_url;
                        document.getElementById('dashboardFrame').style.display = 'block';
                        document.getElementById('dashboardPlaceholder').style.display = 'none';
                    }, 2000);
                }
            } catch(e) { showToast('Start failed: ' + e.message, 'error'); document.getElementById('btnStartSniffer').disabled = false; }
        }

        async function stopSniffer() {
            try {
                await fetch('/api/sniffer/stop', {method:'POST'});
                showToast('Sniffer stopped', 'info');
                appendConsole('Sniffer stopped');
                updateSnifferStatus(false);
                loadFiles();
            } catch(e) { showToast('Stop failed', 'error'); }
        }

        function updateSnifferStatus(running, url) {
            const dot = document.getElementById('snifferStatusDot');
            const txt = document.getElementById('snifferStatusText');
            const btnS = document.getElementById('btnStartSniffer');
            const btnX = document.getElementById('btnStopSniffer');
            if (running) {
                dot.className = 'status-dot running';
                txt.textContent = 'Running';
                btnS.disabled = true; btnX.disabled = false;
            } else {
                dot.className = 'status-dot';
                txt.textContent = 'Stopped';
                btnS.disabled = false; btnX.disabled = true;
                document.getElementById('dashboardFrame').style.display = 'none';
                document.getElementById('dashboardPlaceholder').style.display = 'block';
            }
        }

        function openDashboard() {
            if (settings.http_port) window.open('http://0.0.0.0:' + settings.http_port, '_blank');
        }

        // ── Analyze / Compare ──
        async function analyzeLog() {
            if (!selectedAnalyzeFile) return;
            const btn = document.getElementById('btnAnalyze');
            btn.disabled = true; btn.innerHTML = '<div class="spinner"></div> Analyzing...';
            appendConsole('Analyzing: ' + selectedAnalyzeFile);
            try {
                const res = await fetch('/api/analyze', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({file:selectedAnalyzeFile})});
                const data = await res.json();
                if (data.error) { showToast(data.error, 'error'); appendConsole('Error: ' + data.error); }
                else { appendConsole(data.stdout); if (data.html_report) { showToast('Analysis complete', 'success'); addReportTab(data.html_report); loadFiles(); } }
            } catch(e) { showToast('Failed: ' + e.message, 'error'); }
            btn.disabled = false; btn.innerHTML = '📊 Analyze';
        }

        async function compareLogs() {
            const f1 = document.getElementById('compareFile1').value;
            const f2 = document.getElementById('compareFile2').value;
            if (!f1 || !f2) { showToast('Select both files', 'error'); return; }
            const btn = document.getElementById('btnCompare');
            btn.disabled = true; btn.innerHTML = '<div class="spinner"></div> Comparing...';
            try {
                const res = await fetch('/api/compare', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({file1:f1, file2:f2})});
                const data = await res.json();
                if (data.error) { showToast(data.error, 'error'); }
                else if (data.html_report) { showToast('Comparison complete', 'success'); addReportTab(data.html_report); loadFiles(); }
            } catch(e) { showToast('Failed: ' + e.message, 'error'); }
            btn.disabled = false; btn.innerHTML = '⚖️ Compare';
        }

        function addReportTab(path) {
            reportTabs.push({name: path.split('/').pop(), path});
            updateReportTabs();
            showReport(path);
            document.querySelector('[data-tab="results"]').click();
        }
        function updateReportTabs() {
            const c = document.getElementById('reportTabs');
            if (reportTabs.length === 0) { c.innerHTML = '<span style="color:var(--text-dim);padding:8px">No reports</span>'; return; }
            c.innerHTML = reportTabs.map((r,i) =>
                '<div class="report-tab" data-index="' + i + '" onclick="showReport(\\''+r.path+'\\')">'+r.name+'</div>'
            ).join('');
        }
        function showReport(path) {
            document.getElementById('resultsFrame').src = '/api/report/' + path.split('/').pop();
            document.getElementById('resultsFrame').style.display = 'block';
            document.getElementById('resultsPlaceholder').style.display = 'none';
            document.querySelectorAll('.report-tab').forEach(t => {
                t.classList.toggle('active', reportTabs[t.dataset.index]?.path === path);
            });
        }
        function openReport(path) { addReportTab(path); }

        async function checkSnifferStatus() {
            try {
                const res = await fetch('/api/sniffer/status');
                const data = await res.json();
                updateSnifferStatus(data.running, data.dashboard_url);
            } catch(e) {}
        }

        // ── Mode change ──
        document.getElementById('snifferMode').addEventListener('change', e => {
            document.getElementById('scenarioGroup').style.display = e.target.value === 'simulate' ? 'block' : 'none';
        });

        // ── Init ──
        loadHealth();
        loadFiles();
        loadScenarios();
        loadSettings();
        loadSerial();
        loadCleanup();
        checkSnifferStatus();
        setInterval(checkSnifferStatus, 5000);
        setInterval(loadHealth, 30000);
    </script>
</body>
</html>
'''


@app.route('/')
def index():
    """Serve the main launcher page"""
    return Response(LAUNCHER_HTML, mimetype='text/html')


# =============================================================================
# Main Entry Point
# =============================================================================

def main():
    port = 8080
    url = f"http://0.0.0.0:{port}"
    
    print(f"""
╔═══════════════════════════════════════════════════════════════════╗
║              ⚡ PowerBox Diagnostic Suite v20.3 ⚡                ║
║                      Web-Based Launcher                          ║
╚═══════════════════════════════════════════════════════════════════╝

  Server running at: {url}
  
  Press Ctrl+C to stop the server.
""")
    
    # Open browser after short delay
    def open_browser():
        import time
        time.sleep(1)
        webbrowser.open(url)
    
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Handle Ctrl+C gracefully
    def signal_handler(sig, frame):
        print("\n\nShutting down...")
        if sniffer_process and sniffer_process.poll() is None:
            sniffer_process.terminate()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    # Run Flask
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)


if __name__ == '__main__':
    main()
