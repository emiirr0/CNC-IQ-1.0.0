from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MachineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    provider_type: str
    enabled: bool
    created_at: datetime


class TelemetryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    sampled_at: datetime
    spindle_rpm: float
    feed_rate: float
    x_position_mm: float
    y_position_mm: float
    z_position_mm: float
    spindle_load_pct: float
    tool_life_min: int
    cycle_time_s: float
    machine_status: int
    vibration_mm_s: float
    coolant_temp_c: float
    production_counter: int
    plc_ready: bool
    plc_state: int
    alarm_code: int
    sensor_status: int
    quality: str
    source: str
    sequence: int


class MachineStatus(BaseModel):
    machine_id: int
    communication: str
    telemetry_source: str
    plc_communication: str
    last_sample_at: datetime | None
    age_seconds: float | None
    plc_ready: bool | None
    plc_state: int | None
    alarm_code: int | None
    quality: str | None
    latest: TelemetryOut | None


class SimulationSampleIn(BaseModel):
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


class CycleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    cycle_no: int
    started_at: datetime
    ended_at: datetime | None
    result: str
    source: str
    recipe_id: int | None


class AlarmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    alarm_code: int
    severity: str
    opened_at: datetime
    closed_at: datetime | None
    acknowledged_by: str | None


class AlarmAckOut(BaseModel):
    id: int
    state: str
    acknowledged_by: str
    acknowledged_at: datetime


class AIInsightOut(BaseModel):
    generated_at: datetime
    provider: str
    model: str
    summary: str
    findings: list[str]
    suggested_checks: list[str]
    advisory_only: bool = True


class AnomalyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    model_version: str
    score: float
    features: dict[str, float]
    related_cycle_id: int | None
    created_at: datetime
