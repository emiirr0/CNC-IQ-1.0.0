from fastapi.testclient import TestClient

from cnciq_ai.main import AISettings, create_app


def evidence():
    return {
        "machine_name": "CNC Milling Center 01", "source": "simulation", "status": "running",
        "spindle_rpm": 4200, "spindle_load_pct": 62, "vibration_mm_s": 1.4,
        "coolant_temp_c": 24, "tool_life_min": 80, "production_counter": 9,
        "alarm_code": 0, "availability_pct": 90, "performance_pct": 80, "oee_pct": 72,
        "recent_vibration_mm_s": [1.2, 1.3, 1.4], "language": "en",
    }


def test_gateway_requires_internal_service_credential():
    client = TestClient(create_app(AISettings(internal_token="service-token")))
    response = client.post("/internal/v1/insights", json=evidence())
    assert response.status_code == 401


def test_provider_disabled_fails_closed_with_authenticated_request():
    client = TestClient(create_app(AISettings(internal_token="service-token", provider="disabled")))
    response = client.post("/internal/v1/insights", json=evidence(), headers={"X-CNCIQ-AI-Token": "service-token"})
    assert response.status_code == 503


def test_evidence_is_bounded_and_rejects_unknown_fields():
    client = TestClient(create_app(AISettings(internal_token="service-token")))
    payload = evidence() | {"operator_password": "never-forward-this"}
    response = client.post("/internal/v1/insights", json=payload, headers={"X-CNCIQ-AI-Token": "service-token"})
    assert response.status_code == 422
