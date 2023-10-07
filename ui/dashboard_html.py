#!/usr/bin/env python3
"""
PowerBox Dashboard HTML Generator v20.3 — Assembler

Reads separate CSS, HTML body, and JS files and assembles them
into a single HTML string for serving to the browser.

Architecture:
    ui/styles/dashboard.css      — All dashboard CSS
    ui/templates/shell.html      — HTML skeleton with %%PLACEHOLDER%% markers
    ui/templates/body.html       — Header, views, PiP camera HTML
    ui/scripts/dashboard.js      — All dashboard JavaScript
    ui/analyzer_module.py        — Analyzer CSS/HTML/JS (injected at assembly)
    ui/measurement_module.py     — Measurement tools CSS/HTML/JS (injected at assembly)
    ui/report_module.py          — Diagnostic report generator CSS/JS (injected at assembly)

Placeholders:
    %%MAIN_CSS%%   → dashboard.css content
    %%BODY%%       → body.html content (which itself contains %%MAIN_JS%% and %%AZ_HTML%%)
    %%MAIN_JS%%    → dashboard.js content
    %%AZ_CSS%%     → Analyzer module CSS
    %%AZ_HTML%%    → Analyzer module HTML
    %%AZ_JS%%      → Analyzer module JS
    %%MT_CSS%%     → Measurement module CSS
    %%MT_HTML%%    → Measurement module HTML
    %%MT_JS%%      → Measurement module JS
    %%RPT_CSS%%    → Report module CSS
    %%RPT_JS%%     → Report module JS
    %%WS_PORT%%    → WebSocket port number
"""

import os
from ui.analyzer_module import get_analyzer_css, get_analyzer_html, get_analyzer_js
from ui.measurement_module import get_measurement_css, get_measurement_html, get_measurement_js
from ui.report_module import get_report_css, get_report_js

# Cache file contents (read once, reuse across calls)
_file_cache = {}


def _read_file(base_dir: str, *path_parts: str) -> str:
    """Read a component file, with caching."""
    filepath = os.path.join(base_dir, *path_parts)
    if filepath not in _file_cache:
        with open(filepath, 'r', encoding='utf-8') as f:
            _file_cache[filepath] = f.read()
    return _file_cache[filepath]


def invalidate_cache():
    """Clear the file cache (useful during development)."""
    _file_cache.clear()


def get_dashboard_html(ws_port: int = 8765) -> str:
    """Generate comprehensive multi-view dashboard HTML.

    Reads component files from disk, injects analyzer module content,
    and returns a complete HTML document ready to serve.

    Args:
        ws_port: WebSocket server port for real-time data streaming.

    Returns:
        Complete HTML string for the dashboard.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Read component files
    css = _read_file(base_dir, 'styles', 'dashboard.css')
    body = _read_file(base_dir, 'templates', 'body.html')
    js = _read_file(base_dir, 'scripts', 'dashboard.js')
    shell = _read_file(base_dir, 'templates', 'shell.html')

    # Get analyzer module content (raw strings, not template-safe)
    az_css = get_analyzer_css()
    az_html = get_analyzer_html()
    az_js = get_analyzer_js()

    # Get measurement module content
    mt_css = get_measurement_css()
    mt_html = get_measurement_html()
    mt_js = get_measurement_js()

    # Get report module content
    rpt_css = get_report_css()
    rpt_js = get_report_js()

    # Assemble: inject JS into body first, then body into shell
    body_assembled = body.replace('%%MAIN_JS%%', js)

    html = shell
    html = html.replace('%%MAIN_CSS%%', css)
    html = html.replace('%%BODY%%', body_assembled)
    html = html.replace('%%AZ_CSS%%', az_css)
    html = html.replace('%%AZ_HTML%%', az_html)
    html = html.replace('%%AZ_JS%%', az_js)
    html = html.replace('%%MT_CSS%%', mt_css)
    html = html.replace('%%MT_HTML%%', mt_html)
    html = html.replace('%%MT_JS%%', mt_js)
    html = html.replace('%%RPT_CSS%%', rpt_css)
    html = html.replace('%%RPT_JS%%', rpt_js)
    html = html.replace('%%WS_PORT%%', str(ws_port))

    return html
