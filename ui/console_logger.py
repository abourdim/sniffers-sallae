"""
PowerBox Diagnostic Sniffer - Console Output and Logging
Handles colored console output and file logging
"""

import os
import sys
from datetime import datetime
from typing import Optional, Dict, List, Any

from core.constants import (
    Colors, FAULT_CODES, get_fault_severity, LIMITS,
    MESSAGE_TYPE_NAMES, FSM_STATES
)
from core.message_decoder import (
    StatusMessage, CommandMessage, MeterLiveDataMessage,
    VersionMessage, MeterInfoMessage, TemperatureMessage,
    RTConfigMessage, PENInfoMessage, TICDataMessage,
    DebugMessage, CalibrationStatusMessage, GridcodesParametersMessage
)


class ConsoleOutput:
    """
    Handles colored console output with different verbosity levels
    """
    
    VERBOSITY_QUIET = 0      # Only faults and major events
    VERBOSITY_NORMAL = 1     # Status changes + faults
    VERBOSITY_VERBOSE = 2    # All messages
    VERBOSITY_DEBUG = 3      # All messages + hex dumps
    
    def __init__(self, verbosity: int = VERBOSITY_NORMAL, use_colors: bool = True):
        self.verbosity = verbosity
        self.use_colors = use_colors and self._supports_color()
        self.last_status: Optional[StatusMessage] = None
        self.message_count = 0
    
    def _supports_color(self) -> bool:
        """Check if terminal supports colors"""
        if os.environ.get('NO_COLOR'):
            return False
        if not hasattr(sys.stdout, 'isatty'):
            return False
        return sys.stdout.isatty()
    
    def _color(self, text: str, color: str) -> str:
        """Apply color to text if colors are enabled"""
        if self.use_colors:
            return f"{color}{text}{Colors.RESET}"
        return text
    
    def print_header(self):
        """Print startup header"""
        print()
        print(self._color("=" * 80, Colors.CYAN))
        print(self._color("  PowerBox Diagnostic Sniffer", Colors.CYAN + Colors.BOLD))
        print(self._color("  EVIC <-> Power Board Communication Monitor", Colors.CYAN))
        print(self._color("=" * 80, Colors.CYAN))
        print()
        print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  Verbosity: {['QUIET', 'NORMAL', 'VERBOSE', 'DEBUG'][self.verbosity]}")
        print()
        print(self._color("-" * 80, Colors.DIM))
        print()
    
    def print_message(self, decoded: Dict, changes: List[Dict] = None):
        """Print a decoded message to console"""
        
        timestamp = decoded.get("timestamp", datetime.now())
        msg_type = decoded.get("type", "UNKNOWN")
        direction = decoded.get("direction", "UNKNOWN")
        message = decoded.get("message")
        error = decoded.get("error")
        
        # CRC info
        crc_received = decoded.get("crc_received", 0)
        crc_valid = decoded.get("crc_valid", True)
        crc_calculated = decoded.get("crc_calculated", crc_received)
        
        self.message_count += 1
        
        # Direction indicator
        if direction == "PB_TO_EVIC":
            dir_str = self._color("PB→EVIC", Colors.BLUE)
        elif direction == "EVIC_TO_PB":
            dir_str = self._color("EVIC→PB", Colors.MAGENTA)
        else:
            dir_str = self._color("??????", Colors.DIM)
        
        # CRC indicator
        if crc_valid:
            crc_str = self._color(f"CRC:0x{crc_received:02X}✓", Colors.GREEN)
        else:
            crc_str = self._color(f"CRC:0x{crc_received:02X}✗(exp 0x{crc_calculated:02X})", Colors.RED + Colors.BOLD)
        
        # Timestamp
        ts_str = timestamp.strftime("%H:%M:%S.") + f"{timestamp.microsecond // 1000:03d}"
        
        # Handle errors
        if error:
            print(f"[{ts_str}] {dir_str} {self._color('ERROR', Colors.RED + Colors.BOLD)}: {error} {crc_str}")
            return
        
        # Handle different message types with CRC
        if msg_type == "STATUS":
            self._print_status(ts_str, dir_str, message, changes, crc_str)
        elif msg_type == "COMMAND":
            self._print_command(ts_str, dir_str, message, crc_str)
        elif msg_type == "METER_LIVE_DATA":
            self._print_meter(ts_str, dir_str, message, crc_str)
        elif msg_type == "TEMPERATURE":
            self._print_temperature(ts_str, dir_str, message, crc_str)
        elif msg_type == "VERSION":
            self._print_version(ts_str, dir_str, message, crc_str)
        elif msg_type == "METER_INFO":
            self._print_meter_info(ts_str, dir_str, message, crc_str)
        elif msg_type == "METER_COEFS":
            self._print_meter_coefs(ts_str, dir_str, message, crc_str)
        elif msg_type == "DEBUG":
            self._print_debug(ts_str, dir_str, message, crc_str)
        elif msg_type == "RT_CONFIG":
            self._print_rt_config(ts_str, dir_str, message, crc_str)
        elif msg_type == "NVM_INFO":
            self._print_nvm_info(ts_str, dir_str, message, crc_str)
        elif msg_type == "PEN_INFO":
            self._print_pen_info(ts_str, dir_str, message, crc_str)
        elif msg_type == "TIC_DATA":
            self._print_tic_data(ts_str, dir_str, message, crc_str)
        elif msg_type == "CALIBRATION_STATUS_PB":
            self._print_calib_status(ts_str, dir_str, message, crc_str)
        elif msg_type == "CALIBRATION_AVERAGE_DATA":
            self._print_calib_avg(ts_str, dir_str, message, crc_str)
        elif msg_type == "GRIDCODES_PARAMETERS":
            self._print_gridcodes(ts_str, dir_str, message, crc_str)
        elif msg_type == "MB_WATCHDOG":
            self._print_mb_watchdog(ts_str, dir_str, message, crc_str)
        elif msg_type == "SERVICE_COMMAND":
            self._print_service_cmd(ts_str, dir_str, message, crc_str)
        elif msg_type == "CRC_ERROR":
            print(f"[{ts_str}] {dir_str} {self._color('CRC ERROR', Colors.BG_RED + Colors.WHITE)} {crc_str}")
        else:
            if self.verbosity >= self.VERBOSITY_VERBOSE:
                print(f"[{ts_str}] {dir_str} {msg_type}")
        
        # Debug: show raw hex
        if self.verbosity >= self.VERBOSITY_DEBUG:
            raw_hex = decoded.get("raw_hex", "")
            if raw_hex:
                print(f"          {self._color('RAW:', Colors.DIM)} {raw_hex}")
    
    def _print_status(self, ts_str: str, dir_str: str, status: StatusMessage, changes: List[Dict], crc_str: str = ""):
        """Print STATUS message"""
        
        has_fault = status.fault_code != 0
        has_important_change = changes and any(c.get("important") for c in changes)
        
        # Determine if we should print this message
        if self.verbosity == self.VERBOSITY_QUIET and not has_fault and not has_important_change:
            return
        if self.verbosity == self.VERBOSITY_NORMAL and not changes and not has_fault:
            return
        
        # Build status line
        parts = []
        
        # FSM State
        state_color = Colors.GREEN if status.fsm_state_name in ["CHARGING_MAIN", "CHARGING_AUX", "NORM"] else \
                     Colors.RED if status.fsm_state_name in ["FAULT", "USER_RESETTABLE_FAULT", "NON_RECOVERABLE_FAULT"] else \
                     Colors.YELLOW if status.fsm_state_name in ["WELD_DETECT", "WAIT_NORM", "PAUSE"] else \
                     Colors.WHITE
        parts.append(f"FSM:{self._color(status.fsm_state_name, state_color)}")
        
        # Contactors
        cont_l1n = self._color("●", Colors.GREEN) if status.contactors_l1_n else self._color("○", Colors.DIM)
        cont_l2l3 = self._color("●", Colors.GREEN) if status.contactors_l2_l3 else self._color("○", Colors.DIM)
        parts.append(f"Cont:{cont_l1n}{cont_l2l3}")
        
        # Current limit
        parts.append(f"{status.soft_current_limit}A")
        
        # Supercap voltage with trend indicator
        supercap_color = Colors.GREEN if status.supercap_voltage >= LIMITS["supercap_warning"] else \
                        Colors.YELLOW if status.supercap_voltage >= LIMITS["supercap_min"] else \
                        Colors.RED
        supercap_str = f"{status.supercap_voltage:.1f}V"
        
        # Add trend if we have previous status
        if self.last_status:
            delta = status.supercap_voltage - self.last_status.supercap_voltage
            if delta < -0.3:
                supercap_str += self._color("↓", Colors.RED)
            elif delta > 0.3:
                supercap_str += self._color("↑", Colors.GREEN)
        
        parts.append(f"SC:{self._color(supercap_str, supercap_color)}")
        
        # Fault status
        if has_fault:
            severity = get_fault_severity(status.fault_code)
            severity_color = Colors.severity_color(severity)
            fault_str = f"⚠️ {status.fault_code_name}"
            parts.append(self._color(fault_str, severity_color))
        else:
            parts.append(self._color("✓", Colors.GREEN))
        
        # Print main line
        print(f"[{ts_str}] {dir_str} STATUS | {' | '.join(parts)} {crc_str}")
        
        # Print changes if any
        if changes and self.verbosity >= self.VERBOSITY_NORMAL:
            for change in changes:
                if change.get("important") or self.verbosity >= self.VERBOSITY_VERBOSE:
                    field = change.get("field", "")
                    old = change.get("old", "")
                    new = change.get("new", "")
                    
                    if "fault" in field.lower() and change.get("severity") in ["CRITICAL", "HIGH"]:
                        change_color = Colors.RED + Colors.BOLD
                    elif change.get("important"):
                        change_color = Colors.YELLOW
                    else:
                        change_color = Colors.DIM
                    
                    print(f"          {self._color(f'↳ {field}: {old} → {new}', change_color)}")
        
        # Print active fault bits
        if status.faults_active and self.verbosity >= self.VERBOSITY_VERBOSE:
            bits_str = ", ".join(status.faults_active)
            print(f"          {self._color(f'↳ Fault bits: {bits_str}', Colors.YELLOW)}")
        
        self.last_status = status
    
    def _print_command(self, ts_str: str, dir_str: str, cmd: CommandMessage, crc_str: str = ""):
        """Print COMMAND message"""
        
        if self.verbosity < self.VERBOSITY_NORMAL:
            return
        
        parts = []
        
        # Contactor command
        cont_color = Colors.GREEN if "ENABLE" in cmd.cont_en_name else Colors.YELLOW
        parts.append(f"ContEn:{self._color(cmd.cont_en_name, cont_color)}")
        
        # Socket command
        if cmd.socket != 0:
            parts.append(f"Socket:{cmd.socket_name}")
        
        # Current limit
        parts.append(f"MaxI:{cmd.max_current_A}A")
        
        # Special flags
        if cmd.start_bootloader:
            parts.append(self._color("BOOTLOADER!", Colors.RED + Colors.BOLD))
        if cmd.weld_forcetrip:
            parts.append(self._color("WELD_TRIP", Colors.YELLOW))
        
        print(f"[{ts_str}] {dir_str} CMD    | {' | '.join(parts)} {crc_str}")
    
    def _print_meter(self, ts_str: str, dir_str: str, meter, crc_str: str = ""):
        """Print METER_LIVE_DATA message"""
        
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        
        parts = []
        
        # Voltage
        v_color = Colors.GREEN
        if meter.voltage_l1 > LIMITS["voltage_max"] or meter.voltage_l1 < LIMITS["voltage_min"]:
            v_color = Colors.RED
        parts.append(f"V:{self._color(f'{meter.voltage_l1:.1f}V', v_color)}")
        
        # Current
        parts.append(f"I:{meter.current_l1:.1f}A")
        
        # Power
        power_kw = meter.active_power_total / 1000
        parts.append(f"P:{power_kw:.1f}kW")
        
        # Frequency
        f_color = Colors.GREEN
        if meter.frequency > LIMITS["frequency_max"] or meter.frequency < LIMITS["frequency_min"]:
            f_color = Colors.RED
        parts.append(f"F:{self._color(f'{meter.frequency:.2f}Hz', f_color)}")
        
        # Power factor
        parts.append(f"PF:{meter.power_factor_total:.2f}")
        
        print(f"[{ts_str}] {dir_str} METER  | {' | '.join(parts)} {crc_str}")
    
    def _print_temperature(self, ts_str: str, dir_str: str, temp, crc_str: str = ""):
        """Print TEMPERATURE message"""
        
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        
        t1_color = Colors.RED if temp.temp1_celsius > LIMITS["temp_warning"] else Colors.GREEN
        t2_color = Colors.RED if temp.temp2_celsius > LIMITS["temp_warning"] else Colors.GREEN
        
        t1_str = self._color(f"{temp.temp1_celsius:.1f}°C", t1_color)
        t2_str = self._color(f"{temp.temp2_celsius:.1f}°C", t2_color)
        
        print(f"[{ts_str}] {dir_str} TEMP   | T1:{t1_str} | T2:{t2_str} {crc_str}")
    
    def _print_version(self, ts_str: str, dir_str: str, version, crc_str: str = ""):
        """Print VERSION message"""
        
        print(f"[{ts_str}] {dir_str} VERSION {crc_str}")
        print(f"          Target: {version.target_name} Rev{version.board_revision}")
        print(f"          Serial: {version.serial_number}")
        print(f"          FW: g{version.git_version_hex} (Build #{version.build_number})")
        print(f"          Info: {version.build_info}")
    
    def print_stats_banner(self, stats: Dict):
        """Print live statistics banner"""
        
        duration = stats["session"]["duration_str"]
        total_msgs = stats["messages"]["total"]
        msg_rate = stats["messages"]["rate_per_sec"]
        faults = stats["faults"]["total_events"]
        current_state = stats["states"]["current"] or "UNKNOWN"
        crc_errors = stats["communication"]["crc_errors"]
        
        print()
        print(self._color("─" * 80, Colors.DIM))
        
        line1 = f"  Duration: {duration} | Messages: {total_msgs} ({msg_rate}/s) | CRC Errors: {crc_errors}"
        line2 = f"  State: {current_state} | Faults: {faults}"
        
        if stats["faults"]["active_fault"]:
            line2 += f" | " + self._color(f"ACTIVE: {stats['faults']['active_fault']}", Colors.RED + Colors.BOLD)
        
        print(line1)
        print(line2)
        print(self._color("─" * 80, Colors.DIM))
    
    def print_help(self):
        """Print keyboard shortcuts help"""
        print()
        print(self._color("Keyboard shortcuts:", Colors.CYAN))
        print("  [Q] Quit          [S] Show stats      [R] Generate report")
        print("  [V] Toggle verbose  [C] Clear screen    [H] Help")
        print()
    
    def _print_meter_info(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print METER_INFO message"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        ready = self._color("READY", Colors.GREEN) if msg.meter_ready else self._color("NOT_READY", Colors.YELLOW)
        phase = "3-Phase" if msg.meter_3phase else "1-Phase"
        print(f"[{ts_str}] {dir_str} M_INFO | Type:{msg.meter_type_name} | {ready} | {phase} {crc_str}")
    
    def _print_meter_coefs(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print METER_COEFS message"""
        if self.verbosity < self.VERBOSITY_DEBUG:
            return
        print(f"[{ts_str}] {dir_str} M_COEF | PLConst:{msg.pl_constant} | UGainA:{msg.u_gain_a} | IGainA:{msg.i_gain_a} {crc_str}")
    
    def _print_debug(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print DEBUG message"""
        text = msg.debug_string if msg.debug_string else f"[{len(msg.debug_data)} bytes]"
        print(f"[{ts_str}] {dir_str} {self._color('DEBUG', Colors.YELLOW)} | {text} {crc_str}")
    
    def _print_rt_config(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print RT_CONFIG message"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        v_min = msg.voltage_min / 1000 if msg.voltage_min else 0
        v_max = msg.voltage_max / 1000 if msg.voltage_max else 0
        f_min = msg.frequency_min / 100 if msg.frequency_min else 0
        f_max = msg.frequency_max / 100 if msg.frequency_max else 0
        print(f"[{ts_str}] {dir_str} RTCONF | V:{v_min:.0f}-{v_max:.0f}V | F:{f_min:.1f}-{f_max:.1f}Hz | I:{msg.current_limit}A {crc_str}")
    
    def _print_nvm_info(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print NVM_INFO message"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        valid = self._color("VALID", Colors.GREEN) if msg.nvm_valid else self._color("INVALID", Colors.RED)
        print(f"[{ts_str}] {dir_str} NVM    | {valid} | S/N:{msg.serial_number} {crc_str}")
    
    def _print_pen_info(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print PEN_INFO message"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        parts = [f"Type:{msg.pen_type_name}"]
        if msg.voltage_l_v > 0:
            parts.append(f"VL1N:{msg.voltage_l_v:.1f}V")
        if msg.voltage_ne_mv > 0:
            parts.append(f"VNE:{msg.voltage_ne_mv:.0f}mV")
        if msg.current_ne_ma > 0:
            parts.append(f"INE:{msg.current_ne_ma:.1f}mA")
        print(f"[{ts_str}] {dir_str} PEN    | {' | '.join(parts)} {crc_str}")
    
    def _print_tic_data(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print TIC_DATA message (French meter)"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        parts = [f"Mode:{msg.frame_mode_name}"]
        if msg.adco:
            parts.append(f"ADCO:{msg.adco}")
        if msg.papp:
            parts.append(f"PAPP:{msg.papp}VA")
        if msg.iinst:
            parts.append(f"I:{msg.iinst}A")
        print(f"[{ts_str}] {dir_str} TIC    | {' | '.join(parts)} {crc_str}")
    
    def _print_calib_status(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print CALIBRATION_STATUS_PB message"""
        status_color = Colors.GREEN if msg.status == 2 else Colors.YELLOW if msg.status == 1 else Colors.RED
        print(f"[{ts_str}] {dir_str} CALIB  | {self._color(msg.status_name, status_color)} | Progress:{msg.progress}% {crc_str}")
    
    def _print_calib_avg(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print CALIBRATION_AVERAGE_DATA message"""
        if self.verbosity < self.VERBOSITY_DEBUG:
            return
        print(f"[{ts_str}] {dir_str} CAL_AV | V:{msg.avg_voltage_l1:.1f}V | I:{msg.avg_current_l1:.3f}A | N:{msg.sample_count} {crc_str}")
    
    def _print_gridcodes(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print GRIDCODES_PARAMETERS message"""
        if self.verbosity < self.VERBOSITY_VERBOSE:
            return
        v_min = msg.v_min_disconnect / 1000 if msg.v_min_disconnect else 0
        v_max = msg.v_max_disconnect / 1000 if msg.v_max_disconnect else 0
        f_min = msg.f_min_disconnect / 100 if msg.f_min_disconnect else 0
        f_max = msg.f_max_disconnect / 100 if msg.f_max_disconnect else 0
        print(f"[{ts_str}] {dir_str} GRID   | VDisc:{v_min:.0f}-{v_max:.0f}V | FDisc:{f_min:.1f}-{f_max:.1f}Hz {crc_str}")
    
    def _print_mb_watchdog(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print MB_WATCHDOG message"""
        print(f"[{ts_str}] {dir_str} WDOG   | Cmd:{msg.command_name} | Timeout:{msg.timeout_seconds}s {crc_str}")
    
    def _print_service_cmd(self, ts_str: str, dir_str: str, msg, crc_str: str = ""):
        """Print SERVICE_COMMAND message"""
        cmd_color = Colors.RED if msg.command in [2, 3] else Colors.YELLOW
        print(f"[{ts_str}] {dir_str} SVCMD  | {self._color(msg.command_name, cmd_color)} | Param:{msg.parameter} {crc_str}")


class FileLogger:
    """
    Handles logging to files (.log and .csv)
    """
    
    def __init__(self, base_path: str = None):
        if base_path is None:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            # Default to logs/ directory
            script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            logs_dir = os.path.join(script_dir, "logs")
            os.makedirs(logs_dir, exist_ok=True)
            base_path = os.path.join(logs_dir, f"powerbox_diagnostic_{timestamp}")
        
        self.base_path = base_path
        self.log_path = f"{base_path}.log"
        self.csv_path = f"{base_path}.csv"
        
        self._init_log_file()
        self._init_csv_file()
        self.message_count = 0
    
    def _init_log_file(self):
        """Initialize the .log file with header"""
        with open(self.log_path, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write("POWERBOX DIAGNOSTIC LOG\n")
            f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
    
    def _init_csv_file(self):
        """Initialize the .csv file with header"""
        with open(self.csv_path, 'w') as f:
            headers = [
                # Timing & message info
                "timestamp_iso", "timestamp_ms", "direction", "type",
                "crc", "crc_valid",
                # STATUS fields
                "fsm_state", "fault_code", "fault_name", "fault_bits",
                "proximity", "imd_state", "socket_lock",
                "supercap_v", "contactors_l1n", "contactors_l2l3",
                "ready", "rcm_value",
                # METER_LIVE_DATA fields  
                "voltage_l1", "voltage_l2", "voltage_l3",
                "current_l1", "current_l2", "current_l3",
                "power_w", "power_factor", "frequency",
                "energy_fwd",
                # TEMPERATURE fields
                "temp1", "temp2",
                # COMMAND fields
                "cont_command", "socket_command", "max_current",
                # Raw data
                "raw_hex"
            ]
            f.write(",".join(headers) + "\n")
    
    def log_message(self, decoded: Dict, changes: List[Dict] = None):
        """Log a decoded message to both files"""
        self.message_count += 1
        
        timestamp = decoded.get("timestamp", datetime.now())
        msg_type = decoded.get("type", "UNKNOWN")
        direction = decoded.get("direction", "UNKNOWN")
        message = decoded.get("message")
        error = decoded.get("error")
        raw_hex = decoded.get("raw_hex", "")
        
        # CRC info
        crc_received = decoded.get("crc_received", 0)
        crc_calculated = decoded.get("crc_calculated", crc_received)
        crc_valid = decoded.get("crc_valid", True)
        
        self._log_to_text(timestamp, msg_type, direction, message, changes, error, raw_hex,
                          crc_received, crc_calculated, crc_valid)
        self._log_to_csv(timestamp, msg_type, direction, message, raw_hex, crc_received, crc_valid)
    
    def _log_to_text(self, timestamp, msg_type, direction, message, changes, error, raw_hex,
                      crc_received=0, crc_calculated=0, crc_valid=True):
        """Write detailed entry to .log file"""
        with open(self.log_path, 'a') as f:
            ts_str = timestamp.strftime("%Y-%m-%d %H:%M:%S.") + f"{timestamp.microsecond // 1000:03d}"
            
            f.write("-" * 80 + "\n")
            f.write(f"[{ts_str}] {direction} - {msg_type}\n")
            
            if raw_hex:
                # Show payload + CRC as continuous hex
                f.write(f"RAW: {raw_hex}{crc_received:02X}\n")
            
            # CRC validation result
            if crc_valid:
                f.write(f"CRC: rx=0x{crc_received:02X} calc=0x{crc_calculated:02X} ✓ VALID\n")
            else:
                f.write(f"CRC: rx=0x{crc_received:02X} calc=0x{crc_calculated:02X} ✗ MISMATCH!\n")
            
            if error:
                f.write(f"ERROR: {error}\n")
            
            if message:
                f.write("\nDECODED:\n")
                if msg_type == "STATUS":
                    self._log_status_detail(f, message)
                elif msg_type == "COMMAND":
                    self._log_command_detail(f, message)
                elif msg_type == "METER_LIVE_DATA":
                    self._log_meter_detail(f, message)
                elif msg_type == "TEMPERATURE":
                    self._log_temperature_detail(f, message)
                elif msg_type == "VERSION":
                    self._log_version_detail(f, message)
            
            if changes:
                f.write("\nCHANGES:\n")
                for change in changes:
                    important = " [IMPORTANT]" if change.get("important") else ""
                    f.write(f"  - {change.get('field')}: {change.get('old')} -> {change.get('new')}{important}\n")
            
            f.write("\n")
    
    def _log_status_detail(self, f, status: StatusMessage):
        """Write detailed STATUS message to log"""
        f.write(f"  Tick:              {status.tick} ({status.tick/1000:.3f}s)\n")
        f.write(f"  FSM State:         {status.fsm_state_name} ({status.fsm_state})\n")
        f.write(f"  Current Limits:    Hard={status.hard_current_limit}A, Soft={status.soft_current_limit}A\n")
        f.write(f"  Supercap Voltage:  {status.supercap_voltage:.1f}V\n")
        f.write(f"  Socket Lock:       {status.socket_lock_state_name}\n")
        f.write(f"  Proximity:         {status.proximity_name}\n")
        f.write(f"  IMD State:         {status.imd_state_name}\n")
        f.write(f"\n")
        
        if status.fault_code != 0:
            f.write(f"  *** FAULT CODE:    {status.fault_code} ({status.fault_code_name}) [{status.fault_severity}] ***\n")
        else:
            f.write(f"  Fault Code:        {status.fault_code} (NO_FAULT)\n")
        
        f.write(f"  Fault Bits Raw:    0x{status.faults_raw:08X}\n")
        if status.faults_active:
            f.write(f"  Fault Bits Active: {', '.join(status.faults_active)}\n")
        f.write(f"\n")
        f.write(f"  Contactors L1/N:   {'ON' if status.contactors_l1_n else 'OFF'}\n")
        f.write(f"  Contactors L2/L3:  {'ON' if status.contactors_l2_l3 else 'OFF'}\n")
        f.write(f"  Ready:             {'YES' if status.ready else 'NO'}\n")
    
    def _log_command_detail(self, f, cmd: CommandMessage):
        """Write detailed COMMAND message to log"""
        f.write(f"  Contactor Enable:  {cmd.cont_en_name}\n")
        f.write(f"  Socket Command:    {cmd.socket_name}\n")
        f.write(f"  Max Current:       {cmd.max_current_A}A\n")
        f.write(f"  Phase Map:         {cmd.phase_map_name}\n")
        f.write(f"  Flags:             WELD={cmd.weld_forcetrip}, BOOT={cmd.start_bootloader}\n")
    
    def _log_meter_detail(self, f, meter):
        """Write detailed METER message to log"""
        f.write(f"  Voltage L1:        {meter.voltage_l1:.1f}V\n")
        f.write(f"  Voltage L2:        {getattr(meter, 'voltage_l2', 0):.1f}V\n")
        f.write(f"  Voltage L3:        {getattr(meter, 'voltage_l3', 0):.1f}V\n")
        f.write(f"  Current L1:        {meter.current_l1:.2f}A\n")
        f.write(f"  Active Power:      {getattr(meter, 'active_power_total', 0):.1f}W\n")
        f.write(f"  Frequency:         {meter.frequency:.2f}Hz\n")
        f.write(f"  Power Factor:      {getattr(meter, 'power_factor_total', 0):.3f}\n")
    
    def _log_temperature_detail(self, f, temp):
        """Write detailed TEMPERATURE message to log"""
        f.write(f"  Temperature 1:     {temp.temp1_celsius:.1f}C (raw: {temp.temp1_raw})\n")
        f.write(f"  Temperature 2:     {temp.temp2_celsius:.1f}C (raw: {temp.temp2_raw})\n")
    
    def _log_version_detail(self, f, version):
        """Write detailed VERSION message to log"""
        f.write(f"  Target:            {version.target_name}\n")
        f.write(f"  Board Revision:    {version.board_revision}\n")
        f.write(f"  Serial Number:     {version.serial_number}\n")
        f.write(f"  Git Version:       g{version.git_version_hex}\n")
        f.write(f"  Build Number:      {version.build_number}\n")
        f.write(f"  Build Info:        {version.build_info}\n")
    
    def _log_to_csv(self, timestamp, msg_type, direction, message, raw_hex, crc_received=0, crc_valid=True):
        """Write entry to .csv file"""
        row = {
            # Timing & message info
            "timestamp_iso": timestamp.isoformat(),
            "timestamp_ms": int(timestamp.timestamp() * 1000),
            "direction": direction,
            "type": msg_type,
            "crc": f"0x{crc_received:02X}",
            "crc_valid": "1" if crc_valid else "0",
            # STATUS fields
            "fsm_state": "",
            "fault_code": "",
            "fault_name": "",
            "fault_bits": "",
            "proximity": "",
            "imd_state": "",
            "socket_lock": "",
            "supercap_v": "",
            "contactors_l1n": "",
            "contactors_l2l3": "",
            "ready": "",
            "rcm_value": "",
            # METER_LIVE_DATA fields
            "voltage_l1": "",
            "voltage_l2": "",
            "voltage_l3": "",
            "current_l1": "",
            "current_l2": "",
            "current_l3": "",
            "power_w": "",
            "power_factor": "",
            "frequency": "",
            "energy_fwd": "",
            # TEMPERATURE fields
            "temp1": "",
            "temp2": "",
            # COMMAND fields
            "cont_command": "",
            "socket_command": "",
            "max_current": "",
            # Raw data
            "raw_hex": raw_hex,
        }
        
        if message:
            if msg_type == "STATUS":
                row["fsm_state"] = getattr(message, 'fsm_state_name', '')
                row["fault_code"] = getattr(message, 'fault_code', '')
                row["fault_name"] = getattr(message, 'fault_code_name', '')
                row["fault_bits"] = f"0x{getattr(message, 'faults_raw', 0):08X}"
                row["proximity"] = getattr(message, 'proximity_name', '')
                row["imd_state"] = getattr(message, 'imd_state_name', '')
                row["socket_lock"] = getattr(message, 'socket_lock_state_name', '')
                row["supercap_v"] = f"{getattr(message, 'supercap_voltage', 0):.1f}"
                row["contactors_l1n"] = "1" if getattr(message, 'contactors_l1_n', False) else "0"
                row["contactors_l2l3"] = "1" if getattr(message, 'contactors_l2_l3', False) else "0"
                row["ready"] = "1" if getattr(message, 'ready', False) else "0"
                row["rcm_value"] = str(getattr(message, 'rcm_value', ''))
            
            elif msg_type == "METER_LIVE_DATA":
                row["voltage_l1"] = f"{getattr(message, 'voltage_l1', 0):.1f}"
                row["voltage_l2"] = f"{getattr(message, 'voltage_l2', 0):.1f}"
                row["voltage_l3"] = f"{getattr(message, 'voltage_l3', 0):.1f}"
                row["current_l1"] = f"{getattr(message, 'current_l1', 0):.2f}"
                row["current_l2"] = f"{getattr(message, 'current_l2', 0):.2f}"
                row["current_l3"] = f"{getattr(message, 'current_l3', 0):.2f}"
                row["power_w"] = f"{getattr(message, 'active_power_total', 0):.1f}"
                row["power_factor"] = f"{getattr(message, 'power_factor_total', 0):.3f}"
                row["frequency"] = f"{getattr(message, 'frequency', 0):.2f}"
                row["energy_fwd"] = f"{getattr(message, 'energy_active_forward', 0):.1f}"
            
            elif msg_type == "TEMPERATURE":
                row["temp1"] = f"{getattr(message, 'temp1_celsius', 0):.1f}"
                row["temp2"] = f"{getattr(message, 'temp2_celsius', 0):.1f}"
            
            elif msg_type == "COMMAND":
                row["cont_command"] = getattr(message, 'cont_en_name', '')
                row["socket_command"] = getattr(message, 'socket_name', '')
                row["max_current"] = str(getattr(message, 'max_current_A', ''))
        
        with open(self.csv_path, 'a') as f:
            values = [str(row[k]) for k in [
                "timestamp_iso", "timestamp_ms", "direction", "type",
                "crc", "crc_valid",
                "fsm_state", "fault_code", "fault_name", "fault_bits",
                "proximity", "imd_state", "socket_lock",
                "supercap_v", "contactors_l1n", "contactors_l2l3",
                "ready", "rcm_value",
                "voltage_l1", "voltage_l2", "voltage_l3",
                "current_l1", "current_l2", "current_l3",
                "power_w", "power_factor", "frequency",
                "energy_fwd",
                "temp1", "temp2",
                "cont_command", "socket_command", "max_current",
                "raw_hex"
            ]]
            # Quote values that contain commas or quotes for proper CSV
            escaped = []
            for v in values:
                if ',' in v or '"' in v or '\n' in v:
                    escaped.append('"' + v.replace('"', '""') + '"')
                else:
                    escaped.append(v)
            f.write(",".join(escaped) + "\n")
    
    def log_summary(self, stats: Dict):
        """Write final summary to log file"""
        with open(self.log_path, 'a') as f:
            f.write("\n" + "=" * 80 + "\n")
            f.write("SESSION SUMMARY\n")
            f.write("=" * 80 + "\n\n")
            
            f.write(f"Duration:            {stats['session']['duration_str']}\n")
            f.write(f"Total Messages:      {stats['messages']['total']}\n")
            f.write(f"Message Rate:        {stats['messages']['rate_per_sec']}/sec\n")
            f.write(f"CRC Errors:          {stats['communication']['crc_errors']}\n")
            f.write(f"\nFault Events: {stats['faults']['total_events']}\n")
            
            if stats['faults']['by_code']:
                f.write("Faults by Code:\n")
                for code, count in stats['faults']['by_code'].items():
                    name = FAULT_CODES.get(code, f"UNKNOWN_{code}")
                    f.write(f"  - {code} ({name}): {count}\n")
            
            f.write(f"\nLog file: {self.log_path}\n")
            f.write(f"CSV file: {self.csv_path}\n")
    
    def get_paths(self) -> Dict[str, str]:
        """Get log file paths"""
        return {"log": self.log_path, "csv": self.csv_path}
