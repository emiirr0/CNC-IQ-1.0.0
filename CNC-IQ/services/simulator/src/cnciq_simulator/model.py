"""Deterministic, hardware-free CNC milling-cell digital twin."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum

from . import register_map as reg


class Scenario(StrEnum):
    NORMAL = "normal"
    SENSOR_FAULT = "sensor-fault"
    ESTOP = "estop"
    HIGH_VIBRATION = "high-vibration"
    HIGH_LOAD = "high-load"


@dataclass(frozen=True, slots=True)
class SensorFrame:
    tick: int
    phase: str
    spindle_rpm: int
    feed_rate: int
    x_position_mm: float
    y_position_mm: float
    z_position_mm: float
    spindle_load_pct: float
    tool_life_min: int
    cycle_time_s: int
    machine_status: int
    vibration_mm_s: float
    coolant_temp_c: float
    production_counter: int
    data_valid: bool
    sensor_fault: bool
    heartbeat: bool
    simulated_estop: bool

    def holding_registers(self) -> list[int]:
        flags = ((reg.STATUS_DATA_VALID if self.data_valid else 0)
                 | (reg.STATUS_SENSOR_FAULT if self.sensor_fault else 0)
                 | (reg.STATUS_HEARTBEAT if self.heartbeat else 0)
                 | (reg.STATUS_ESTOP if self.simulated_estop else 0)
                 | reg.STATUS_SIMULATED)
        words = [self.spindle_rpm, self.feed_rate, round(self.x_position_mm * 10),
                 round(self.y_position_mm * 10), round(self.z_position_mm * 10),
                 round(self.spindle_load_pct * 10), self.tool_life_min,
                 self.cycle_time_s, self.machine_status, flags,
                 round(self.vibration_mm_s * 100), round(self.coolant_temp_c * 10),
                 self.production_counter, 0, 0, 0]
        if len(words) != reg.REGISTER_COUNT or any(not 0 <= word <= 0xFFFF for word in words):
            raise ValueError("CNC sample does not fit the v2 16-register contract")
        return words

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class MachineSimulator:
    """A repeatable 30-second milling cycle with approach, cut, retract and idle."""

    CYCLE_SECONDS = 30

    def sample(self, tick: int, scenario: Scenario = Scenario.NORMAL) -> SensorFrame:
        if tick < 0:
            raise ValueError("tick must be non-negative")
        phase_tick = tick % self.CYCLE_SECONDS
        phase = "approach" if phase_tick < 4 else "cut" if phase_tick < 20 else "retract" if phase_tick < 24 else "idle"
        running = phase in {"approach", "cut", "retract"}
        spindle = 0 if phase == "idle" else 900 + min(phase_tick, 20) * 105
        feed = 0 if phase != "cut" else 420 + (phase_tick % 5) * 12
        progress = min(1.0, max(0.0, (phase_tick - 4) / 16))
        load = 0.0 if phase == "idle" else 24.0 if phase != "cut" else 57.0 + (phase_tick % 4) * 2.5
        vibration = 0.35 if phase == "idle" else 1.15 + (phase_tick % 3) * .08
        if scenario is Scenario.HIGH_VIBRATION:
            vibration = 5.8
        if scenario is Scenario.HIGH_LOAD:
            load = 96.0
        fault = scenario is Scenario.SENSOR_FAULT
        return SensorFrame(
            tick=tick, phase=phase, spindle_rpm=spindle, feed_rate=feed,
            x_position_mm=round(120 + progress * 180, 1),
            y_position_mm=round(65 + (phase_tick % 8) * 2.5, 1),
            z_position_mm=round(210 - (progress * 18 if phase == "cut" else 0), 1),
            spindle_load_pct=load, tool_life_min=max(0, 420 - tick // 30),
            cycle_time_s=phase_tick, machine_status=reg.MACHINE_ALARM if scenario is Scenario.ESTOP else reg.MACHINE_RUNNING if running else reg.MACHINE_IDLE,
            vibration_mm_s=vibration, coolant_temp_c=round(22 + min(15, tick / 240), 1),
            production_counter=tick // self.CYCLE_SECONDS,
            data_valid=not fault, sensor_fault=fault, heartbeat=bool(tick % 2),
            simulated_estop=scenario is Scenario.ESTOP,
        )
