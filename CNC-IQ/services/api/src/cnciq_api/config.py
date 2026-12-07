from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./cnciq.db")
    modbus_host: str = os.getenv("MODBUS_HOST", "127.0.0.1")
    modbus_port: int = int(os.getenv("MODBUS_PORT", "502"))
    modbus_device_id: int = int(os.getenv("MODBUS_DEVICE_ID", "1"))
    collector_enabled: bool = os.getenv("COLLECTOR_ENABLED", "false").lower() == "true"
    telemetry_mode: str = os.getenv("TELEMETRY_MODE", "simulation").lower()
    simulator_token: str = os.getenv("SIMULATOR_TOKEN", "local-simulation-token")
    auth_enabled: bool = os.getenv("AUTH_ENABLED", "false").lower() == "true"
    oidc_issuer: str = os.getenv("OIDC_ISSUER", "")
    oidc_jwks_url: str = os.getenv("OIDC_JWKS_URL", "")
    oidc_audience: str = os.getenv("OIDC_AUDIENCE", "cnciq-api")
    ai_gateway_url: str = os.getenv("AI_GATEWAY_URL", "http://ai-gateway:8001")
    ai_gateway_token: str = os.getenv("AI_GATEWAY_TOKEN", "")
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "20"))
    collector_interval_seconds: float = float(os.getenv("COLLECTOR_INTERVAL_SECONDS", "1"))
    stale_after_seconds: int = int(os.getenv("STALE_AFTER_SECONDS", "5"))
    anomaly_model_path: str = os.getenv("ANOMALY_MODEL_PATH", "models/iforest.joblib")
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    )


settings = Settings()
if settings.telemetry_mode not in {"simulation", "simulation_plc", "plc"}:
    raise ValueError("TELEMETRY_MODE must be 'simulation', 'simulation_plc' or 'plc'")
if settings.auth_enabled and not (settings.oidc_issuer and settings.oidc_jwks_url and settings.oidc_audience):
    raise ValueError("OIDC_ISSUER, OIDC_JWKS_URL and OIDC_AUDIENCE are required when AUTH_ENABLED=true")
if settings.auth_enabled:
    for endpoint in (settings.oidc_issuer, settings.oidc_jwks_url):
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"}:
            raise ValueError("OIDC issuer and JWKS endpoints must use HTTPS")
