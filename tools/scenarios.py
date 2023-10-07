#!/usr/bin/env python3
"""
PowerBox Simulator Scenarios
Pre-defined test scenarios for different diagnostic situations
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable
from enum import Enum


class FSMState(Enum):
    """PowerBox FSM States - matches FSM_STATES in constants.py"""
    INIT = 0
    IMD_INIT = 1
    IMD_SELF_TEST = 2
    NORM = 3
    CHARGING_MAIN = 4
    CHARGING_AUX = 5
    WELD_DETECT = 6
    WAIT_NORM = 7
    FAULT = 8
    PAUSE = 9
    USER_RESETTABLE_FAULT = 10
    NON_RECOVERABLE_FAULT = 11
    IMD_METERS_TESTS = 12
    RT_CALIBRATION = 13


@dataclass
class ScenarioStep:
    """Single step in a scenario"""
    duration_ms: int                    # How long this step lasts
    fsm_state: int = 1                  # FSM state (default IDLE)
    fault_code: int = 0                 # Fault code (0 = no fault)
    supercap_voltage: float = 24.5      # Supercap voltage
    voltage_l1: float = 230.0           # Grid voltage L1
    voltage_l2: float = 230.0           # Grid voltage L2
    voltage_l3: float = 230.0           # Grid voltage L3
    current: float = 0.0                # Charging current (A)
    frequency: float = 50.0             # Grid frequency
    temp1: float = 35.0                 # Temperature sensor 1
    temp2: float = 33.0                 # Temperature sensor 2
    contactors_l1n: bool = False        # L1/N contactor state
    contactors_l2l3: bool = False       # L2/L3 contactor state
    description: str = ""               # Step description for logging


@dataclass 
class Scenario:
    """Complete test scenario"""
    name: str
    description: str
    steps: List[ScenarioStep] = field(default_factory=list)
    loop: bool = False                  # Loop scenario when complete
    
    def total_duration_ms(self) -> int:
        return sum(step.duration_ms for step in self.steps)
    
    def total_duration_str(self) -> str:
        total_ms = self.total_duration_ms()
        seconds = total_ms // 1000
        minutes = seconds // 60
        seconds = seconds % 60
        return f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"


# =============================================================================
# PRE-DEFINED SCENARIOS
# =============================================================================

def scenario_normal_charge() -> Scenario:
    """Normal charging session - vehicle arrives, charges, leaves"""
    return Scenario(
        name="Normal Charging Session",
        description="Complete charge cycle: idle → ready → charging → complete",
        loop=True,
        steps=[
            # Idle - waiting for vehicle
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                description="Idle - waiting for vehicle"
            ),
            # Vehicle connected - ready
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.NORM.value,
                description="Vehicle connected - ready to charge"
            ),
            # Preparing - pre-charge checks
            ScenarioStep(
                duration_ms=2000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                description="Preparing - running pre-charge checks"
            ),
            # Charging - ramp up
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=10.0,
                contactors_l1n=True,
                temp1=38.0,
                description="Charging - ramping up to 10A"
            ),
            # Charging - full power
            ScenarioStep(
                duration_ms=20000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=45.0,
                temp2=40.0,
                description="Charging - full power 32A"
            ),
            # Charging - ramp down
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=10.0,
                contactors_l1n=True,
                temp1=42.0,
                description="Charging - ramping down"
            ),
            # Finishing
            ScenarioStep(
                duration_ms=2000,
                fsm_state=FSMState.WELD_DETECT.value,
                description="Finishing - session complete"
            ),
            # Back to idle
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                temp1=38.0,
                temp2=35.0,
                description="Idle - vehicle disconnected"
            ),
        ]
    )


def scenario_power_failure() -> Scenario:
    """Power failure during charging"""
    return Scenario(
        name="Power Failure",
        description="Simulates AC mains loss during active charging",
        loop=True,
        steps=[
            # Normal charging
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=45.0,
                description="Charging normally at 32A"
            ),
            # Power starts to fail - voltage drop
            ScenarioStep(
                duration_ms=500,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=200.0,
                voltage_l2=200.0,
                voltage_l3=200.0,
                current=25.0,
                contactors_l1n=True,
                supercap_voltage=24.0,
                description="Voltage dropping - power unstable"
            ),
            # Power failure detected
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.FAULT.value,
                fault_code=37,  # POWER_FAILURE
                voltage_l1=0.0,
                voltage_l2=0.0,
                voltage_l3=0.0,
                current=0.0,
                contactors_l1n=False,
                supercap_voltage=22.0,
                description="FAULT: Power failure detected!"
            ),
            # Supercap draining
            ScenarioStep(
                duration_ms=500,
                fsm_state=FSMState.FAULT.value,
                fault_code=37,
                voltage_l1=0.0,
                current=0.0,
                supercap_voltage=19.0,
                description="Supercap draining - 19V"
            ),
            ScenarioStep(
                duration_ms=500,
                fsm_state=FSMState.FAULT.value,
                fault_code=37,
                voltage_l1=0.0,
                current=0.0,
                supercap_voltage=16.0,
                description="Supercap draining - 16V"
            ),
            # Power restored
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.FAULT.value,
                fault_code=37,
                voltage_l1=230.0,
                voltage_l2=230.0,
                voltage_l3=230.0,
                supercap_voltage=18.0,
                description="Power restored - fault latched"
            ),
            # Supercap recharging
            ScenarioStep(
                duration_ms=2000,
                fsm_state=FSMState.FAULT.value,
                fault_code=37,
                supercap_voltage=22.0,
                description="Supercap recharging - 22V"
            ),
            # Fault cleared - back to idle
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                supercap_voltage=24.5,
                description="Fault cleared - system recovered"
            ),
        ]
    )


def scenario_ground_fault() -> Scenario:
    """Ground fault (RCD trip) during charging"""
    return Scenario(
        name="Ground Fault (RCD Trip)",
        description="Earth leakage detected - immediate contactor open",
        loop=True,
        steps=[
            # Normal charging
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                description="Charging normally at 32A"
            ),
            # Ground fault detected - instant trip
            ScenarioStep(
                duration_ms=10,  # 10ms response time
                fsm_state=FSMState.FAULT.value,
                fault_code=11,  # GROUND_FAULT
                current=0.0,
                contactors_l1n=False,
                description="FAULT: Ground fault - contactors OPEN"
            ),
            # Fault latched
            ScenarioStep(
                duration_ms=10000,
                fsm_state=FSMState.FAULT.value,
                fault_code=11,
                description="Ground fault latched - requires manual reset"
            ),
            # Manual reset - back to idle
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                description="Manual reset - system cleared"
            ),
        ]
    )


def scenario_overcurrent() -> Scenario:
    """Overcurrent protection trip"""
    return Scenario(
        name="Overcurrent Protection",
        description="Current exceeds limit - protection activates",
        loop=True,
        steps=[
            # Normal charging at limit
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=48.0,
                description="Charging at maximum 32A"
            ),
            # Current spike
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=38.0,  # Over limit
                contactors_l1n=True,
                temp1=50.0,
                description="Current spike detected - 38A"
            ),
            # Overcurrent fault
            ScenarioStep(
                duration_ms=50,
                fsm_state=FSMState.FAULT.value,
                fault_code=6,  # HARD_OVERCURRENT
                current=0.0,
                contactors_l1n=False,
                description="FAULT: Overcurrent - contactors OPEN"
            ),
            # Fault latched
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.FAULT.value,
                fault_code=6,
                temp1=45.0,
                description="Overcurrent fault latched"
            ),
            # Recovery
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                temp1=40.0,
                description="Fault cleared - cooling down"
            ),
        ]
    )


def scenario_overvoltage() -> Scenario:
    """Grid overvoltage event"""
    return Scenario(
        name="Grid Overvoltage",
        description="Grid voltage exceeds safe limits",
        loop=True,
        steps=[
            # Normal charging
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                description="Charging normally"
            ),
            # Voltage rising
            ScenarioStep(
                duration_ms=1000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=245.0,
                voltage_l2=245.0,
                voltage_l3=245.0,
                current=30.0,
                contactors_l1n=True,
                description="Grid voltage rising - 245V"
            ),
            # Overvoltage warning
            ScenarioStep(
                duration_ms=500,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=255.0,
                voltage_l2=255.0,
                voltage_l3=255.0,
                current=25.0,
                contactors_l1n=True,
                description="Overvoltage warning - 255V"
            ),
            # Overvoltage fault
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.FAULT.value,
                fault_code=7,  # OVERVOLTAGE
                voltage_l1=260.0,
                voltage_l2=260.0,
                voltage_l3=260.0,
                current=0.0,
                contactors_l1n=False,
                description="FAULT: Overvoltage - 260V"
            ),
            # Voltage returns to normal
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.FAULT.value,
                fault_code=7,
                voltage_l1=230.0,
                voltage_l2=230.0,
                voltage_l3=230.0,
                description="Voltage normal - fault latched"
            ),
            # Recovery
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                description="Fault cleared"
            ),
        ]
    )


def scenario_undervoltage() -> Scenario:
    """Grid undervoltage (brownout)"""
    return Scenario(
        name="Grid Undervoltage (Brownout)",
        description="Grid voltage drops below safe limits",
        loop=True,
        steps=[
            # Normal charging
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                description="Charging normally"
            ),
            # Voltage dropping
            ScenarioStep(
                duration_ms=1000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=215.0,
                voltage_l2=215.0,
                voltage_l3=215.0,
                current=28.0,
                contactors_l1n=True,
                description="Voltage dropping - 215V"
            ),
            # Undervoltage fault
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.FAULT.value,
                fault_code=8,  # UNDERVOLTAGE
                voltage_l1=195.0,
                voltage_l2=195.0,
                voltage_l3=195.0,
                current=0.0,
                contactors_l1n=False,
                description="FAULT: Undervoltage - 195V"
            ),
            # Voltage recovers
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.FAULT.value,
                fault_code=8,
                voltage_l1=230.0,
                voltage_l2=230.0,
                voltage_l3=230.0,
                description="Voltage recovered - fault latched"
            ),
            # Back to normal
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                description="Fault cleared"
            ),
        ]
    )


def scenario_contactor_weld() -> Scenario:
    """Contactor weld detection"""
    return Scenario(
        name="Contactor Weld",
        description="Welded contactor detected during safety check",
        loop=True,
        steps=[
            # Charging session ends
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.WELD_DETECT.value,
                contactors_l1n=True,
                description="Finishing charge session"
            ),
            # Try to open contactors - weld detected
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.FAULT.value,
                fault_code=16,  # CONTACTORS_WELDED
                contactors_l1n=True,  # Still on despite command
                description="FAULT: Contactor weld detected!"
            ),
            # Fault latched - critical safety issue
            ScenarioStep(
                duration_ms=15000,
                fsm_state=FSMState.FAULT.value,
                fault_code=16,
                contactors_l1n=True,
                description="Contactor weld - requires service"
            ),
        ]
    )


def scenario_temperature_rise() -> Scenario:
    """Thermal management - temperature rise during extended charging"""
    return Scenario(
        name="Temperature Rise",
        description="Temperature increases during extended high-power charging",
        loop=True,
        steps=[
            # Start charging - cool
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=35.0,
                temp2=33.0,
                description="Starting charge - 35°C"
            ),
            # Warming up
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=45.0,
                temp2=42.0,
                description="Warming up - 45°C"
            ),
            # Getting hot
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                temp1=55.0,
                temp2=50.0,
                description="Getting hot - 55°C"
            ),
            # Approaching limit - reduce current
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=24.0,  # Derated
                contactors_l1n=True,
                temp1=62.0,
                temp2=55.0,
                description="Thermal derating - 24A at 62°C"
            ),
            # Stabilizing
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=24.0,
                contactors_l1n=True,
                temp1=58.0,
                temp2=52.0,
                description="Temperature stabilizing - 58°C"
            ),
            # Session ends
            ScenarioStep(
                duration_ms=3000,
                fsm_state=FSMState.WELD_DETECT.value,
                temp1=55.0,
                temp2=50.0,
                description="Session complete"
            ),
            # Cooling down
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                temp1=45.0,
                temp2=40.0,
                description="Cooling down - 45°C"
            ),
        ]
    )


def scenario_mc2_communication_loss() -> Scenario:
    """MC2 safety controller communication failure"""
    return Scenario(
        name="MC2 Communication Loss",
        description="Loss of communication with safety microcontroller",
        loop=True,
        steps=[
            # Normal operation
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                current=32.0,
                contactors_l1n=True,
                description="Charging normally"
            ),
            # Communication timeout
            ScenarioStep(
                duration_ms=250,  # Modbus timeout
                fsm_state=FSMState.FAULT.value,
                fault_code=65,  # MC2_COMMUNICATION_FAULT
                current=0.0,
                contactors_l1n=False,
                description="FAULT: MC2 communication timeout"
            ),
            # Fault latched
            ScenarioStep(
                duration_ms=10000,
                fsm_state=FSMState.FAULT.value,
                fault_code=65,
                description="MC2 fault - requires power cycle"
            ),
            # System restart
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                description="System restarted"
            ),
        ]
    )


def scenario_three_phase_imbalance() -> Scenario:
    """Three-phase voltage/current imbalance"""
    return Scenario(
        name="Three-Phase Imbalance",
        description="Phase loss / imbalance detection",
        loop=True,
        steps=[
            # Normal 3-phase charging
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=230.0,
                voltage_l2=230.0,
                voltage_l3=230.0,
                current=32.0,
                contactors_l1n=True,
                contactors_l2l3=True,
                description="3-phase charging - balanced"
            ),
            # Phase B dropping
            ScenarioStep(
                duration_ms=1000,
                fsm_state=FSMState.CHARGING_MAIN.value,
                voltage_l1=230.0,
                voltage_l2=180.0,  # Dropping
                voltage_l3=230.0,
                current=28.0,
                contactors_l1n=True,
                contactors_l2l3=True,
                description="Phase B voltage low - 180V"
            ),
            # Phase B loss
            ScenarioStep(
                duration_ms=100,
                fsm_state=FSMState.FAULT.value,
                fault_code=21,  # Custom - phase loss (use appropriate code)
                voltage_l1=230.0,
                voltage_l2=0.0,
                voltage_l3=230.0,
                current=0.0,
                contactors_l1n=False,
                contactors_l2l3=False,
                description="FAULT: Phase B loss"
            ),
            # Fault latched
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.FAULT.value,
                fault_code=21,
                voltage_l1=230.0,
                voltage_l2=0.0,
                voltage_l3=230.0,
                description="Phase loss fault - check supply"
            ),
            # Phase restored
            ScenarioStep(
                duration_ms=5000,
                fsm_state=FSMState.NORM.value,
                voltage_l1=230.0,
                voltage_l2=230.0,
                voltage_l3=230.0,
                description="All phases restored"
            ),
        ]
    )


# =============================================================================
# SCENARIO REGISTRY
# =============================================================================

SCENARIOS: Dict[str, Callable[[], Scenario]] = {
    "normal": scenario_normal_charge,
    "power_failure": scenario_power_failure,
    "ground_fault": scenario_ground_fault,
    "overcurrent": scenario_overcurrent,
    "overvoltage": scenario_overvoltage,
    "undervoltage": scenario_undervoltage,
    "contactor_weld": scenario_contactor_weld,
    "temperature": scenario_temperature_rise,
    "mc2_comm": scenario_mc2_communication_loss,
    "phase_imbalance": scenario_three_phase_imbalance,
}


def list_scenarios() -> List[Dict]:
    """Get list of available scenarios with descriptions"""
    result = []
    for key, factory in SCENARIOS.items():
        scenario = factory()
        result.append({
            "key": key,
            "name": scenario.name,
            "description": scenario.description,
            "duration": scenario.total_duration_str(),
            "steps": len(scenario.steps),
            "loop": scenario.loop,
        })
    return result


def get_scenario(name: str) -> Optional[Scenario]:
    """Get scenario by name"""
    if name in SCENARIOS:
        return SCENARIOS[name]()
    return None


def print_scenarios():
    """Print available scenarios"""
    print("\nAvailable Scenarios:")
    print("=" * 60)
    for info in list_scenarios():
        loop_str = " (loops)" if info["loop"] else ""
        print(f"\n  {info['key']:<18} {info['name']}")
        print(f"  {'':<18} {info['description']}")
        print(f"  {'':<18} Duration: {info['duration']}, Steps: {info['steps']}{loop_str}")
    print()


if __name__ == "__main__":
    print_scenarios()
