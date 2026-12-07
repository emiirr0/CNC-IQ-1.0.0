# CNC-IQ — Intelligent CNC Monitoring System

Industrial CNC milling monitoring digital twin built with OpenPLC, Modbus TCP, FastAPI, MySQL, React/TypeScript, scikit-learn, and Docker Compose.

![CNC machining center](docs/images/cnc-machining-center.png)

## What it does

- Tracks spindle speed/load, feed rate, X/Y/Z positions, tool life, cycle time, vibration, coolant temperature, machine state, alarms, and production count.
- Exports bounded, audited telemetry and cycle history as CSV; lets authorized operators acknowledge alarms without clearing PLC state.
- Runs a CNC cycle simulator without physical hardware and labels simulation telemetry separately from PLC data.
- Reads OpenPLC telemetry over Modbus TCP; PLC safety and emergency-stop behavior stays outside the API.
- Stores telemetry, cycle history, anomalies, alarm state, configuration and audit records in MySQL.
- Calculates an explicitly estimated OEE and runs scikit-learn Isolation Forest in shadow mode.
- Provides a bilingual Turkish/English dark industrial dashboard.
- Offers an optional, private AI gateway for bounded read-only telemetry summaries. AI is disabled by default and never sends commands to a machine.

## Quick start

Requirements: Docker Desktop with Linux containers. In the project directory:

```powershell
Copy-Item .env.example .env
docker compose -f deploy/compose.yaml up -d --build
```

Open the dashboard at `http://localhost:5173`, API health at `http://localhost:8000/api/v1/health`, and OpenPLC Runtime at `https://localhost:8443`. Local ports bind to loopback. The default mode is `TELEMETRY_MODE=simulation`.

## PLC mode

Compile `plc/src/monitoring.st` in OpenPLC Editor v4 and confirm the 16-register CNC-IQ v2 map. The currently running Runtime may still contain the legacy 12-register map. Do not enable `plc` or `simulation_plc` until the CNC-IQ program/map is loaded. In `simulation_plc`, the digital twin writes to OpenPLC; in `plc`, the API only reads. These sources are displayed distinctly.

The PLC sample monitors signals and generates alarms; this repository does not issue spindle or axis commands. E-stop and safety interlocks remain in the PLC/safety circuits. The sample is not a certified safety system.

## AI setup

AI is disabled by default. Configure `AI_PROVIDER`, `AI_API_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` in a protected environment, plus a random `AI_GATEWAY_TOKEN`. Never commit secrets. See [AI integration](docs/ai-integration.md). The gateway accepts an OpenAI-compatible API endpoint; no provider is selected by this repository.

## Project layout

| Path | Responsibility |
| --- | --- |
| `plc/` | OpenPLC Structured Text and register map |
| `services/simulator/` | Digital twin and HTTP/Modbus telemetry sources |
| `services/api/` | FastAPI, auth/RBAC, collection, OEE, alarms, audit and AI orchestration |
| `services/ai-gateway/` | Private provider adapter; disabled until configured |
| `services/anomaly/` | Isolation Forest anomaly scoring |
| `frontend/` | React + TypeScript dashboard and production Nginx image |
| `database/` | MySQL schema and data-retention resources |
| `deploy/` | Development and production-shaped Docker Compose configurations |
| `docs/` | Architecture, security, deployment, user guide and register map |

## Verify changes

```powershell
python -m pytest services/simulator/tests services/api/tests services/anomaly/tests services/ai-gateway/tests -q
Push-Location frontend; npm ci; npm run build; Pop-Location
docker compose -f deploy/compose.yaml config --quiet
```

GitHub Actions runs Python tests and the dashboard production build on pushes and pull requests. The development AI-gateway process reuses the API's Python runtime image; production builds it as a separate minimal service image.

## Documentation

- [System architecture](docs/architecture.md)
- [Security and roles](docs/security.md)
- [AI integration](docs/ai-integration.md)
- [Deployment](docs/deployment.md)
- [Operator guide](docs/user-guide.md)
- [Security reporting](SECURITY.md)
- [Contribution guide](CONTRIBUTING.md)
- [API and database](docs/api-database.md)
- [Modbus register map](docs/modbus-map.md)
- [Anomaly analysis](docs/anomaly.md)

## Production readiness

This is a production-shaped reference implementation, not a site-certified industrial control product. Before company deployment, configure the organization's OIDC provider and secrets manager, review the threat model, validate CNC vendor connectivity and safety, set machine-specific OEE targets, test backup/restore, and complete hardware-in-the-loop acceptance. See [production deployment boundaries](docs/deployment.md).

No software license is included; select and add the license appropriate to your organization before publishing a public repository.
