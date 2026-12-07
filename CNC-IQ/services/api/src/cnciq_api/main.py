from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import logging
import hmac
import csv
import io

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import create_engine, select, update, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from .config import settings
from .db import Base, make_engine, make_session_factory
from .models import Alarm, AnomalyEvent, AuditEvent, Machine, ProductionCycle, TelemetrySample
from .modbus import TelemetryCollector
from .schemas import AlarmOut, AnomalyOut, CycleOut, MachineOut, MachineStatus, SimulationSampleIn, TelemetryOut
from cnciq_simulator import register_map as reg
from .security import Principal, permits, verify_access_token
from .schemas import AIInsightOut, AlarmAckOut
import httpx

logger = logging.getLogger(__name__)


def age_seconds(sampled_at: datetime, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    # SQLite does not preserve timezone metadata for DATETIME columns.
    return max(0.0, (now.replace(tzinfo=None) - sampled_at.replace(tzinfo=None)).total_seconds())


def create_app(
    database_url: str | None = None,
    collector_enabled: bool | None = None,
    initialize_schema: bool = False,
) -> FastAPI:
    url = database_url or settings.database_url
    engine_args = {}
    if url in {"sqlite://", "sqlite:///:memory:"}:
        engine_args = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
    else:
        engine_args = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    engine = create_engine(url, pool_pre_ping=True, **engine_args) if engine_args else make_engine(url)
    session_factory = make_session_factory(engine)
    use_collector = (settings.collector_enabled if collector_enabled is None else collector_enabled) and settings.telemetry_mode in {"plc", "simulation_plc"}
    collector = TelemetryCollector(
        session_factory,
        settings.modbus_host,
        settings.modbus_port,
        settings.modbus_device_id,
        settings.collector_interval_seconds,
    )
    model_path = Path(settings.anomaly_model_path)
    if model_path.exists():
        try:
            from cnciq_anomaly import AnomalyDetector

            collector.anomaly_detector = AnomalyDetector.load(model_path)
        except Exception as exc:
            logger.warning("Anomaly model could not be loaded; scoring is disabled: %s", exc)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if initialize_schema:
            Base.metadata.create_all(engine)
        with session_factory() as session:
            if session.get(Machine, 1) is None:
                session.add(Machine(id=1, name="CNC Milling Center 01", provider_type=settings.telemetry_mode))
                session.commit()
            else:
                session.execute(
                    update(Machine)
                    .where(Machine.id == 1)
                    .values(name="CNC Milling Center 01", provider_type=settings.telemetry_mode)
                )
                session.commit()
        if use_collector:
            collector.start()
        app.state.collector = collector
        yield
        collector.stop()
        engine.dispose()

    app = FastAPI(title="CNC-IQ API", version="1.0.0", lifespan=lifespan, docs_url=None if settings.auth_enabled else "/docs", redoc_url=None if settings.auth_enabled else "/redoc")
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.collector = collector
    app.state.stale_after_seconds = settings.stale_after_seconds
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def authenticate(request: Request, call_next):
        path = request.url.path
        if path in {"/api/v1/health", "/api/v1/health/ready", "/api/v1/internal/simulation-sample"} or request.method == "OPTIONS":
            return await call_next(request)
        principal = Principal("local-dev", None, frozenset({"cnciq_admin"}))
        if settings.auth_enabled:
            header = request.headers.get("authorization", "")
            if not header.startswith("Bearer "):
                return JSONResponse({"detail": "Bearer access token required"}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
            try:
                principal = verify_access_token(header[7:].strip())
            except Exception:
                return JSONResponse({"detail": "Invalid or expired access token"}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
        required = "cnciq_viewer" if request.method == "GET" or path == "/api/v1/ai/insights" else (
            "cnciq_operator" if path.endswith("/acknowledge") else "cnciq_admin"
        )
        if not permits(principal, required):
            return JSONResponse({"detail": f"Role {required} required"}, status_code=403)
        request.state.principal = principal
        return await call_next(request)

    def get_db():
        with session_factory() as session:
            yield session

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "telemetry_mode": settings.telemetry_mode,
                "collector_enabled": use_collector, "plc_communication": "not_selected" if settings.telemetry_mode == "simulation" else ("connected" if collector.connected else "disconnected")}

    @app.get("/api/v1/health/ready")
    def ready():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ready", "database": "connected"}
        except Exception as exc:
            logger.exception("Readiness check failed")
            raise HTTPException(status_code=503, detail="Database unavailable") from exc

    @app.get("/api/v1/auth/me")
    def auth_me(request: Request):
        principal = request.state.principal
        return {"subject": principal.subject, "email": principal.email, "roles": sorted(principal.roles)}

    @app.post("/api/v1/internal/simulation-sample", status_code=202)
    def simulation_sample(payload: SimulationSampleIn, x_simulator_token: str | None = Header(default=None)):
        if settings.telemetry_mode != "simulation":
            raise HTTPException(status_code=409, detail="Simulation ingestion is disabled in PLC mode")
        if not x_simulator_token or not hmac.compare_digest(x_simulator_token, settings.simulator_token):
            raise HTTPException(status_code=401, detail="Invalid simulator token")
        sampled_at = datetime.now(timezone.utc)
        with session_factory() as session:
            sample = TelemetrySample(
                machine_id=1, sampled_at=sampled_at,
                spindle_rpm=payload.spindle_rpm, feed_rate=payload.feed_rate,
                x_position_mm=payload.x_position_mm, y_position_mm=payload.y_position_mm,
                z_position_mm=payload.z_position_mm, spindle_load_pct=payload.spindle_load_pct,
                tool_life_min=payload.tool_life_min, cycle_time_s=payload.cycle_time_s,
                machine_status=payload.machine_status, vibration_mm_s=payload.vibration_mm_s,
                coolant_temp_c=payload.coolant_temp_c, production_counter=payload.production_counter,
                sensor_status=(int(payload.data_valid) | (int(payload.sensor_fault) << 1) |
                               (int(payload.heartbeat) << 2) | (int(payload.simulated_estop) << 3) | 16),
                quality="sensor_fault" if payload.sensor_fault else "good" if payload.data_valid else "invalid",
                plc_ready=False, plc_state=0, alarm_code=(1001 if payload.simulated_estop else
                            1003 if payload.sensor_fault else 1101 if payload.vibration_mm_s > 4.5 else
                            1102 if payload.spindle_load_pct > 90 else 1103 if payload.tool_life_min == 0 else 0),
                source="simulation", sequence=payload.tick, raw_registers=[],
            )
            session.add(sample)
            session.flush()
            TelemetryCollector._update_alarm(session, sample)
            detector = collector.anomaly_detector
            if detector is not None and sample.quality == "good":
                result = detector.score(sample)
                if result.is_anomaly:
                    session.add(AnomalyEvent(machine_id=1, model_version=result.model_version,
                                             score=result.score, features=result.features))
            previous = session.scalar(select(TelemetrySample).where(
                TelemetrySample.machine_id == 1, TelemetrySample.id != sample.id
            ).order_by(TelemetrySample.id.desc()).limit(1))
            previous_running = previous is not None and previous.machine_status == reg.MACHINE_RUNNING
            current_running = payload.machine_status == reg.MACHINE_RUNNING
            if current_running and not previous_running:
                cycle_no = session.scalar(select(ProductionCycle.cycle_no).where(
                    ProductionCycle.machine_id == 1).order_by(ProductionCycle.cycle_no.desc()).limit(1)) or 0
                session.add(ProductionCycle(machine_id=1, cycle_no=cycle_no + 1,
                            started_at=sampled_at, result="in_progress", source="simulation"))
            elif previous_running and not current_running:
                cycle = session.scalar(select(ProductionCycle).where(
                    ProductionCycle.machine_id == 1, ProductionCycle.ended_at.is_(None)
                ).order_by(ProductionCycle.started_at.desc()).limit(1))
                if cycle:
                    cycle.ended_at = sampled_at
                    cycle.result = "observed"
            session.commit()
        return {"accepted": True, "source": "simulation", "tick": payload.tick}

    @app.get("/api/v1/machines", response_model=list[MachineOut])
    def list_machines(db: Session = Depends(get_db)):
        return db.scalars(select(Machine).order_by(Machine.id)).all()

    @app.get("/api/v1/machines/{machine_id}/status", response_model=MachineStatus)
    def machine_status(machine_id: int, db: Session = Depends(get_db)):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        latest = db.scalar(
            select(TelemetrySample)
            .where(TelemetrySample.machine_id == machine_id)
            .order_by(TelemetrySample.sampled_at.desc(), TelemetrySample.id.desc())
            .limit(1)
        )
        age = age_seconds(latest.sampled_at) if latest else None
        communication = "unknown" if age is None else ("connected" if age <= app.state.stale_after_seconds else "stale")
        return MachineStatus(
            machine_id=machine_id,
            communication=communication,
            telemetry_source=latest.source if latest else settings.telemetry_mode,
            plc_communication=("not_selected" if settings.telemetry_mode == "simulation" else "connected" if app.state.collector.connected else "disconnected"),
            last_sample_at=latest.sampled_at if latest else None,
            age_seconds=age,
            plc_ready=latest.plc_ready if latest else None,
            plc_state=latest.plc_state if latest else None,
            alarm_code=latest.alarm_code if latest else None,
            quality=latest.quality if latest else None,
            latest=latest,
        )

    @app.get("/api/v1/machines/{machine_id}/telemetry", response_model=list[TelemetryOut])
    def telemetry(
        machine_id: int,
        from_time: datetime | None = Query(default=None, alias="from"),
        to_time: datetime | None = Query(default=None, alias="to"),
        limit: int = Query(default=300, ge=1, le=2000),
        db: Session = Depends(get_db),
    ):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        query = select(TelemetrySample).where(TelemetrySample.machine_id == machine_id)
        if from_time:
            query = query.where(TelemetrySample.sampled_at >= from_time)
        if to_time:
            query = query.where(TelemetrySample.sampled_at <= to_time)
        return db.scalars(query.order_by(TelemetrySample.sampled_at.desc()).limit(limit)).all()

    @app.get("/api/v1/machines/{machine_id}/telemetry.csv")
    def telemetry_csv(machine_id: int, request: Request, limit: int = Query(default=10000, ge=1, le=100000), db: Session = Depends(get_db)):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        rows = db.scalars(select(TelemetrySample).where(TelemetrySample.machine_id == machine_id)
                          .order_by(TelemetrySample.sampled_at.desc(), TelemetrySample.id.desc()).limit(limit)).all()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["sampled_at", "source", "quality", "machine_status", "spindle_rpm", "feed_rate",
                         "x_position_mm", "y_position_mm", "z_position_mm", "spindle_load_pct", "tool_life_min",
                         "cycle_time_s", "vibration_mm_s", "coolant_temp_c", "production_counter", "alarm_code"])
        for row in reversed(rows):
            writer.writerow([row.sampled_at.isoformat(), row.source, row.quality, row.machine_status, row.spindle_rpm,
                             row.feed_rate, row.x_position_mm, row.y_position_mm, row.z_position_mm, row.spindle_load_pct,
                             row.tool_life_min, row.cycle_time_s, row.vibration_mm_s, row.coolant_temp_c,
                             row.production_counter, row.alarm_code])
        principal: Principal = request.state.principal
        db.add(AuditEvent(actor_sub=principal.subject[:160], action="telemetry.export", resource_type="machine",
                          resource_id=str(machine_id), details={"format": "csv", "rows": len(rows)}))
        db.commit()
        return Response(output.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=cnciq-machine-{machine_id}-telemetry.csv"})

    @app.get("/api/v1/machines/{machine_id}/cycles", response_model=list[CycleOut])
    def cycles(machine_id: int, limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        return db.scalars(
            select(ProductionCycle)
            .where(ProductionCycle.machine_id == machine_id)
            .order_by(ProductionCycle.started_at.desc())
            .limit(limit)
        ).all()

    @app.get("/api/v1/machines/{machine_id}/cycles.csv")
    def cycles_csv(machine_id: int, request: Request, limit: int = Query(default=10000, ge=1, le=100000), db: Session = Depends(get_db)):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        rows = db.scalars(select(ProductionCycle).where(ProductionCycle.machine_id == machine_id)
                          .order_by(ProductionCycle.started_at.desc()).limit(limit)).all()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["cycle_no", "started_at", "ended_at", "result", "source", "recipe_id"])
        for row in reversed(rows):
            writer.writerow([row.cycle_no, row.started_at.isoformat(), row.ended_at.isoformat() if row.ended_at else "",
                             row.result, row.source, row.recipe_id or ""])
        principal: Principal = request.state.principal
        db.add(AuditEvent(actor_sub=principal.subject[:160], action="cycles.export", resource_type="machine",
                          resource_id=str(machine_id), details={"format": "csv", "rows": len(rows)}))
        db.commit()
        return Response(output.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=cnciq-machine-{machine_id}-cycles.csv"})

    @app.get("/api/v1/machines/{machine_id}/oee")
    def machine_oee(machine_id: int, db: Session = Depends(get_db)):
        if db.get(Machine, machine_id) is None:
            raise HTTPException(status_code=404, detail="Machine not found")
        rows = db.scalars(select(TelemetrySample).where(
            TelemetrySample.machine_id == machine_id, TelemetrySample.source.in_(("simulation", "openplc"))
        ).order_by(TelemetrySample.sampled_at.desc()).limit(28800)).all()
        if not rows:
            return {"availability": 0.0, "performance": 0.0, "quality": 100.0, "oee": 0.0,
                    "production_counter": 0, "basis": "no_data"}
        availability = sum(row.machine_status == reg.MACHINE_RUNNING for row in rows) / len(rows)
        completed_cycles = db.scalars(select(ProductionCycle).where(
            ProductionCycle.machine_id == machine_id,
            ProductionCycle.ended_at.is_not(None),
            ProductionCycle.ended_at >= datetime.now(timezone.utc) - timedelta(hours=8),
            ProductionCycle.source.in_(("simulation", "openplc")),
        )).all()
        actual_cycle_seconds = sum(
            max(0.0, (cycle.ended_at.replace(tzinfo=None) - cycle.started_at.replace(tzinfo=None)).total_seconds())
            for cycle in completed_cycles if cycle.ended_at is not None
        )
        # The current simulated RUNNING portion has a 24-second ideal; this is not a recipe-specific target.
        performance = min(1.0, 24.0 * len(completed_cycles) / actual_cycle_seconds) if actual_cycle_seconds > 0 else 0.0
        quality = 1.0  # no reject counter is wired yet; clearly reported as an estimate
        return {"availability": round(availability * 100, 1), "performance": round(performance * 100, 1),
                "quality": round(quality * 100, 1), "oee": round(availability * performance * quality * 100, 1),
                "production_counter": rows[0].production_counter,
                "basis": "estimated_from_samples; ideal_running_cycle_24s; quality_has_no_reject_signal"}

    @app.get("/api/v1/alarms", response_model=list[AlarmOut])
    def alarms(
        machine_id: int | None = None,
        state: str = Query(default="all", pattern="^(all|open|closed)$"),
        limit: int = Query(default=100, ge=1, le=500),
        db: Session = Depends(get_db),
    ):
        query = select(Alarm)
        if machine_id is not None:
            query = query.where(Alarm.machine_id == machine_id)
        if state == "open":
            query = query.where(Alarm.closed_at.is_(None))
        elif state == "closed":
            query = query.where(Alarm.closed_at.is_not(None))
        return db.scalars(query.order_by(Alarm.opened_at.desc()).limit(limit)).all()

    @app.post("/api/v1/alarms/{alarm_id}/acknowledge", response_model=AlarmAckOut)
    def acknowledge_alarm(alarm_id: int, request: Request, db: Session = Depends(get_db)):
        alarm = db.get(Alarm, alarm_id)
        if alarm is None:
            raise HTTPException(status_code=404, detail="Alarm not found")
        if alarm.closed_at is not None:
            raise HTTPException(status_code=409, detail="Closed alarm cannot be acknowledged")
        principal: Principal = request.state.principal
        alarm.acknowledged_by = principal.subject[:120]
        acknowledged_at = datetime.now(timezone.utc)
        db.add(AuditEvent(actor_sub=principal.subject[:160], action="alarm.acknowledge",
                          resource_type="alarm", resource_id=str(alarm.id), details={"alarm_code": alarm.alarm_code}))
        db.commit()
        return AlarmAckOut(id=alarm.id, state="acknowledged", acknowledged_by=principal.subject,
                           acknowledged_at=acknowledged_at)

    @app.post("/api/v1/ai/insights", response_model=AIInsightOut)
    async def ai_insights(request: Request, language: str = Query(default="en", pattern="^(en|tr)$"), db: Session = Depends(get_db)):
        if not settings.ai_gateway_token:
            raise HTTPException(status_code=503, detail="AI gateway is not configured")
        machine = db.get(Machine, 1)
        latest = db.scalar(select(TelemetrySample).where(TelemetrySample.machine_id == 1)
                           .order_by(TelemetrySample.sampled_at.desc(), TelemetrySample.id.desc()).limit(1))
        if machine is None or latest is None:
            raise HTTPException(status_code=409, detail="No telemetry is available for analysis")
        if age_seconds(latest.sampled_at) > app.state.stale_after_seconds or latest.quality != "good":
            raise HTTPException(status_code=409, detail="Latest telemetry is stale or invalid; AI analysis is unavailable")
        rows = db.scalars(select(TelemetrySample.vibration_mm_s).where(TelemetrySample.machine_id == 1)
                          .order_by(TelemetrySample.sampled_at.desc()).limit(30)).all()
        oee = machine_oee(1, db)
        state_name = {0: "stopped", 1: "idle", 2: "running", 3: "alarm"}.get(latest.machine_status, "unknown")
        evidence = {
            "machine_name": machine.name, "source": latest.source, "status": state_name,
            "spindle_rpm": latest.spindle_rpm, "spindle_load_pct": latest.spindle_load_pct,
            "vibration_mm_s": latest.vibration_mm_s, "coolant_temp_c": latest.coolant_temp_c,
            "tool_life_min": latest.tool_life_min, "production_counter": latest.production_counter,
            "alarm_code": latest.alarm_code, "availability_pct": oee["availability"],
            "performance_pct": oee["performance"], "oee_pct": oee["oee"],
            "recent_vibration_mm_s": list(reversed(rows)), "language": language,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
                response = await client.post(f"{settings.ai_gateway_url.rstrip('/')}/internal/v1/insights",
                    headers={"X-CNCIQ-AI-Token": settings.ai_gateway_token}, json=evidence)
            if response.status_code == 503:
                raise HTTPException(status_code=503, detail="AI provider is disabled or not configured")
            response.raise_for_status()
            result = AIInsightOut.model_validate(response.json())
        except HTTPException:
            raise
        except httpx.HTTPError as exc:
            logger.warning("AI gateway request failed: %s", exc.__class__.__name__)
            raise HTTPException(status_code=502, detail="AI gateway request failed") from exc
        principal: Principal = request.state.principal
        db.add(AuditEvent(actor_sub=principal.subject[:160], action="ai.insights.create",
                          resource_type="machine", resource_id="1", details={"language": language, "source": latest.source}))
        db.commit()
        return result

    @app.get("/api/v1/anomalies", response_model=list[AnomalyOut])
    def anomalies(
        machine_id: int | None = None,
        from_time: datetime | None = Query(default=None, alias="from"),
        to_time: datetime | None = Query(default=None, alias="to"),
        limit: int = Query(default=100, ge=1, le=500),
        db: Session = Depends(get_db),
    ):
        query = select(AnomalyEvent)
        if machine_id is not None:
            query = query.where(AnomalyEvent.machine_id == machine_id)
        if from_time:
            query = query.where(AnomalyEvent.created_at >= from_time)
        if to_time:
            query = query.where(AnomalyEvent.created_at <= to_time)
        return db.scalars(query.order_by(AnomalyEvent.created_at.desc()).limit(limit)).all()

    @app.websocket("/api/v1/stream")
    async def stream(websocket: WebSocket):
        if settings.auth_enabled:
            header = websocket.headers.get("authorization", "")
            if not header.startswith("Bearer "):
                await websocket.close(code=1008)
                return
            try:
                principal = verify_access_token(header[7:].strip())
                if not permits(principal, "cnciq_viewer"):
                    await websocket.close(code=1008)
                    return
            except Exception:
                await websocket.close(code=1008)
                return
        await websocket.accept()
        try:
            while True:
                with session_factory() as session:
                    latest = session.scalar(
                        select(TelemetrySample)
                        .where(TelemetrySample.machine_id == 1)
                        .order_by(TelemetrySample.sampled_at.desc(), TelemetrySample.id.desc())
                        .limit(1)
                    )
                    data = MachineStatus(
                        machine_id=1,
                        communication=(
                            "unknown" if latest is None else
                            ("connected" if age_seconds(latest.sampled_at) <= app.state.stale_after_seconds else "stale")
                        ),
                        telemetry_source=latest.source if latest else settings.telemetry_mode,
                        plc_communication=("not_selected" if settings.telemetry_mode == "simulation" else "connected" if app.state.collector.connected else "disconnected"),
                        last_sample_at=latest.sampled_at if latest else None,
                        age_seconds=age_seconds(latest.sampled_at) if latest else None,
                        plc_ready=latest.plc_ready if latest else None,
                        plc_state=latest.plc_state if latest else None,
                        alarm_code=latest.alarm_code if latest else None,
                        quality=latest.quality if latest else None,
                        latest=latest,
                    )
                await websocket.send_json(data.model_dump(mode="json"))
                await asyncio.sleep(1)
        except WebSocketDisconnect:
            return

    return app


app = create_app()
