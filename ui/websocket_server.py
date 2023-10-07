#!/usr/bin/env python3
"""
PowerBox Diagnostic Sniffer - WebSocket Server
Real-time data streaming to HTML dashboard
"""

import asyncio
import json
import socket
import threading
import time
import weakref
from collections import deque
from datetime import datetime
from typing import Set, Optional, Any
from dataclasses import asdict

# Import dashboard HTML generator
from ui.dashboard_html import get_dashboard_html

try:
    import websockets
    from websockets.server import serve
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    print("WebSocket support requires: pip install websockets")


class WebSocketServer:
    """
    WebSocket server for real-time dashboard updates
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8765, sniffer_config: dict = None):
        self.host = host
        self.port = port
        self.sniffer_config = sniffer_config or {}
        self.clients: Set = set()
        self.server = None
        self.loop = None
        self.thread = None
        self.running = False
        
        # Data buffers for new clients
        self.last_status = None
        self.last_meter = None
        self.last_temperature = None
        self.last_version = None
        self.stats_summary = {}
        
        # Ring buffers for charts (keep last N samples) — deque for O(1) append/evict
        self.max_samples = 500
        self._buffer_lock = threading.Lock()
        self.voltage_history = deque(maxlen=self.max_samples)
        self.current_history = deque(maxlen=self.max_samples)
        self.power_history = deque(maxlen=self.max_samples)
        self.frequency_history = deque(maxlen=self.max_samples)
        self.temperature_history = deque(maxlen=self.max_samples)
        self.supercap_history = deque(maxlen=self.max_samples)
        self.fault_events = deque(maxlen=100)
        
        # Additional buffers for enhanced dashboard
        self.energy_history = deque(maxlen=self.max_samples)
        
        # CRC statistics
        self.crc_stats = {
            "total_frames": 0,
            "valid_frames": 0,
            "error_frames": 0,
            "last_error": None,
            "error_rate": 0.0
        }
        self.power_factor_history = deque(maxlen=self.max_samples)
        self.reactive_power_history = deque(maxlen=self.max_samples)
        self.apparent_power_history = deque(maxlen=self.max_samples)
        self.fsm_state_history = deque(maxlen=self.max_samples)
        self.contactor_history = deque(maxlen=self.max_samples)
    
    def start(self):
        """Start WebSocket server in background thread"""
        if not WEBSOCKETS_AVAILABLE:
            print("WebSocket server not available (websockets package not installed)")
            return False
        
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True)
        self.thread.start()
        
        # Wait for server to start
        time.sleep(0.5)
        print(f"  WebSocket server: ws://{self.host}:{self.port}")
        print(f"  Dashboard: http://{self.host}:{self.port + 1}")
        return True
    
    def stop(self):
        """Stop WebSocket server"""
        self.running = False
        if self.loop and self.loop.is_running():
            try:
                self.loop.call_soon_threadsafe(self.loop.stop)
            except Exception:
                pass  # Ignore shutdown errors
    
    def _run_server(self):
        """Run WebSocket server (in thread)"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        try:
            self.loop.run_until_complete(self._serve())
        except Exception as e:
            if self.running:  # Only print if not shutting down
                print(f"WebSocket server error: {e}")
        finally:
            try:
                # Cancel all pending tasks
                pending = asyncio.all_tasks(self.loop)
                for task in pending:
                    task.cancel()
                self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            try:
                self.loop.close()
            except Exception:
                pass
    
    async def _serve(self):
        """Async server main"""
        self.server = None
        try:
            # Add ping/pong keepalive to prevent connection timeouts
            self.server = await serve(
                self._handle_client, 
                self.host, 
                self.port,
                ping_interval=30,  # Send ping every 30 seconds
                ping_timeout=10,   # Wait 10 seconds for pong response
                close_timeout=5,   # Timeout for closing connection
                max_size=10 * 1024 * 1024,  # 10MB max message size
                reuse_address=True,
            )
            while self.running:
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            pass  # Normal shutdown
        except Exception as e:
            if self.running:
                print(f"WebSocket serve error: {e}")
        finally:
            if self.server:
                self.server.close()
                try:
                    await asyncio.wait_for(self.server.wait_closed(), timeout=1.0)
                except Exception:
                    pass
    
    async def _handle_client(self, websocket):
        """Handle new WebSocket client connection"""
        self.clients.add(websocket)
        client_addr = websocket.remote_address
        print(f"  Dashboard client connected: {client_addr}")
        
        try:
            # Send current state to new client
            await self._send_initial_state(websocket)
            
            # Keep connection alive and handle messages
            async for message in websocket:
                await self._handle_message(websocket, message)
                
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            print(f"  Dashboard client disconnected: {client_addr}")
    
    async def _send_initial_state(self, websocket):
        """Send current state to newly connected client"""
        # Send buffered data (snapshot under lock)
        with self._buffer_lock:
            history_snapshot = {
                "voltage": list(self.voltage_history)[-100:],
                "current": list(self.current_history)[-100:],
                "power": list(self.power_history)[-100:],
                "frequency": list(self.frequency_history)[-100:],
                "temperature": list(self.temperature_history)[-100:],
                "supercap": list(self.supercap_history)[-100:],
            }
            fault_snapshot = list(self.fault_events)[-50:]
        
        initial_data = {
            "type": "initial",
            "timestamp": datetime.now().isoformat(),
            "config": self.sniffer_config,
            "data": {
                "last_status": self._serialize(self.last_status),
                "last_meter": self._serialize(self.last_meter),
                "last_temperature": self._serialize(self.last_temperature),
                "last_version": self._serialize(self.last_version),
                "stats": self.stats_summary,
                "crc_stats": self.crc_stats,
                "history": history_snapshot,
                "fault_events": fault_snapshot,
            }
        }
        await websocket.send(json.dumps(initial_data))
    
    async def _handle_message(self, websocket, message):
        """Handle incoming message from client"""
        try:
            data = json.loads(message)
            msg_type = data.get("type")
            
            if msg_type == "ping":
                await websocket.send(json.dumps({"type": "pong"}))
            elif msg_type == "get_stats":
                await websocket.send(json.dumps({
                    "type": "stats",
                    "data": self.stats_summary
                }))
            elif msg_type == "get_history":
                with self._buffer_lock:
                    hist = {
                        "voltage": list(self.voltage_history),
                        "current": list(self.current_history),
                        "power": list(self.power_history),
                        "frequency": list(self.frequency_history),
                        "temperature": list(self.temperature_history),
                        "supercap": list(self.supercap_history),
                    }
                await websocket.send(json.dumps({
                    "type": "history",
                    "data": hist
                }))
        except json.JSONDecodeError:
            pass
    
    def broadcast(self, msg_type: str, data: Any, direction: str = None, crc_info: dict = None):
        """Broadcast message to all connected clients"""
        if not self.clients:
            return
        
        timestamp = datetime.now().isoformat()
        
        # Update CRC statistics
        if crc_info:
            self.crc_stats["total_frames"] += 1
            if crc_info.get("valid", True):
                self.crc_stats["valid_frames"] += 1
            else:
                self.crc_stats["error_frames"] += 1
                self.crc_stats["last_error"] = {
                    "time": timestamp,
                    "received": crc_info.get("received", 0),
                    "calculated": crc_info.get("calculated", 0)
                }
            # Calculate error rate
            if self.crc_stats["total_frames"] > 0:
                self.crc_stats["error_rate"] = (
                    self.crc_stats["error_frames"] / self.crc_stats["total_frames"] * 100
                )
        
        message = {
            "type": msg_type,
            "timestamp": timestamp,
            "direction": direction,
            "data": self._serialize(data),
            "crc": crc_info if crc_info else {"valid": True}
        }
        
        # Update local buffers based on message type
        self._update_buffers(msg_type, data, timestamp)
        
        # Send to all clients
        json_msg = json.dumps(message)
        
        if self.loop and self.running:
            asyncio.run_coroutine_threadsafe(
                self._broadcast_to_clients(json_msg),
                self.loop
            )
    
    async def _broadcast_to_clients(self, message: str):
        """Async broadcast to all clients, removing dead connections"""
        if self.clients:
            clients_snapshot = list(self.clients)
            results = await asyncio.gather(
                *[client.send(message) for client in clients_snapshot],
                return_exceptions=True
            )
            # Remove clients that failed to receive
            for client, result in zip(clients_snapshot, results):
                if isinstance(result, Exception):
                    self.clients.discard(client)
    
    def _update_buffers(self, msg_type: str, data: Any, timestamp: str):
        """Update local data buffers (thread-safe via lock, O(1) via deque)"""
        with self._buffer_lock:
            self._update_buffers_unlocked(msg_type, data, timestamp)

    def _update_buffers_unlocked(self, msg_type: str, data: Any, timestamp: str):
        """Internal buffer update — caller must hold _buffer_lock"""
        
        if msg_type == "STATUS":
            self.last_status = data
            
            # Extract supercap voltage for history
            if hasattr(data, 'supercap_voltage'):
                self.supercap_history.append({
                    "t": timestamp,
                    "v": data.supercap_voltage
                })
            
            # Track FSM state changes
            if hasattr(data, 'fsm_state_name'):
                self.fsm_state_history.append({
                    "t": timestamp,
                    "state": data.fsm_state_name,
                    "state_id": data.fsm_state
                })
            
            # Track contactor states
            if hasattr(data, 'contactors_l1_n'):
                self.contactor_history.append({
                    "t": timestamp,
                    "l1n": data.contactors_l1_n,
                    "l2l3": getattr(data, 'contactors_l2_l3', False)
                })
            
            # Check for fault events
            if hasattr(data, 'fault_code') and data.fault_code != 0:
                self.fault_events.append({
                    "t": timestamp,
                    "code": data.fault_code,
                    "name": data.fault_code_name,
                    "severity": data.fault_severity,
                    "fsm_state": data.fsm_state_name,
                })
        
        elif msg_type == "METER_LIVE_DATA":
            self.last_meter = data
            
            if hasattr(data, 'voltage_l1'):
                self.voltage_history.append({
                    "t": timestamp,
                    "l1": data.voltage_l1,
                    "l2": getattr(data, 'voltage_l2', 0),
                    "l3": getattr(data, 'voltage_l3', 0),
                })
            
            if hasattr(data, 'current_l1'):
                self.current_history.append({
                    "t": timestamp,
                    "l1": data.current_l1,
                    "l2": getattr(data, 'current_l2', 0),
                    "l3": getattr(data, 'current_l3', 0),
                })
            
            if hasattr(data, 'active_power_total'):
                self.power_history.append({
                    "t": timestamp,
                    "p": data.active_power_total,
                    "p1": getattr(data, 'active_power_l1', 0),
                    "p2": getattr(data, 'active_power_l2', 0),
                    "p3": getattr(data, 'active_power_l3', 0),
                })
            
            if hasattr(data, 'frequency'):
                self.frequency_history.append({
                    "t": timestamp,
                    "f": data.frequency,
                })
            
            # Power factor
            if hasattr(data, 'power_factor_total'):
                self.power_factor_history.append({
                    "t": timestamp,
                    "pf": data.power_factor_total,
                    "pf1": getattr(data, 'power_factor_l1', 0),
                    "pf2": getattr(data, 'power_factor_l2', 0),
                    "pf3": getattr(data, 'power_factor_l3', 0),
                })
            
            # Reactive power
            if hasattr(data, 'reactive_power_total'):
                self.reactive_power_history.append({
                    "t": timestamp,
                    "q": data.reactive_power_total,
                })
            
            # Apparent power
            if hasattr(data, 'apparent_power_total'):
                self.apparent_power_history.append({
                    "t": timestamp,
                    "s": data.apparent_power_total,
                })
            
            # Energy (cumulative)
            if hasattr(data, 'energy_active_forward'):
                self.energy_history.append({
                    "t": timestamp,
                    "fwd": data.energy_active_forward,
                    "rev": getattr(data, 'energy_active_reverse', 0),
                })
        
        elif msg_type == "TEMPERATURE":
            self.last_temperature = data
            
            if hasattr(data, 'temp1_celsius'):
                self.temperature_history.append({
                    "t": timestamp,
                    "t1": data.temp1_celsius,
                    "t2": data.temp2_celsius,
                })
        
        elif msg_type == "VERSION":
            self.last_version = data
    
    def update_stats(self, stats: dict):
        """Update statistics summary"""
        self.stats_summary = stats
        
        # Broadcast stats update
        if self.clients and self.loop and self.running:
            message = json.dumps({
                "type": "stats",
                "timestamp": datetime.now().isoformat(),
                "data": stats
            })
            asyncio.run_coroutine_threadsafe(
                self._broadcast_to_clients(message),
                self.loop
            )
    
    def _serialize(self, obj: Any) -> Any:
        """Serialize object to JSON-compatible format"""
        if obj is None:
            return None
        
        if hasattr(obj, '__dataclass_fields__'):
            # Dataclass - convert to dict
            result = {}
            for field in obj.__dataclass_fields__:
                value = getattr(obj, field)
                if isinstance(value, datetime):
                    result[field] = value.isoformat()
                elif isinstance(value, bytes):
                    result[field] = value.hex()
                elif isinstance(value, list):
                    result[field] = value
                else:
                    result[field] = value
            return result
        
        if isinstance(obj, dict):
            return obj
        
        return str(obj)


class DashboardHTTPServer:
    """
    Simple HTTP server to serve the dashboard HTML
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8766, ws_port: int = 8765):
        self.host = host
        self.port = port
        self.ws_port = ws_port
        self.thread = None
        self.running = False
    
    def start(self):
        """Start HTTP server in background"""
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True)
        self.thread.start()
    
    def stop(self):
        """Stop HTTP server"""
        self.running = False
        if hasattr(self, '_server') and self._server:
            self._server.shutdown()
    
    def _run_server(self):
        """Run simple HTTP server"""
        from http.server import HTTPServer, BaseHTTPRequestHandler
        
        ws_port = self.ws_port
        
        class DashboardHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/" or self.path == "/index.html":
                    self.send_response(200)
                    self.send_header("Content-type", "text/html")
                    self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                    self.wfile.write(get_dashboard_html(ws_port).encode())
                else:
                    self.send_response(404)
                    self.end_headers()
            
            def log_message(self, format, *args):
                pass  # Suppress logging
        
        class ReusableHTTPServer(HTTPServer):
            allow_reuse_address = True
            allow_reuse_port = True
        
        # Try to bind, killing stale processes if needed
        for attempt in range(3):
            try:
                self._server = ReusableHTTPServer((self.host, self.port), DashboardHandler)
                break
            except OSError as e:
                if e.errno == 98 and attempt < 2:  # Address already in use
                    import subprocess
                    try:
                        subprocess.run(
                            ["fuser", "-k", f"{self.port}/tcp"],
                            capture_output=True, timeout=3
                        )
                    except Exception:
                        pass
                    time.sleep(1)
                else:
                    print(f"[Dashboard] Could not bind to port {self.port}: {e}")
                    return
        
        while self.running:
            self._server.handle_request()
        
        self._server.server_close()


