"""
PowerBox Diagnostic Sniffer - Complete Message Decoder
Decodes ALL TLV messages from Power Board with full details
"""

import struct
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from datetime import datetime

from core.constants import (
    MessageType, MESSAGE_TYPE_NAMES, FAULT_CODES, FAULT_BITS,
    FSM_STATES, CONT_EN_COMMANDS, SOCKET_LOCK_STATES, SOCKET_LOCK_COMMANDS,
    PROXIMITY_STATES, IMD_STATES, PHASE_MAP_CODES, METER_TYPES,
    get_fault_severity, LIMITS
)


# =============================================================================
# Message Dataclasses
# =============================================================================

@dataclass
class StatusMessage:
    """Decoded STATUS message (Type 1) - Complete"""
    timestamp_ms: datetime = None
    raw_timestamp: int = 0
    
    # Power Board tick
    tick: int = 0
    tick_seconds: float = 0.0
    
    # States
    fsm_state: int = 0
    fsm_state_name: str = ""
    hard_current_limit: int = 0
    soft_current_limit: int = 0
    aux_current_limit: int = 0
    supercap_voltage: float = 0.0
    
    # Socket lock
    socket_lock_sense_enable: bool = False
    socket_lock_state: int = 0
    socket_lock_state_name: str = ""
    socket_lock_command: int = 0
    socket_lock_command_name: str = ""
    
    # Proximity and settings
    proximity: int = 0
    proximity_name: str = ""
    current_limit_switch: int = 0
    grid_3_phase_mode: bool = False
    
    # IMD/RCM
    imd_state: int = 0
    imd_state_name: str = ""
    imd_test_state: int = 0
    ct_rcm_used: bool = False
    ready: bool = False
    rcm_value: int = 0
    
    # Host command feedback
    host_command_inputs: int = 0
    host_command_cont_en: int = 0
    host_command_cont_en_name: str = ""
    
    # Faults
    fault_code: int = 0
    fault_code_name: str = ""
    fault_severity: str = ""
    faults_raw: int = 0
    faults_active: List[str] = field(default_factory=list)
    
    # Inputs
    user_fault_reset: bool = False
    contactors_main_enable: bool = False
    contactors_aux_enable: bool = False
    factory_reset: bool = False
    phase_map: int = 0
    phase_map_name: str = ""
    user_button: bool = False
    
    # Signals
    relay_weld_l1_n: bool = False
    relay_weld_l2_l3: bool = False
    in_chp: bool = False
    in_day_night: bool = False
    ds_fuse_sense: bool = False
    ds_plug_sense: bool = False
    ds_key_switch: bool = False
    signal_grid_3_phase_mode: bool = False
    
    # Outputs
    rcm_test: bool = False
    contactors_l1_n: bool = False
    contactors_l2_l3: bool = False
    contactors_ds: bool = False
    contactors_hold: bool = False
    chp_out: bool = False
    weld_out: bool = False
    
    user_button_depression_time: int = 0
    
    raw_hex: str = ""


@dataclass
class CommandMessage:
    """Decoded COMMAND message (Type 7) - Complete"""
    timestamp_ms: datetime = None
    
    cont_en: int = 0
    cont_en_name: str = ""
    socket: int = 0
    socket_name: str = ""
    inputs: int = 0
    max_current_A: int = 0
    phase_map: int = 0
    phase_map_name: str = ""
    
    # Input flags decoded
    weld_forcetrip: bool = False
    chp_out: bool = False
    start_bootloader: bool = False
    eol_test_mode: bool = False
    enable_rocof: bool = False
    
    raw_hex: str = ""


@dataclass
class VersionMessage:
    """Decoded VERSION message (Type 0) - Complete"""
    timestamp_ms: datetime = None
    
    target_name: str = ""
    serial_number: str = ""
    ct_serial_number: str = ""
    git_version: int = 0
    git_version_hex: str = ""
    swap_relays: bool = False
    data_ok: bool = False
    board_revision: str = ""
    build_number: int = 0
    board_info: int = 0
    build_info: str = ""
    
    # Board info decoded
    board_valid: bool = False
    board_testing: bool = False
    board_3p_build: bool = False
    board_3p_config: bool = False
    board_socketed: bool = False
    board_onboard_meter: bool = False
    board_ul: bool = False
    board_lock_driver: bool = False
    
    raw_hex: str = ""


@dataclass
class MeterInfoMessage:
    """Decoded METER_INFO message (Type 2)"""
    timestamp_ms: datetime = None
    
    meter_type: int = 0
    meter_type_name: str = ""
    flags: int = 0
    
    # Flags decoded
    meter_ready: bool = False
    meter_3phase: bool = False
    
    raw_hex: str = ""


@dataclass
class MeterCoefsMessage:
    """Decoded METER_COEFS message (Type 3) - Calibration coefficients"""
    timestamp_ms: datetime = None
    
    # M90E32AS calibration values
    pl_constant: int = 0
    p_offset_a: int = 0
    q_offset_a: int = 0
    p_offset_b: int = 0
    q_offset_b: int = 0
    p_offset_c: int = 0
    q_offset_c: int = 0
    pq_gain_a: int = 0
    phi_a: int = 0
    pq_gain_b: int = 0
    phi_b: int = 0
    pq_gain_c: int = 0
    phi_c: int = 0
    u_gain_a: int = 0
    i_gain_a: int = 0
    u_gain_b: int = 0
    i_gain_b: int = 0
    u_gain_c: int = 0
    i_gain_c: int = 0
    
    raw_hex: str = ""


@dataclass
class MeterLiveDataMessage:
    """Decoded METER_LIVE_DATA message (Type 4) - Complete"""
    timestamp_ms: datetime = None
    
    # Protocol version detected (2=ATM90E32AS v2, 3=ATM90E32AS v3, 4=SDM72D)
    protocol_version: int = 2
    
    # Voltage per phase (V)
    voltage_l1: float = 0.0
    voltage_l2: float = 0.0
    voltage_l3: float = 0.0
    
    # Current per phase (A)
    current_l1: float = 0.0
    current_l2: float = 0.0
    current_l3: float = 0.0
    current_n: float = 0.0
    
    # Power - Active (W)
    active_power_total: float = 0.0
    active_power_l1: float = 0.0
    active_power_l2: float = 0.0
    active_power_l3: float = 0.0
    
    # Power - Reactive (VAR)
    reactive_power_total: float = 0.0
    reactive_power_l1: float = 0.0
    reactive_power_l2: float = 0.0
    reactive_power_l3: float = 0.0
    
    # Power - Apparent (VA)
    apparent_power_total: float = 0.0
    apparent_power_l1: float = 0.0
    apparent_power_l2: float = 0.0
    apparent_power_l3: float = 0.0
    
    # Power Factor
    power_factor_total: float = 0.0
    power_factor_l1: float = 0.0
    power_factor_l2: float = 0.0
    power_factor_l3: float = 0.0
    
    # Other
    frequency: float = 0.0
    temperature: float = 0.0
    
    # Energy (Wh)
    energy_active_forward: float = 0.0
    energy_active_reverse: float = 0.0
    energy_reactive_forward: float = 0.0
    energy_reactive_reverse: float = 0.0
    
    # SDM72D specific (Wh)
    energy_active_import: float = 0.0
    import_active_power: float = 0.0
    export_active_power: float = 0.0
    
    # Status registers
    emm_state_0: int = 0
    emm_state_1: int = 0
    
    raw_hex: str = ""


@dataclass 
class TemperatureMessage:
    """Decoded TEMPERATURE message (Type 5) - Complete"""
    timestamp_ms: datetime = None
    
    temp1_raw: int = 0
    temp2_raw: int = 0
    temp1_celsius: float = 0.0
    temp2_celsius: float = 0.0
    
    # Extended temperatures
    temp_extended_count: int = 0
    temp_extended_raw: List[int] = field(default_factory=list)
    temp_extended_celsius: List[float] = field(default_factory=list)
    
    raw_hex: str = ""


@dataclass
class DebugMessage:
    """Decoded DEBUG message (Type 6)"""
    timestamp_ms: datetime = None
    
    debug_string: str = ""
    debug_data: bytes = b""
    
    raw_hex: str = ""


@dataclass
class RTConfigMessage:
    """Decoded RT_CONFIG message (Type 8) - Runtime Configuration"""
    timestamp_ms: datetime = None
    
    # Configuration fields (30 bytes)
    voltage_min: int = 0  # mV
    voltage_max: int = 0  # mV
    frequency_min: int = 0  # cHz (centiherts)
    frequency_max: int = 0  # cHz
    current_limit: int = 0  # A
    rocof_limit: int = 0  # mHz/s
    
    # Timing parameters
    voltage_trip_time: int = 0  # ms
    frequency_trip_time: int = 0  # ms
    reconnect_time: int = 0  # s
    
    # Flags
    enable_rocof: bool = False
    enable_overvoltage_10min: bool = False
    
    raw_hex: str = ""


@dataclass
class NVMInfoMessage:
    """Decoded NVM_INFO message (Type 9) - Non-Volatile Memory Info"""
    timestamp_ms: datetime = None
    
    # Part 1 (32 bytes)
    nvm_version: int = 0
    serial_number: str = ""
    calibration_date: str = ""
    
    # Part 2 (32 bytes)
    hardware_version: str = ""
    production_date: str = ""
    
    # Flags
    nvm_valid: bool = False
    calibrated: bool = False
    
    raw_hex: str = ""


@dataclass
class PENInfoMessage:
    """Decoded PEN_INFO message (Type 10) - PE-N Monitor Status"""
    timestamp_ms: datetime = None
    
    pen_type: int = 0
    pen_type_name: str = ""
    
    # STPM3x measurements
    stpm3x_voltage_factor: int = 0
    stpm3x_current_factor: int = 0
    stpm3x_current_ne: int = 0  # mA
    stpm3x_voltage_ne: int = 0  # mV
    voltage_l_mv: int = 0  # L1-N voltage in mV
    
    # Calculated values
    current_ne_ma: float = 0.0
    voltage_ne_mv: float = 0.0
    voltage_l_v: float = 0.0
    
    # Status
    pen_fault: bool = False
    pen_i_fault: bool = False
    pen_v_fault: bool = False
    ne_fault: bool = False
    pen_error: bool = False
    
    raw_hex: str = ""


@dataclass
class TICDataMessage:
    """Decoded TIC_DATA message (Type 11) - French Meter Interface"""
    timestamp_ms: datetime = None
    
    # Frame info
    frame_mode: int = 0
    frame_mode_name: str = ""
    frame_type: int = 0
    frame_type_name: str = ""
    frame_idr: int = 0
    
    # Common fields (Historical mode)
    adco: str = ""  # Counter address
    optarif: str = ""  # Tariff option
    isousc: int = 0  # Subscribed intensity (A)
    iinst: int = 0  # Instantaneous current (A)
    iinst1: int = 0  # Phase 1 current
    iinst2: int = 0  # Phase 2 current
    iinst3: int = 0  # Phase 3 current
    papp: int = 0  # Apparent power (VA)
    
    # Energy indexes (Wh)
    base: int = 0
    hchc: int = 0  # Off-peak
    hchp: int = 0  # Peak
    
    # Standard mode fields
    east: int = 0  # Total active energy withdrawn
    sinsts: int = 0  # Instant apparent power
    urms1: int = 0  # RMS voltage phase 1
    urms2: int = 0
    urms3: int = 0
    irms1: int = 0  # RMS current phase 1
    irms2: int = 0
    irms3: int = 0
    
    raw_hex: str = ""


@dataclass
class CalibrationStatusMessage:
    """Decoded CALIBRATION_STATUS_PB message (Type 12)"""
    timestamp_ms: datetime = None
    
    status: int = 0
    status_name: str = ""
    progress: int = 0  # 0-100%
    error_code: int = 0
    
    raw_hex: str = ""


@dataclass
class CalibrationAverageDataMessage:
    """Decoded CALIBRATION_AVERAGE_DATA message (Type 13)"""
    timestamp_ms: datetime = None
    
    # Average values during calibration
    avg_voltage_l1: float = 0.0
    avg_voltage_l2: float = 0.0
    avg_voltage_l3: float = 0.0
    avg_current_l1: float = 0.0
    avg_current_l2: float = 0.0
    avg_current_l3: float = 0.0
    avg_power_l1: float = 0.0
    avg_power_l2: float = 0.0
    avg_power_l3: float = 0.0
    avg_frequency: float = 0.0
    sample_count: int = 0
    
    raw_hex: str = ""


@dataclass
class CalibrationSavedCoefsMessage:
    """Decoded CALIBRATION_SAVED_COEFS message (Type 14)"""
    timestamp_ms: datetime = None
    
    # Saved calibration from EEPROM
    coefs_valid: bool = False
    voltage_gain_l1: int = 0
    voltage_gain_l2: int = 0
    voltage_gain_l3: int = 0
    current_gain_l1: int = 0
    current_gain_l2: int = 0
    current_gain_l3: int = 0
    
    raw_hex: str = ""


@dataclass
class GridcodesParametersMessage:
    """Decoded GRIDCODES_PARAMETERS message (Type 17)"""
    timestamp_ms: datetime = None
    
    # Voltage limits (mV)
    v_min_disconnect: int = 0
    v_max_disconnect: int = 0
    v_min_reconnect: int = 0
    v_max_reconnect: int = 0
    
    # Frequency limits (cHz)
    f_min_disconnect: int = 0
    f_max_disconnect: int = 0
    f_min_reconnect: int = 0
    f_max_reconnect: int = 0
    
    # ROCOF (mHz/s)
    rocof_limit: int = 0
    
    # Timing (ms)
    v_trip_time: int = 0
    f_trip_time: int = 0
    reconnect_time: int = 0  # seconds
    
    raw_hex: str = ""


@dataclass
class GridcodesDisconnectParametersMessage:
    """Decoded GRIDCODES_DISCONNECT_PARAMETERS message (Type 18)"""
    timestamp_ms: datetime = None
    
    # Extended disconnect parameters
    overvoltage_10min_limit: int = 0  # mV
    overvoltage_10min_time: int = 0  # seconds
    
    # Anti-islanding
    rocof_enabled: bool = False
    vector_shift_enabled: bool = False
    vector_shift_limit: int = 0  # degrees
    
    raw_hex: str = ""


@dataclass
class MBWatchdogMessage:
    """Decoded MB_WATCHDOG message (Type 19) - Mainboard Watchdog"""
    timestamp_ms: datetime = None
    
    command: int = 0
    command_name: str = ""
    timeout_seconds: int = 0
    
    raw_hex: str = ""


@dataclass
class ServiceCommandMessage:
    """Decoded SERVICE_COMMAND message (Type 20)"""
    timestamp_ms: datetime = None
    
    command: int = 0
    command_name: str = ""
    parameter: int = 0
    
    raw_hex: str = ""


@dataclass
class CalibrationCommandMessage:
    """Decoded CALIBRATION_COMMAND message (Type 15) - To PB"""
    timestamp_ms: datetime = None
    
    command: int = 0
    command_name: str = ""
    phase: int = 0  # Which phase to calibrate
    reference_value: int = 0  # Reference voltage/current
    
    raw_hex: str = ""


@dataclass
class CalibrationNewCoefsMessage:
    """Decoded CALIBRATION_NEW_COEFS message (Type 16) - To PB"""
    timestamp_ms: datetime = None
    
    # New calibration coefficients to write
    voltage_gain_l1: int = 0
    voltage_gain_l2: int = 0
    voltage_gain_l3: int = 0
    current_gain_l1: int = 0
    current_gain_l2: int = 0
    current_gain_l3: int = 0
    power_offset_l1: int = 0
    power_offset_l2: int = 0
    power_offset_l3: int = 0
    
    raw_hex: str = ""


# =============================================================================
# Lookup Tables
# =============================================================================

# Use METER_TYPES from constants as the single source of truth
METER_TYPE_NAMES = METER_TYPES

TIC_FRAME_MODES = {
    0: "UNKNOWN",
    1: "STANDARD",
    2: "HISTORICAL",
    3: "HISTORICAL_SHORT",
}

TIC_FRAME_TYPES = {
    0: "UNKNOWN",
    1: "HIST_TARIFF_BASE",
    2: "HIST_TARIFF_HC",
    3: "HIST_TARIFF_EJP",
    4: "HIST_TARIFF_TEMPO",
    5: "HIST_SHORT",
    6: "STD_CONSUMER",
    7: "STD_PRODUCER",
}

CALIBRATION_STATUS = {
    0: "IDLE",
    1: "IN_PROGRESS",
    2: "COMPLETED",
    3: "ERROR",
    4: "ABORTED",
}

CALIBRATION_COMMANDS = {
    0: "NONE",
    1: "START",
    2: "STOP",
    3: "SAVE",
    4: "RESET",
    5: "SET_REFERENCE",
}

MB_WATCHDOG_COMMANDS = {
    0: "NONE",
    1: "ENABLE",
    2: "DISABLE", 
    3: "KICK",
    4: "RESET",
}

SERVICE_COMMANDS = {
    0: "NONE",
    1: "RESET",
    2: "ENTER_BOOTLOADER",
    3: "FACTORY_RESET",
    4: "CLEAR_FAULTS",
    5: "SELF_TEST",
}

PEN_MONITOR_TYPES = {
    0: "NONE",
    1: "STPM3X",
}


# =============================================================================
# Message Decoder Class
# =============================================================================

class MessageDecoder:
    """
    Decodes ALL TLV message types from Power Board
    """
    
    def __init__(self):
        self.last_status: Optional[StatusMessage] = None
        self.last_command: Optional[CommandMessage] = None
        self.meter_type: int = 0  # Detected meter type
        
        self.stats = {
            "version_count": 0,
            "status_count": 0,
            "meter_info_count": 0,
            "meter_coefs_count": 0,
            "meter_live_count": 0,
            "temperature_count": 0,
            "debug_count": 0,
            "command_count": 0,
            "rt_config_count": 0,
            "nvm_info_count": 0,
            "pen_info_count": 0,
            "tic_data_count": 0,
            "calib_status_count": 0,
            "calib_avg_count": 0,
            "calib_saved_count": 0,
            "gridcodes_count": 0,
            "gridcodes_disc_count": 0,
            "mb_watchdog_count": 0,
            "service_cmd_count": 0,
            "calib_cmd_count": 0,
            "calib_new_coefs_count": 0,
            "unknown_count": 0,
            "decode_errors": 0,
        }
    
    def decode(self, frame: dict, direction: str = "UNKNOWN") -> Optional[dict]:
        """
        Decode a SLIP frame into a message object
        """
        # Extract CRC info from frame
        crc_received = frame.get("crc", frame.get("received_crc", 0))
        crc_calculated = frame.get("calculated_crc", crc_received)  # Same if valid
        crc_valid = frame.get("valid", False)
        
        if not crc_valid:
            return {
                "type": "CRC_ERROR",
                "direction": direction,
                "timestamp": datetime.now(),
                "raw_hex": frame.get("raw", b"").hex(),
                "crc_received": frame.get("received_crc", 0),
                "crc_calculated": frame.get("calculated_crc", 0),
                "crc_valid": False,
                "error": f"CRC mismatch: received 0x{frame.get('received_crc', 0):02X}, "
                        f"calculated 0x{frame.get('calculated_crc', 0):02X}",
            }
        
        payload = frame.get("payload", b"")
        if len(payload) < 2:
            return {
                "type": "INVALID",
                "direction": direction,
                "timestamp": datetime.now(),
                "raw_hex": payload.hex(),
                "crc_received": crc_received,
                "crc_calculated": crc_calculated,
                "crc_valid": True,
                "error": "Payload too short",
            }
        
        msg_type = payload[0]
        msg_length = payload[1]
        msg_data = payload[2:2+msg_length] if len(payload) >= 2 + msg_length else payload[2:]
        
        timestamp = datetime.now()
        
        try:
            decoded = None
            
            if msg_type == MessageType.VERSION:
                decoded = self._decode_version(msg_data, timestamp)
                self.stats["version_count"] += 1
            elif msg_type == MessageType.STATUS:
                decoded = self._decode_status(msg_data, timestamp)
                self.stats["status_count"] += 1
                self.last_status = decoded
            elif msg_type == MessageType.METER_INFO:
                decoded = self._decode_meter_info(msg_data, timestamp)
                self.stats["meter_info_count"] += 1
            elif msg_type == MessageType.METER_COEFS:
                decoded = self._decode_meter_coefs(msg_data, timestamp)
                self.stats["meter_coefs_count"] += 1
            elif msg_type == MessageType.METER_LIVE_DATA:
                decoded = self._decode_meter_live(msg_data, timestamp)
                self.stats["meter_live_count"] += 1
            elif msg_type == MessageType.TEMPERATURE:
                decoded = self._decode_temperature(msg_data, timestamp)
                self.stats["temperature_count"] += 1
            elif msg_type == MessageType.DEBUG:
                decoded = self._decode_debug(msg_data, timestamp)
                self.stats["debug_count"] += 1
            elif msg_type == MessageType.COMMAND:
                decoded = self._decode_command(msg_data, timestamp)
                self.stats["command_count"] += 1
                self.last_command = decoded
            elif msg_type == MessageType.RT_CONFIG:
                decoded = self._decode_rt_config(msg_data, timestamp)
                self.stats["rt_config_count"] += 1
            elif msg_type == MessageType.NVM_INFO:
                decoded = self._decode_nvm_info(msg_data, timestamp)
                self.stats["nvm_info_count"] += 1
            elif msg_type == MessageType.PEN_INFO:
                decoded = self._decode_pen_info(msg_data, timestamp)
                self.stats["pen_info_count"] += 1
            elif msg_type == MessageType.TIC_DATA:
                decoded = self._decode_tic_data(msg_data, timestamp)
                self.stats["tic_data_count"] += 1
            elif msg_type == MessageType.CALIBRATION_STATUS_PB:
                decoded = self._decode_calib_status(msg_data, timestamp)
                self.stats["calib_status_count"] += 1
            elif msg_type == MessageType.CALIBRATION_AVERAGE_DATA:
                decoded = self._decode_calib_avg(msg_data, timestamp)
                self.stats["calib_avg_count"] += 1
            elif msg_type == MessageType.CALIBRATION_SAVED_COEFS:
                decoded = self._decode_calib_saved(msg_data, timestamp)
                self.stats["calib_saved_count"] += 1
            elif msg_type == MessageType.GRIDCODES_PARAMETERS:
                decoded = self._decode_gridcodes(msg_data, timestamp)
                self.stats["gridcodes_count"] += 1
            elif msg_type == MessageType.GRIDCODES_DISCONNECT_PARAMETERS:
                decoded = self._decode_gridcodes_disc(msg_data, timestamp)
                self.stats["gridcodes_disc_count"] += 1
            elif msg_type == MessageType.MB_WATCHDOG:
                decoded = self._decode_mb_watchdog(msg_data, timestamp)
                self.stats["mb_watchdog_count"] += 1
            elif msg_type == MessageType.SERVICE_COMMAND:
                decoded = self._decode_service_cmd(msg_data, timestamp)
                self.stats["service_cmd_count"] += 1
            elif msg_type == MessageType.CALIBRATION_COMMAND:
                decoded = self._decode_calib_cmd(msg_data, timestamp)
                self.stats["calib_cmd_count"] += 1
            elif msg_type == MessageType.CALIBRATION_NEW_COEFS:
                decoded = self._decode_calib_new_coefs(msg_data, timestamp)
                self.stats["calib_new_coefs_count"] += 1
            else:
                self.stats["unknown_count"] += 1
            
            return {
                "type": MESSAGE_TYPE_NAMES.get(msg_type, f"UNKNOWN_{msg_type}"),
                "type_id": msg_type,
                "direction": direction,
                "timestamp": timestamp,
                "message": decoded,
                "raw_hex": payload.hex(),
                "length": msg_length,
                "crc_received": crc_received,
                "crc_calculated": crc_calculated,
                "crc_valid": True,
            }
            
        except Exception as e:
            self.stats["decode_errors"] += 1
            return {
                "type": MESSAGE_TYPE_NAMES.get(msg_type, f"UNKNOWN_{msg_type}"),
                "type_id": msg_type,
                "direction": direction,
                "timestamp": timestamp,
                "raw_hex": payload.hex(),
                "crc_received": crc_received,
                "crc_calculated": crc_calculated,
                "crc_valid": True,
                "error": str(e),
            }
    
    # =========================================================================
    # Individual Message Decoders
    # =========================================================================
    
    def _decode_version(self, data: bytes, timestamp: datetime) -> VersionMessage:
        """Decode VERSION message (Type 0)"""
        msg = VersionMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 64:
            msg.target_name = data[0:2].decode('ascii', errors='ignore').strip('\x00')
            msg.serial_number = data[2:17].decode('ascii', errors='ignore').strip('\x00')
            msg.ct_serial_number = data[17:32].decode('ascii', errors='ignore').strip('\x00')
            msg.git_version = struct.unpack("<I", data[32:36])[0]
            msg.git_version_hex = f"{msg.git_version:08x}"
            
            flags = data[36]
            msg.swap_relays = bool(flags & 0x01)
            msg.data_ok = bool(flags & 0x02)
            
            msg.board_revision = chr(data[37]) if data[37] >= 0x20 else ""
            msg.build_number = struct.unpack("<H", data[38:40])[0]
            msg.board_info = struct.unpack("<I", data[40:44])[0]
            msg.build_info = data[44:64].decode('ascii', errors='ignore').strip('\x00')
            
            # Decode board_info bits
            msg.board_valid = bool(msg.board_info & 0x01)
            msg.board_testing = bool(msg.board_info & 0x02)
            msg.board_3p_build = bool(msg.board_info & 0x04)
            msg.board_3p_config = bool(msg.board_info & 0x08)
            msg.board_socketed = bool(msg.board_info & 0x10)
            msg.board_onboard_meter = bool(msg.board_info & 0x20)
            msg.board_ul = bool(msg.board_info & 0x40)
            msg.board_lock_driver = bool(msg.board_info & 0x80)
        
        return msg
    
    def _decode_status(self, data: bytes, timestamp: datetime) -> StatusMessage:
        """Decode STATUS message (Type 1) - Complete"""
        msg = StatusMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) < 20:
            return msg
        
        # Tick
        msg.tick = struct.unpack("<I", data[0:4])[0]
        msg.tick_seconds = msg.tick / 1000.0
        
        # States
        msg.fsm_state = data[4]
        msg.fsm_state_name = FSM_STATES.get(msg.fsm_state, f"UNKNOWN_{msg.fsm_state}")
        msg.hard_current_limit = data[5]
        msg.soft_current_limit = data[6]
        msg.aux_current_limit = data[7]
        msg.supercap_voltage = data[8] * 0.1
        
        # Socket lock byte
        socket_byte = data[9]
        msg.socket_lock_sense_enable = bool(socket_byte & 0x01)
        msg.socket_lock_state = (socket_byte >> 1) & 0x07
        msg.socket_lock_state_name = SOCKET_LOCK_STATES.get(msg.socket_lock_state, "UNKNOWN")
        msg.socket_lock_command = (socket_byte >> 4) & 0x0F
        msg.socket_lock_command_name = SOCKET_LOCK_COMMANDS.get(msg.socket_lock_command, "UNKNOWN")
        
        # Proximity / switch byte
        prox_byte = data[10]
        msg.proximity = prox_byte & 0x07
        msg.proximity_name = PROXIMITY_STATES.get(msg.proximity, "UNKNOWN")
        msg.current_limit_switch = (prox_byte >> 3) & 0x0F
        msg.grid_3_phase_mode = bool(prox_byte & 0x80)
        
        # IMD byte
        imd_byte = data[11]
        msg.imd_state = imd_byte & 0x07
        msg.imd_state_name = IMD_STATES.get(msg.imd_state, "UNKNOWN")
        msg.imd_test_state = (imd_byte >> 3) & 0x07
        msg.ct_rcm_used = bool(imd_byte & 0x40)
        msg.ready = bool(imd_byte & 0x80)
        
        msg.rcm_value = data[12]
        msg.host_command_inputs = data[13]
        msg.host_command_cont_en = data[14]
        msg.host_command_cont_en_name = CONT_EN_COMMANDS.get(msg.host_command_cont_en, "UNKNOWN")
        
        # Fault code
        msg.fault_code = data[15]
        msg.fault_code_name = FAULT_CODES.get(msg.fault_code, f"UNKNOWN_{msg.fault_code}")
        msg.fault_severity = get_fault_severity(msg.fault_code)
        
        # Faults bitmap
        msg.faults_raw = struct.unpack("<I", data[16:20])[0]
        msg.faults_active = []
        for bit in range(32):
            if msg.faults_raw & (1 << bit):
                bit_name = FAULT_BITS.get(bit, f"bit_{bit}")
                msg.faults_active.append(bit_name)
        
        # Inputs byte
        if len(data) > 20:
            inputs_byte = data[20]
            msg.user_fault_reset = bool(inputs_byte & 0x01)
            msg.contactors_main_enable = bool(inputs_byte & 0x02)
            msg.contactors_aux_enable = bool(inputs_byte & 0x04)
            msg.factory_reset = bool(inputs_byte & 0x08)
            msg.phase_map = (inputs_byte >> 4) & 0x07
            msg.phase_map_name = PHASE_MAP_CODES.get(msg.phase_map, "UNKNOWN")
            msg.user_button = bool(inputs_byte & 0x80)
        
        # Signals byte
        if len(data) > 21:
            signals_byte = data[21]
            msg.relay_weld_l1_n = bool(signals_byte & 0x01)
            msg.relay_weld_l2_l3 = bool(signals_byte & 0x02)
            msg.in_chp = bool(signals_byte & 0x04)
            msg.in_day_night = bool(signals_byte & 0x08)
            msg.ds_fuse_sense = bool(signals_byte & 0x10)
            msg.ds_plug_sense = bool(signals_byte & 0x20)
            msg.ds_key_switch = bool(signals_byte & 0x40)
            msg.signal_grid_3_phase_mode = bool(signals_byte & 0x80)
        
        # Outputs byte
        if len(data) > 22:
            outputs_byte = data[22]
            msg.rcm_test = bool(outputs_byte & 0x01)
            msg.contactors_l1_n = bool(outputs_byte & 0x02)
            msg.contactors_l2_l3 = bool(outputs_byte & 0x04)
            msg.contactors_ds = bool(outputs_byte & 0x08)
            msg.contactors_hold = bool(outputs_byte & 0x10)
            msg.chp_out = bool(outputs_byte & 0x20)
            msg.weld_out = bool(outputs_byte & 0x40)
        
        # User button time
        if len(data) > 23:
            msg.user_button_depression_time = data[23]
        
        return msg
    
    def _decode_meter_info(self, data: bytes, timestamp: datetime) -> MeterInfoMessage:
        """Decode METER_INFO message (Type 2)"""
        msg = MeterInfoMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 2:
            msg.meter_type = data[0]
            msg.meter_type_name = METER_TYPE_NAMES.get(msg.meter_type, f"UNKNOWN_{msg.meter_type}")
            self.meter_type = msg.meter_type  # Store for live data decoding
            
            if len(data) >= 2:
                msg.flags = data[1]
                msg.meter_ready = bool(msg.flags & 0x01)
                msg.meter_3phase = bool(msg.flags & 0x02)
        
        return msg
    
    def _decode_meter_coefs(self, data: bytes, timestamp: datetime) -> MeterCoefsMessage:
        """Decode METER_COEFS message (Type 3)"""
        msg = MeterCoefsMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        # M90E32AS calibration coefficients (96 bytes total in 3 parts)
        if len(data) >= 4:
            msg.pl_constant = struct.unpack("<I", data[0:4])[0]
        
        if len(data) >= 6:
            msg.p_offset_a = struct.unpack("<H", data[4:6])[0]
        if len(data) >= 8:
            msg.q_offset_a = struct.unpack("<H", data[6:8])[0]
        if len(data) >= 10:
            msg.p_offset_b = struct.unpack("<H", data[8:10])[0]
        if len(data) >= 12:
            msg.q_offset_b = struct.unpack("<H", data[10:12])[0]
        if len(data) >= 14:
            msg.p_offset_c = struct.unpack("<H", data[12:14])[0]
        if len(data) >= 16:
            msg.q_offset_c = struct.unpack("<H", data[14:16])[0]
        
        if len(data) >= 18:
            msg.pq_gain_a = struct.unpack("<H", data[16:18])[0]
        if len(data) >= 20:
            msg.phi_a = struct.unpack("<H", data[18:20])[0]
        if len(data) >= 22:
            msg.pq_gain_b = struct.unpack("<H", data[20:22])[0]
        if len(data) >= 24:
            msg.phi_b = struct.unpack("<H", data[22:24])[0]
        if len(data) >= 26:
            msg.pq_gain_c = struct.unpack("<H", data[24:26])[0]
        if len(data) >= 28:
            msg.phi_c = struct.unpack("<H", data[26:28])[0]
        
        # Voltage/Current gains in later parts
        if len(data) >= 64:
            offset = 40  # Approximate offset for gains
            msg.u_gain_a = struct.unpack("<H", data[offset:offset+2])[0]
            msg.i_gain_a = struct.unpack("<H", data[offset+2:offset+4])[0]
            msg.u_gain_b = struct.unpack("<H", data[offset+8:offset+10])[0]
            msg.i_gain_b = struct.unpack("<H", data[offset+10:offset+12])[0]
            msg.u_gain_c = struct.unpack("<H", data[offset+16:offset+18])[0]
            msg.i_gain_c = struct.unpack("<H", data[offset+18:offset+20])[0]
        
        return msg
    
    def _decode_meter_live(self, data: bytes, timestamp: datetime) -> MeterLiveDataMessage:
        """Decode METER_LIVE_DATA message (Type 4)
        
        Supports multiple meter types:
        - SDM72D/SDM230M: 30 x float32 = 120 bytes (Eastron meters)
        - ATM90E32AS v3: 32 bytes energy (4x uint64) + 30 x uint16 = 92 bytes
        - ATM90E32AS v2: 32 bytes energy (16x uint16) + 30 x uint16 = 92 bytes
        
        Uses meter_type from METER_INFO to select decoder; falls back to size heuristic.
        """
        msg = MeterLiveDataMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        # Determine decode path: prefer meter_type, fall back to size heuristic
        if self.meter_type in (4, 5):       # SDM72D / SDM230M
            decode_path = "sdm"
        elif self.meter_type == 6:          # ATM90E32AS_V3
            decode_path = "v3"
        elif self.meter_type in (2, 3):     # ATM90E32AS / ATM90E32AS_V2
            decode_path = "v2"
        elif len(data) == 120:
            decode_path = "sdm"             # Size fallback
        elif len(data) >= 86:
            decode_path = "v3"              # Size fallback (ambiguous, prefer v3)
        else:
            decode_path = None
        
        # SDM72D/SDM230M format (120 bytes = 30 floats)
        if decode_path == "sdm":
            msg.protocol_version = 4  # SDM72D
            
            def get_float(offset):
                return struct.unpack('<f', data[offset:offset+4])[0]
            
            # voltage_V[3] - offsets 0, 4, 8
            msg.voltage_l1 = get_float(0)
            msg.voltage_l2 = get_float(4)
            msg.voltage_l3 = get_float(8)
            
            # current_A[3] - offsets 12, 16, 20
            msg.current_l1 = get_float(12)
            msg.current_l2 = get_float(16)
            msg.current_l3 = get_float(20)
            
            # current_N_A - offset 24
            msg.current_n = get_float(24)
            
            # active_power_W[3] - offsets 28, 32, 36
            msg.active_power_l1 = get_float(28)
            msg.active_power_l2 = get_float(32)
            msg.active_power_l3 = get_float(36)
            
            # total_active_power_W - offset 40
            msg.active_power_total = get_float(40)
            
            # reactive_power_VAr[3] - offsets 44, 48, 52
            msg.reactive_power_l1 = get_float(44)
            msg.reactive_power_l2 = get_float(48)
            msg.reactive_power_l3 = get_float(52)
            
            # total_reactive_power_VAr - offset 56
            msg.reactive_power_total = get_float(56)
            
            # apparent_power_VA[3] - offsets 60, 64, 68
            msg.apparent_power_l1 = get_float(60)
            msg.apparent_power_l2 = get_float(64)
            msg.apparent_power_l3 = get_float(68)
            
            # total_apparent_power_VA - offset 72
            msg.apparent_power_total = get_float(72)
            
            # power_factor[3] - offsets 76, 80, 84
            msg.power_factor_l1 = get_float(76)
            msg.power_factor_l2 = get_float(80)
            msg.power_factor_l3 = get_float(84)
            
            # total_power_factor - offset 88
            msg.power_factor_total = get_float(88)
            
            # frequency_Hz - offset 92
            msg.frequency = get_float(92)
            
            # active_energy_kWh - offset 96 (convert to Wh)
            msg.energy_active_forward = get_float(96) * 1000
            
            # reactive_energy_kVArh - offset 100 (convert to VArh)
            msg.energy_reactive_forward = get_float(100) * 1000
            
            # import_active_power_W - offset 104
            msg.import_active_power = get_float(104)
            
            # export_active_power_W - offset 108
            msg.export_active_power = get_float(108)
            
            # import_active_energy_kWh - offset 112 (convert to Wh)
            msg.energy_active_import = get_float(112) * 1000
            
            # export_active_energy_kWh - offset 116 (convert to Wh)
            msg.energy_active_reverse = get_float(116) * 1000
            
        # ATM90E32AS v3 format
        elif decode_path == "v3":
            msg.protocol_version = 3
            offset = 0
            
            # 4 x uint64 energy counters (32 bytes)
            msg.energy_active_forward = struct.unpack("<Q", data[offset:offset+8])[0]
            msg.energy_active_reverse = struct.unpack("<Q", data[offset+8:offset+16])[0]
            msg.energy_reactive_forward = struct.unpack("<Q", data[offset+16:offset+24])[0]
            msg.energy_reactive_reverse = struct.unpack("<Q", data[offset+24:offset+32])[0]
            offset = 32
            
            # Power values: 5 groups x (4 values + 1 lower nibbles) = 5 x 10 bytes = 50 bytes
            # Active power (10 bytes)
            msg.active_power_total = struct.unpack("<h", data[offset:offset+2])[0]
            msg.active_power_l1 = struct.unpack("<h", data[offset+2:offset+4])[0]
            msg.active_power_l2 = struct.unpack("<h", data[offset+4:offset+6])[0]
            msg.active_power_l3 = struct.unpack("<h", data[offset+6:offset+8])[0]
            # p_mean_l at offset+8 (lower nibbles, skip)
            offset += 10
            
            # Reactive power (10 bytes)
            msg.reactive_power_total = struct.unpack("<h", data[offset:offset+2])[0]
            msg.reactive_power_l1 = struct.unpack("<h", data[offset+2:offset+4])[0]
            msg.reactive_power_l2 = struct.unpack("<h", data[offset+4:offset+6])[0]
            msg.reactive_power_l3 = struct.unpack("<h", data[offset+6:offset+8])[0]
            offset += 10
            
            # Apparent power (10 bytes)
            msg.apparent_power_total = struct.unpack("<H", data[offset:offset+2])[0]
            msg.apparent_power_l1 = struct.unpack("<H", data[offset+2:offset+4])[0]
            msg.apparent_power_l2 = struct.unpack("<H", data[offset+4:offset+6])[0]
            msg.apparent_power_l3 = struct.unpack("<H", data[offset+6:offset+8])[0]
            offset += 10
            
            # Power factor (8 bytes, /1000)
            msg.power_factor_total = struct.unpack("<h", data[offset:offset+2])[0] / 1000.0
            msg.power_factor_l1 = struct.unpack("<h", data[offset+2:offset+4])[0] / 1000.0
            msg.power_factor_l2 = struct.unpack("<h", data[offset+4:offset+6])[0] / 1000.0
            msg.power_factor_l3 = struct.unpack("<h", data[offset+6:offset+8])[0] / 1000.0
            offset += 8
            
            # Voltage RMS (6 bytes, /100 for V)
            msg.voltage_l1 = struct.unpack("<H", data[offset:offset+2])[0] / 100.0
            msg.voltage_l2 = struct.unpack("<H", data[offset+2:offset+4])[0] / 100.0
            msg.voltage_l3 = struct.unpack("<H", data[offset+4:offset+6])[0] / 100.0
            offset += 6
            
            # Current RMS (8 bytes, /1000 for A)
            msg.current_n = struct.unpack("<H", data[offset:offset+2])[0] / 1000.0
            msg.current_l1 = struct.unpack("<H", data[offset+2:offset+4])[0] / 1000.0
            msg.current_l2 = struct.unpack("<H", data[offset+4:offset+6])[0] / 1000.0
            msg.current_l3 = struct.unpack("<H", data[offset+6:offset+8])[0] / 1000.0
            offset += 8
            
            # Frequency (/100 for Hz)
            msg.frequency = struct.unpack("<H", data[offset:offset+2])[0] / 100.0
            offset += 2
            
            # Temperature (/10 for C)
            if len(data) > offset + 2:
                msg.temperature = struct.unpack("<h", data[offset:offset+2])[0] / 10.0
                offset += 2
            
            # EMM state registers
            if len(data) >= offset + 4:
                msg.emm_state_0 = struct.unpack("<H", data[offset:offset+2])[0]
                msg.emm_state_1 = struct.unpack("<H", data[offset+2:offset+4])[0]
        
        # ATM90E32AS v2 format
        elif decode_path == "v2":
            msg.protocol_version = 2
            offset = 0
            
            # 16 x uint16 energy counters (32 bytes) - skip for now
            offset = 32
            
            # Power values
            msg.active_power_total = struct.unpack("<h", data[offset:offset+2])[0]
            msg.active_power_l1 = struct.unpack("<h", data[offset+2:offset+4])[0]
            msg.active_power_l2 = struct.unpack("<h", data[offset+4:offset+6])[0]
            msg.active_power_l3 = struct.unpack("<h", data[offset+6:offset+8])[0]
            offset += 10
            
            msg.reactive_power_total = struct.unpack("<h", data[offset:offset+2])[0]
            offset += 10
            
            msg.apparent_power_total = struct.unpack("<H", data[offset:offset+2])[0]
            offset += 10
            
            # Power factor
            msg.power_factor_total = struct.unpack("<h", data[offset:offset+2])[0] / 1000.0
            offset += 8
            
            # Voltage
            msg.voltage_l1 = struct.unpack("<H", data[offset:offset+2])[0] / 100.0
            msg.voltage_l2 = struct.unpack("<H", data[offset+2:offset+4])[0] / 100.0
            msg.voltage_l3 = struct.unpack("<H", data[offset+4:offset+6])[0] / 100.0
            offset += 6
            
            # Current
            msg.current_n = struct.unpack("<H", data[offset:offset+2])[0] / 1000.0
            msg.current_l1 = struct.unpack("<H", data[offset+2:offset+4])[0] / 1000.0
            msg.current_l2 = struct.unpack("<H", data[offset+4:offset+6])[0] / 1000.0
            msg.current_l3 = struct.unpack("<H", data[offset+6:offset+8])[0] / 1000.0
            offset += 8
            
            # Frequency
            msg.frequency = struct.unpack("<H", data[offset:offset+2])[0] / 100.0
            offset += 2

            # Temperature (/10 for C)
            if len(data) > offset + 1:
                msg.temperature = struct.unpack("<h", data[offset:offset+2])[0] / 10.0
                offset += 2

            # EMM state registers
            if len(data) >= offset + 4:
                msg.emm_state_0 = struct.unpack("<H", data[offset:offset+2])[0]
                msg.emm_state_1 = struct.unpack("<H", data[offset+2:offset+4])[0]
        
        return msg
    
    def _decode_temperature(self, data: bytes, timestamp: datetime) -> TemperatureMessage:
        """Decode TEMPERATURE message (Type 5)"""
        msg = TemperatureMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 4:
            msg.temp1_raw = struct.unpack("<H", data[0:2])[0]
            msg.temp2_raw = struct.unpack("<H", data[2:4])[0]
            msg.temp1_celsius = self._ntc_to_celsius(msg.temp1_raw)
            msg.temp2_celsius = self._ntc_to_celsius(msg.temp2_raw)
        
        if len(data) >= 6:
            msg.temp_extended_count = struct.unpack("<H", data[4:6])[0]
            offset = 6
            for i in range(min(msg.temp_extended_count, 8)):  # Max 8 extended sensors
                if offset + 2 <= len(data):
                    raw = struct.unpack("<H", data[offset:offset+2])[0]
                    msg.temp_extended_raw.append(raw)
                    msg.temp_extended_celsius.append(self._ntc_to_celsius(raw))
                    offset += 2
        
        return msg
    
    def _decode_debug(self, data: bytes, timestamp: datetime) -> DebugMessage:
        """Decode DEBUG message (Type 6)"""
        msg = DebugMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        msg.debug_data = data
        
        # Try to decode as string
        try:
            msg.debug_string = data.decode('ascii', errors='replace').strip('\x00')
        except:
            msg.debug_string = ""
        
        return msg
    
    def _decode_command(self, data: bytes, timestamp: datetime) -> CommandMessage:
        """Decode COMMAND message (Type 7)"""
        msg = CommandMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 5:
            msg.cont_en = data[0]
            msg.cont_en_name = CONT_EN_COMMANDS.get(msg.cont_en, f"UNKNOWN_{msg.cont_en}")
            
            msg.socket = data[1]
            msg.socket_name = SOCKET_LOCK_COMMANDS.get(msg.socket, f"UNKNOWN_{msg.socket}")
            
            msg.inputs = data[2]
            msg.weld_forcetrip = bool(msg.inputs & 0x01)
            msg.chp_out = bool(msg.inputs & 0x02)
            msg.start_bootloader = bool(msg.inputs & 0x04)
            msg.eol_test_mode = bool(msg.inputs & 0x08)
            msg.enable_rocof = bool(msg.inputs & 0x10)
            
            msg.max_current_A = data[3]
            
            msg.phase_map = data[4]
            msg.phase_map_name = PHASE_MAP_CODES.get(msg.phase_map, f"UNKNOWN_{msg.phase_map}")
        
        return msg
    
    def _decode_rt_config(self, data: bytes, timestamp: datetime) -> RTConfigMessage:
        """Decode RT_CONFIG message (Type 8)"""
        msg = RTConfigMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 20:
            msg.voltage_min = struct.unpack("<H", data[0:2])[0]
            msg.voltage_max = struct.unpack("<H", data[2:4])[0]
            msg.frequency_min = struct.unpack("<H", data[4:6])[0]
            msg.frequency_max = struct.unpack("<H", data[6:8])[0]
            msg.current_limit = data[8]
            msg.rocof_limit = struct.unpack("<H", data[9:11])[0]
            msg.voltage_trip_time = struct.unpack("<H", data[11:13])[0]
            msg.frequency_trip_time = struct.unpack("<H", data[13:15])[0]
            msg.reconnect_time = struct.unpack("<H", data[15:17])[0]
            
            if len(data) >= 18:
                flags = data[17]
                msg.enable_rocof = bool(flags & 0x01)
                msg.enable_overvoltage_10min = bool(flags & 0x02)
        
        return msg
    
    def _decode_nvm_info(self, data: bytes, timestamp: datetime) -> NVMInfoMessage:
        """Decode NVM_INFO message (Type 9)"""
        msg = NVMInfoMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 32:
            msg.nvm_version = struct.unpack("<H", data[0:2])[0]
            msg.serial_number = data[2:17].decode('ascii', errors='ignore').strip('\x00')
            msg.calibration_date = data[17:27].decode('ascii', errors='ignore').strip('\x00')
            
            if len(data) >= 31:
                flags = data[30]
                msg.nvm_valid = bool(flags & 0x01)
                msg.calibrated = bool(flags & 0x02)
        
        if len(data) >= 64:
            msg.hardware_version = data[32:42].decode('ascii', errors='ignore').strip('\x00')
            msg.production_date = data[42:52].decode('ascii', errors='ignore').strip('\x00')
        
        return msg
    
    def _decode_pen_info(self, data: bytes, timestamp: datetime) -> PENInfoMessage:
        """Decode PEN_INFO message (Type 10)"""
        msg = PENInfoMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 24:
            msg.pen_type = struct.unpack("<I", data[0:4])[0]
            msg.pen_type_name = PEN_MONITOR_TYPES.get(msg.pen_type, f"UNKNOWN_{msg.pen_type}")
            msg.stpm3x_voltage_factor = struct.unpack("<I", data[4:8])[0]
            msg.stpm3x_current_factor = struct.unpack("<I", data[8:12])[0]
            msg.stpm3x_current_ne = struct.unpack("<I", data[12:16])[0]
            msg.stpm3x_voltage_ne = struct.unpack("<I", data[16:20])[0]
            msg.voltage_l_mv = struct.unpack("<I", data[20:24])[0]
            
            # Calculate human-readable values
            msg.current_ne_ma = msg.stpm3x_current_ne / 1000.0
            msg.voltage_ne_mv = msg.stpm3x_voltage_ne
            msg.voltage_l_v = msg.voltage_l_mv / 1000.0
        
        return msg
    
    def _decode_tic_data(self, data: bytes, timestamp: datetime) -> TICDataMessage:
        """Decode TIC_DATA message (Type 11)"""
        msg = TICDataMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 4:
            msg.frame_mode = data[0]
            msg.frame_mode_name = TIC_FRAME_MODES.get(msg.frame_mode, f"UNKNOWN_{msg.frame_mode}")
            msg.frame_type = data[1]
            msg.frame_type_name = TIC_FRAME_TYPES.get(msg.frame_type, f"UNKNOWN_{msg.frame_type}")
            msg.frame_idr = data[2]
        
        # Parse based on frame mode
        # This is a simplified parser - full TIC parsing is complex
        if len(data) >= 32:
            offset = 4
            # Try to extract common fields
            if msg.frame_mode == 2:  # Historical
                if len(data) >= offset + 12:
                    msg.adco = data[offset:offset+12].decode('ascii', errors='ignore').strip('\x00')
                    offset += 12
                if len(data) >= offset + 4:
                    msg.base = struct.unpack("<I", data[offset:offset+4])[0]
            elif msg.frame_mode == 1:  # Standard
                if len(data) >= offset + 4:
                    msg.east = struct.unpack("<I", data[offset:offset+4])[0]
                    offset += 4
                if len(data) >= offset + 4:
                    msg.sinsts = struct.unpack("<I", data[offset:offset+4])[0]
        
        return msg
    
    def _decode_calib_status(self, data: bytes, timestamp: datetime) -> CalibrationStatusMessage:
        """Decode CALIBRATION_STATUS_PB message (Type 12)"""
        msg = CalibrationStatusMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 3:
            msg.status = data[0]
            msg.status_name = CALIBRATION_STATUS.get(msg.status, f"UNKNOWN_{msg.status}")
            msg.progress = data[1]
            msg.error_code = data[2]
        
        return msg
    
    def _decode_calib_avg(self, data: bytes, timestamp: datetime) -> CalibrationAverageDataMessage:
        """Decode CALIBRATION_AVERAGE_DATA message (Type 13)"""
        msg = CalibrationAverageDataMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 32:
            msg.avg_voltage_l1 = struct.unpack("<H", data[0:2])[0] / 100.0
            msg.avg_voltage_l2 = struct.unpack("<H", data[2:4])[0] / 100.0
            msg.avg_voltage_l3 = struct.unpack("<H", data[4:6])[0] / 100.0
            msg.avg_current_l1 = struct.unpack("<H", data[6:8])[0] / 1000.0
            msg.avg_current_l2 = struct.unpack("<H", data[8:10])[0] / 1000.0
            msg.avg_current_l3 = struct.unpack("<H", data[10:12])[0] / 1000.0
            msg.avg_power_l1 = struct.unpack("<i", data[12:16])[0]
            msg.avg_power_l2 = struct.unpack("<i", data[16:20])[0]
            msg.avg_power_l3 = struct.unpack("<i", data[20:24])[0]
            msg.avg_frequency = struct.unpack("<H", data[24:26])[0] / 100.0
            msg.sample_count = struct.unpack("<H", data[26:28])[0]
        
        return msg
    
    def _decode_calib_saved(self, data: bytes, timestamp: datetime) -> CalibrationSavedCoefsMessage:
        """Decode CALIBRATION_SAVED_COEFS message (Type 14)"""
        msg = CalibrationSavedCoefsMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 14:
            flags = data[0]
            msg.coefs_valid = bool(flags & 0x01)
            msg.voltage_gain_l1 = struct.unpack("<H", data[2:4])[0]
            msg.voltage_gain_l2 = struct.unpack("<H", data[4:6])[0]
            msg.voltage_gain_l3 = struct.unpack("<H", data[6:8])[0]
            msg.current_gain_l1 = struct.unpack("<H", data[8:10])[0]
            msg.current_gain_l2 = struct.unpack("<H", data[10:12])[0]
            msg.current_gain_l3 = struct.unpack("<H", data[12:14])[0]
        
        return msg
    
    def _decode_gridcodes(self, data: bytes, timestamp: datetime) -> GridcodesParametersMessage:
        """Decode GRIDCODES_PARAMETERS message (Type 17)"""
        msg = GridcodesParametersMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 24:
            msg.v_min_disconnect = struct.unpack("<H", data[0:2])[0]
            msg.v_max_disconnect = struct.unpack("<H", data[2:4])[0]
            msg.v_min_reconnect = struct.unpack("<H", data[4:6])[0]
            msg.v_max_reconnect = struct.unpack("<H", data[6:8])[0]
            msg.f_min_disconnect = struct.unpack("<H", data[8:10])[0]
            msg.f_max_disconnect = struct.unpack("<H", data[10:12])[0]
            msg.f_min_reconnect = struct.unpack("<H", data[12:14])[0]
            msg.f_max_reconnect = struct.unpack("<H", data[14:16])[0]
            msg.rocof_limit = struct.unpack("<H", data[16:18])[0]
            msg.v_trip_time = struct.unpack("<H", data[18:20])[0]
            msg.f_trip_time = struct.unpack("<H", data[20:22])[0]
            msg.reconnect_time = struct.unpack("<H", data[22:24])[0]
        
        return msg
    
    def _decode_gridcodes_disc(self, data: bytes, timestamp: datetime) -> GridcodesDisconnectParametersMessage:
        """Decode GRIDCODES_DISCONNECT_PARAMETERS message (Type 18)"""
        msg = GridcodesDisconnectParametersMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 8:
            msg.overvoltage_10min_limit = struct.unpack("<H", data[0:2])[0]
            msg.overvoltage_10min_time = struct.unpack("<H", data[2:4])[0]
            flags = data[4]
            msg.rocof_enabled = bool(flags & 0x01)
            msg.vector_shift_enabled = bool(flags & 0x02)
            msg.vector_shift_limit = data[5]
        
        return msg
    
    def _decode_mb_watchdog(self, data: bytes, timestamp: datetime) -> MBWatchdogMessage:
        """Decode MB_WATCHDOG message (Type 19)"""
        msg = MBWatchdogMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 2:
            msg.command = data[0]
            msg.command_name = MB_WATCHDOG_COMMANDS.get(msg.command, f"UNKNOWN_{msg.command}")
            msg.timeout_seconds = data[1]
        
        return msg
    
    def _decode_service_cmd(self, data: bytes, timestamp: datetime) -> ServiceCommandMessage:
        """Decode SERVICE_COMMAND message (Type 20)"""
        msg = ServiceCommandMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 2:
            msg.command = data[0]
            msg.command_name = SERVICE_COMMANDS.get(msg.command, f"UNKNOWN_{msg.command}")
            msg.parameter = data[1] if len(data) > 1 else 0
        
        return msg
    
    def _decode_calib_cmd(self, data: bytes, timestamp: datetime) -> CalibrationCommandMessage:
        """Decode CALIBRATION_COMMAND message (Type 15)"""
        msg = CalibrationCommandMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 4:
            msg.command = data[0]
            msg.command_name = CALIBRATION_COMMANDS.get(msg.command, f"UNKNOWN_{msg.command}")
            msg.phase = data[1]
            msg.reference_value = struct.unpack("<H", data[2:4])[0]
        
        return msg
    
    def _decode_calib_new_coefs(self, data: bytes, timestamp: datetime) -> CalibrationNewCoefsMessage:
        """Decode CALIBRATION_NEW_COEFS message (Type 16)"""
        msg = CalibrationNewCoefsMessage()
        msg.timestamp_ms = timestamp
        msg.raw_hex = data.hex()
        
        if len(data) >= 18:
            msg.voltage_gain_l1 = struct.unpack("<H", data[0:2])[0]
            msg.voltage_gain_l2 = struct.unpack("<H", data[2:4])[0]
            msg.voltage_gain_l3 = struct.unpack("<H", data[4:6])[0]
            msg.current_gain_l1 = struct.unpack("<H", data[6:8])[0]
            msg.current_gain_l2 = struct.unpack("<H", data[8:10])[0]
            msg.current_gain_l3 = struct.unpack("<H", data[10:12])[0]
            msg.power_offset_l1 = struct.unpack("<h", data[12:14])[0]
            msg.power_offset_l2 = struct.unpack("<h", data[14:16])[0]
            msg.power_offset_l3 = struct.unpack("<h", data[16:18])[0]
        
        return msg
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _ntc_to_celsius(self, raw: int) -> float:
        """Convert NTC raw ADC value to Celsius
        
        Simulation uses: raw = 4000 - temp * 50
        So: temp = (4000 - raw) / 50
        
        Real NTC 10K B3977 would use Steinhart-Hart equation,
        but we match the simulation formula for consistency.
        """
        if raw == 0 or raw >= 0xFFFF:
            return 0.0
        
        # Match simulation encoding: raw = 4000 - temp * 50
        # Inverse: temp = (4000 - raw) / 50
        temp = (4000 - raw) / 50.0
        
        # Clamp to reasonable range
        return max(-20.0, min(150.0, temp))
    
    def get_stats(self):
        """Get decoder statistics"""
        return self.stats.copy()


# =============================================================================
# Change Detection
# =============================================================================

def detect_changes(old_status: Optional[StatusMessage], new_status: StatusMessage) -> List[dict]:
    """Detect changes between two status messages"""
    changes = []
    
    if old_status is None:
        return [{"field": "INITIAL", "old": None, "new": "First message"}]
    
    # FSM state
    if old_status.fsm_state != new_status.fsm_state:
        changes.append({
            "field": "fsm_state",
            "old": old_status.fsm_state_name,
            "new": new_status.fsm_state_name,
            "important": True,
        })
    
    # Fault code
    if old_status.fault_code != new_status.fault_code:
        changes.append({
            "field": "fault_code",
            "old": f"{old_status.fault_code} ({old_status.fault_code_name})",
            "new": f"{new_status.fault_code} ({new_status.fault_code_name})",
            "important": new_status.fault_code != 0,
            "severity": new_status.fault_severity,
        })
    
    # Fault bits
    if old_status.faults_raw != new_status.faults_raw:
        old_bits = set(old_status.faults_active)
        new_bits = set(new_status.faults_active)
        
        added = new_bits - old_bits
        removed = old_bits - new_bits
        
        if added:
            changes.append({
                "field": "faults_active",
                "old": None,
                "new": f"SET: {', '.join(added)}",
                "important": True,
            })
        if removed:
            changes.append({
                "field": "faults_cleared",
                "old": f"CLEARED: {', '.join(removed)}",
                "new": None,
                "important": False,
            })
    
    # Contactors
    if old_status.contactors_l1_n != new_status.contactors_l1_n:
        changes.append({
            "field": "contactors_l1_n",
            "old": "ON" if old_status.contactors_l1_n else "OFF",
            "new": "ON" if new_status.contactors_l1_n else "OFF",
            "important": True,
        })
    
    if old_status.contactors_l2_l3 != new_status.contactors_l2_l3:
        changes.append({
            "field": "contactors_l2_l3",
            "old": "ON" if old_status.contactors_l2_l3 else "OFF",
            "new": "ON" if new_status.contactors_l2_l3 else "OFF",
            "important": True,
        })
    
    # Socket lock
    if old_status.socket_lock_state != new_status.socket_lock_state:
        changes.append({
            "field": "socket_lock",
            "old": old_status.socket_lock_state_name,
            "new": new_status.socket_lock_state_name,
            "important": True,
        })
    
    # Supercap voltage
    voltage_delta = new_status.supercap_voltage - old_status.supercap_voltage
    if abs(voltage_delta) > 0.5:
        changes.append({
            "field": "supercap_voltage",
            "old": f"{old_status.supercap_voltage:.1f}V",
            "new": f"{new_status.supercap_voltage:.1f}V",
            "delta": voltage_delta,
            "important": new_status.supercap_voltage < LIMITS["supercap_warning"],
        })
    
    # IMD state
    if old_status.imd_state != new_status.imd_state:
        changes.append({
            "field": "imd_state",
            "old": old_status.imd_state_name,
            "new": new_status.imd_state_name,
            "important": new_status.imd_state >= 2,  # Warning or worse
        })
    
    # Proximity
    if old_status.proximity != new_status.proximity:
        changes.append({
            "field": "proximity",
            "old": old_status.proximity_name,
            "new": new_status.proximity_name,
            "important": True,
        })
    
    return changes
