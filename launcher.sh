#!/bin/bash
#
# PowerBox Diagnostic Sniffer - Interactive Launcher
# Version 3.9.0
#

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
WHITE='\033[1;37m'
DIM='\033[2m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SNIFFER_PY="$SCRIPT_DIR/core/sniffer.py"
LOG_ANALYZER="$SCRIPT_DIR/tools/log_analyzer.py"
LOG_COMPARE="$SCRIPT_DIR/tools/log_compare.py"
README_MD="$SCRIPT_DIR/README.md"
README_HTML="$SCRIPT_DIR/README.html"
DOCS_DIR="$SCRIPT_DIR/docs"
LOG_DIR="$SCRIPT_DIR/logs"

# Create logs directory if it doesn't exist
mkdir -p "$LOG_DIR"

# Check if sniffer.py exists, if not check in powerbox_sniffer subfolder
if [ ! -f "$SNIFFER_PY" ]; then
    if [ -f "$SCRIPT_DIR/powerbox_sniffer/core/sniffer.py" ]; then
        SCRIPT_DIR="$SCRIPT_DIR/powerbox_sniffer"
        SNIFFER_PY="$SCRIPT_DIR/core/sniffer.py"
        LOG_ANALYZER="$SCRIPT_DIR/tools/log_analyzer.py"
        LOG_COMPARE="$SCRIPT_DIR/tools/log_compare.py"
        README_MD="$SCRIPT_DIR/README.md"
        README_HTML="$SCRIPT_DIR/README.html"
        DOCS_DIR="$SCRIPT_DIR/docs"
        LOG_DIR="$SCRIPT_DIR/logs"
        mkdir -p "$LOG_DIR"
    fi
fi

# Default ports
WS_PORT=8765
HTTP_PORT=8766

# Default serial ports (can be changed in menu)
PB_PORT="/dev/ttyUSB0"
EVIC_PORT="/dev/ttyUSB1"

# Verbosity level
VERBOSITY=1

# Clear screen and show header
show_header() {
    clear
    echo -e "${CYAN}"
    echo "╔═══════════════════════════════════════════════════════════════════╗"
    echo "║              ⚡ PowerBox Diagnostic Sniffer v20.3 ⚡               ║"
    echo "║                 EVIC ↔ Power Board Communication                  ║"
    echo "╚═══════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

# Show main menu
show_main_menu() {
    echo -e "${WHITE}MAIN MENU${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${CYAN}Live Sniffing:${NC}"
    echo -e "  ${GREEN}1)${NC} Run Simulation"
    echo -e "  ${GREEN}2)${NC} Run Scenario"
    echo -e "  ${GREEN}3)${NC} Run with Hardware"
    echo -e "  ${GREEN}4)${NC} Launch Dashboard Only"
    echo ""
    echo -e "  ${CYAN}Log Analysis:${NC}"
    echo -e "  ${GREEN}5)${NC} Analyze Log File"
    echo -e "  ${GREEN}6)${NC} Compare Two Logs"
    echo ""
    echo -e "  ${YELLOW}7)${NC} Settings"
    echo -e "  ${YELLOW}8)${NC} View Documentation"
    echo -e "  ${YELLOW}9)${NC} View Log Files"
    echo -e "  ${YELLOW}d)${NC} Open HTML Docs"
    echo -e "  ${YELLOW}i)${NC} Install Dependencies"
    echo ""
    echo -e "  ${RED}0)${NC} Exit"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo -e "${DIM}Dashboard: I/O Controller, PiP Camera, 6 view tabs${NC}"
}

# Show scenario menu
show_scenario_menu() {
    echo -e "${WHITE}SELECT SCENARIO${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${CYAN}Charging Scenarios:${NC}"
    echo -e "  ${GREEN}1)${NC}  normal          - Complete charge cycle (43s)"
    echo ""
    echo -e "  ${CYAN}Fault Scenarios:${NC}"
    echo -e "  ${GREEN}2)${NC}  power_failure   - AC mains loss (16s)"
    echo -e "  ${GREEN}3)${NC}  ground_fault    - RCD trip (20s)"
    echo -e "  ${GREEN}4)${NC}  overcurrent     - Current limit exceeded (15s)"
    echo -e "  ${GREEN}5)${NC}  overvoltage     - Grid voltage high (14s)"
    echo -e "  ${GREEN}6)${NC}  undervoltage    - Grid voltage low (14s)"
    echo -e "  ${GREEN}7)${NC}  contactor_weld  - Welded contactor (18s)"
    echo ""
    echo -e "  ${CYAN}System Scenarios:${NC}"
    echo -e "  ${GREEN}8)${NC}  temperature     - Thermal rise (31s)"
    echo -e "  ${GREEN}9)${NC}  mc2_comm        - MC2 comm failure (20s)"
    echo -e "  ${GREEN}10)${NC} phase_imbalance - 3-phase imbalance (16s)"
    echo ""
    echo -e "  ${RED}0)${NC}  Back to Main Menu"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
}

# Show settings menu
show_settings_menu() {
    echo -e "${WHITE}SETTINGS${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${CYAN}Current Settings:${NC}"
    echo -e "  PB Port:     ${YELLOW}$PB_PORT${NC}"
    echo -e "  EVIC Port:   ${YELLOW}$EVIC_PORT${NC}"
    echo -e "  WS Port:     ${YELLOW}$WS_PORT${NC}"
    echo -e "  HTTP Port:   ${YELLOW}$HTTP_PORT${NC}"
    echo -e "  Verbosity:   ${YELLOW}$VERBOSITY${NC} (0=quiet, 1=normal, 2=verbose, 3=debug)"
    echo ""
    echo -e "  ${GREEN}1)${NC} Set PB Serial Port"
    echo -e "  ${GREEN}2)${NC} Set EVIC Serial Port"
    echo -e "  ${GREEN}3)${NC} Set WebSocket Port"
    echo -e "  ${GREEN}4)${NC} Set Verbosity Level"
    echo -e "  ${GREEN}5)${NC} Detect Serial Ports"
    echo ""
    echo -e "  ${RED}0)${NC} Back to Main Menu"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
}

# Show docs menu
show_docs_menu() {
    echo -e "${WHITE}DOCUMENTATION${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${CYAN}General:${NC}"
    echo -e "  ${GREEN}1)${NC} View README (terminal)"
    echo -e "  ${GREEN}2)${NC} Open README.html (browser)"
    echo -e "  ${GREEN}3)${NC} Open README.md (editor)"
    echo ""
    echo -e "  ${CYAN}Reference Docs:${NC}"
    echo -e "  ${GREEN}4)${NC} List Message Types"
    echo -e "  ${GREEN}5)${NC} List Scenarios"
    echo -e "  ${GREEN}6)${NC} Show Keyboard Shortcuts"
    echo ""
    echo -e "  ${CYAN}HTML Documentation:${NC}"
    echo -e "  ${GREEN}a)${NC} I/O Controller Guide"
    echo -e "  ${GREEN}b)${NC} Status LEDs Reference"
    echo -e "  ${GREEN}c)${NC} Raw I/O Pins Reference"
    echo -e "  ${GREEN}d)${NC} Protocol Verification"
    echo -e "  ${GREEN}e)${NC} Island Fault Info"
    echo -e "  ${GREEN}f)${NC} Power Active Signal"
    echo ""
    echo -e "  ${RED}0)${NC} Back to Main Menu"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
}

# Show logs menu
show_logs_menu() {
    echo -e "${WHITE}LOG FILES${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    
    # Find log files
    LOG_FILES=($(ls -t "$LOG_DIR"/*.log 2>/dev/null | head -10))
    CSV_FILES=($(ls -t "$LOG_DIR"/*.csv 2>/dev/null | head -10))
    HTML_FILES=($(ls -t "$LOG_DIR"/powerbox_*.html 2>/dev/null | head -10))
    
    if [ ${#LOG_FILES[@]} -eq 0 ] && [ ${#CSV_FILES[@]} -eq 0 ]; then
        echo -e "  ${DIM}No log files found${NC}"
    else
        echo -e "  ${CYAN}Recent Log Files:${NC}"
        i=1
        for f in "${LOG_FILES[@]:0:5}"; do
            fname=$(basename "$f")
            fsize=$(du -h "$f" 2>/dev/null | cut -f1)
            echo -e "  ${GREEN}$i)${NC} $fname ${DIM}($fsize)${NC}"
            ((i++))
        done
        
        if [ ${#HTML_FILES[@]} -gt 0 ]; then
            echo ""
            echo -e "  ${CYAN}HTML Reports:${NC}"
            for f in "${HTML_FILES[@]:0:3}"; do
                fname=$(basename "$f")
                echo -e "  ${GREEN}$i)${NC} $fname"
                ((i++))
            done
        fi
    fi
    
    echo ""
    echo -e "  ${YELLOW}a)${NC} Open log directory"
    echo -e "  ${YELLOW}c)${NC} Clean old logs"
    echo ""
    echo -e "  ${RED}0)${NC} Back to Main Menu"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
}

# Run options menu (before launching)
show_run_options() {
    local mode="$1"
    local scenario="$2"
    
    echo -e "${WHITE}RUN OPTIONS${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "  ${CYAN}Mode:${NC} $mode"
    [ -n "$scenario" ] && echo -e "  ${CYAN}Scenario:${NC} $scenario"
    echo ""
    echo -e "  ${GREEN}1)${NC} Run (console only)"
    echo -e "  ${GREEN}2)${NC} Run with Dashboard"
    echo -e "  ${GREEN}3)${NC} Run with Dashboard + Open Browser"
    echo ""
    echo -e "  ${YELLOW}v)${NC} Change verbosity (current: $VERBOSITY)"
    echo ""
    echo -e "  ${RED}0)${NC} Back"
    echo ""
    echo -e "${DIM}─────────────────────────────────────────${NC}"
}

# Install dependencies
do_install() {
    show_header
    echo -e "${WHITE}Installing Dependencies...${NC}"
    echo ""
    
    echo -e "${CYAN}[1/3]${NC} Installing Python packages..."
    pip install pyserial websockets --break-system-packages 2>/dev/null || \
    pip install pyserial websockets --user 2>/dev/null || \
    pip3 install pyserial websockets 2>/dev/null
    
    echo ""
    echo -e "${CYAN}[2/3]${NC} Adding user to dialout group..."
    sudo usermod -a -G dialout "$USER" 2>/dev/null && \
        echo -e "${GREEN}Added $USER to dialout group${NC}" || \
        echo -e "${YELLOW}Could not add to dialout (may need sudo)${NC}"
    
    echo ""
    echo -e "${CYAN}[3/3]${NC} Checking installation..."
    python3 -c "import serial; import websockets; print('OK')" 2>/dev/null && \
        echo -e "${GREEN}✓ All dependencies installed${NC}" || \
        echo -e "${RED}✗ Some dependencies missing${NC}"
    
    echo ""
    echo -e "${YELLOW}Note: Log out and back in for serial port access${NC}"
    echo ""
    read -p "Press Enter to continue..."
}

# Run sniffer with options
run_sniffer() {
    local mode="$1"
    local scenario="$2"
    local with_ws="$3"
    local open_browser="$4"
    
    local -a cmd=(python3 "$SNIFFER_PY" -v "$VERBOSITY")
    
    case "$mode" in
        "simulate")
            cmd+=(--simulate)
            ;;
        "scenario")
            cmd+=(--simulate --scenario "$scenario")
            ;;
        "hardware")
            cmd+=(--pb-port "$PB_PORT" --evic-port "$EVIC_PORT")
            ;;
    esac
    
    if [ "$with_ws" = "yes" ]; then
        cmd+=(--websocket --ws-port "$WS_PORT")
    fi
    
    show_header
    echo -e "${WHITE}Starting Sniffer...${NC}"
    echo -e "${DIM}${cmd[*]}${NC}"
    echo ""
    
    if [ "$open_browser" = "yes" ]; then
        # Open browser after short delay
        (sleep 2 && xdg-open "http://localhost:$HTTP_PORT" 2>/dev/null || \
                    open "http://localhost:$HTTP_PORT" 2>/dev/null || \
                    echo "Open http://localhost:$HTTP_PORT in browser") &
    fi
    
    "${cmd[@]}"
    
    echo ""
    read -p "Press Enter to continue..."
}

# Detect serial ports
detect_serial_ports() {
    echo -e "${CYAN}Detecting serial ports...${NC}"
    echo ""
    
    if [ -d /dev/serial/by-id ]; then
        echo -e "${WHITE}Available ports:${NC}"
        ls -la /dev/serial/by-id/ 2>/dev/null
    else
        echo -e "${WHITE}USB serial devices:${NC}"
        ls -la /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "No USB serial devices found"
    fi
    
    echo ""
    read -p "Press Enter to continue..."
}

# Open documentation
open_docs() {
    local choice="$1"
    
    case "$choice" in
        1)
            # View in terminal
            if command -v less &> /dev/null; then
                less "$README_MD"
            else
                cat "$README_MD" | more
            fi
            ;;
        2)
            # Open HTML in browser
            xdg-open "$README_HTML" 2>/dev/null || \
            open "$README_HTML" 2>/dev/null || \
            echo "Could not open browser. File: $README_HTML"
            sleep 1
            ;;
        3)
            # Open in editor
            ${EDITOR:-nano} "$README_MD"
            ;;
        4)
            # List message types
            show_header
            echo -e "${WHITE}MESSAGE TYPES (21 Total)${NC}"
            echo -e "${DIM}─────────────────────────────────────────${NC}"
            echo ""
            echo "ID  Type              Direction   Description"
            echo "──  ────              ─────────   ───────────"
            echo " 0  VERSION           PB→EVIC     Firmware version"
            echo " 1  STATUS            PB→EVIC     FSM state, faults"
            echo " 2  METER_INFO        PB→EVIC     Meter configuration"
            echo " 3  METER_COEFS       PB→EVIC     Calibration coefficients"
            echo " 4  METER_LIVE_DATA   PB→EVIC     Electrical measurements"
            echo " 5  TEMPERATURE       PB→EVIC     Temperature sensors"
            echo " 6  DEBUG             PB→EVIC     Debug messages"
            echo " 7  COMMAND           EVIC→PB     Control commands"
            echo " 8  RT_CONFIG         EVIC→PB     Runtime configuration"
            echo " 9  NVM_INFO          Both        Non-volatile memory"
            echo "10  PEN_INFO          PB→EVIC     Protective Earth Neutral"
            echo "11  TIC_DATA          PB→EVIC     French Linky meter"
            echo "12  BROADCAST_CMD     EVIC→PB     Broadcast commands"
            echo "13  BROADCAST_RESP    PB→EVIC     Broadcast responses"
            echo "14  PLC_STATE         PB→EVIC     PLC network state"
            echo "15  PLC_DEBUG         PB→EVIC     PLC debug data"
            echo "16  SLAC_STATE        PB→EVIC     SLAC protocol state"
            echo "17  SLAC_DEBUG        PB→EVIC     SLAC debug data"
            echo "18  MB_WATCHDOG       EVIC→PB     Modbus watchdog"
            echo "19  SERVICE_CMD       EVIC→PB     Service commands"
            echo "20  CALIB_CMD         EVIC→PB     Calibration commands"
            echo "21  CALIB_NEW_COEFS   EVIC→PB     New calibration coefs"
            echo ""
            read -p "Press Enter to continue..."
            ;;
        5)
            # List scenarios
            show_header
            python3 "$SNIFFER_PY" --list-scenarios
            echo ""
            read -p "Press Enter to continue..."
            ;;
        6)
            # Keyboard shortcuts
            show_header
            echo -e "${WHITE}KEYBOARD SHORTCUTS${NC}"
            echo -e "${DIM}─────────────────────────────────────────${NC}"
            echo ""
            echo "  Q  - Quit the sniffer"
            echo "  S  - Show statistics summary"
            echo "  R  - Generate HTML report"
            echo "  V  - Toggle verbosity level"
            echo "  C  - Clear screen"
            echo "  H  - Show help"
            echo ""
            read -p "Press Enter to continue..."
            ;;
        a)
            # I/O Controller Guide
            open_html_doc "IO_CONTROLLER.html" "I/O Controller Guide"
            ;;
        b)
            # Status LEDs Reference
            open_html_doc "STATUS_LEDS.html" "Status LEDs Reference"
            ;;
        c)
            # Raw I/O Pins Reference
            open_html_doc "RAW_IO.html" "Raw I/O Pins Reference"
            ;;
        d)
            # Protocol Verification
            open_html_doc "PROTOCOL_VERIFICATION.html" "Protocol Verification"
            ;;
        e)
            # Island Fault Info
            open_html_doc "ISLAND_FAULT.html" "Island Fault Info"
            ;;
        f)
            # Power Active Signal
            open_html_doc "PWR_ACTIVE.html" "Power Active Signal"
            ;;
    esac
}

# Open HTML documentation file
open_html_doc() {
    local filename="$1"
    local title="$2"
    local filepath="$DOCS_DIR/$filename"
    
    if [ -f "$filepath" ]; then
        echo -e "${CYAN}Opening $title...${NC}"
        xdg-open "$filepath" 2>/dev/null || \
        open "$filepath" 2>/dev/null || \
        echo "Could not open browser. File: $filepath"
        sleep 1
    else
        echo -e "${RED}File not found: $filepath${NC}"
        read -p "Press Enter to continue..."
    fi
}

# View/manage log files
manage_logs() {
    local choice="$1"
    
    LOG_FILES=($(ls -t "$LOG_DIR"/*.log 2>/dev/null | head -10))
    HTML_FILES=($(ls -t "$LOG_DIR"/powerbox_*.html 2>/dev/null | head -10))
    ALL_FILES=("${LOG_FILES[@]}" "${HTML_FILES[@]}")
    
    if [[ "$choice" =~ ^[0-9]+$ ]] && [ "$choice" -ge 1 ] && [ "$choice" -le ${#ALL_FILES[@]} ]; then
        local file="${ALL_FILES[$((choice-1))]}"
        if [[ "$file" == *.html ]]; then
            xdg-open "$file" 2>/dev/null || open "$file" 2>/dev/null
        else
            less "$file"
        fi
    elif [ "$choice" = "a" ]; then
        xdg-open "$LOG_DIR" 2>/dev/null || open "$LOG_DIR" 2>/dev/null || \
            echo "Directory: $LOG_DIR"
        sleep 1
    elif [ "$choice" = "c" ]; then
        echo -e "${YELLOW}This will delete log files older than 7 days.${NC}"
        read -p "Continue? (y/n): " confirm
        if [ "$confirm" = "y" ]; then
            find "$LOG_DIR" -name "powerbox_*.log" -mtime +7 -delete 2>/dev/null
            find "$LOG_DIR" -name "powerbox_*.csv" -mtime +7 -delete 2>/dev/null
            echo -e "${GREEN}Old logs cleaned${NC}"
        fi
        sleep 1
    fi
}

# Analyze a single log file
analyze_log() {
    show_header
    echo -e "${WHITE}ANALYZE LOG FILE${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "${DIM}Usage: python log_analyzer.py <file.csv> [--html report.html]${NC}"
    echo -e "${DIM}       python log_analyzer.py <file.csv> --find faults|state-changes|crc-errors|anomalies|sessions${NC}"
    echo ""
    
    # List available CSV files
    CSV_FILES=($(ls -t "$LOG_DIR"/*.csv 2>/dev/null | head -10))
    
    if [ ${#CSV_FILES[@]} -eq 0 ]; then
        echo -e "${RED}No CSV files found in $LOG_DIR${NC}"
        echo ""
        read -p "Press Enter to continue..."
        return
    fi
    
    echo -e "${CYAN}Available CSV files:${NC}"
    i=1
    for f in "${CSV_FILES[@]}"; do
        fname=$(basename "$f")
        fsize=$(du -h "$f" 2>/dev/null | cut -f1)
        echo -e "  ${GREEN}$i)${NC} $fname ${DIM}($fsize)${NC}"
        ((i++))
    done
    echo ""
    echo -e "  ${YELLOW}p)${NC} Enter custom path"
    echo -e "  ${RED}0)${NC} Back"
    echo ""
    
    read -p "Select file: " file_choice
    
    local csv_file=""
    if [ "$file_choice" = "0" ]; then
        return
    elif [ "$file_choice" = "p" ]; then
        read -p "Enter CSV path: " csv_file
    elif [[ "$file_choice" =~ ^[0-9]+$ ]] && [ "$file_choice" -ge 1 ] && [ "$file_choice" -le ${#CSV_FILES[@]} ]; then
        csv_file="${CSV_FILES[$((file_choice-1))]}"
    else
        echo -e "${RED}Invalid selection${NC}"
        sleep 1
        return
    fi
    
    if [ ! -f "$csv_file" ]; then
        echo -e "${RED}File not found: $csv_file${NC}"
        sleep 1
        return
    fi
    
    # Generate HTML filename
    local html_file="${csv_file%.csv}_analysis.html"
    
    echo ""
    echo -e "${CYAN}Analyzing: $(basename "$csv_file")${NC}"
    echo -e "${DIM}HTML report: $(basename "$html_file")${NC}"
    echo ""
    
    # Run analyzer with HTML output
    python3 "$LOG_ANALYZER" "$csv_file" --html "$html_file"
    
    echo ""
    read -p "Open HTML report in browser? (y/n): " open_browser
    if [ "$open_browser" = "y" ]; then
        xdg-open "$html_file" 2>/dev/null || open "$html_file" 2>/dev/null
    fi
    
    echo ""
    read -p "Press Enter to continue..."
}

# Compare two log files
compare_logs() {
    show_header
    echo -e "${WHITE}COMPARE TWO LOG FILES${NC}"
    echo -e "${DIM}─────────────────────────────────────────${NC}"
    echo ""
    echo -e "${DIM}Usage: python log_compare.py <baseline.csv> <test.csv> [--html comparison.html]${NC}"
    echo -e "${DIM}       python log_compare.py <file1> <file2> -t voltage=2.0 -t current=0.5${NC}"
    echo ""
    
    # List available CSV files
    CSV_FILES=($(ls -t "$LOG_DIR"/*.csv 2>/dev/null | head -10))
    
    if [ ${#CSV_FILES[@]} -lt 2 ]; then
        echo -e "${RED}Need at least 2 CSV files for comparison${NC}"
        echo ""
        read -p "Press Enter to continue..."
        return
    fi
    
    echo -e "${CYAN}Available CSV files:${NC}"
    i=1
    for f in "${CSV_FILES[@]}"; do
        fname=$(basename "$f")
        fsize=$(du -h "$f" 2>/dev/null | cut -f1)
        echo -e "  ${GREEN}$i)${NC} $fname ${DIM}($fsize)${NC}"
        ((i++))
    done
    echo ""
    
    # Select first file (baseline)
    read -p "Select BASELINE file (1-${#CSV_FILES[@]}): " choice1
    if ! [[ "$choice1" =~ ^[0-9]+$ ]] || [ "$choice1" -lt 1 ] || [ "$choice1" -gt ${#CSV_FILES[@]} ]; then
        echo -e "${RED}Invalid selection${NC}"
        sleep 1
        return
    fi
    local file1="${CSV_FILES[$((choice1-1))]}"
    
    # Select second file (test)
    read -p "Select TEST file (1-${#CSV_FILES[@]}): " choice2
    if ! [[ "$choice2" =~ ^[0-9]+$ ]] || [ "$choice2" -lt 1 ] || [ "$choice2" -gt ${#CSV_FILES[@]} ]; then
        echo -e "${RED}Invalid selection${NC}"
        sleep 1
        return
    fi
    local file2="${CSV_FILES[$((choice2-1))]}"
    
    # Generate HTML filename
    local html_file="$LOG_DIR/comparison_$(date +%Y%m%d_%H%M%S).html"
    
    echo ""
    echo -e "${CYAN}Comparing:${NC}"
    echo -e "  [A] Baseline: $(basename "$file1")"
    echo -e "  [B] Test:     $(basename "$file2")"
    echo -e "${DIM}HTML report: $(basename "$html_file")${NC}"
    echo ""
    
    # Run comparison with HTML output
    python3 "$LOG_COMPARE" "$file1" "$file2" --html "$html_file"
    
    echo ""
    read -p "Open HTML report in browser? (y/n): " open_browser
    if [ "$open_browser" = "y" ]; then
        xdg-open "$html_file" 2>/dev/null || open "$html_file" 2>/dev/null
    fi
    
    echo ""
    read -p "Press Enter to continue..."
}

# Main menu loop
main_menu() {
    while true; do
        show_header
        show_main_menu
        read -p "Select option: " choice
        
        case $choice in
            1)
                # Simulation submenu
                show_header
                show_run_options "Simulation" ""
                read -p "Select option: " run_opt
                case $run_opt in
                    1) run_sniffer "simulate" "" "no" "no" ;;
                    2) run_sniffer "simulate" "" "yes" "no" ;;
                    3) run_sniffer "simulate" "" "yes" "yes" ;;
                    v) 
                        read -p "Verbosity (0-3): " VERBOSITY
                        ;;
                esac
                ;;
            2)
                # Scenario menu
                while true; do
                    show_header
                    show_scenario_menu
                    read -p "Select scenario: " scn_choice
                    
                    local scenario=""
                    case $scn_choice in
                        1) scenario="normal" ;;
                        2) scenario="power_failure" ;;
                        3) scenario="ground_fault" ;;
                        4) scenario="overcurrent" ;;
                        5) scenario="overvoltage" ;;
                        6) scenario="undervoltage" ;;
                        7) scenario="contactor_weld" ;;
                        8) scenario="temperature" ;;
                        9) scenario="mc2_comm" ;;
                        10) scenario="phase_imbalance" ;;
                        0) break ;;
                        *) continue ;;
                    esac
                    
                    if [ -n "$scenario" ]; then
                        show_header
                        show_run_options "Scenario" "$scenario"
                        read -p "Select option: " run_opt
                        case $run_opt in
                            1) run_sniffer "scenario" "$scenario" "no" "no" ;;
                            2) run_sniffer "scenario" "$scenario" "yes" "no" ;;
                            3) run_sniffer "scenario" "$scenario" "yes" "yes" ;;
                            v) read -p "Verbosity (0-3): " VERBOSITY ;;
                        esac
                    fi
                done
                ;;
            3)
                # Hardware mode
                show_header
                echo -e "${WHITE}Hardware Mode${NC}"
                echo -e "${DIM}Current ports: PB=$PB_PORT, EVIC=$EVIC_PORT${NC}"
                echo ""
                show_run_options "Hardware" ""
                read -p "Select option: " run_opt
                case $run_opt in
                    1) run_sniffer "hardware" "" "no" "no" ;;
                    2) run_sniffer "hardware" "" "yes" "no" ;;
                    3) run_sniffer "hardware" "" "yes" "yes" ;;
                    v) read -p "Verbosity (0-3): " VERBOSITY ;;
                esac
                ;;
            4)
                # Dashboard only (simulation in background)
                show_header
                echo -e "${WHITE}Launching Dashboard...${NC}"
                echo -e "${DIM}Starting simulation with WebSocket server${NC}"
                echo ""
                echo "Dashboard URL: http://localhost:$HTTP_PORT"
                echo ""
                (sleep 2 && xdg-open "http://localhost:$HTTP_PORT" 2>/dev/null || \
                            open "http://localhost:$HTTP_PORT" 2>/dev/null) &
                run_sniffer "simulate" "" "yes" "no"
                ;;
            5)
                # Analyze log file
                analyze_log
                ;;
            6)
                # Compare two logs
                compare_logs
                ;;
            7)
                # Settings menu
                while true; do
                    show_header
                    show_settings_menu
                    read -p "Select option: " set_choice
                    
                    case $set_choice in
                        1) read -p "PB Port [$PB_PORT]: " tmp; [ -n "$tmp" ] && PB_PORT="$tmp" ;;
                        2) read -p "EVIC Port [$EVIC_PORT]: " tmp; [ -n "$tmp" ] && EVIC_PORT="$tmp" ;;
                        3) read -p "WebSocket Port [$WS_PORT]: " tmp; [ -n "$tmp" ] && WS_PORT="$tmp" ;;
                        4) read -p "Verbosity (0-3) [$VERBOSITY]: " tmp; [ -n "$tmp" ] && VERBOSITY="$tmp" ;;
                        5) detect_serial_ports ;;
                        0) break ;;
                    esac
                done
                ;;
            8)
                # Docs menu
                while true; do
                    show_header
                    show_docs_menu
                    read -p "Select option: " doc_choice
                    
                    case $doc_choice in
                        [1-6]|[a-f]) open_docs "$doc_choice" ;;
                        0) break ;;
                    esac
                done
                ;;
            9)
                # Logs menu
                while true; do
                    show_header
                    show_logs_menu
                    read -p "Select option: " log_choice
                    
                    case $log_choice in
                        0) break ;;
                        *) manage_logs "$log_choice" ;;
                    esac
                done
                ;;
            d|D)
                # Quick HTML docs menu
                show_header
                echo -e "${WHITE}HTML DOCUMENTATION${NC}"
                echo -e "${DIM}─────────────────────────────────────────${NC}"
                echo ""
                echo -e "  ${GREEN}1)${NC} I/O Controller Guide"
                echo -e "  ${GREEN}2)${NC} Status LEDs Reference"
                echo -e "  ${GREEN}3)${NC} Raw I/O Pins Reference"
                echo -e "  ${GREEN}4)${NC} Protocol Verification"
                echo -e "  ${GREEN}5)${NC} Island Fault Info"
                echo -e "  ${GREEN}6)${NC} Power Active Signal"
                echo ""
                read -p "Select (1-6, 0=back): " html_choice
                case $html_choice in
                    1) open_html_doc "IO_CONTROLLER.html" "I/O Controller" ;;
                    2) open_html_doc "STATUS_LEDS.html" "Status LEDs" ;;
                    3) open_html_doc "RAW_IO.html" "Raw I/O" ;;
                    4) open_html_doc "PROTOCOL_VERIFICATION.html" "Protocol Verification" ;;
                    5) open_html_doc "ISLAND_FAULT.html" "Island Fault" ;;
                    6) open_html_doc "PWR_ACTIVE.html" "Power Active" ;;
                esac
                ;;
            i|I)
                do_install
                ;;
            0|q|Q)
                echo ""
                echo -e "${GREEN}Goodbye!${NC}"
                exit 0
                ;;
        esac
    done
}

# Check if running from correct directory
if [ ! -f "$SNIFFER_PY" ]; then
    echo -e "${RED}Error: sniffer.py not found${NC}"
    echo "Please run this script from the powerbox_sniffer directory"
    exit 1
fi

# Start main menu
main_menu
