"""
PowerBox Diagnostic Sniffer - Constants and Fault Code Definitions
Based on pb_fault_codes.yaml and pb_msg_info.h
"""

# =============================================================================
# SLIP Protocol Constants
# =============================================================================
SLIP_END = 0xC0
SLIP_ESC = 0xDB
SLIP_ESC_END = 0xDC
SLIP_ESC_ESC = 0xDD

# =============================================================================
# Serial Configuration
# =============================================================================
BAUDRATE = 9600
BYTESIZE = 8
PARITY = 'N'
STOPBITS = 1

# =============================================================================
# TLV Message Types (Host Interface) - from host_if.h
# =============================================================================
class MessageType:
    VERSION = 0                          # PB → EVIC: Firmware version info
    STATUS = 1                           # PB → EVIC: State, faults, I/O (~100ms)
    METER_INFO = 2                       # PB → EVIC: Meter type and config
    METER_COEFS = 3                      # PB → EVIC: Calibration coefficients
    METER_LIVE_DATA = 4                  # PB → EVIC: Live V/I/P/F readings
    TEMPERATURE = 5                      # PB → EVIC: Temperature sensors
    DEBUG = 6                            # PB → EVIC: Debug strings
    COMMAND = 7                          # EVIC → PB: Control commands
    RT_CONFIG = 8                        # Bidirectional: Runtime configuration
    NVM_INFO = 9                         # PB → EVIC: EEPROM/NVM data
    PEN_INFO = 10                        # PB → EVIC: PE-N monitor status
    TIC_DATA = 11                        # PB → EVIC: French meter (TIC) data
    CALIBRATION_STATUS_PB = 12           # PB → EVIC: Calibration status
    CALIBRATION_AVERAGE_DATA = 13        # PB → EVIC: Calibration averages
    CALIBRATION_SAVED_COEFS = 14         # PB → EVIC: Saved calibration
    CALIBRATION_COMMAND = 15             # EVIC → PB: Calibration commands
    CALIBRATION_NEW_COEFS = 16           # EVIC → PB: New calibration values
    GRIDCODES_PARAMETERS = 17            # Bidirectional: Grid code limits
    GRIDCODES_DISCONNECT_PARAMETERS = 18 # Bidirectional: Disconnect params
    MB_WATCHDOG = 19                     # EVIC → PB: Mainboard watchdog
    SERVICE_COMMAND = 20                 # EVIC → PB: Service commands

MESSAGE_TYPE_NAMES = {
    0: "VERSION",
    1: "STATUS",
    2: "METER_INFO",
    3: "METER_COEFS",
    4: "METER_LIVE_DATA",
    5: "TEMPERATURE",
    6: "DEBUG",
    7: "COMMAND",
    8: "RT_CONFIG",
    9: "NVM_INFO",
    10: "PEN_INFO",
    11: "TIC_DATA",
    12: "CALIBRATION_STATUS_PB",
    13: "CALIBRATION_AVERAGE_DATA",
    14: "CALIBRATION_SAVED_COEFS",
    15: "CALIBRATION_COMMAND",
    16: "CALIBRATION_NEW_COEFS",
    17: "GRIDCODES_PARAMETERS",
    18: "GRIDCODES_DISCONNECT_PARAMETERS",
    19: "MB_WATCHDOG",
    20: "SERVICE_COMMAND",
}

# =============================================================================
# Fault Codes (from pb_fault_codes.yaml)
# =============================================================================
FAULT_CODES = {
    0: "NO_FAULT",
    1: "BENDER_ERROR",
    2: "BENDER_FAULT_1",
    3: "BENDER_FAULT_2",
    4: "OVERTEMPERATURE_1",
    5: "OVERTEMPERATURE_2",
    6: "HARD_OVERCURRENT",
    7: "OVERVOLTAGE",
    8: "UNDERVOLTAGE",
    9: "HIGH_FREQUENCY",
    10: "LOW_FREQUENCY",
    11: "GROUND_FAULT",
    12: "CT_RCM_FAULT",
    13: "PROXIMITY",
    14: "PHASE_2_AND_3_MISSING",
    15: "PHASE_SEQUENCE_ERROR",
    16: "CONTACTORS_WELDED",
    17: "CODE_INTEGRITY_FAULT",
    18: "METER_FAULT",
    19: "IMMEDIATE_BENDER_ERROR",
    20: "IMMEDIATE_BENDER_FAULT_1",
    21: "IMMEDIATE_BENDER_FAULT_2",
    22: "IDLE_CURRENT",
    23: "UNEXPECTED_MAIN_RELAY_ENABLE",
    24: "UNEXPECTED_AUX_RELAY_ENABLE",
    25: "UNEXPECTED_FAULT_RESET",
    26: "INVALID_PROXIMITY",
    27: "PHASE_2_MISSING",
    28: "PHASE_3_MISSING",
    29: "MAIN_RELAY1_STUCK_OPEN",
    30: "MAIN_RELAY2_STUCK_OPEN",
    31: "MAIN_RELAY1_STUCK_CLOSED",
    32: "MAIN_RELAY2_STUCK_CLOSED",
    33: "SOFT_OVERCURRENT",
    34: "HOST_COMMAND_TIMEOUT",
    35: "MAIN_3_PHASE_MODE_NOT_AVAILABLE",
    36: "INVALID_HARD_CURRENT_LIMIT",
    37: "POWER_FAILURE",
    38: "BENDER_INIT_ERROR",
    39: "BENDER_SELF_TEST_ERROR",
    40: "MAIN_RELAYS_STUCK_OPEN",
    41: "LOW_TEMP_FAULT_1",
    42: "LOW_TEMP_FAULT_2",
    43: "EARTH_RELAY_STUCK_OPEN",
    44: "EARTH_RELAY_STUCK_CLOSED",
    45: "OVERTEMPERATURE_3",
    46: "LOW_TEMP_FAULT_3",
    47: "RELAY_FULL_VOLTAGE_FAULT",
    48: "RELAY_HOLD_VOLTAGE_FAULT",
    49: "CT_TEST_FAULT",
    50: "VARIANT_SOCKET_FAULT",
    51: "OVERTEMPERATURE_4",
    52: "LOW_TEMP_FAULT_4",
    53: "NVM_DATA_FAULT",
    54: "PEN_ERROR",
    55: "PEN_FAULT",
    56: "NE_FAULT",
    57: "LOCK_TEST_FAULT",
    58: "CONTACTORS_ERROR",
    59: "INVALID_SERIAL_NUMBER",
    60: "METER_CONFIGURATION_RESET_FAULT",
    61: "ROCOF_FAULT",
    62: "OVERVOLTAGE_10_MIN",
    63: "PHASE_B_OR_C_DETECTED_IN_SINGLE_PHASE_MODE",
    64: "GRIDCODE_CONFIG_FAULT",
    65: "MC2_COMMUNICATION_FAULT",
    66: "MC2_FAULT",
    67: "MC2_ENABLE_FAULT",
    68: "MC2_METER_FAULT",
    69: "MC2_ENABLE_MISMATCH",
    70: "MC2_OVERVOLTAGE",
    71: "MC2_UNDERVOLTAGE",
    72: "MC2_HIGH_FREQUENCY",
    73: "MC2_LOW_FREQUENCY",
    74: "MC2_ROCOF_FAULT",
    75: "MC2_OVERVOLTAGE_10_MIN",
    76: "MC2_CONTACTORS_WELDED",
    77: "MC2_CONTACTORS_FAILED_OPEN",
    78: "RESERVED_78",
    79: "MC2_HIGH_TEMPERATURE_FAULT",
    80: "MC2_LOW_TEMPERATURE_FAULT",
}

# Fault severity levels
FAULT_SEVERITY = {
    "CRITICAL": [6, 7, 8, 11, 12, 16, 37, 40, 43, 44, 65, 66, 69, 76, 77],  # Immediate safety
    "HIGH": [1, 2, 3, 4, 5, 9, 10, 19, 20, 21, 33, 38, 39, 54, 55, 56, 61, 70, 71, 72, 73, 74, 79, 80],
    "MEDIUM": [14, 15, 17, 18, 22, 27, 28, 29, 30, 31, 32, 34, 41, 42, 45, 46, 47, 48, 49, 50, 51, 52, 53, 57, 58, 60, 62, 63, 64, 67, 68, 75],
    "LOW": [13, 23, 24, 25, 26, 35, 36, 59],
    "NONE": [0],
}

def get_fault_severity(fault_code):
    """Get severity level for a fault code"""
    for severity, codes in FAULT_SEVERITY.items():
        if fault_code in codes:
            return severity
    return "UNKNOWN"

# =============================================================================
# Fault Bit Definitions (32 bits)
# =============================================================================
FAULT_BITS = {
    0: "rcm_error",
    1: "rcm_fault_1",
    2: "rcm_fault_2",
    3: "ct_rcm_fault",
    4: "meter_fault",
    5: "meter_undervoltage",
    6: "meter_overvoltage",
    7: "meter_hard_overcurrent",
    8: "meter_soft_overcurrent",
    9: "meter_idle_current",
    10: "meter_grid_freq_high",
    11: "meter_grid_freq_low",
    12: "phase_sequence_error",
    13: "earth_fault",
    14: "power_cycle",
    15: "fuse_fault",
    16: "overtemperature1",
    17: "overtemperature2",
    18: "host_command_timeout",
    19: "power_fail_warning",
    20: "power_fail_fault",
    21: "phase_b_loss",
    22: "phase_c_loss",
    23: "switch_error",
    24: "low_temp_fault1",
    25: "low_temp_fault2",
    26: "user_button_stuck",
    27: "rt_config",
    28: "pen_fault",
    29: "ne_fault",
    30: "pen_error",
    31: "reserved1",
}

# =============================================================================
# FSM States
# =============================================================================
FSM_STATES = {
    0: "INIT",
    1: "IMD_INIT",
    2: "IMD_SELF_TEST",
    3: "NORM",
    4: "CHARGING_MAIN",
    5: "CHARGING_AUX",
    6: "WELD_DETECT",
    7: "WAIT_NORM",
    8: "FAULT",
    9: "PAUSE",
    10: "USER_RESETTABLE_FAULT",
    11: "NON_RECOVERABLE_FAULT",
    12: "IMD_METERS_TESTS",
    13: "RT_CALIBRATION",
}

# =============================================================================
# Contactor Enable Commands
# =============================================================================
CONT_EN_COMMANDS = {
    0: "DISABLE",
    1: "ENABLE_MAIN_1_PHASE",
    2: "ENABLE_MAIN_3_PHASE",
    3: "ENABLE_AUX",
    4: "PREPARE",
}

# =============================================================================
# Socket Lock States (from pb_socket_lock.h)
# =============================================================================
SOCKET_LOCK_STATES = {
    0: "LOCKED",
    1: "UNLOCKED",
    2: "LOCKING",
    3: "UNLOCKING",
    4: "UNKNOWN",
    5: "ERROR",
    6: "TEST",
}

SOCKET_LOCK_COMMANDS = {
    0: "NONE",
    1: "LOCK",
    2: "UNLOCK",
    3: "FORCE_LOCK",
    4: "FORCE_UNLOCK",
}

# =============================================================================
# Proximity States (from proximity.h)
# =============================================================================
PROXIMITY_STATES = {
    0: "NOT_PRESENT",
    1: "DISCONNECTED",
    2: "R1500_13A",
    3: "R680_20A",
    4: "R220_32A",
    5: "R100_63A_3P_OR_70A_1P",
    6: "SHORT",
    7: "INVALID",
}

# =============================================================================
# IMD States (from imd.h)
# =============================================================================
IMD_STATES = {
    0: "INIT",
    1: "INIT_FAILED",
    2: "OK",
    3: "ERROR",
    4: "FAULT_1",
    5: "FAULT_2",
    6: "SELF_TEST",
    7: "SELF_TEST_ERROR",
    8: "OFF",
}

# =============================================================================
# Phase Map Codes
# =============================================================================
PHASE_MAP_CODES = {
    0: "NONE",
    1: "ABC_123",
    2: "ABC_132",
    3: "ABC_213",
    4: "ABC_231",
    5: "ABC_312",
    6: "ABC_321",
}

# =============================================================================
# Meter Types
# =============================================================================
METER_TYPES = {
    0: "UNDEFINED_0",
    1: "STPM34TR",
    2: "ATM90E32AS",
    3: "ATM90E32AS_V2",
    4: "SDM72D",
    5: "SDM230M",
    6: "ATM90E32AS_V3",
    7: "UNKNOWN",
}

# =============================================================================
# Electrical Limits (for highlighting anomalies)
# =============================================================================
LIMITS = {
    "voltage_min": 207,  # V
    "voltage_max": 253,  # V
    "voltage_loss": 50,  # V
    "frequency_min": 49.5,  # Hz
    "frequency_max": 50.5,  # Hz
    "supercap_min": 18.0,  # V
    "supercap_warning": 22.0,  # V
    "supercap_max": 26.0,  # V
    "temp_warning": 60,  # °C
    "temp_max": 80,  # °C
    "temp_min": -10,  # °C
}

# =============================================================================
# Console Colors (ANSI escape codes)
# =============================================================================
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    
    @staticmethod
    def severity_color(severity):
        """Get color for fault severity"""
        colors = {
            "CRITICAL": Colors.BG_RED + Colors.WHITE + Colors.BOLD,
            "HIGH": Colors.RED + Colors.BOLD,
            "MEDIUM": Colors.YELLOW,
            "LOW": Colors.CYAN,
            "NONE": Colors.GREEN,
        }
        return colors.get(severity, Colors.WHITE)
