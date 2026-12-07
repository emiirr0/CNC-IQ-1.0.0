# Deployment guide

## Local development

1. Copy `.env.example` to `.env` and set local credentials.
2. Run `docker compose -f deploy/compose.yaml up -d --build`.
3. Open `http://localhost:5173`. API health is at `http://localhost:8000/api/v1/health`; OpenPLC Runtime is at `https://localhost:8443`.
4. Keep `TELEMETRY_MODE=simulation` until the CNC-IQ v2 PLC program has been compiled and deployed.

Python images use the official `https://pypi.org/simple` index by default. Organizations using an approved package mirror can override it with `docker compose -f deploy/compose.yaml build --build-arg PIP_INDEX_URL=https://<approved-mirror>/simple api`.

## Production-shaped deployment

Set a public DNS name to the host and make ports 80/443 reachable for Caddy certificate provisioning. Create a production `.env` outside version control with unique database passwords, URL-safe database password characters, simulator and AI service tokens, `PUBLIC_DOMAIN`, `TLS_EMAIL`, `VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`, and complete OIDC issuer/JWKS/audience configuration. Register the dashboard callback URL with the IdP. The production overlay refuses to start when required credentials are missing. Then run:

```sh
docker compose -f deploy/compose.yaml -f deploy/compose.prod.yaml up -d --build
```

Only Caddy publishes ports in the production overlay. MySQL, OpenPLC, API, simulator and AI gateway remain private to the Compose network. Place the host behind company network controls, configure backups and alerting, and pin reviewed image versions before rollout.

## PLC mode transition

The currently running OpenPLC Runtime uses the legacy register map. Do not select `plc` or `simulation_plc` until `plc/src/monitoring.st` is compiled in OpenPLC Editor and the 16-register CNC-IQ v2 map has been confirmed in Runtime. For `simulation_plc`, the digital twin writes to OpenPLC. For `plc`, the API reads only. These modes are separate and their telemetry source labels are preserved.

## Production readiness boundaries

This repository gives a production deployment shape, not a site-certified production system. Company-specific IdP setup, safety assessment, CNC vendor protocol integration, OEE recipe targets, monitoring/backup operations, vulnerability review, and hardware-in-the-loop acceptance remain site responsibilities. No CNC vendor adapter or certified safety logic is included.
