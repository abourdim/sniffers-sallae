#!/usr/bin/env python3
"""
PowerBox Diagnostic Sniffer - Main Application
Captures and decodes EVIC <-> Power Board communication

Usage:
    python -m core.sniffer --pb-port /dev/ttyUSB0 --evic-port /dev/ttyUSB1
    python -m core.sniffer --simulate  # Run with simulated data for testing
"""

import argparse
import sys
import os
import time
import threading
import signal
from datetime import datetime
from typing import Optional

# Add parent directory to path for imports when run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.constants import BAUDRATE, Colors
from core.slip_decoder import SLIPDecoder
from core.message_decoder import MessageDecoder, detect_changes
from core.statistics_engine import StatisticsEngine
from ui.console_logger import ConsoleOutput, FileLogger
from tools.report_generator import ReportGenerator


class PowerBoxSniffer:
    """
    Main sniffer application
    Captures communication between EVIC and Power Board
    """
    
    def __init__(self, pb_port: str = None, evic_port: str = None,
                 verbosity: int = 1, log_path: str = None, simulate: bool = False,
                 websocket: bool = False, ws_port: int = 8765, scenario: str = None):
        """
        Initialize sniffer
        
        Args:
            pb_port: Serial port for Power Board TX line (PB -> EVIC)
            evic_port: Serial port for EVIC TX line (EVIC -> PB)
            verbosity: Console verbosity level (0-3)
            log_path: Base path for log files
            simulate: Run in simulation mode with fake data
            websocket: Enable WebSocket server for real-time dashboard
            ws_port: WebSocket server port
            scenario: Simulation scenario name
        """
        self.pb_port = pb_port
        self.evic_port = evic_port
        self.simulate = simulate
        self.websocket_enabled = websocket
        self.ws_port = ws_port
        self.scenario = scenario
        
        # Initialize components
        self.pb_decoder = SLIPDecoder()
        self.evic_decoder = SLIPDecoder()
        self.message_decoder = MessageDecoder()
        self.stats_engine = StatisticsEngine()
        self.console = ConsoleOutput(verbosity=verbosity)
        self.file_logger = FileLogger(base_path=log_path)
        self.report_generator = ReportGenerator(self.stats_engine)
        
        # WebSocket server (optional)
        self.ws_server = None
        self.http_server = None
        
        # Serial ports (initialized in start())
        self.pb_serial = None
        self.evic_serial = None
        
        # Control flags
        self.running = False
        self.paused = False
        
        # Last status for change detection
        self.last_status = None
        
        # Lock for thread-safe access to shared state in _process_data
        self._process_lock = threading.Lock()
    
    def start(self):
        """Start the sniffer"""
        self.running = True
        
        self.console.print_header()
        
        # Start WebSocket server if enabled
        if self.websocket_enabled:
            self._start_websocket_server()
        
        if self.simulate:
            print(f"  Mode: {Colors.YELLOW}SIMULATION{Colors.RESET}")
            print()
            self._run_simulation()
        else:
            print(f"  PB Port:   {self.pb_port}")
            print(f"  EVIC Port: {self.evic_port}")
            print()
            self._run_capture()
    
    def _start_websocket_server(self):
        """Start WebSocket server for real-time dashboard"""
        try:
            from ui.websocket_server import WebSocketServer, DashboardHTTPServer
            
            sniffer_config = {
                "mode": "simulation" if self.simulate else "hardware",
                "pb_port": self.pb_port,
                "evic_port": self.evic_port,
                "scenario": self.scenario,
                "ws_port": self.ws_port,
            }
            self.ws_server = WebSocketServer(port=self.ws_port, sniffer_config=sniffer_config)
            if self.ws_server.start():
                self.http_server = DashboardHTTPServer(port=self.ws_port + 1, ws_port=self.ws_port)
                self.http_server.start()
                print(f"  {Colors.GREEN}Dashboard ready!{Colors.RESET}")
            else:
                print(f"  {Colors.YELLOW}WebSocket server failed to start{Colors.RESET}")
                self.ws_server = None
        except ImportError as e:
            print(f"  {Colors.YELLOW}WebSocket not available: pip install websockets{Colors.RESET}")
            self.ws_server = None
    
    def stop(self):
        """Stop the sniffer"""
        self.running = False
        
        # Stop WebSocket server
        if self.ws_server:
            self.ws_server.stop()
        if self.http_server:
            self.http_server.stop()
        
        # Close serial ports
        if self.pb_serial:
            self.pb_serial.close()
        if self.evic_serial:
            self.evic_serial.close()
        
        # Write summary
        stats = self.stats_engine.get_summary()
        self.file_logger.log_summary(stats)
        self.console.print_stats_banner(stats)
        
        print()
        print(f"Log files saved:")
        paths = self.file_logger.get_paths()
        print(f"  {paths['log']}")
        print(f"  {paths['csv']}")
    
    def generate_report(self) -> str:
        """Generate HTML report"""
        report_path = self.report_generator.generate()
        print(f"\nReport generated: {report_path}")
        return report_path
    
    def _run_capture(self):
        """Run actual serial capture"""
        try:
            import serial
        except ImportError:
            print(f"{Colors.RED}ERROR: pyserial not installed{Colors.RESET}")
            print("Install with: pip install pyserial")
            sys.exit(1)
        
        # Open serial ports
        try:
            self.pb_serial = serial.Serial(
                port=self.pb_port,
                baudrate=BAUDRATE,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=0.1
            )
            print(f"  Opened PB port: {self.pb_port}")
        except Exception as e:
            print(f"{Colors.RED}ERROR opening PB port: {e}{Colors.RESET}")
            sys.exit(1)
        
        try:
            self.evic_serial = serial.Serial(
                port=self.evic_port,
                baudrate=BAUDRATE,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=0.1
            )
            print(f"  Opened EVIC port: {self.evic_port}")
        except Exception as e:
            print(f"{Colors.RED}ERROR opening EVIC port: {e}{Colors.RESET}")
            self.pb_serial.close()
            sys.exit(1)
        
        print()
        self.console.print_help()
        print()
        
        # Start reader threads
        pb_thread = threading.Thread(target=self._read_pb_port, daemon=True)
        evic_thread = threading.Thread(target=self._read_evic_port, daemon=True)
        
        pb_thread.start()
        evic_thread.start()
        
        # Main loop - handle keyboard input
        self._main_loop()
    
    def _read_pb_port(self):
        """Thread: Read from Power Board TX line"""
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
            
            try:
                data = self.pb_serial.read(64)
                if data:
                    self._process_data(data, "PB_TO_EVIC")
            except Exception as e:
                if self.running:
                    print(f"\n{Colors.RED}PB read error: {e}{Colors.RESET}")
    
    def _read_evic_port(self):
        """Thread: Read from EVIC TX line"""
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
            
            try:
                data = self.evic_serial.read(64)
                if data:
                    self._process_data(data, "EVIC_TO_PB")
            except Exception as e:
                if self.running:
                    print(f"\n{Colors.RED}EVIC read error: {e}{Colors.RESET}")
    
    def _process_data(self, data: bytes, direction: str):
        """Process received data (thread-safe)"""
        # Select appropriate decoder
        decoder = self.pb_decoder if direction == "PB_TO_EVIC" else self.evic_decoder
        
        # Decode SLIP frames
        frames = decoder.feed(data)
        
        with self._process_lock:
            for frame in frames:
                # Decode message
                decoded = self.message_decoder.decode(frame, direction)
                
                if decoded:
                    # Detect changes for STATUS messages
                    changes = None
                    if decoded.get("type") == "STATUS" and decoded.get("message"):
                        changes = detect_changes(self.last_status, decoded["message"])
                        self.last_status = decoded["message"]
                    
                    # Update statistics
                    self.stats_engine.update(decoded)
                    
                    # Console output
                    self.console.print_message(decoded, changes)
                    
                    # File logging
                    self.file_logger.log_message(decoded, changes)
                    
                    # WebSocket broadcast (real-time dashboard)
                    if self.ws_server:
                        crc_info = {
                            "received": decoded.get("crc_received", 0),
                            "calculated": decoded.get("crc_calculated", 0),
                            "valid": decoded.get("crc_valid", True)
                        }
                        
                        # Broadcast message data if available
                        if decoded.get("message"):
                            self.ws_server.broadcast(
                                decoded.get("type"),
                                decoded.get("message"),
                                direction,
                                crc_info=crc_info
                            )
                        # Also broadcast CRC errors (without message data)
                        elif not crc_info["valid"]:
                            self.ws_server.broadcast(
                                "CRC_ERROR",
                                {"error": decoded.get("error", "CRC mismatch")},
                                direction,
                                crc_info=crc_info
                            )
    
    def _run_simulation(self):
        """Run with simulated data for testing"""
        from core.slip_decoder import encode_slip_frame
        import struct
        import random
        
        print("Generating simulated traffic...")
        print()
        self.console.print_help()
        print()
        
        tick = 0
        
        # Load scenario
        if self.scenario:
            from tools.scenarios import get_scenario, print_scenarios
            scenario = get_scenario(self.scenario)
            if scenario:
                print(f"  Scenario: {Colors.CYAN}{scenario.name}{Colors.RESET}")
                print(f"  {scenario.description}")
                print(f"  Duration: {scenario.total_duration_str()}, Steps: {len(scenario.steps)}")
                if scenario.loop:
                    print(f"  {Colors.YELLOW}(Looping){Colors.RESET}")
                print()
                if scenario.steps:
                    print(f"  {Colors.GREEN}▶ [1/{len(scenario.steps)}] {scenario.steps[0].description}{Colors.RESET}")
            else:
                print(f"  {Colors.RED}Unknown scenario: {self.scenario}{Colors.RESET}")
                print_scenarios()
                return
        else:
            scenario = None
            print(f"  {Colors.YELLOW}No scenario - using random simulation{Colors.RESET}")
            print(f"  Tip: Use --scenario <name> for specific test cases")
        
        print()
        self.console.print_help()
        print()
        
        # Scenario state
        step_idx = 0
        step_start = time.time()
        step_elapsed = 0
        
        # Default values (used when no scenario)
        fsm_state = 1  # IDLE
        supercap = 24.5
        fault_code = 0
        faults = 0
        voltage = 230.0
        current = 0.0
        temp1 = 35.0
        temp2 = 33.0
        contactors_l1n = False
        contactors_l2l3 = False
        
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
            
            # Get values from scenario or use defaults
            if scenario and scenario.steps:
                step = scenario.steps[step_idx]
                step_elapsed = (time.time() - step_start) * 1000  # ms
                
                # Check if step is complete
                if step_elapsed >= step.duration_ms:
                    step_idx += 1
                    if step_idx >= len(scenario.steps):
                        if scenario.loop:
                            step_idx = 0
                            print(f"\n  {Colors.CYAN}━━━ Scenario looping ━━━{Colors.RESET}\n")
                        else:
                            print(f"\n  {Colors.GREEN}━━━ Scenario complete ━━━{Colors.RESET}\n")
                            break
                    step_start = time.time()
                    step = scenario.steps[step_idx]
                    if step.description:
                        # Color based on fault status
                        if step.fault_code != 0:
                            color = Colors.RED
                            icon = "⚠"
                        elif step.fsm_state == 5:  # CHARGING
                            color = Colors.GREEN
                            icon = "⚡"
                        else:
                            color = Colors.YELLOW
                            icon = "▶"
                        print(f"  {color}{icon} [{step_idx+1}/{len(scenario.steps)}] {step.description}{Colors.RESET}")
                
                # Apply step values
                fsm_state = step.fsm_state
                fault_code = step.fault_code
                supercap = step.supercap_voltage
                voltage = step.voltage_l1
                current = step.current
                temp1 = step.temp1
                temp2 = step.temp2
                contactors_l1n = step.contactors_l1n
                contactors_l2l3 = step.contactors_l2l3
                
                # Set fault bits based on fault code
                faults = self._fault_code_to_bits(fault_code)
            else:
                # Random simulation (old behavior)
                if random.random() < 0.02:  # Occasional state change
                    fsm_state = random.choice([1, 3, 4, 5, 6])
                if fsm_state == 5:  # Charging
                    current = 32.0
                    contactors_l1n = True
                    temp1 = min(60, temp1 + 0.1)
                else:
                    current = 0.0
                    contactors_l1n = False
                    temp1 = max(35, temp1 - 0.05)
            
            # Generate STATUS message
            status_data = self._generate_status_message(
                tick, fsm_state, int(supercap * 10), fault_code, faults,
                contactors_l1n, contactors_l2l3
            )
            status_frame = encode_slip_frame(status_data)
            self._process_data(status_frame, "PB_TO_EVIC")
            
            # Generate COMMAND message
            if random.random() < 0.3:
                cmd_data = self._generate_command_message(fsm_state)
                cmd_frame = encode_slip_frame(cmd_data)
                self._process_data(cmd_frame, "EVIC_TO_PB")
            
            # Generate METER message (more frequent when charging)
            meter_chance = 0.5 if fsm_state == 5 else 0.2
            if random.random() < meter_chance:
                meter_data = self._generate_meter_message_with_values(
                    voltage, current, temp1
                )
                meter_frame = encode_slip_frame(meter_data)
                self._process_data(meter_frame, "PB_TO_EVIC")
            
            # Generate TEMPERATURE message
            if random.random() < 0.1:
                temp_data = self._generate_temp_message(temp1, temp2)
                temp_frame = encode_slip_frame(temp_data)
                self._process_data(temp_frame, "PB_TO_EVIC")
            
            tick += 100
            time.sleep(0.1)
    
    def _fault_code_to_bits(self, fault_code: int) -> int:
        """Convert fault code to fault bits"""
        FAULT_BITS = {
            6: 0x00000080,   # HARD_OVERCURRENT -> meter_hard_overcurrent
            7: 0x00000040,   # OVERVOLTAGE -> meter_overvoltage
            8: 0x00000020,   # UNDERVOLTAGE -> meter_undervoltage
            11: 0x00002000,  # GROUND_FAULT -> earth_fault
            12: 0x00000008,  # CT_RCM_FAULT -> ct_rcm_fault
            16: 0x00000000,  # CONTACTORS_WELDED (no specific bit)
            37: 0x00100000,  # POWER_FAILURE -> power_fail_fault
            65: 0x00000000,  # MC2_COMMUNICATION (no specific bit)
        }
        return FAULT_BITS.get(fault_code, 0)
    
    def _generate_status_message(self, tick, fsm_state, supercap, fault_code, faults,
                                  contactors_l1n=False, contactors_l2l3=False):
        """Generate a simulated STATUS message"""
        import struct
        
        data = bytearray(26)
        data[0] = 0x01  # Type: STATUS
        data[1] = 24    # Length
        
        # Pack fields
        struct.pack_into("<I", data, 2, tick)  # tick
        data[6] = fsm_state  # fsm_state
        data[7] = 32  # hard_current_limit
        data[8] = 32  # soft_current_limit
        data[9] = 0   # aux_current_limit
        data[10] = supercap  # supercap_voltage (deciVolts)
        data[11] = 0x01  # socket locked
        data[12] = 0x04  # proximity 32A (R220_32A)
        data[13] = 0x81  # IMD normal, ready
        data[14] = 0    # rcm_value
        data[15] = 0    # host_command_inputs
        data[16] = 1    # host_command_cont_en
        data[17] = fault_code  # fault_code
        struct.pack_into("<I", data, 18, faults)  # faults
        data[22] = 0x02  # inputs: main_enable
        
        # outputs byte: bit1=L1N, bit2=L2L3
        outputs = 0
        if contactors_l1n:
            outputs |= 0x02
        if contactors_l2l3:
            outputs |= 0x04
        data[24] = outputs
        
        return bytes(data)
    
    def _generate_command_message(self, fsm_state):
        """Generate a simulated COMMAND message"""
        data = bytearray(7)
        data[0] = 0x07  # Type: COMMAND
        data[1] = 5     # Length
        data[2] = 1 if fsm_state >= 4 else 0  # cont_en
        data[3] = 1 if fsm_state >= 3 else 0  # socket lock
        data[4] = 0     # inputs
        data[5] = 32    # max_current
        data[6] = 1     # phase_map
        
        return bytes(data)
    
    def _generate_meter_message(self, fsm_state):
        """Generate a simulated METER message (v2 format)"""
        import struct
        import random
        
        # V2 format needs 86 bytes of data, but decoder checks >= 72
        # Use 88 bytes to be safe (2 header + 86 data)
        data = bytearray(88)
        data[0] = 0x04  # Type: METER_LIVE_DATA
        data[1] = 86    # Length (data bytes after header)
        
        voltage_raw = 23000 + random.randint(-200, 200)  # ~230V in centivolts
        current_raw = 30000 if fsm_state == 5 else 100   # ~30A or 0.1A in mA
        power = int(voltage_raw * current_raw / 1000000) if fsm_state == 5 else 0  # W
        
        # Data starts at byte 2 (after header)
        # Offset in data portion (not including header)
        
        # Bytes 0-31 (data offset 0-31): Energy - leave as zeros
        
        # Bytes 32-41: Power values (offset 32 in data)
        struct.pack_into("<h", data, 2+32, power)        # active_power_total
        struct.pack_into("<h", data, 2+34, power//3)     # active_power_l1
        struct.pack_into("<h", data, 2+36, power//3)     # active_power_l2
        struct.pack_into("<h", data, 2+38, power//3)     # active_power_l3
        # 2 bytes padding to make 10
        
        # Bytes 42-51: Reactive power (offset 42)
        struct.pack_into("<h", data, 2+42, 0)            # reactive_power_total
        # rest is padding
        
        # Bytes 52-61: Apparent power (offset 52)
        struct.pack_into("<H", data, 2+52, abs(power))   # apparent_power_total
        # rest is padding
        
        # Bytes 62-69: Power factor (offset 62)
        pf = 980 if fsm_state == 5 else 1000  # 0.98 or 1.0 (scaled *1000)
        struct.pack_into("<h", data, 2+62, pf)           # power_factor_total
        # rest is padding
        
        # Bytes 70-75: Voltage (offset 70) - in centivolts
        struct.pack_into("<H", data, 2+70, voltage_raw)  # voltage_l1
        struct.pack_into("<H", data, 2+72, voltage_raw)  # voltage_l2  
        struct.pack_into("<H", data, 2+74, voltage_raw)  # voltage_l3
        
        # Bytes 76-83: Current (offset 76) - in mA
        struct.pack_into("<H", data, 2+76, 0)            # current_n
        struct.pack_into("<H", data, 2+78, current_raw)  # current_l1
        struct.pack_into("<H", data, 2+80, current_raw)  # current_l2
        struct.pack_into("<H", data, 2+82, current_raw)  # current_l3
        
        # Bytes 84-85: Frequency (offset 84) - in centihertz
        struct.pack_into("<H", data, 2+84, 5000 + random.randint(-5, 5))  # 50.00Hz
        
        return bytes(data)
    
    def _generate_meter_message_with_values(self, voltage: float, current: float, temp: float):
        """Generate a METER message with specific values"""
        import struct
        import random
        
        data = bytearray(88)
        data[0] = 0x04  # Type: METER_LIVE_DATA
        data[1] = 86    # Length
        
        # Add small random noise
        voltage_raw = int(voltage * 100) + random.randint(-50, 50)  # centivolts
        current_raw = int(current * 1000) + random.randint(-100, 100)  # mA
        power = int(voltage * current) if current > 0 else 0
        
        # Power values (offset 32)
        struct.pack_into("<h", data, 2+32, power)
        struct.pack_into("<h", data, 2+34, power//3)
        struct.pack_into("<h", data, 2+36, power//3)
        struct.pack_into("<h", data, 2+38, power//3)
        
        # Reactive power (offset 42)
        struct.pack_into("<h", data, 2+42, 0)
        
        # Apparent power (offset 52)
        struct.pack_into("<H", data, 2+52, abs(power))
        
        # Power factor (offset 62)
        pf = 980 if current > 1 else 1000
        struct.pack_into("<h", data, 2+62, pf)
        
        # Voltage (offset 70) - centivolts
        struct.pack_into("<H", data, 2+70, voltage_raw)
        struct.pack_into("<H", data, 2+72, voltage_raw + random.randint(-20, 20))
        struct.pack_into("<H", data, 2+74, voltage_raw + random.randint(-20, 20))
        
        # Current (offset 76) - mA
        struct.pack_into("<H", data, 2+76, 0)  # neutral
        struct.pack_into("<H", data, 2+78, max(0, current_raw))
        struct.pack_into("<H", data, 2+80, max(0, current_raw + random.randint(-200, 200)))
        struct.pack_into("<H", data, 2+82, max(0, current_raw + random.randint(-200, 200)))
        
        # Frequency (offset 84) - centihertz
        struct.pack_into("<H", data, 2+84, 5000 + random.randint(-5, 5))
        
        return bytes(data)
    
    def _generate_temp_message(self, temp1: float, temp2: float):
        """Generate a TEMPERATURE message"""
        import struct
        import random
        
        data = bytearray(8)
        data[0] = 0x05  # Type: TEMPERATURE
        data[1] = 6     # Length
        
        # Convert celsius to raw NTC value (approximate inverse)
        # This is a rough approximation
        temp1_raw = int(4000 - temp1 * 50) + random.randint(-10, 10)
        temp2_raw = int(4000 - temp2 * 50) + random.randint(-10, 10)
        
        struct.pack_into("<H", data, 2, max(100, temp1_raw))
        struct.pack_into("<H", data, 4, max(100, temp2_raw))
        
        return bytes(data)
    
    def _main_loop(self):
        """Main loop for keyboard input handling"""
        import select
        import tty
        import termios
        
        # Save terminal settings
        old_settings = termios.tcgetattr(sys.stdin)
        
        try:
            tty.setcbreak(sys.stdin.fileno())
            
            stats_interval = 30  # Show stats every 30 seconds
            last_stats = time.time()
            
            while self.running:
                # Check for keyboard input
                if select.select([sys.stdin], [], [], 0.1)[0]:
                    key = sys.stdin.read(1).upper()
                    
                    if key == 'Q':
                        print("\nStopping...")
                        self.running = False
                    elif key == 'S':
                        stats = self.stats_engine.get_summary()
                        self.console.print_stats_banner(stats)
                    elif key == 'R':
                        self.generate_report()
                    elif key == 'V':
                        self.console.verbosity = (self.console.verbosity + 1) % 4
                        levels = ['QUIET', 'NORMAL', 'VERBOSE', 'DEBUG']
                        print(f"\nVerbosity: {levels[self.console.verbosity]}")
                    elif key == 'C':
                        os.system('clear' if os.name == 'posix' else 'cls')
                        self.console.print_header()
                    elif key == 'H':
                        self.console.print_help()
                    elif key == 'P':
                        self.paused = not self.paused
                        print(f"\n{'PAUSED' if self.paused else 'RESUMED'}")
                
                # Periodic stats display
                if time.time() - last_stats > stats_interval:
                    stats = self.stats_engine.get_summary()
                    self.console.print_stats_banner(stats)
                    last_stats = time.time()
        
        except Exception as e:
            print(f"\nError in main loop: {e}")
        
        finally:
            # Restore terminal settings
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)


def main():
    parser = argparse.ArgumentParser(
        description="PowerBox Diagnostic Sniffer - EVIC/PowerBoard Communication Monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --pb-port /dev/ttyUSB0 --evic-port /dev/ttyUSB1
  %(prog)s --simulate
  %(prog)s --simulate -v 2
  %(prog)s --simulate --websocket    # With real-time dashboard
  %(prog)s --simulate --scenario power_failure
  %(prog)s --list-scenarios          # Show available scenarios
        """
    )
    
    parser.add_argument('--pb-port', '-p', 
                       help='Serial port for Power Board TX line (PB -> EVIC)')
    parser.add_argument('--evic-port', '-e',
                       help='Serial port for EVIC TX line (EVIC -> PB)')
    parser.add_argument('--simulate', '-s', action='store_true',
                       help='Run in simulation mode with fake data')
    parser.add_argument('--scenario', '-c',
                       help='Simulation scenario (use --list-scenarios to see options)')
    parser.add_argument('--list-scenarios', action='store_true',
                       help='List available simulation scenarios and exit')
    parser.add_argument('--verbosity', '-v', type=int, default=1, choices=[0,1,2,3],
                       help='Verbosity level: 0=quiet, 1=normal, 2=verbose, 3=debug')
    parser.add_argument('--log-path', '-l',
                       help='Base path for log files (default: auto-generated)')
    parser.add_argument('--websocket', '-w', action='store_true',
                       help='Enable WebSocket server for real-time HTML dashboard')
    parser.add_argument('--ws-port', type=int, default=8765,
                       help='WebSocket server port (default: 8765)')
    
    args = parser.parse_args()
    
    # List scenarios and exit
    if args.list_scenarios:
        from tools.scenarios import print_scenarios
        print_scenarios()
        sys.exit(0)
    
    # Validate arguments
    if not args.simulate:
        if not args.pb_port or not args.evic_port:
            parser.error("--pb-port and --evic-port required (or use --simulate)")
    
    # Create and run sniffer
    sniffer = PowerBoxSniffer(
        pb_port=args.pb_port,
        evic_port=args.evic_port,
        verbosity=args.verbosity,
        log_path=args.log_path,
        simulate=args.simulate,
        websocket=args.websocket,
        ws_port=args.ws_port,
        scenario=args.scenario,
    )
    
    # Handle Ctrl+C
    def signal_handler(sig, frame):
        print("\nInterrupted...")
        sniffer.stop()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        sniffer.start()
    finally:
        sniffer.stop()


if __name__ == "__main__":
    main()
