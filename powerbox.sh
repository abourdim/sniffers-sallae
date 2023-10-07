#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
# PowerBox Super Launcher v20.3
# Unified entry point for the PowerBox Diagnostic Suite
#
# Usage:
#   ./powerbox.sh              Interactive menu
#   ./powerbox.sh --sim        Quick simulation + dashboard
#   ./powerbox.sh --hw         Quick hardware + dashboard (auto-detect)
#   ./powerbox.sh --web        Web launcher
#   ./powerbox.sh --ports      List serial ports
#   ./powerbox.sh --cleanup    Run cleanup
#   ./powerbox.sh --stop       Stop running instances
#   ./powerbox.sh --status     Show status only
# ═══════════════════════════════════════════════════════════════════

set -o pipefail

# ── Version ──
VERSION="v20.3"

# ── Colors ──
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
WHITE='\033[1;37m'
DIM='\033[2m'
BOLD='\033[1m'
NC='\033[0m'

# ── Symbols ──
OK="${GREEN}✓${NC}"
WARN="${YELLOW}⚠${NC}"
FAIL="${RED}✗${NC}"
BULLET="${CYAN}›${NC}"

# ── Script directory (resolve symlinks) ──
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}" 2>/dev/null || echo "${BASH_SOURCE[0]}")")" && pwd)"

# Check for nested directory structure
if [ ! -f "$SCRIPT_DIR/core/sniffer.py" ] && [ -d "$SCRIPT_DIR/powerbox_sniffer"* ] 2>/dev/null; then
    for d in "$SCRIPT_DIR"/powerbox_sniffer*; do
        if [ -f "$d/core/sniffer.py" ]; then
            SCRIPT_DIR="$d"
            break
        fi
    done
fi

# ── Paths ──
SNIFFER_PY="$SCRIPT_DIR/core/sniffer.py"
LAUNCHER_SH="$SCRIPT_DIR/launcher.sh"
LAUNCHER_PY="$SCRIPT_DIR/launcher_server.py"
LOG_ANALYZER="$SCRIPT_DIR/tools/log_analyzer.py"
LOG_COMPARE="$SCRIPT_DIR/tools/log_compare.py"
README_HTML="$SCRIPT_DIR/README.html"
REQUIREMENTS="$SCRIPT_DIR/requirements.txt"
LOG_DIR="$SCRIPT_DIR/logs"
DOCS_DIR="$SCRIPT_DIR/docs"

# ── Config file ──
CONFIG_FILE="$SCRIPT_DIR/.powerbox.conf"
PID_FILE="$SCRIPT_DIR/.powerbox.pid"

# ── Defaults ──
PB_PORT="/dev/ttyUSB0"
EVIC_PORT="/dev/ttyUSB1"
WS_PORT=8765
HTTP_PORT=8766
WEB_PORT=8080
VERBOSITY=1
LAST_MODE=""

# ── State ──
_PYTHON=""          # resolved python command
_PYTHON_VER=""      # python version string
_PREFLIGHT_OK=true  # set false if critical check fails
_RECENT=()          # command history (max 5)
_CHILDREN=()        # child PIDs to clean up

# ═══════════════════════════════════════════════════════════════════
# CONFIG PERSISTENCE
# ═══════════════════════════════════════════════════════════════════

load_config() {
    if [ -f "$CONFIG_FILE" ]; then
        while IFS='=' read -r key value; do
            # skip comments and empty lines
            [[ "$key" =~ ^#.*$ || -z "$key" ]] && continue
            value="${value%%#*}"      # strip inline comments
            value="${value%"${value##*[![:space:]]}"}"  # trim trailing
            value="${value#"${value%%[![:space:]]*}"}"  # trim leading
            case "$key" in
                pb_port)    PB_PORT="$value" ;;
                evic_port)  EVIC_PORT="$value" ;;
                ws_port)    WS_PORT="$value" ;;
                http_port)  HTTP_PORT="$value" ;;
                web_port)   WEB_PORT="$value" ;;
                verbosity)  VERBOSITY="$value" ;;
                last_mode)  LAST_MODE="$value" ;;
            esac
        done < "$CONFIG_FILE"
    fi
}

save_config() {
    cat > "$CONFIG_FILE" << EOF
# PowerBox Super Launcher Configuration
# Auto-generated — $(date -Iseconds)
pb_port=$PB_PORT
evic_port=$EVIC_PORT
ws_port=$WS_PORT
http_port=$HTTP_PORT
web_port=$WEB_PORT
verbosity=$VERBOSITY
last_mode=$LAST_MODE
EOF
}

add_history() {
    _RECENT=("$1" "${_RECENT[@]}")
    # keep max 5
    _RECENT=("${_RECENT[@]:0:5}")
}

# ═══════════════════════════════════════════════════════════════════
# PRE-FLIGHT CHECKS
# ═══════════════════════════════════════════════════════════════════

# Find a working python3 — sets _PYTHON and _PYTHON_VER globals
# IMPORTANT: call directly, NOT inside $() subshell
find_python() {
    [ -n "$_PYTHON" ] && return 0  # already found
    for cmd in python3 python; do
        if command -v "$cmd" &>/dev/null; then
            local ver major minor
            ver="$("$cmd" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")' 2>/dev/null)"
            major="$("$cmd" -c 'import sys; print(sys.version_info.major)' 2>/dev/null)"
            minor="$("$cmd" -c 'import sys; print(sys.version_info.minor)' 2>/dev/null)"
            if [ "${major:-0}" -ge 3 ] && [ "${minor:-0}" -ge 8 ]; then
                _PYTHON="$cmd"
                _PYTHON_VER="$ver"
                return 0
            fi
        fi
    done
    return 1
}

# Check Python packages — returns "ok", "partial", or "missing"
check_packages() {
    local missing=()
    local present=()
    for pkg in serial websockets flask plotly; do
        local import_name="$pkg"
        [ "$pkg" = "serial" ] && import_name="serial"
        if $_PYTHON -c "import $import_name" 2>/dev/null; then
            present+=("$pkg")
        else
            missing+=("$pkg")
        fi
    done
    
    if [ ${#missing[@]} -eq 0 ]; then
        echo "ok|${present[*]}"
    elif [ ${#present[@]} -gt 0 ]; then
        echo "partial|missing: ${missing[*]}"
    else
        echo "missing|${missing[*]}"
    fi
}

# Check venv
check_venv() {
    for d in "$SCRIPT_DIR/venv" "$SCRIPT_DIR/.venv"; do
        if [ -f "$d/bin/activate" ]; then
            echo "$d"
            return 0
        fi
    done
    return 1
}

activate_venv() {
    local venv_dir
    venv_dir="$(check_venv)"
    if [ -n "$venv_dir" ]; then
        # shellcheck disable=SC1091
        source "$venv_dir/bin/activate"
        _PYTHON="python"
        _PYTHON_VER="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")' 2>/dev/null)"
        return 0
    fi
    return 1
}

# Check dialout group
check_dialout() {
    if id -nG 2>/dev/null | grep -qw dialout; then
        echo "yes"
    else
        echo "no"
    fi
}

# Check if a port is in use — returns PID or empty
port_in_use() {
    local port="$1"
    local pid
    pid="$(ss -tlnp 2>/dev/null | grep ":${port} " | grep -oP 'pid=\K\d+' | head -1)"
    if [ -n "$pid" ]; then
        local pname
        pname="$(ps -p "$pid" -o comm= 2>/dev/null)"
        echo "${pid}:${pname}"
    fi
}

# Check disk space on logs partition (returns MB free)
check_disk_space() {
    mkdir -p "$LOG_DIR"
    local free_mb
    free_mb="$(df -BM "$LOG_DIR" 2>/dev/null | awk 'NR==2{gsub("M","",$4); print $4}')"
    echo "${free_mb:-0}"
}

# Last session summary from most recent CSV
last_session_summary() {
    mkdir -p "$LOG_DIR"
    local latest
    latest="$(ls -t "$LOG_DIR"/*.csv 2>/dev/null | head -1)"
    if [ -z "$latest" ]; then
        echo "none"
        return
    fi
    
    local fname size lines age_str
    fname="$(basename "$latest")"
    size="$(du -h "$latest" 2>/dev/null | cut -f1)"
    lines="$(wc -l < "$latest" 2>/dev/null)"
    lines=$((lines - 1))  # subtract header
    [ "$lines" -lt 0 ] && lines=0
    
    # Age
    local mod_epoch now_epoch age_sec
    mod_epoch="$(stat -c %Y "$latest" 2>/dev/null || stat -f %m "$latest" 2>/dev/null)"
    now_epoch="$(date +%s)"
    if [ -n "$mod_epoch" ]; then
        age_sec=$((now_epoch - mod_epoch))
        if [ "$age_sec" -lt 60 ]; then
            age_str="${age_sec}s ago"
        elif [ "$age_sec" -lt 3600 ]; then
            age_str="$((age_sec / 60))m ago"
        elif [ "$age_sec" -lt 86400 ]; then
            age_str="$((age_sec / 3600))h ago"
        else
            age_str="$((age_sec / 86400))d ago"
        fi
    else
        age_str="unknown"
    fi
    
    echo "${fname}|${size}|${lines} msgs|${age_str}"
}

# Get LAN IP
get_lan_ip() {
    local ip
    ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    [ -z "$ip" ] && ip="$(ip route get 1.1.1.1 2>/dev/null | grep -oP 'src \K\S+')"
    echo "${ip:-unknown}"
}

# ═══════════════════════════════════════════════════════════════════
# SERIAL PORT MANAGEMENT
# ═══════════════════════════════════════════════════════════════════

# Enumerate all serial ports with full diagnostics
list_serial_ports_detail() {
    echo -e "${WHITE}${BOLD}🔍 SERIAL PORTS${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    
    local ports=()
    local free_count=0
    local total_count=0
    
    # Gather all candidate ports
    for dev in /dev/ttyUSB* /dev/ttyACM* /dev/ttyS[0-3]; do
        [ -e "$dev" ] || continue
        # Skip ttyS* unless they have real hardware behind them
        if [[ "$dev" == /dev/ttyS* ]]; then
            # Check if it's a real port (has an IRQ != 0 or is in /dev/serial/)
            local sysdev="/sys/class/tty/$(basename "$dev")/device"
            [ -d "$sysdev" ] || continue
        fi
        ports+=("$dev")
    done
    
    if [ ${#ports[@]} -eq 0 ]; then
        echo -e "  ${DIM}No serial ports found${NC}"
        echo ""
    else
        for dev in "${ports[@]}"; do
            total_count=$((total_count + 1))
            local desc="" by_id="" r_ok="" w_ok="" lock_info="" open_ok=""
            
            # Description from udevadm
            desc="$(udevadm info --query=property "$dev" 2>/dev/null | grep 'ID_MODEL=' | cut -d= -f2)"
            [ -z "$desc" ] && desc="$(udevadm info --query=property "$dev" 2>/dev/null | grep 'ID_SERIAL_SHORT=' | cut -d= -f2)"
            [ -z "$desc" ] && desc="unknown"
            
            # Manufacturer
            local mfg
            mfg="$(udevadm info --query=property "$dev" 2>/dev/null | grep 'ID_VENDOR=' | cut -d= -f2)"
            [ -n "$mfg" ] && desc="$desc ($mfg)"
            
            # By-id symlink
            for link in /dev/serial/by-id/*; do
                [ -e "$link" ] || continue
                local target
                target="$(readlink -f "$link")"
                if [ "$target" = "$dev" ]; then
                    by_id="$(basename "$link")"
                    break
                fi
            done
            
            # Permission check
            [ -r "$dev" ] && r_ok="yes" || r_ok="no"
            [ -w "$dev" ] && w_ok="yes" || w_ok="no"
            
            # Lock check (fuser)
            local fuser_out
            fuser_out="$(fuser "$dev" 2>/dev/null)"
            if [ -n "$fuser_out" ]; then
                local lock_pid lock_name
                lock_pid="$(echo "$fuser_out" | tr -d '[:space:]')"
                lock_name="$(ps -p "$lock_pid" -o comm= 2>/dev/null)"
                lock_info="locked by PID $lock_pid ($lock_name)"
            fi
            
            # Actual open test
            if [ "$r_ok" = "yes" ] && [ "$w_ok" = "yes" ] && [ -z "$lock_info" ]; then
                if $_PYTHON -c "
import serial, sys
try:
    s = serial.Serial('$dev', 9600, timeout=0.5)
    s.close()
    sys.exit(0)
except:
    sys.exit(1)
" 2>/dev/null; then
                    open_ok="yes"
                    free_count=$((free_count + 1))
                else
                    open_ok="no (open failed)"
                fi
            else
                open_ok="no"
            fi
            
            # Display
            local marker=""
            [ "$dev" = "$PB_PORT" ]   && marker=" ${CYAN}← PB${NC}"
            [ "$dev" = "$EVIC_PORT" ] && marker=" ${MAGENTA}← EVIC${NC}"
            
            echo -ne "  ${WHITE}$dev${NC}"
            echo -ne "  ${DIM}$desc${NC}"
            echo -e "$marker"
            
            [ -n "$by_id" ] && echo -e "    ${DIM}by-id: $by_id${NC}"
            
            # Status line
            echo -ne "    "
            [ "$r_ok" = "yes" ]  && echo -ne "${OK} read  " || echo -ne "${FAIL} read  "
            [ "$w_ok" = "yes" ]  && echo -ne "${OK} write  " || echo -ne "${FAIL} write  "
            
            if [ -n "$lock_info" ]; then
                echo -e "${FAIL} ${RED}$lock_info${NC}"
            elif [ "$open_ok" = "yes" ]; then
                echo -e "${OK} ${GREEN}free & openable${NC}"
            else
                echo -e "${FAIL} ${RED}$open_ok${NC}"
            fi
            echo ""
        done
    fi
    
    # ModemManager check
    if systemctl is-active --quiet ModemManager 2>/dev/null; then
        echo -e "  ${WARN} ${YELLOW}ModemManager is ACTIVE — may grab serial ports and send AT commands${NC}"
        echo -e "    ${DIM}→ sudo systemctl stop ModemManager${NC}"
        echo -e "    ${DIM}→ sudo systemctl disable ModemManager${NC}"
        echo ""
    fi
    
    # Dialout group
    if [ "$(check_dialout)" = "no" ]; then
        echo -e "  ${WARN} ${YELLOW}User '$USER' is NOT in 'dialout' group${NC}"
        echo -e "    ${DIM}→ sudo usermod -aG dialout $USER && logout${NC}"
        echo ""
    fi
    
    # Current config
    echo -e "  ${DIM}Current config:${NC}  PB=${CYAN}$PB_PORT${NC}  EVIC=${MAGENTA}$EVIC_PORT${NC}"
    echo -e "  ${DIM}Found: $total_count port(s), $free_count free & openable${NC}"
    echo ""
    
    # Auto-assign offer
    if [ "$total_count" -ge 2 ]; then
        local usable=()
        for dev in "${ports[@]}"; do
            if [ -r "$dev" ] && [ -w "$dev" ]; then
                local fout
                fout="$(fuser "$dev" 2>/dev/null)"
                [ -z "$fout" ] && usable+=("$dev")
            fi
        done
        if [ ${#usable[@]} -ge 2 ]; then
            echo -e "  ${GREEN}Auto-assign available:${NC} ${usable[0]} (PB) + ${usable[1]} (EVIC)"
            echo -ne "  Auto-assign? [y/N]: "
            read -r ans
            if [[ "$ans" =~ ^[Yy]$ ]]; then
                PB_PORT="${usable[0]}"
                EVIC_PORT="${usable[1]}"
                save_config
                echo -e "  ${OK} Assigned PB=${CYAN}$PB_PORT${NC}  EVIC=${MAGENTA}$EVIC_PORT${NC}"
            fi
        fi
    elif [ "$total_count" -eq 1 ]; then
        echo -e "  ${WARN} ${YELLOW}Only 1 port found — dual-port hardware mode needs 2${NC}"
    fi
    
    # Manual assignment
    echo ""
    echo -ne "  Set PB port manually? [Enter=skip]: "
    read -r tmp
    if [ -n "$tmp" ]; then
        PB_PORT="$tmp"
        save_config
        echo -e "  ${OK} PB set to ${CYAN}$PB_PORT${NC}"
    fi
    echo -ne "  Set EVIC port manually? [Enter=skip]: "
    read -r tmp
    if [ -n "$tmp" ]; then
        EVIC_PORT="$tmp"
        save_config
        echo -e "  ${OK} EVIC set to ${MAGENTA}$EVIC_PORT${NC}"
    fi
}

# Quick serial count for preflight line
serial_port_count() {
    local count=0
    local free=0
    for dev in /dev/ttyUSB* /dev/ttyACM*; do
        [ -e "$dev" ] || continue
        count=$((count + 1))
        if [ -r "$dev" ] && [ -w "$dev" ]; then
            local fout
            fout="$(fuser "$dev" 2>/dev/null)"
            [ -z "$fout" ] && free=$((free + 1))
        fi
    done
    echo "${count}|${free}"
}

# ═══════════════════════════════════════════════════════════════════
# PROCESS MANAGEMENT
# ═══════════════════════════════════════════════════════════════════

write_pid() {
    echo "$$" > "$PID_FILE"
    # also store child PIDs as they're launched
}

add_child_pid() {
    local pid="$1"
    _CHILDREN+=("$pid")
    # Update PID file with all pids
    {
        echo "$$"
        for p in "${_CHILDREN[@]}"; do
            echo "$p"
        done
    } > "$PID_FILE"
}

check_stale_process() {
    if [ -f "$PID_FILE" ]; then
        local main_pid
        main_pid="$(head -1 "$PID_FILE")"
        if [ -n "$main_pid" ] && [ "$main_pid" != "$$" ] && kill -0 "$main_pid" 2>/dev/null; then
            local pname
            pname="$(ps -p "$main_pid" -o comm= 2>/dev/null)"
            echo "${main_pid}:${pname}"
            return 0
        fi
    fi
    return 1
}

# Find orphaned sniffer/flask/websocket processes
find_orphaned_processes() {
    local orphans=()
    
    # Sniffer processes
    while IFS= read -r line; do
        [ -n "$line" ] && orphans+=("$line")
    done < <(pgrep -af "python.*sniffer\.py" 2>/dev/null | grep -v "grep\|$$" | awk '{print $1 ":" $0}')
    
    # Flask launcher_server
    while IFS= read -r line; do
        [ -n "$line" ] && orphans+=("$line")
    done < <(pgrep -af "python.*launcher_server" 2>/dev/null | grep -v "grep\|$$" | awk '{print $1 ":" $0}')
    
    # WebSocket servers (our specific ones)
    while IFS= read -r line; do
        [ -n "$line" ] && orphans+=("$line")
    done < <(pgrep -af "python.*websocket_server" 2>/dev/null | grep -v "grep\|$$" | awk '{print $1 ":" $0}')
    
    echo "${orphans[@]}"
}

kill_all_children() {
    for pid in "${_CHILDREN[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null
            wait "$pid" 2>/dev/null
        fi
    done
    _CHILDREN=()
    rm -f "$PID_FILE"
}

# Trap handler for clean shutdown
cleanup_trap() {
    echo ""
    echo -e "${DIM}Cleaning up...${NC}"
    kill_all_children
    # Kill any processes we started
    jobs -p 2>/dev/null | xargs -r kill 2>/dev/null
    rm -f "$PID_FILE"
    echo -e "${GREEN}Stopped.${NC}"
}

stop_running_instances() {
    echo -e "${WHITE}${BOLD}Stopping PowerBox instances...${NC}"
    echo ""
    
    local found=false
    
    # Check PID file
    if [ -f "$PID_FILE" ]; then
        while IFS= read -r pid; do
            if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
                local pname
                pname="$(ps -p "$pid" -o args= 2>/dev/null)"
                echo -e "  Stopping PID $pid: ${DIM}$pname${NC}"
                kill "$pid" 2>/dev/null
                found=true
            fi
        done < "$PID_FILE"
        rm -f "$PID_FILE"
    fi
    
    # Find and kill orphaned processes
    local orphans
    orphans="$(find_orphaned_processes)"
    if [ -n "$orphans" ]; then
        for entry in $orphans; do
            local pid="${entry%%:*}"
            local info="${entry#*:}"
            echo -e "  Stopping orphan PID $pid: ${DIM}$info${NC}"
            kill "$pid" 2>/dev/null
            found=true
        done
    fi
    
    # Release ports
    for p in $WS_PORT $HTTP_PORT $WEB_PORT; do
        local holder
        holder="$(port_in_use "$p")"
        if [ -n "$holder" ]; then
            local hpid="${holder%%:*}"
            local hname="${holder#*:}"
            echo -e "  Port $p held by PID $hpid ($hname) — releasing"
            kill "$hpid" 2>/dev/null
            found=true
        fi
    done
    
    if [ "$found" = false ]; then
        echo -e "  ${DIM}No running instances found${NC}"
    else
        sleep 1
        echo -e "  ${OK} Done"
    fi
    echo ""
}

# ═══════════════════════════════════════════════════════════════════
# CLEANUP
# ═══════════════════════════════════════════════════════════════════

cleanup_menu() {
    while true; do
        clear
        show_header_compact
        echo -e "${WHITE}${BOLD}🧹 CLEANUP${NC}"
        echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
        echo ""
        
        # Scan status
        mkdir -p "$LOG_DIR"
        local log_count log_size oldest_age
        log_count="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' 2>/dev/null | wc -l)"
        log_size="$(du -sh "$LOG_DIR" 2>/dev/null | cut -f1)"
        
        local old_log_count
        old_log_count="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' -mtime +7 2>/dev/null | wc -l)"
        
        local orphan_count
        orphan_count="$(find_orphaned_processes | wc -w)"
        
        local cache_size
        cache_size="$(find "$SCRIPT_DIR" -type d -name '__pycache__' -exec du -sb {} + 2>/dev/null | awk '{s+=$1}END{printf "%.1f", s/1048576}')"
        
        local empty_logs
        empty_logs="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' -empty 2>/dev/null | wc -l)"
        
        local orphan_reports=0
        for html in "$LOG_DIR"/*.html; do
            [ -f "$html" ] || continue
            local base
            base="$(basename "$html" .html)"
            # Check common naming patterns
            if [ ! -f "$LOG_DIR/$base.csv" ] && [ ! -f "$LOG_DIR/${base%_report}.csv" ] && [ ! -f "$LOG_DIR/${base%_analysis}.csv" ]; then
                orphan_reports=$((orphan_reports + 1))
            fi
        done
        
        echo -e "  ${WHITE}Logs:${NC}       $log_count files, $log_size total ($old_log_count older than 7 days)"
        echo -e "  ${WHITE}Processes:${NC}  $orphan_count orphaned"
        echo -e "  ${WHITE}Cache:${NC}      ${cache_size}MB in __pycache__"
        echo -e "  ${WHITE}Temp:${NC}       $empty_logs empty logs, $orphan_reports orphan reports"
        echo ""
        echo -e "  ${GREEN}1)${NC} Clean old logs (>7 days)"
        echo -e "  ${GREEN}2)${NC} Compress old logs to archive"
        echo -e "  ${GREEN}3)${NC} Kill orphaned processes"
        echo -e "  ${GREEN}4)${NC} Clear Python cache"
        echo -e "  ${GREEN}5)${NC} Remove empty logs & orphan reports"
        echo -e "  ${GREEN}6)${NC} ${YELLOW}Clean ALL of the above${NC}"
        echo -e "  ${GREEN}7)${NC} ${RED}Delete ALL logs${NC}"
        echo -e "  ${GREEN}8)${NC} Reset config to defaults"
        echo ""
        echo -e "  ${RED}0)${NC} Back"
        echo ""
        echo -ne "  Select: "
        read -r choice
        
        case "$choice" in
            1) cleanup_old_logs ;;
            2) cleanup_compress_logs ;;
            3) cleanup_kill_orphans ;;
            4) cleanup_pycache ;;
            5) cleanup_temp_files ;;
            6) cleanup_all ;;
            7) cleanup_delete_all_logs ;;
            8) cleanup_reset_config ;;
            0) return ;;
        esac
    done
}

cleanup_old_logs() {
    echo ""
    local files
    files="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' -mtime +7 2>/dev/null)"
    local count
    count="$(echo "$files" | grep -c . 2>/dev/null)"
    [ "$count" -eq 0 ] && { echo -e "  ${DIM}No logs older than 7 days${NC}"; pause; return; }
    
    local size
    size="$(echo "$files" | xargs du -ch 2>/dev/null | tail -1 | cut -f1)"
    echo -e "  Found $count log(s) older than 7 days ($size)"
    echo -ne "  ${YELLOW}Delete them? [y/N]:${NC} "
    read -r ans
    if [[ "$ans" =~ ^[Yy]$ ]]; then
        echo "$files" | xargs rm -f
        # Also remove matching HTML reports
        for csv in $files; do
            local base
            base="$(basename "$csv" .csv)"
            rm -f "$LOG_DIR/${base}.html" "$LOG_DIR/${base}_report.html" "$LOG_DIR/${base}_analysis.html"
        done
        echo -e "  ${OK} Deleted $count log(s)"
    fi
    pause
}

cleanup_compress_logs() {
    echo ""
    local files
    files="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' -mtime +7 2>/dev/null)"
    local count
    count="$(echo "$files" | grep -c . 2>/dev/null)"
    [ "$count" -eq 0 ] && { echo -e "  ${DIM}No logs older than 7 days to compress${NC}"; pause; return; }
    
    local month
    month="$(date +%Y-%m)"
    local archive_dir="$LOG_DIR/archive"
    mkdir -p "$archive_dir"
    local archive="$archive_dir/logs_${month}.tar.gz"
    
    echo -e "  Compressing $count log(s) → $archive"
    echo "$files" | xargs tar czf "$archive" 2>/dev/null
    if [ $? -eq 0 ]; then
        echo "$files" | xargs rm -f
        local asize
        asize="$(du -h "$archive" | cut -f1)"
        echo -e "  ${OK} Archived ($asize)"
    else
        echo -e "  ${FAIL} Compression failed"
    fi
    pause
}

cleanup_kill_orphans() {
    echo ""
    local orphans
    orphans="$(find_orphaned_processes)"
    if [ -z "$orphans" ]; then
        echo -e "  ${DIM}No orphaned processes found${NC}"
        pause
        return
    fi
    
    echo -e "  Found orphaned processes:"
    for entry in $orphans; do
        local pid="${entry%%:*}"
        local info="${entry#*:}"
        echo -e "    PID $pid: ${DIM}$info${NC}"
    done
    echo -ne "  ${YELLOW}Kill all? [y/N]:${NC} "
    read -r ans
    if [[ "$ans" =~ ^[Yy]$ ]]; then
        for entry in $orphans; do
            local pid="${entry%%:*}"
            kill "$pid" 2>/dev/null
        done
        sleep 1
        echo -e "  ${OK} Done"
    fi
    # Also remove stale PID file
    rm -f "$PID_FILE"
    pause
}

cleanup_pycache() {
    echo ""
    local dirs
    dirs="$(find "$SCRIPT_DIR" -type d -name '__pycache__' 2>/dev/null)"
    local count
    count="$(echo "$dirs" | grep -c . 2>/dev/null)"
    if [ "$count" -eq 0 ]; then
        echo -e "  ${DIM}No __pycache__ directories found${NC}"
        pause
        return
    fi
    echo -e "  Removing $count __pycache__ directories..."
    echo "$dirs" | xargs rm -rf
    # Also remove .pyc files
    find "$SCRIPT_DIR" -name '*.pyc' -delete 2>/dev/null
    echo -e "  ${OK} Cleaned"
    pause
}

cleanup_temp_files() {
    echo ""
    local deleted=0
    
    # Empty CSV logs
    for f in "$LOG_DIR"/*.csv; do
        [ -f "$f" ] || continue
        if [ ! -s "$f" ]; then
            rm -f "$f"
            deleted=$((deleted + 1))
        fi
    done
    
    # Orphan HTML reports (no matching CSV)
    for html in "$LOG_DIR"/*.html; do
        [ -f "$html" ] || continue
        local base
        base="$(basename "$html" .html)"
        if [ ! -f "$LOG_DIR/$base.csv" ] && [ ! -f "$LOG_DIR/${base%_report}.csv" ] && [ ! -f "$LOG_DIR/${base%_analysis}.csv" ]; then
            rm -f "$html"
            deleted=$((deleted + 1))
        fi
    done
    
    echo -e "  ${OK} Removed $deleted temp file(s)"
    pause
}

cleanup_all() {
    echo ""
    echo -e "  ${YELLOW}Running full cleanup...${NC}"
    
    # Kill orphans
    local orphans
    orphans="$(find_orphaned_processes)"
    for entry in $orphans; do
        local pid="${entry%%:*}"
        kill "$pid" 2>/dev/null
    done
    rm -f "$PID_FILE"
    
    # Compress old logs
    local old_files
    old_files="$(find "$LOG_DIR" -maxdepth 1 -name '*.csv' -mtime +7 2>/dev/null)"
    local old_count
    old_count="$(echo "$old_files" | grep -c . 2>/dev/null)"
    if [ "$old_count" -gt 0 ]; then
        local archive_dir="$LOG_DIR/archive"
        mkdir -p "$archive_dir"
        local archive="$archive_dir/logs_$(date +%Y-%m).tar.gz"
        echo "$old_files" | xargs tar czf "$archive" 2>/dev/null && echo "$old_files" | xargs rm -f
        echo -e "  ${OK} Archived $old_count old log(s)"
    fi
    
    # Pycache
    find "$SCRIPT_DIR" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null
    find "$SCRIPT_DIR" -name '*.pyc' -delete 2>/dev/null
    echo -e "  ${OK} Cleared Python cache"
    
    # Empty/orphan files
    local temp_del=0
    for f in "$LOG_DIR"/*.csv; do
        [ -f "$f" ] && [ ! -s "$f" ] && rm -f "$f" && temp_del=$((temp_del + 1))
    done
    for html in "$LOG_DIR"/*.html; do
        [ -f "$html" ] || continue
        local base
        base="$(basename "$html" .html)"
        if [ ! -f "$LOG_DIR/$base.csv" ] && [ ! -f "$LOG_DIR/${base%_report}.csv" ] && [ ! -f "$LOG_DIR/${base%_analysis}.csv" ]; then
            rm -f "$html" && temp_del=$((temp_del + 1))
        fi
    done
    echo -e "  ${OK} Removed $temp_del temp file(s)"
    
    echo -e "\n  ${GREEN}Full cleanup complete${NC}"
    pause
}

cleanup_delete_all_logs() {
    echo ""
    local count
    count="$(find "$LOG_DIR" -maxdepth 1 \( -name '*.csv' -o -name '*.html' \) 2>/dev/null | wc -l)"
    local size
    size="$(du -sh "$LOG_DIR" 2>/dev/null | cut -f1)"
    echo -e "  ${RED}WARNING: This will delete ALL $count log/report files ($size)${NC}"
    echo -ne "  ${RED}Type 'DELETE' to confirm:${NC} "
    read -r ans
    if [ "$ans" = "DELETE" ]; then
        rm -f "$LOG_DIR"/*.csv "$LOG_DIR"/*.html
        rm -rf "$LOG_DIR/archive"
        echo -e "  ${OK} All logs deleted"
    else
        echo -e "  ${DIM}Cancelled${NC}"
    fi
    pause
}

cleanup_reset_config() {
    echo ""
    echo -e "  This will reset all settings to defaults:"
    echo -e "  ${DIM}PB=/dev/ttyUSB0  EVIC=/dev/ttyUSB1  WS=8765  HTTP=8766  Verbosity=1${NC}"
    echo -ne "  ${YELLOW}Reset? [y/N]:${NC} "
    read -r ans
    if [[ "$ans" =~ ^[Yy]$ ]]; then
        rm -f "$CONFIG_FILE"
        rm -f "$SCRIPT_DIR/launcher_config.json"
        PB_PORT="/dev/ttyUSB0"
        EVIC_PORT="/dev/ttyUSB1"
        WS_PORT=8765
        HTTP_PORT=8766
        WEB_PORT=8080
        VERBOSITY=1
        LAST_MODE=""
        save_config
        echo -e "  ${OK} Config reset"
    fi
    pause
}

# ═══════════════════════════════════════════════════════════════════
# INSTALL / REPAIR
# ═══════════════════════════════════════════════════════════════════

install_repair() {
    clear
    show_header_compact
    echo -e "${WHITE}${BOLD}🔧 INSTALL / REPAIR${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    
    # Step 1: venv
    echo -e "  ${CYAN}[1/5]${NC} Virtual environment..."
    local venv_dir
    venv_dir="$(check_venv)"
    if [ -n "$venv_dir" ]; then
        echo -e "        ${OK} Found: $venv_dir"
    else
        echo -ne "        No venv found. Create one? [Y/n]: "
        read -r ans
        if [[ ! "$ans" =~ ^[Nn]$ ]]; then
            $_PYTHON -m venv "$SCRIPT_DIR/venv" 2>/dev/null
            if [ $? -eq 0 ]; then
                # shellcheck disable=SC1091
                source "$SCRIPT_DIR/venv/bin/activate"
                _PYTHON="python"
                _PYTHON_VER="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")' 2>/dev/null)"
                echo -e "        ${OK} Created & activated"
            else
                echo -e "        ${WARN} Could not create venv (python3-venv may not be installed)"
            fi
        fi
    fi
    
    # Step 2: pip packages
    echo -e "  ${CYAN}[2/5]${NC} Installing Python packages..."
    if [ -f "$REQUIREMENTS" ]; then
        $_PYTHON -m pip install -r "$REQUIREMENTS" --break-system-packages 2>/dev/null \
            || $_PYTHON -m pip install -r "$REQUIREMENTS" --user 2>/dev/null \
            || $_PYTHON -m pip install -r "$REQUIREMENTS" 2>/dev/null
        
        local pkg_status
        pkg_status="$(check_packages)"
        local pkg_state="${pkg_status%%|*}"
        if [ "$pkg_state" = "ok" ]; then
            echo -e "        ${OK} All packages installed"
        else
            echo -e "        ${WARN} ${pkg_status#*|}"
        fi
    else
        echo -e "        ${WARN} requirements.txt not found"
    fi
    
    # Step 3: dialout group
    echo -e "  ${CYAN}[3/5]${NC} Serial port access (dialout group)..."
    if [ "$(check_dialout)" = "yes" ]; then
        echo -e "        ${OK} User '$USER' is in dialout group"
    else
        echo -ne "        User '$USER' NOT in dialout. Add now? [Y/n]: "
        read -r ans
        if [[ ! "$ans" =~ ^[Nn]$ ]]; then
            sudo usermod -aG dialout "$USER" 2>/dev/null
            if [ $? -eq 0 ]; then
                echo -e "        ${OK} Added — ${YELLOW}log out and back in to take effect${NC}"
            else
                echo -e "        ${FAIL} Failed (may need sudo privileges)"
            fi
        fi
    fi
    
    # Step 4: ModemManager
    echo -e "  ${CYAN}[4/5]${NC} ModemManager check..."
    if systemctl is-active --quiet ModemManager 2>/dev/null; then
        echo -ne "        ${WARN} ModemManager is ACTIVE. Disable? [Y/n]: "
        read -r ans
        if [[ ! "$ans" =~ ^[Nn]$ ]]; then
            sudo systemctl stop ModemManager 2>/dev/null
            sudo systemctl disable ModemManager 2>/dev/null
            echo -e "        ${OK} Stopped & disabled"
        fi
    else
        echo -e "        ${OK} Not running"
    fi
    
    # Step 5: udev rules
    echo -e "  ${CYAN}[5/5]${NC} udev rules for stable serial names..."
    local udev_file="/etc/udev/rules.d/99-powerbox.rules"
    if [ -f "$udev_file" ]; then
        echo -e "        ${OK} Already installed: $udev_file"
    else
        echo -e "        ${DIM}Optional: Create udev rules for stable /dev/powerbox_pb & /dev/powerbox_evic names${NC}"
        echo -ne "        Install udev rules? [y/N]: "
        read -r ans
        if [[ "$ans" =~ ^[Yy]$ ]]; then
            echo -e "        ${DIM}Connect PB serial adapter and press Enter...${NC}"
            read -r
            local pb_serial
            pb_serial="$(udevadm info /dev/ttyUSB0 2>/dev/null | grep 'ID_SERIAL_SHORT=' | cut -d= -f2)"
            if [ -z "$pb_serial" ]; then
                echo -e "        ${FAIL} Could not read serial number from /dev/ttyUSB0"
            else
                echo -e "        ${DIM}Connect EVIC serial adapter and press Enter...${NC}"
                read -r
                local evic_serial
                evic_serial="$(udevadm info /dev/ttyUSB1 2>/dev/null | grep 'ID_SERIAL_SHORT=' | cut -d= -f2)"
                if [ -z "$evic_serial" ]; then
                    echo -e "        ${FAIL} Could not read serial number from /dev/ttyUSB1"
                else
                    sudo tee "$udev_file" > /dev/null << UDEV
# PowerBox Diagnostic Sniffer — stable serial port names
SUBSYSTEM=="tty", ATTRS{serial}=="$pb_serial", SYMLINK+="powerbox_pb", MODE="0666"
SUBSYSTEM=="tty", ATTRS{serial}=="$evic_serial", SYMLINK+="powerbox_evic", MODE="0666"
UDEV
                    sudo udevadm control --reload-rules 2>/dev/null
                    sudo udevadm trigger 2>/dev/null
                    PB_PORT="/dev/powerbox_pb"
                    EVIC_PORT="/dev/powerbox_evic"
                    save_config
                    echo -e "        ${OK} Rules installed. PB=$pb_serial → /dev/powerbox_pb, EVIC=$evic_serial → /dev/powerbox_evic"
                fi
            fi
        fi
    fi
    
    echo ""
    echo -e "  ${GREEN}Install/repair complete${NC}"
    pause
}

# ═══════════════════════════════════════════════════════════════════
# LOG TOOLS
# ═══════════════════════════════════════════════════════════════════

log_tools_menu() {
    while true; do
        clear
        show_header_compact
        echo -e "${WHITE}${BOLD}📊 LOG TOOLS${NC}"
        echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
        echo ""
        
        mkdir -p "$LOG_DIR"
        
        # List available CSV files
        local csvs=()
        while IFS= read -r f; do
            [ -n "$f" ] && csvs+=("$f")
        done < <(ls -t "$LOG_DIR"/*.csv 2>/dev/null)
        
        if [ ${#csvs[@]} -eq 0 ]; then
            echo -e "  ${DIM}No log files found in $LOG_DIR${NC}"
            echo ""
        else
            echo -e "  ${WHITE}Available logs:${NC}"
            local i=1
            for csv in "${csvs[@]}"; do
                local fname size lines
                fname="$(basename "$csv")"
                size="$(du -h "$csv" 2>/dev/null | cut -f1)"
                lines="$(wc -l < "$csv" 2>/dev/null)"
                lines=$((lines - 1))
                [ "$lines" -lt 0 ] && lines=0
                echo -e "    ${DIM}$i)${NC} $fname ${DIM}($size, $lines msgs)${NC}"
                i=$((i + 1))
                [ "$i" -gt 15 ] && { echo -e "    ${DIM}... and $((${#csvs[@]} - 15)) more${NC}"; break; }
            done
            echo ""
        fi
        
        echo -e "  ${GREEN}a)${NC} Analyze a log file"
        echo -e "  ${GREEN}c)${NC} Compare two log files"
        echo -e "  ${GREEN}o)${NC} Open log directory"
        echo ""
        echo -e "  ${RED}0)${NC} Back"
        echo ""
        echo -ne "  Select: "
        read -r choice
        
        case "$choice" in
            a|A)
                if [ ${#csvs[@]} -eq 0 ]; then
                    echo -e "  ${FAIL} No logs available"
                    pause
                    continue
                fi
                echo -ne "  Log number (1-${#csvs[@]}): "
                read -r num
                if [[ "$num" =~ ^[0-9]+$ ]] && [ "$num" -ge 1 ] && [ "$num" -le ${#csvs[@]} ]; then
                    local csv="${csvs[$((num - 1))]}"
                    local html="${csv%.csv}_analysis.html"
                    echo -e "  Analyzing $(basename "$csv")..."
                    $_PYTHON "$LOG_ANALYZER" "$csv" --html "$html" 2>&1
                    if [ -f "$html" ]; then
                        echo -e "  ${OK} Report: $html"
                        xdg-open "$html" 2>/dev/null || open "$html" 2>/dev/null || true
                    fi
                else
                    echo -e "  ${FAIL} Invalid selection"
                fi
                pause
                ;;
            c|C)
                if [ ${#csvs[@]} -lt 2 ]; then
                    echo -e "  ${FAIL} Need at least 2 logs to compare"
                    pause
                    continue
                fi
                echo -ne "  First log number: "
                read -r n1
                echo -ne "  Second log number: "
                read -r n2
                if [[ "$n1" =~ ^[0-9]+$ ]] && [[ "$n2" =~ ^[0-9]+$ ]] && \
                   [ "$n1" -ge 1 ] && [ "$n1" -le ${#csvs[@]} ] && \
                   [ "$n2" -ge 1 ] && [ "$n2" -le ${#csvs[@]} ]; then
                    local f1="${csvs[$((n1 - 1))]}"
                    local f2="${csvs[$((n2 - 1))]}"
                    local html="${f1%.csv}_vs_$(basename "${f2%.csv}").html"
                    echo -e "  Comparing..."
                    $_PYTHON "$LOG_COMPARE" "$f1" "$f2" --html "$html" 2>&1
                    if [ -f "$html" ]; then
                        echo -e "  ${OK} Report: $html"
                        xdg-open "$html" 2>/dev/null || open "$html" 2>/dev/null || true
                    fi
                else
                    echo -e "  ${FAIL} Invalid selection"
                fi
                pause
                ;;
            o|O)
                xdg-open "$LOG_DIR" 2>/dev/null || open "$LOG_DIR" 2>/dev/null || ls -la "$LOG_DIR"
                pause
                ;;
            0) return ;;
        esac
    done
}

# ═══════════════════════════════════════════════════════════════════
# QUICK LAUNCH MODES
# ═══════════════════════════════════════════════════════════════════

quick_sim() {
    local scenario="$1"
    
    clear
    show_header_compact
    echo -e "${WHITE}${BOLD}⚡ QUICK SIMULATION${NC}"
    echo ""
    
    # Check port availability
    for p in $WS_PORT $HTTP_PORT; do
        local holder
        holder="$(port_in_use "$p")"
        if [ -n "$holder" ]; then
            local hpid="${holder%%:*}"
            local hname="${holder#*:}"
            echo -e "  ${WARN} Port $p in use by PID $hpid ($hname)"
            echo -ne "  Kill it? [Y/n]: "
            read -r ans
            if [[ ! "$ans" =~ ^[Nn]$ ]]; then
                kill "$hpid" 2>/dev/null
                sleep 1
            else
                echo -e "  ${FAIL} Cannot continue with port $p in use"
                pause
                return
            fi
        fi
    done
    
    local lan_ip
    lan_ip="$(get_lan_ip)"
    
    echo -e "  Dashboard:  ${GREEN}http://localhost:$HTTP_PORT${NC}"
    [ "$lan_ip" != "unknown" ] && echo -e "  LAN:        ${GREEN}http://${lan_ip}:$HTTP_PORT${NC}"
    echo -e "  WebSocket:  ws://localhost:$WS_PORT"
    echo -e "  Verbosity:  $VERBOSITY"
    [ -n "$scenario" ] && echo -e "  Scenario:   $scenario"
    echo ""
    echo -e "  ${DIM}Press Ctrl+C to stop${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    
    # Build command
    local -a cmd=("$_PYTHON" "$SNIFFER_PY" --simulate --websocket --ws-port "$WS_PORT" -v "$VERBOSITY")
    [ -n "$scenario" ] && cmd+=(--scenario "$scenario")
    
    # Open browser after delay
    (sleep 3 && { xdg-open "http://localhost:$HTTP_PORT" 2>/dev/null || open "http://localhost:$HTTP_PORT" 2>/dev/null; }) &
    local browser_pid=$!
    add_child_pid $browser_pid
    
    # Run sniffer (blocking)
    LAST_MODE="sim${scenario:+:$scenario}"
    save_config
    add_history "sim${scenario:+:$scenario}"
    
    trap cleanup_trap INT TERM
    "${cmd[@]}"
    trap - INT TERM
    
    kill_all_children
    echo ""
}

quick_hardware() {
    clear
    show_header_compact
    echo -e "${WHITE}${BOLD}🔌 QUICK HARDWARE${NC}"
    echo ""
    
    # Check serial ports exist
    if [ ! -e "$PB_PORT" ]; then
        echo -e "  ${FAIL} PB port not found: $PB_PORT"
        echo -e "  ${DIM}Use option 5 (Serial Ports) to detect and assign ports${NC}"
        pause
        return
    fi
    if [ ! -e "$EVIC_PORT" ]; then
        echo -e "  ${FAIL} EVIC port not found: $EVIC_PORT"
        echo -e "  ${DIM}Use option 5 (Serial Ports) to detect and assign ports${NC}"
        pause
        return
    fi
    
    # Check ports are openable
    for label_port in "PB:$PB_PORT" "EVIC:$EVIC_PORT"; do
        local label="${label_port%%:*}"
        local port="${label_port#*:}"
        if ! $_PYTHON -c "import serial; s=serial.Serial('$port', 9600, timeout=0.5); s.close()" 2>/dev/null; then
            echo -e "  ${FAIL} Cannot open $label port: $port"
            local fout
            fout="$(fuser "$port" 2>/dev/null)"
            if [ -n "$fout" ]; then
                local lock_name
                lock_name="$(ps -p "$(echo "$fout" | tr -d '[:space:]')" -o comm= 2>/dev/null)"
                echo -e "  ${DIM}Locked by: $lock_name (PID $fout)${NC}"
            fi
            pause
            return
        fi
    done
    
    # Check network ports
    for p in $WS_PORT $HTTP_PORT; do
        local holder
        holder="$(port_in_use "$p")"
        if [ -n "$holder" ]; then
            local hpid="${holder%%:*}"
            local hname="${holder#*:}"
            echo -e "  ${WARN} Port $p in use by PID $hpid ($hname)"
            echo -ne "  Kill it? [Y/n]: "
            read -r ans
            if [[ ! "$ans" =~ ^[Nn]$ ]]; then
                kill "$hpid" 2>/dev/null
                sleep 1
            else
                echo -e "  ${FAIL} Cannot continue"
                pause
                return
            fi
        fi
    done
    
    local lan_ip
    lan_ip="$(get_lan_ip)"
    
    echo -e "  PB port:    ${CYAN}$PB_PORT${NC}"
    echo -e "  EVIC port:  ${MAGENTA}$EVIC_PORT${NC}"
    echo -e "  Dashboard:  ${GREEN}http://localhost:$HTTP_PORT${NC}"
    [ "$lan_ip" != "unknown" ] && echo -e "  LAN:        ${GREEN}http://${lan_ip}:$HTTP_PORT${NC}"
    echo ""
    echo -e "  ${DIM}Press Ctrl+C to stop${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    
    local -a cmd=("$_PYTHON" "$SNIFFER_PY" --pb-port "$PB_PORT" --evic-port "$EVIC_PORT" --websocket --ws-port "$WS_PORT" -v "$VERBOSITY")
    
    # Open browser after delay
    (sleep 3 && { xdg-open "http://localhost:$HTTP_PORT" 2>/dev/null || open "http://localhost:$HTTP_PORT" 2>/dev/null; }) &
    add_child_pid $!
    
    LAST_MODE="hardware"
    save_config
    add_history "hardware"
    
    trap cleanup_trap INT TERM
    "${cmd[@]}"
    trap - INT TERM
    
    kill_all_children
    echo ""
}

scenario_menu() {
    clear
    show_header_compact
    echo -e "${WHITE}${BOLD}⚡ QUICK SIM — Select Scenario${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${GREEN}1)${NC}  ${WHITE}normal${NC}           Complete charge cycle (43s)"
    echo -e "  ${GREEN}2)${NC}  ${WHITE}power_failure${NC}    AC mains loss (16s)"
    echo -e "  ${GREEN}3)${NC}  ${WHITE}ground_fault${NC}     RCD trip (20s)"
    echo -e "  ${GREEN}4)${NC}  ${WHITE}overcurrent${NC}      Current limit exceeded (15s)"
    echo -e "  ${GREEN}5)${NC}  ${WHITE}overvoltage${NC}      Grid voltage high (14s)"
    echo -e "  ${GREEN}6)${NC}  ${WHITE}undervoltage${NC}     Grid voltage low (14s)"
    echo -e "  ${GREEN}7)${NC}  ${WHITE}contactor_weld${NC}   Welded contactor (18s)"
    echo -e "  ${GREEN}8)${NC}  ${WHITE}temperature${NC}      Thermal rise (31s)"
    echo -e "  ${GREEN}9)${NC}  ${WHITE}mc2_comm${NC}         MC2 comm failure (20s)"
    echo -e "  ${GREEN}10)${NC} ${WHITE}phase_imbalance${NC}  3-phase imbalance (16s)"
    echo ""
    echo -e "  ${GREEN}r)${NC}  Random/default simulation (no scenario)"
    echo -e "  ${RED}0)${NC}  Back"
    echo ""
    echo -ne "  Select: "
    read -r choice
    
    local scenarios=(normal power_failure ground_fault overcurrent overvoltage undervoltage contactor_weld temperature mc2_comm phase_imbalance)
    
    case "$choice" in
        [1-9])  quick_sim "${scenarios[$((choice - 1))]}" ;;
        10)     quick_sim "phase_imbalance" ;;
        r|R)    quick_sim "" ;;
        0)      return ;;
        *)      echo -e "  ${FAIL} Invalid selection"; pause ;;
    esac
}

# ═══════════════════════════════════════════════════════════════════
# DELEGATED LAUNCHERS
# ═══════════════════════════════════════════════════════════════════

launch_terminal() {
    if [ ! -f "$LAUNCHER_SH" ]; then
        echo -e "  ${FAIL} launcher.sh not found"
        pause
        return
    fi
    add_history "terminal"
    LAST_MODE="terminal"
    save_config
    bash "$LAUNCHER_SH"
}

launch_web() {
    clear
    show_header_compact
    echo -e "${WHITE}${BOLD}🌐 WEB LAUNCHER${NC}"
    echo ""
    
    local holder
    holder="$(port_in_use "$WEB_PORT")"
    if [ -n "$holder" ]; then
        local hpid="${holder%%:*}"
        local hname="${holder#*:}"
        echo -e "  ${WARN} Port $WEB_PORT in use by PID $hpid ($hname)"
        echo -ne "  Kill it? [Y/n]: "
        read -r ans
        if [[ ! "$ans" =~ ^[Nn]$ ]]; then
            kill "$hpid" 2>/dev/null
            sleep 1
        else
            echo -e "  ${FAIL} Cannot continue"
            pause
            return
        fi
    fi
    
    local lan_ip
    lan_ip="$(get_lan_ip)"
    
    echo -e "  URL:   ${GREEN}http://localhost:$WEB_PORT${NC}"
    [ "$lan_ip" != "unknown" ] && echo -e "  LAN:   ${GREEN}http://${lan_ip}:$WEB_PORT${NC}"
    echo ""
    echo -e "  ${DIM}Press Ctrl+C to stop${NC}"
    echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    
    add_history "web"
    LAST_MODE="web"
    save_config
    
    trap cleanup_trap INT TERM
    $_PYTHON "$LAUNCHER_PY"
    trap - INT TERM
}

open_docs() {
    if [ -f "$README_HTML" ]; then
        xdg-open "$README_HTML" 2>/dev/null || open "$README_HTML" 2>/dev/null || \
            echo -e "  ${FAIL} Could not open browser. File: $README_HTML"
    else
        echo -e "  ${FAIL} README.html not found"
    fi
    sleep 1
}

# ═══════════════════════════════════════════════════════════════════
# UI
# ═══════════════════════════════════════════════════════════════════

show_header() {
    echo -e "${CYAN}"
    echo "╔═══════════════════════════════════════════════════════════════════╗"
    echo "║              ⚡ PowerBox Diagnostic Suite $VERSION ⚡               ║"
    echo "║                 EVIC ↔ Power Board Communication                  ║"
    echo "╚═══════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

show_header_compact() {
    echo -e "${CYAN}══ ⚡ PowerBox $VERSION ════════════════════════════════════════${NC}"
    echo ""
}

show_preflight() {
    # Python
    find_python  # sets _PYTHON and _PYTHON_VER directly
    if [ -n "$_PYTHON" ]; then
        echo -ne "  Python: ${GREEN}$_PYTHON_VER${NC} ${OK}  "
    else
        echo -ne "  Python: ${RED}not found${NC} ${FAIL}  "
        _PREFLIGHT_OK=false
    fi
    
    # Venv
    local venv_dir
    venv_dir="$(check_venv)"
    if [ -n "$venv_dir" ]; then
        echo -ne "venv: ${GREEN}active${NC} ${OK}  "
    fi
    
    # Packages
    local pkg_status
    pkg_status="$(check_packages)"
    local pkg_state="${pkg_status%%|*}"
    case "$pkg_state" in
        ok)      echo -ne "Pkgs: ${GREEN}OK${NC} ${OK}  " ;;
        partial) echo -ne "Pkgs: ${YELLOW}${pkg_status#*|}${NC} ${WARN}  " ;;
        missing) echo -ne "Pkgs: ${RED}missing${NC} ${FAIL}  " ;;
    esac
    
    # Dialout
    local dial
    dial="$(check_dialout)"
    [ "$dial" = "yes" ] && echo -ne "dialout: ${OK}  " || echo -ne "dialout: ${FAIL}  "
    
    echo ""
    
    # Second line: ports and serial
    echo -ne "  "
    
    # Network ports
    local ports_ok=true
    for p in $WS_PORT $HTTP_PORT; do
        local holder
        holder="$(port_in_use "$p")"
        if [ -n "$holder" ]; then
            ports_ok=false
        fi
    done
    $ports_ok && echo -ne "Ports: ${GREEN}free${NC} ${OK}  " || echo -ne "Ports: ${YELLOW}in use${NC} ${WARN}  "
    
    # Serial
    local serial_info
    serial_info="$(serial_port_count)"
    local s_total="${serial_info%%|*}"
    local s_free="${serial_info#*|}"
    if [ "$s_total" -gt 0 ]; then
        echo -ne "Serial: ${GREEN}$s_total port(s) ($s_free free)${NC}  "
    else
        echo -ne "Serial: ${DIM}0 ports${NC}  "
    fi
    
    # Disk
    local disk_mb
    disk_mb="$(check_disk_space)"
    if [ "${disk_mb:-0}" -lt 500 ]; then
        echo -ne "Disk: ${RED}${disk_mb}MB free${NC} ${FAIL}"
    elif [ "${disk_mb:-0}" -lt 2000 ]; then
        echo -ne "Disk: ${YELLOW}${disk_mb}MB${NC}"
    fi
    
    echo ""
    
    # LAN IP
    local lan_ip
    lan_ip="$(get_lan_ip)"
    [ "$lan_ip" != "unknown" ] && echo -e "  ${DIM}LAN: $lan_ip${NC}"
    
    # Last session
    local last
    last="$(last_session_summary)"
    if [ "$last" != "none" ]; then
        local l_fname l_size l_msgs l_age
        IFS='|' read -r l_fname l_size l_msgs l_age <<< "$last"
        echo -e "  ${DIM}Last session: $l_fname ($l_size, $l_msgs, $l_age)${NC}"
    fi
    
    # Stale process warning
    local stale
    stale="$(check_stale_process)"
    if [ -n "$stale" ]; then
        local spid="${stale%%:*}"
        local sname="${stale#*:}"
        echo -e "  ${WARN} ${YELLOW}Previous instance still running: PID $spid ($sname)${NC}"
    fi
    
    # Command history
    if [ ${#_RECENT[@]} -gt 0 ]; then
        echo -ne "  ${DIM}Recent:"
        for h in "${_RECENT[@]}"; do
            echo -ne " $h →"
        done
        echo -e " ...${NC}"
    fi
}

show_menu() {
    echo ""
    echo -e "  ${WHITE}${BOLD}MAIN MENU${NC}"
    echo -e "  ${DIM}───────────────────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${GREEN}1)${NC} 🖥  Terminal Launcher         ${DIM}(launcher.sh)${NC}"
    echo -e "  ${GREEN}2)${NC} 🌐  Web Launcher              ${DIM}(launcher_server.py)${NC}"
    echo -e "  ${GREEN}3)${NC} ⚡  Quick Sim + Dashboard     ${DIM}(one-shot, Ctrl-C to stop)${NC}"
    echo -e "  ${GREEN}4)${NC} 🔌  Quick Hardware + Dashboard ${DIM}(auto-detect serial)${NC}"
    echo -e "  ${GREEN}5)${NC} 🔍  List Serial Ports"
    echo -e "  ${GREEN}6)${NC} 📊  Log Tools                 ${DIM}(analyze / compare)${NC}"
    echo -e "  ${GREEN}7)${NC} 🔧  Install / Repair"
    echo -e "  ${GREEN}8)${NC} 📖  Open Docs"
    echo -e "  ${GREEN}9)${NC} 🧹  Cleanup"
    echo ""
    echo -e "  ${YELLOW}s)${NC} ⚙   Settings"
    echo -e "  ${RED}0)${NC} Exit"
    echo ""
}

settings_menu() {
    while true; do
        clear
        show_header_compact
        echo -e "${WHITE}${BOLD}⚙  SETTINGS${NC}"
        echo -e "${DIM}───────────────────────────────────────────────────────${NC}"
        echo ""
        echo -e "  PB port:     ${CYAN}$PB_PORT${NC}"
        echo -e "  EVIC port:   ${MAGENTA}$EVIC_PORT${NC}"
        echo -e "  WS port:     $WS_PORT"
        echo -e "  HTTP port:   $HTTP_PORT"
        echo -e "  Web port:    $WEB_PORT"
        echo -e "  Verbosity:   ${YELLOW}$VERBOSITY${NC} ${DIM}(0=quiet, 1=normal, 2=verbose, 3=debug)${NC}"
        echo ""
        echo -e "  ${GREEN}1)${NC} Set PB serial port"
        echo -e "  ${GREEN}2)${NC} Set EVIC serial port"
        echo -e "  ${GREEN}3)${NC} Set WebSocket port"
        echo -e "  ${GREEN}4)${NC} Set HTTP port"
        echo -e "  ${GREEN}5)${NC} Set Web Launcher port"
        echo -e "  ${GREEN}6)${NC} Set verbosity"
        echo ""
        echo -e "  ${RED}0)${NC} Back"
        echo ""
        echo -ne "  Select: "
        read -r choice
        
        case "$choice" in
            1) echo -ne "  PB Port [$PB_PORT]: "; read -r tmp; [ -n "$tmp" ] && PB_PORT="$tmp" && save_config ;;
            2) echo -ne "  EVIC Port [$EVIC_PORT]: "; read -r tmp; [ -n "$tmp" ] && EVIC_PORT="$tmp" && save_config ;;
            3) echo -ne "  WS Port [$WS_PORT]: "; read -r tmp; [ -n "$tmp" ] && WS_PORT="$tmp" && save_config ;;
            4) echo -ne "  HTTP Port [$HTTP_PORT]: "; read -r tmp; [ -n "$tmp" ] && HTTP_PORT="$tmp" && save_config ;;
            5) echo -ne "  Web Port [$WEB_PORT]: "; read -r tmp; [ -n "$tmp" ] && WEB_PORT="$tmp" && save_config ;;
            6) echo -ne "  Verbosity (0-3) [$VERBOSITY]: "; read -r tmp; [ -n "$tmp" ] && VERBOSITY="$tmp" && save_config ;;
            0) return ;;
        esac
    done
}

pause() {
    echo ""
    read -rp "  Press Enter to continue..."
}

# ═══════════════════════════════════════════════════════════════════
# FIRST-RUN WIZARD
# ═══════════════════════════════════════════════════════════════════

first_run_check() {
    # If config exists, not first run
    [ -f "$CONFIG_FILE" ] && return 0
    
    # Also skip if logs dir exists with files
    [ -d "$LOG_DIR" ] && [ "$(ls "$LOG_DIR"/*.csv 2>/dev/null | wc -l)" -gt 0 ] && return 0
    
    clear
    show_header
    echo -e "  ${WHITE}${BOLD}Welcome! Looks like this is your first run.${NC}"
    echo ""
    echo -ne "  Run setup wizard? [Y/n]: "
    read -r ans
    
    if [[ "$ans" =~ ^[Nn]$ ]]; then
        # Just create minimal config
        mkdir -p "$LOG_DIR"
        save_config
        return 0
    fi
    
    # Run install/repair
    install_repair
    
    # Serial port detection
    echo ""
    echo -e "  ${WHITE}Now let's find your serial ports...${NC}"
    echo ""
    list_serial_ports_detail
    
    mkdir -p "$LOG_DIR"
    save_config
    
    echo ""
    echo -e "  ${GREEN}Setup complete! Launching main menu...${NC}"
    sleep 2
}

# ═══════════════════════════════════════════════════════════════════
# MAIN LOOP
# ═══════════════════════════════════════════════════════════════════

main_menu() {
    while true; do
        clear
        show_header
        show_preflight
        show_menu
        
        echo -ne "  Select: "
        read -r choice
        
        case "$choice" in
            1) launch_terminal ;;
            2) launch_web ;;
            3) scenario_menu ;;
            4) quick_hardware ;;
            5)
                clear
                show_header_compact
                list_serial_ports_detail
                pause
                ;;
            6) log_tools_menu ;;
            7) install_repair ;;
            8) open_docs; add_history "docs" ;;
            9) cleanup_menu ;;
            s|S) settings_menu ;;
            0|q|Q)
                echo ""
                echo -e "  ${GREEN}Goodbye!${NC}"
                rm -f "$PID_FILE"
                exit 0
                ;;
        esac
    done
}

# ═══════════════════════════════════════════════════════════════════
# CLI ARGUMENT PARSING
# ═══════════════════════════════════════════════════════════════════

usage() {
    echo "PowerBox Super Launcher $VERSION"
    echo ""
    echo "Usage: $(basename "$0") [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --sim [SCENARIO]  Quick simulation + dashboard"
    echo "  --hw              Quick hardware + dashboard"
    echo "  --web             Launch web-based GUI"
    echo "  --terminal        Launch terminal TUI"
    echo "  --ports           List serial ports"
    echo "  --cleanup         Run cleanup"
    echo "  --stop            Stop all running instances"
    echo "  --status          Show status only"
    echo "  --install         Run install/repair"
    echo "  --help            Show this help"
    echo ""
    echo "Examples:"
    echo "  $(basename "$0") --sim                   Random simulation"
    echo "  $(basename "$0") --sim normal            Normal charge scenario"
    echo "  $(basename "$0") --sim power_failure     Power failure scenario"
    echo "  $(basename "$0") --hw                    Hardware sniffing"
    echo ""
}

# ═══════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════

main() {
    # Verify sniffer exists
    if [ ! -f "$SNIFFER_PY" ]; then
        echo -e "${RED}Error: sniffer.py not found at $SNIFFER_PY${NC}"
        echo "Please run this script from the powerbox_sniffer directory"
        exit 1
    fi
    
    # Load saved config
    load_config
    
    # Find Python (needed for everything)
    find_python  # sets _PYTHON and _PYTHON_VER directly
    if [ -z "$_PYTHON" ]; then
        echo -e "${RED}Error: Python 3.8+ not found${NC}"
        echo "Install Python 3 and try again"
        exit 1
    fi
    
    # Activate venv if available
    activate_venv 2>/dev/null
    
    # Create logs dir
    mkdir -p "$LOG_DIR"
    
    # Write PID file
    write_pid
    
    # CLI mode
    if [ $# -gt 0 ]; then
        case "$1" in
            --sim)
                quick_sim "${2:-}"
                ;;
            --hw|--hardware)
                quick_hardware
                ;;
            --web)
                launch_web
                ;;
            --terminal)
                launch_terminal
                ;;
            --ports)
                list_serial_ports_detail
                ;;
            --cleanup)
                cleanup_menu
                ;;
            --stop)
                stop_running_instances
                ;;
            --status)
                show_header
                show_preflight
                echo ""
                ;;
            --install)
                install_repair
                ;;
            --help|-h)
                usage
                ;;
            *)
                echo "Unknown option: $1"
                usage
                exit 1
                ;;
        esac
        rm -f "$PID_FILE"
        exit 0
    fi
    
    # Interactive mode
    first_run_check
    main_menu
}

# Go
main "$@"
