#!/usr/bin/env python3
"""
Arduino Firmata Bridge Server
Provides WebSocket interface to Arduino for browsers without WebSerial support.

Usage:
    python arduino_bridge.py /dev/ttyACM0
    python arduino_bridge.py COM3  # Windows

Dashboard connects to ws://0.0.0.0:8767 for Arduino control.
"""

import asyncio
import json
import serial
import sys
import time
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler

try:
    import websockets
except ImportError:
    print("Installing websockets...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "websockets", "--break-system-packages"])
    import websockets

# Firmata constants
DIGITAL_MESSAGE = 0x90
ANALOG_MESSAGE = 0xE0
REPORT_ANALOG = 0xC0
REPORT_DIGITAL = 0xD0
SET_PIN_MODE = 0xF4
SET_DIGITAL_PIN_VALUE = 0xF5
START_SYSEX = 0xF0
END_SYSEX = 0xF7
SYSTEM_RESET = 0xFF

# Pin modes
INPUT = 0x00
OUTPUT = 0x01
ANALOG = 0x02
PWM = 0x03
SERVO = 0x04
INPUT_PULLUP = 0x0B

# Pin mapping
RELAY_PINS = [2, 3, 4, 5]      # D2-D5
INPUT_PINS = [8, 9, 10, 11]    # D8-D11
ANALOG_PINS = [0, 1, 2, 3]     # A0-A3

class ArduinoBridge:
    def __init__(self, port, baud=57600):
        self.port = port
        self.baud = baud
        self.serial = None
        self.connected = False
        self.relay_state = [False, False, False, False]
        self.input_state = [False, False, False, False]
        self.analog_values = [0, 0, 0, 0]
        self.clients = set()
        self.read_thread = None
        self.running = False
        self.loop = None
        
    def connect(self):
        """Connect to Arduino"""
        try:
            self.serial = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2)  # Wait for Arduino reset
            self.connected = True
            self.running = True
            
            # Initialize Firmata
            self._init_firmata()
            
            # Start read thread
            self.read_thread = threading.Thread(target=self._read_loop, daemon=True)
            self.read_thread.start()
            
            print(f"✓ Connected to Arduino on {self.port}")
            return True
        except Exception as e:
            print(f"✗ Failed to connect: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from Arduino"""
        self.running = False
        self.connected = False
        if self.serial:
            try:
                self.serial.close()
            except:
                pass
        print("Disconnected from Arduino")
    
    def _init_firmata(self):
        """Initialize Firmata protocol"""
        if not self.serial:
            return
            
        # Set relay pins as OUTPUT
        for pin in RELAY_PINS:
            self.serial.write(bytes([SET_PIN_MODE, pin, OUTPUT]))
            time.sleep(0.01)
        
        # Set input pins as INPUT_PULLUP
        for pin in INPUT_PINS:
            self.serial.write(bytes([SET_PIN_MODE, pin, INPUT_PULLUP]))
            time.sleep(0.01)
        
        # Enable analog reporting
        for pin in ANALOG_PINS:
            self.serial.write(bytes([REPORT_ANALOG | pin, 1]))
            time.sleep(0.01)
        
        # Enable digital port reporting (port 1 = pins 8-15)
        self.serial.write(bytes([REPORT_DIGITAL | 1, 1]))
        
        print("Firmata initialized")
    
    def _read_loop(self):
        """Read data from Arduino"""
        buffer = []
        while self.running and self.serial:
            try:
                if self.serial.in_waiting > 0:
                    byte = self.serial.read(1)
                    if byte:
                        b = byte[0]
                        
                        # Analog message (0xE0-0xEF)
                        if 0xE0 <= b <= 0xEF:
                            pin = b & 0x0F
                            if pin < len(ANALOG_PINS):
                                data = self.serial.read(2)
                                if len(data) == 2:
                                    value = data[0] | (data[1] << 7)
                                    self.analog_values[pin] = value
                                    self._broadcast_state()
                        
                        # Digital message (0x90-0x9F)
                        elif 0x90 <= b <= 0x9F:
                            port = b & 0x0F
                            data = self.serial.read(2)
                            if len(data) == 2 and port == 1:
                                port_value = data[0] | (data[1] << 7)
                                # Extract input pin states (pins 8-11 = bits 0-3 of port 1)
                                for i, pin in enumerate(INPUT_PINS):
                                    bit = pin - 8  # Convert to bit position in port 1
                                    self.input_state[i] = bool(port_value & (1 << bit))
                                self._broadcast_state()
                else:
                    time.sleep(0.01)
            except Exception as e:
                if self.running:
                    print(f"Read error: {e}")
                break
    
    def _broadcast_state(self):
        """Broadcast state to all WebSocket clients"""
        if not self.clients or self.loop is None:
            return
        state = {
            'type': 'state',
            'relays': self.relay_state,
            'inputs': self.input_state,
            'analog': self.analog_values,
            'analog_volts': [round(v * 5.0 / 1023, 2) for v in self.analog_values]
        }
        message = json.dumps(state)
        # Schedule broadcast in event loop
        for client in list(self.clients):
            try:
                asyncio.run_coroutine_threadsafe(client.send(message), self.loop)
            except:
                pass
    
    def set_relay(self, relay_idx, state):
        """Set relay state"""
        if not self.connected or relay_idx >= len(RELAY_PINS):
            return False
        
        pin = RELAY_PINS[relay_idx]
        value = 1 if state else 0
        self.serial.write(bytes([SET_DIGITAL_PIN_VALUE, pin, value]))
        self.relay_state[relay_idx] = state
        self._broadcast_state()
        return True
    
    def set_all_relays(self, state):
        """Set all relays"""
        for i in range(len(RELAY_PINS)):
            self.set_relay(i, state)
    
    async def handle_client(self, websocket, path):
        """Handle WebSocket client"""
        self.clients.add(websocket)
        print(f"Client connected ({len(self.clients)} total)")
        
        # Send initial state
        state = {
            'type': 'state',
            'connected': self.connected,
            'relays': self.relay_state,
            'inputs': self.input_state,
            'analog': self.analog_values,
            'analog_volts': [round(v * 5.0 / 1023, 2) for v in self.analog_values]
        }
        await websocket.send(json.dumps(state))
        
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    cmd = data.get('cmd')
                    
                    if cmd == 'set_relay':
                        idx = data.get('relay', 0)
                        val = data.get('state', False)
                        self.set_relay(idx, val)
                        
                    elif cmd == 'toggle_relay':
                        idx = data.get('relay', 0)
                        self.set_relay(idx, not self.relay_state[idx])
                        
                    elif cmd == 'all_on':
                        self.set_all_relays(True)
                        
                    elif cmd == 'all_off':
                        self.set_all_relays(False)
                        
                    elif cmd == 'get_state':
                        state = {
                            'type': 'state',
                            'connected': self.connected,
                            'relays': self.relay_state,
                            'inputs': self.input_state,
                            'analog': self.analog_values,
                            'analog_volts': [round(v * 5.0 / 1023, 2) for v in self.analog_values]
                        }
                        await websocket.send(json.dumps(state))
                        
                except json.JSONDecodeError:
                    print(f"Invalid JSON: {message}")
                except Exception as e:
                    print(f"Command error: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            print(f"Client disconnected ({len(self.clients)} total)")
    
    async def run_server(self, host='0.0.0.0', port=8767):
        """Run WebSocket server"""
        self.loop = asyncio.get_event_loop()
        
        print(f"\n{'='*60}")
        print(f"  Arduino Firmata Bridge Server")
        print(f"{'='*60}")
        print(f"  Serial Port: {self.port}")
        print(f"  WebSocket:   ws://{host}:{port}")
        print(f"{'='*60}")
        print(f"\n  Dashboard will auto-connect when you open I/O Control tab")
        print(f"  Press Ctrl+C to stop\n")
        
        async with websockets.serve(self.handle_client, host, port):
            await asyncio.Future()  # Run forever


def list_serial_ports():
    """List available serial ports"""
    import serial.tools.list_ports
    ports = serial.tools.list_ports.comports()
    if not ports:
        print("No serial ports found")
        return []
    
    print("\nAvailable serial ports:")
    for i, port in enumerate(ports):
        print(f"  {i+1}) {port.device} - {port.description}")
    return [p.device for p in ports]


def main():
    if len(sys.argv) < 2:
        # List ports and prompt
        ports = list_serial_ports()
        if ports:
            print("\nUsage: python arduino_bridge.py <port>")
            print(f"Example: python arduino_bridge.py {ports[0]}")
        else:
            print("\nPlug in your Arduino and try again.")
        sys.exit(1)
    
    port = sys.argv[1]
    bridge = ArduinoBridge(port)
    
    if not bridge.connect():
        sys.exit(1)
    
    try:
        asyncio.run(bridge.run_server())
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        bridge.disconnect()


if __name__ == '__main__':
    main()
