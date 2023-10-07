"""
PowerBox Diagnostic Sniffer - Statistics Engine
Collects and computes statistics from captured messages
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from collections import defaultdict
import statistics

from core.constants import FSM_STATES, FAULT_CODES, LIMITS, get_fault_severity


@dataclass
class FaultEvent:
    """Record of a fault occurrence"""
    timestamp: datetime
    fault_code: int
    fault_name: str
    severity: str
    duration_ms: Optional[float] = None
    cleared_timestamp: Optional[datetime] = None
    supercap_at_fault: float = 0.0
    fsm_state_at_fault: str = ""
    context_before: List[Dict] = field(default_factory=list)
    context_after: List[Dict] = field(default_factory=list)


@dataclass
class StateTransition:
    """Record of an FSM state transition"""
    timestamp: datetime
    from_state: str
    to_state: str
    duration_in_prev_state_ms: float = 0.0


@dataclass
class MeterSample:
    """Single meter reading sample"""
    timestamp: datetime
    voltage_l1: float = 0.0
    voltage_l2: float = 0.0
    voltage_l3: float = 0.0
    current_l1: float = 0.0
    current_l2: float = 0.0
    current_l3: float = 0.0
    active_power: float = 0.0
    frequency: float = 0.0
    power_factor: float = 0.0


@dataclass
class TemperatureSample:
    """Single temperature reading"""
    timestamp: datetime
    temp1: float = 0.0
    temp2: float = 0.0


@dataclass
class SupercapSample:
    """Single supercap voltage reading"""
    timestamp: datetime
    voltage: float = 0.0


class StatisticsEngine:
    """
    Collects and computes statistics from captured messages
    """
    
    def __init__(self):
        self.start_time: Optional[datetime] = None
        self.last_update: Optional[datetime] = None
        
        # Message counts
        self.message_counts = defaultdict(int)
        self.direction_counts = {"PB_TO_EVIC": 0, "EVIC_TO_PB": 0}
        
        # Fault tracking
        self.fault_events: List[FaultEvent] = []
        self.active_fault: Optional[FaultEvent] = None
        self.fault_counts = defaultdict(int)
        
        # State tracking
        self.state_transitions: List[StateTransition] = []
        self.state_durations = defaultdict(float)  # Total time in each state (ms)
        self.state_entry_counts = defaultdict(int)
        self.current_state: Optional[str] = None
        self.current_state_entry_time: Optional[datetime] = None
        
        # Meter data
        self.meter_samples: List[MeterSample] = []
        self.meter_stats = {
            "voltage_l1": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "voltage_l2": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "voltage_l3": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "current_l1": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "current_l2": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "current_l3": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "active_power": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "frequency": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "power_factor": {"min": float('inf'), "max": float('-inf'), "samples": []},
        }
        
        # Temperature data
        self.temp_samples: List[TemperatureSample] = []
        self.temp_stats = {
            "temp1": {"min": float('inf'), "max": float('-inf'), "samples": []},
            "temp2": {"min": float('inf'), "max": float('-inf'), "samples": []},
        }
        
        # Supercap data
        self.supercap_samples: List[SupercapSample] = []
        self.supercap_stats = {"min": float('inf'), "max": float('-inf'), "samples": []}
        
        # Communication stats
        self.crc_errors = 0
        self.framing_errors = 0
        self.message_gaps: List[float] = []  # Time between messages
        self.last_message_time: Optional[datetime] = None
        
        # Context buffer for fault analysis
        self.recent_statuses: List[Dict] = []
        self.context_buffer_size = 50  # Keep last 50 status messages
        
        # Anomalies detected
        self.anomalies: List[Dict] = []
        
        # Maximum samples to retain (prevents unbounded memory growth)
        self.MAX_SAMPLES = 100_000
    
    def _trim_list(self, lst: list):
        """Trim a list to MAX_SAMPLES, keeping the most recent entries"""
        if len(lst) > self.MAX_SAMPLES:
            excess = len(lst) - self.MAX_SAMPLES
            del lst[:excess]
    
    def update(self, decoded_message: Dict):
        """Process a decoded message and update statistics"""
        
        timestamp = decoded_message.get("timestamp") or datetime.now()
        msg_type = decoded_message.get("type", "UNKNOWN")
        direction = decoded_message.get("direction", "UNKNOWN")
        message = decoded_message.get("message")
        
        # Initialize start time
        if self.start_time is None:
            self.start_time = timestamp
        self.last_update = timestamp
        
        # Count messages
        self.message_counts[msg_type] += 1
        if direction in self.direction_counts:
            self.direction_counts[direction] += 1
        
        # Track message gaps
        if self.last_message_time:
            gap = (timestamp - self.last_message_time).total_seconds() * 1000
            self.message_gaps.append(gap)
            
            # Detect communication gaps
            if gap > 500:  # More than 500ms between messages
                self.anomalies.append({
                    "type": "COMMUNICATION_GAP",
                    "timestamp": timestamp,
                    "value": gap,
                    "message": f"Message gap of {gap:.0f}ms detected",
                })
        self.last_message_time = timestamp
        
        # Process by message type
        if msg_type == "STATUS" and message:
            self._process_status(message, timestamp)
        elif msg_type == "METER_LIVE_DATA" and message:
            self._process_meter(message, timestamp)
        elif msg_type == "TEMPERATURE" and message:
            self._process_temperature(message, timestamp)
        elif msg_type == "CRC_ERROR":
            self.crc_errors += 1
    
    def _process_status(self, status, timestamp: datetime):
        """Process a STATUS message"""
        
        # Store in context buffer
        status_dict = {
            "timestamp": timestamp,
            "fsm_state": status.fsm_state_name,
            "fault_code": status.fault_code,
            "fault_name": status.fault_code_name,
            "supercap": status.supercap_voltage,
            "contactors_l1n": status.contactors_l1_n,
            "contactors_l2l3": status.contactors_l2_l3,
            "faults_active": status.faults_active.copy(),
        }
        self.recent_statuses.append(status_dict)
        if len(self.recent_statuses) > self.context_buffer_size:
            self.recent_statuses.pop(0)
        
        # Track FSM state transitions
        if status.fsm_state_name != self.current_state:
            if self.current_state is not None:
                # Calculate duration in previous state
                duration = (timestamp - self.current_state_entry_time).total_seconds() * 1000
                self.state_durations[self.current_state] += duration
                
                # Record transition
                self.state_transitions.append(StateTransition(
                    timestamp=timestamp,
                    from_state=self.current_state,
                    to_state=status.fsm_state_name,
                    duration_in_prev_state_ms=duration,
                ))
            
            self.current_state = status.fsm_state_name
            self.current_state_entry_time = timestamp
            self.state_entry_counts[self.current_state] += 1
        
        # Track fault events
        if status.fault_code != 0:
            if self.active_fault is None or self.active_fault.fault_code != status.fault_code:
                # New fault
                if self.active_fault:
                    # Close previous fault
                    self.active_fault.cleared_timestamp = timestamp
                    self.active_fault.duration_ms = (timestamp - self.active_fault.timestamp).total_seconds() * 1000
                    self.active_fault.context_after = self.recent_statuses[-10:].copy()
                
                # Start new fault
                self.active_fault = FaultEvent(
                    timestamp=timestamp,
                    fault_code=status.fault_code,
                    fault_name=status.fault_code_name,
                    severity=status.fault_severity,
                    supercap_at_fault=status.supercap_voltage,
                    fsm_state_at_fault=status.fsm_state_name,
                    context_before=self.recent_statuses[-10:].copy(),
                )
                self.fault_events.append(self.active_fault)
                self.fault_counts[status.fault_code] += 1
        else:
            if self.active_fault:
                # Fault cleared
                self.active_fault.cleared_timestamp = timestamp
                self.active_fault.duration_ms = (timestamp - self.active_fault.timestamp).total_seconds() * 1000
                self.active_fault.context_after = self.recent_statuses[-10:].copy()
                self.active_fault = None
        
        # Track supercap voltage
        self.supercap_samples.append(SupercapSample(
            timestamp=timestamp,
            voltage=status.supercap_voltage,
        ))
        self._trim_list(self.supercap_samples)
        self._update_minmax(self.supercap_stats, status.supercap_voltage, timestamp)
        
        # Check for supercap anomalies
        if status.supercap_voltage < LIMITS["supercap_warning"]:
            self.anomalies.append({
                "type": "SUPERCAP_LOW",
                "timestamp": timestamp,
                "value": status.supercap_voltage,
                "message": f"Supercap voltage low: {status.supercap_voltage:.1f}V",
            })
            self._trim_list(self.anomalies)
    
    def _process_meter(self, meter, timestamp: datetime):
        """Process a METER_LIVE_DATA message"""
        
        sample = MeterSample(
            timestamp=timestamp,
            voltage_l1=meter.voltage_l1,
            voltage_l2=getattr(meter, 'voltage_l2', 0),
            voltage_l3=getattr(meter, 'voltage_l3', 0),
            current_l1=meter.current_l1,
            current_l2=getattr(meter, 'current_l2', 0),
            current_l3=getattr(meter, 'current_l3', 0),
            active_power=getattr(meter, 'active_power_total', 0),
            frequency=meter.frequency,
            power_factor=getattr(meter, 'power_factor_total', 0),
        )
        self.meter_samples.append(sample)
        self._trim_list(self.meter_samples)
        field_mapping = {
            "voltage_l1": "voltage_l1",
            "voltage_l2": "voltage_l2", 
            "voltage_l3": "voltage_l3",
            "current_l1": "current_l1",
            "current_l2": "current_l2",
            "current_l3": "current_l3",
            "active_power": "active_power_total",
            "frequency": "frequency",
            "power_factor": "power_factor_total",
        }
        for stat_name, attr_name in field_mapping.items():
            value = getattr(meter, attr_name, 0)
            if value != 0:  # Skip zero values (might be invalid)
                self._update_minmax(self.meter_stats[stat_name], value, timestamp)
        
        # Check for voltage anomalies
        for phase, voltage in [("L1", meter.voltage_l1), ("L2", getattr(meter, 'voltage_l2', 0)), ("L3", getattr(meter, 'voltage_l3', 0))]:
            if voltage > 0:  # Only check if we have a reading
                if voltage > LIMITS["voltage_max"]:
                    self.anomalies.append({
                        "type": "OVERVOLTAGE",
                        "timestamp": timestamp,
                        "value": voltage,
                        "message": f"Overvoltage on {phase}: {voltage:.1f}V",
                    })
                elif voltage < LIMITS["voltage_min"] and voltage > LIMITS["voltage_loss"]:
                    self.anomalies.append({
                        "type": "UNDERVOLTAGE", 
                        "timestamp": timestamp,
                        "value": voltage,
                        "message": f"Undervoltage on {phase}: {voltage:.1f}V",
                    })
        
        # Check frequency
        if meter.frequency > 0:
            if meter.frequency > LIMITS["frequency_max"]:
                self.anomalies.append({
                    "type": "HIGH_FREQUENCY",
                    "timestamp": timestamp,
                    "value": meter.frequency,
                    "message": f"High grid frequency: {meter.frequency:.2f}Hz",
                })
            elif meter.frequency < LIMITS["frequency_min"]:
                self.anomalies.append({
                    "type": "LOW_FREQUENCY",
                    "timestamp": timestamp,
                    "value": meter.frequency,
                    "message": f"Low grid frequency: {meter.frequency:.2f}Hz",
                })
    
    def _process_temperature(self, temp, timestamp: datetime):
        """Process a TEMPERATURE message"""
        
        sample = TemperatureSample(
            timestamp=timestamp,
            temp1=temp.temp1_celsius,
            temp2=temp.temp2_celsius,
        )
        self.temp_samples.append(sample)
        self._trim_list(self.temp_samples)
        
        self._update_minmax(self.temp_stats["temp1"], temp.temp1_celsius, timestamp)
        self._update_minmax(self.temp_stats["temp2"], temp.temp2_celsius, timestamp)
        
        # Check for temperature anomalies
        for sensor, value in [("Temp1", temp.temp1_celsius), ("Temp2", temp.temp2_celsius)]:
            if value > LIMITS["temp_warning"]:
                self.anomalies.append({
                    "type": "HIGH_TEMPERATURE",
                    "timestamp": timestamp,
                    "value": value,
                    "message": f"High temperature on {sensor}: {value:.1f}°C",
                })
    
    def _update_minmax(self, stats_dict: Dict, value: float, timestamp: datetime):
        """Update min/max statistics"""
        if value < stats_dict["min"]:
            stats_dict["min"] = value
            stats_dict["min_time"] = timestamp
        if value > stats_dict["max"]:
            stats_dict["max"] = value
            stats_dict["max_time"] = timestamp
        stats_dict["samples"].append((timestamp, value))
        
        # Limit sample storage to prevent memory issues
        if len(stats_dict["samples"]) > 100000:
            # Downsample: keep every other sample
            stats_dict["samples"] = stats_dict["samples"][::2]
    
    def get_session_duration(self) -> timedelta:
        """Get total session duration"""
        if self.start_time and self.last_update:
            return self.last_update - self.start_time
        return timedelta(0)
    
    def get_summary(self) -> Dict:
        """Get summary statistics"""
        duration = self.get_session_duration()
        total_messages = sum(self.message_counts.values())
        
        # Calculate message rate
        duration_seconds = duration.total_seconds() or 1
        msg_rate = total_messages / duration_seconds
        
        # Calculate average message gap
        avg_gap = statistics.mean(self.message_gaps) if self.message_gaps else 0
        
        return {
            "session": {
                "start_time": self.start_time,
                "end_time": self.last_update,
                "duration": duration,
                "duration_str": str(duration).split('.')[0],
            },
            "messages": {
                "total": total_messages,
                "rate_per_sec": round(msg_rate, 2),
                "by_type": dict(self.message_counts),
                "by_direction": dict(self.direction_counts),
                "avg_gap_ms": round(avg_gap, 2),
            },
            "communication": {
                "crc_errors": self.crc_errors,
                "framing_errors": self.framing_errors,
                "quality_percent": round(100 * (1 - self.crc_errors / max(total_messages, 1)), 2),
            },
            "faults": {
                "total_events": len(self.fault_events),
                "by_code": dict(self.fault_counts),
                "active_fault": self.active_fault.fault_name if self.active_fault else None,
            },
            "states": {
                "current": self.current_state,
                "transitions": len(self.state_transitions),
                "time_by_state": {k: round(v/1000, 1) for k, v in self.state_durations.items()},
                "entries_by_state": dict(self.state_entry_counts),
            },
            "electrical": {
                "voltage_l1": self._get_stat_summary(self.meter_stats["voltage_l1"]),
                "voltage_l2": self._get_stat_summary(self.meter_stats["voltage_l2"]),
                "voltage_l3": self._get_stat_summary(self.meter_stats["voltage_l3"]),
                "current_l1": self._get_stat_summary(self.meter_stats["current_l1"]),
                "frequency": self._get_stat_summary(self.meter_stats["frequency"]),
                "active_power": self._get_stat_summary(self.meter_stats["active_power"]),
            },
            "temperature": {
                "temp1": self._get_stat_summary(self.temp_stats["temp1"]),
                "temp2": self._get_stat_summary(self.temp_stats["temp2"]),
            },
            "supercap": self._get_stat_summary(self.supercap_stats),
            "anomalies": {
                "total": len(self.anomalies),
                "by_type": self._count_anomalies_by_type(),
            },
        }
    
    def _get_stat_summary(self, stats: Dict) -> Dict:
        """Get min/max/avg summary for a stat"""
        samples = [s[1] for s in stats.get("samples", [])]
        if not samples:
            return {"min": None, "max": None, "avg": None}
        
        return {
            "min": round(stats.get("min", 0), 2) if stats.get("min") != float('inf') else None,
            "max": round(stats.get("max", 0), 2) if stats.get("max") != float('-inf') else None,
            "avg": round(statistics.mean(samples), 2) if samples else None,
        }
    
    def _count_anomalies_by_type(self) -> Dict[str, int]:
        """Count anomalies by type"""
        counts = defaultdict(int)
        for anomaly in self.anomalies:
            counts[anomaly["type"]] += 1
        return dict(counts)
    
    def get_fault_events(self) -> List[FaultEvent]:
        """Get all fault events"""
        return self.fault_events
    
    def get_meter_data_for_charts(self) -> Dict:
        """Get meter data formatted for charting"""
        return {
            "timestamps": [s.timestamp.isoformat() for s in self.meter_samples],
            "voltage_l1": [s.voltage_l1 for s in self.meter_samples],
            "voltage_l2": [s.voltage_l2 for s in self.meter_samples],
            "voltage_l3": [s.voltage_l3 for s in self.meter_samples],
            "current_l1": [s.current_l1 for s in self.meter_samples],
            "current_l2": [s.current_l2 for s in self.meter_samples],
            "current_l3": [s.current_l3 for s in self.meter_samples],
            "active_power": [s.active_power for s in self.meter_samples],
            "frequency": [s.frequency for s in self.meter_samples],
            "power_factor": [s.power_factor for s in self.meter_samples],
        }
    
    def get_temperature_data_for_charts(self) -> Dict:
        """Get temperature data formatted for charting"""
        return {
            "timestamps": [s.timestamp.isoformat() for s in self.temp_samples],
            "temp1": [s.temp1 for s in self.temp_samples],
            "temp2": [s.temp2 for s in self.temp_samples],
        }
    
    def get_supercap_data_for_charts(self) -> Dict:
        """Get supercap data formatted for charting"""
        return {
            "timestamps": [s.timestamp.isoformat() for s in self.supercap_samples],
            "voltage": [s.voltage for s in self.supercap_samples],
        }
