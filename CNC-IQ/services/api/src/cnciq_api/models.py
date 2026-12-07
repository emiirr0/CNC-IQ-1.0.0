from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Machine(Base):
    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(24), default="simulation", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class TelemetrySample(Base):
    __tablename__ = "telemetry_samples"
    __table_args__ = (Index("ix_telemetry_machine_sampled", "machine_id", "sampled_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    sampled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    spindle_rpm: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    feed_rate: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    x_position_mm: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    y_position_mm: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    z_position_mm: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    spindle_load_pct: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    tool_life_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cycle_time_s: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    machine_status: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    vibration_mm_s: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    coolant_temp_c: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    production_counter: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    plc_ready: Mapped[bool] = mapped_column(Boolean, nullable=False)
    plc_state: Mapped[int] = mapped_column(Integer, nullable=False)
    alarm_code: Mapped[int] = mapped_column(Integer, nullable=False)
    sensor_status: Mapped[int] = mapped_column(Integer, nullable=False)
    quality: Mapped[str] = mapped_column(String(24), nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="openplc", nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_registers: Mapped[list[int]] = mapped_column(JSON, nullable=False)


class ProductionCycle(Base):
    __tablename__ = "production_cycles"
    __table_args__ = (UniqueConstraint("machine_id", "cycle_no", name="uq_cycle_machine_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    cycle_no: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[str] = mapped_column(String(24), default="in_progress", nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="openplc", nullable=False)
    recipe_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Alarm(Base):
    __tablename__ = "alarms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    alarm_code: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(120), nullable=True)


class CommandRequest(Base):
    __tablename__ = "command_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    command: Mapped[str] = mapped_column(String(32), nullable=False)
    nonce: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    result: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    features: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    related_cycle_id: Mapped[int | None] = mapped_column(ForeignKey("production_cycles.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MachineConfiguration(Base):
    __tablename__ = "machine_configurations"
    __table_args__ = (UniqueConstraint("machine_id", "version", name="uq_machine_config_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    sample_interval: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    register_map_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_sub: Mapped[str] = mapped_column(String(160), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
