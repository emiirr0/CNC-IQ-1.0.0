from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone

from sqlalchemy import select

from .models import Alarm, AnomalyEvent, Machine, ProductionCycle, TelemetrySample, utc_now
from cnciq_simulator import register_map as reg

logger = logging.getLogger(__name__)


def sample_from_registers(registers: list[int], machine_id: int, sequence: int) -> TelemetrySample:
    if len(registers) < reg.REGISTER_COUNT:
        raise ValueError(f"Expected {reg.REGISTER_COUNT} holding registers for CNC-IQ map v2")
    sensor_status = registers[reg.SENSOR_STATUS]
    quality = "good"
    if sensor_status & 2:
        quality = "sensor_fault"
    elif not sensor_status & 1:
        quality = "invalid"
    return TelemetrySample(
        machine_id=machine_id,
        sampled_at=datetime.now(timezone.utc),
        spindle_rpm=registers[reg.SPINDLE_RPM], feed_rate=registers[reg.FEED_RATE],
        x_position_mm=registers[reg.X_POSITION] / 10,
        y_position_mm=registers[reg.Y_POSITION] / 10,
        z_position_mm=registers[reg.Z_POSITION] / 10,
        spindle_load_pct=registers[reg.SPINDLE_LOAD] / 10,
        tool_life_min=registers[reg.TOOL_LIFE], cycle_time_s=registers[reg.CYCLE_TIME],
        machine_status=registers[reg.MACHINE_STATUS],
        vibration_mm_s=registers[reg.VIBRATION] / 100,
        coolant_temp_c=registers[reg.COOLANT_TEMPERATURE] / 10,
        production_counter=registers[reg.PRODUCTION_COUNTER],
        sensor_status=sensor_status,
        quality=quality,
        plc_ready=bool(registers[reg.PLC_READY]),
        alarm_code=registers[reg.PLC_ALARM],
        plc_state=registers[reg.PLC_STATE],
        source="simulation" if sensor_status & reg.STATUS_SIMULATED else "openplc",
        sequence=sequence,
        raw_registers=registers[:reg.REGISTER_COUNT],
    )


class TelemetryCollector:
    def __init__(self, session_factory, host: str, port: int, device_id: int, interval: float, machine_id: int = 1):
        self.session_factory = session_factory
        self.host = host
        self.port = port
        self.device_id = device_id
        self.interval = interval
        self.machine_id = machine_id
        self.connected = False
        self.last_success: datetime | None = None
        self.last_error: str | None = None
        self.sequence = 0
        self.anomaly_detector = None
        self._cycle_opened_at: datetime | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self.run_forever, name="modbus-collector", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=3)

    def run_forever(self) -> None:
        try:
            from pymodbus.client import ModbusTcpClient
        except ImportError as exc:
            self.last_error = f"pymodbus unavailable: {exc}"
            return

        while not self._stop_event.is_set():
            started = time.monotonic()
            client = ModbusTcpClient(self.host, port=self.port, timeout=2)
            try:
                if not client.connect():
                    raise ConnectionError(f"Modbus TCP connect failed: {self.host}:{self.port}")
                response = client.read_holding_registers(address=0, count=reg.REGISTER_COUNT, device_id=self.device_id)
                if response.isError():
                    raise RuntimeError(f"Modbus read failed: {response}")
                self.store_registers(list(response.registers))
                self.connected = True
                self.last_success = utc_now()
                self.last_error = None
            except Exception as exc:  # keep the collector alive through network/PLC errors
                self.connected = False
                self.last_error = str(exc)
                logger.warning("PLC telemetry read failed: %s", exc)
            finally:
                client.close()
            elapsed = time.monotonic() - started
            self._stop_event.wait(max(0.05, self.interval - elapsed))

    def store_registers(self, registers: list[int]) -> TelemetrySample:
        self.sequence += 1
        sample = sample_from_registers(registers, self.machine_id, self.sequence)
        with self.session_factory() as session:
            machine = session.get(Machine, self.machine_id)
            if machine is None:
                machine = Machine(id=self.machine_id, name="CNC Milling Center 01", provider_type="plc")
                session.add(machine)
                session.flush()
            session.add(sample)
            self._update_alarm(session, sample)
            self._update_cycle(session, sample)
            if self.anomaly_detector is not None and sample.quality == "good":
                result = self.anomaly_detector.score(sample)
                if result.is_anomaly:
                    session.add(
                        AnomalyEvent(
                            machine_id=sample.machine_id,
                            model_version=result.model_version,
                            score=result.score,
                            features=result.features,
                        )
                    )
            session.commit()
        self.connected = True
        self.last_success = sample.sampled_at
        self.last_error = None
        return sample

    @staticmethod
    def _update_alarm(session, sample: TelemetrySample) -> None:
        current = session.scalar(
            select(Alarm)
            .where(Alarm.machine_id == sample.machine_id, Alarm.closed_at.is_(None))
            .order_by(Alarm.opened_at.desc())
        )
        if current and current.alarm_code != sample.alarm_code:
            current.closed_at = sample.sampled_at
            current = None
        if sample.alarm_code and current is None:
            session.add(
                Alarm(
                    machine_id=sample.machine_id,
                    alarm_code=sample.alarm_code,
                    severity="critical" if sample.alarm_code == 1001 else "warning",
                    opened_at=sample.sampled_at,
                )
            )
        elif sample.alarm_code == 0 and current is not None:
            current.closed_at = sample.sampled_at

    def _update_cycle(self, session, sample: TelemetrySample) -> None:
        if sample.machine_status == reg.MACHINE_RUNNING and self._cycle_opened_at is None:
            self._cycle_opened_at = sample.sampled_at
            return
        if sample.machine_status != reg.MACHINE_RUNNING and self._cycle_opened_at is not None:
            latest_no = session.scalar(
                select(ProductionCycle.cycle_no)
                .where(ProductionCycle.machine_id == sample.machine_id)
                .order_by(ProductionCycle.cycle_no.desc())
                .limit(1)
            ) or 0
            session.add(
                ProductionCycle(
                    machine_id=sample.machine_id,
                    cycle_no=latest_no + 1,
                    started_at=self._cycle_opened_at,
                    ended_at=sample.sampled_at,
                    result="observed",
                    source=sample.source,
                )
            )
            self._cycle_opened_at = None
