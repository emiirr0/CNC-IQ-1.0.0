from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from fastapi.testclient import TestClient

from cnciq_api.main import create_app
from cnciq_api.config import settings
from cnciq_api.models import Alarm, AuditEvent, Machine, TelemetrySample


def make_test_client():
    app = create_app("sqlite://", collector_enabled=False, initialize_schema=True)
    return app, TestClient(app)


def test_health_and_seeded_machine():
    app, client = make_test_client()
    with client:
        assert client.get("/api/v1/health").json()["status"] == "ok"
        response = client.get("/api/v1/machines")
        assert response.status_code == 200
        assert response.json()[0]["provider_type"] == "simulation"
    app.state.engine.dispose()


def test_readiness_local_identity_and_alarm_ack_audit():
    app, client = make_test_client()
    with client:
        assert client.get("/api/v1/health/ready").json()["database"] == "connected"
        assert client.get("/api/v1/auth/me").json()["roles"] == ["cnciq_admin"]
        with app.state.session_factory() as db:
            alarm = Alarm(machine_id=1, alarm_code=1102, severity="warning")
            db.add(alarm)
            db.commit()
            alarm_id = alarm.id
        response = client.post(f"/api/v1/alarms/{alarm_id}/acknowledge")
        assert response.status_code == 200
        assert response.json()["state"] == "acknowledged"
        with app.state.session_factory() as db:
            assert db.query(AuditEvent).one().action == "alarm.acknowledge"
    app.state.engine.dispose()


def test_auth_enabled_protects_api_but_leaves_health_public():
    previous = settings.auth_enabled
    object.__setattr__(settings, "auth_enabled", True)
    app, client = make_test_client()
    try:
        with client:
            assert client.get("/api/v1/health").status_code == 200
            assert client.get("/api/v1/machines").status_code == 401
    finally:
        object.__setattr__(settings, "auth_enabled", previous)
        app.state.engine.dispose()


def test_csv_exports_are_bounded_and_audited():
    app, client = make_test_client()
    with client:
        telemetry = client.get("/api/v1/machines/1/telemetry.csv?limit=10")
        cycles = client.get("/api/v1/machines/1/cycles.csv?limit=10")
        assert telemetry.status_code == 200 and "spindle_rpm" in telemetry.text
        assert cycles.status_code == 200 and "cycle_no" in cycles.text
        assert client.get("/api/v1/machines/1/telemetry.csv?limit=100001").status_code == 422
        with app.state.session_factory() as db:
            assert db.query(AuditEvent).count() == 2
    app.state.engine.dispose()


def test_status_unknown_then_connected_and_stale():
    app, client = make_test_client()
    with client:
        assert client.get("/api/v1/machines/1/status").json()["communication"] == "unknown"
        with app.state.session_factory() as db:
            db.add(
                TelemetrySample(
                    machine_id=1,
                    sampled_at=datetime.now(timezone.utc),
                    plc_ready=True,
                    plc_state=1,
                    alarm_code=0,
                    sensor_status=1,
                    quality="good",
                    source="test",
                    sequence=1,
                    raw_registers=[2400] * 16,
                )
            )
            db.commit()
        status = client.get("/api/v1/machines/1/status").json()
        assert status["communication"] == "connected"
        assert status["latest"]["spindle_rpm"] == 0
        with app.state.session_factory() as db:
            sample = db.scalar(select(TelemetrySample))
            sample.sampled_at = datetime.now(timezone.utc) - timedelta(seconds=30)
            db.commit()
        assert client.get("/api/v1/machines/1/status").json()["communication"] == "stale"
        assert client.get("/api/v1/machines/99/status").status_code == 404
    app.state.engine.dispose()


def test_telemetry_limit_is_bounded_and_alarm_state_filter_works():
    app, client = make_test_client()
    with client:
        with app.state.session_factory() as db:
            db.add(Alarm(machine_id=1, alarm_code=1003, severity="warning"))
            db.commit()
        assert client.get("/api/v1/machines/1/telemetry?limit=2001").status_code == 422
        assert len(client.get("/api/v1/alarms?state=open").json()) == 1
        assert len(client.get("/api/v1/alarms?state=closed").json()) == 0
    app.state.engine.dispose()


def test_collector_persists_samples_alarm_transitions_and_observed_cycles():
    app, client = make_test_client()
    with client:
        collector = app.state.collector
        collector.store_registers([2400, 520, 1350, 780, 2100, 920, 410, 15, 2, 7, 125, 238, 24, 1, 1102, 2])
        collector.store_registers([0, 0, 1350, 780, 2100, 0, 410, 0, 1, 5, 35, 230, 24, 1, 0, 1])

        telemetry = client.get("/api/v1/machines/1/telemetry?limit=2").json()
        assert len(telemetry) == 2
        assert telemetry[1]["quality"] == "sensor_fault"
        assert telemetry[1]["spindle_rpm"] == 2400
        assert telemetry[1]["spindle_load_pct"] == 92
        assert len(client.get("/api/v1/alarms?state=open").json()) == 0
        assert len(client.get("/api/v1/alarms?state=closed").json()) == 1
        cycles = client.get("/api/v1/machines/1/cycles").json()
        assert cycles[0]["result"] == "observed"
        assert cycles[0]["source"] == "openplc"
        assert client.get("/api/v1/machines/1/oee").status_code == 200
    app.state.engine.dispose()


def test_simulation_ingest_is_authenticated_and_provenance_is_explicit():
    app, client = make_test_client()
    frame = {"tick": 7, "phase": "cut", "spindle_rpm": 1450, "feed_rate": 444,
             "x_position_mm": 150, "y_position_mm": 80, "z_position_mm": 202,
             "spindle_load_pct": 60, "tool_life_min": 420, "cycle_time_s": 7,
             "machine_status": 2, "vibration_mm_s": 1.3, "coolant_temp_c": 22,
             "production_counter": 0, "data_valid": True, "sensor_fault": False,
             "heartbeat": True, "simulated_estop": False}
    with client:
        assert client.post("/api/v1/internal/simulation-sample", json=frame).status_code == 401
        accepted = client.post("/api/v1/internal/simulation-sample", json=frame,
                               headers={"X-Simulator-Token": "local-simulation-token"})
        assert accepted.status_code == 202
        status = client.get("/api/v1/machines/1/status").json()
        assert status["telemetry_source"] == "simulation"
        assert status["plc_communication"] == "not_selected"
        assert status["latest"]["spindle_rpm"] == 1450
        next_frame = {**frame, "tick": 25, "machine_status": 1}
        client.post("/api/v1/internal/simulation-sample", json=next_frame,
                    headers={"X-Simulator-Token": "local-simulation-token"})
        cycles = client.get("/api/v1/machines/1/cycles").json()
        assert cycles[0]["source"] == "simulation"
        assert cycles[0]["result"] == "observed"
    app.state.engine.dispose()
