# AI analysis gateway

```mermaid
flowchart LR
  UI[Dashboard] -->|POST /api/v1/ai/insights| API[FastAPI]
  API -->|latest bounded telemetry + OEE| GW[Private AI gateway]
  GW -->|HTTPS, configured provider only| LLM[OpenAI-compatible provider]
  GW --> API
  API -->|advisory JSON| UI
  API -. audit event .-> DB[(MySQL)]
  PLC[OpenPLC / CNC] -. read-only telemetry .-> API
```

The browser never receives provider credentials. The API selects a bounded evidence set and calls the private `ai-gateway` service using `AI_GATEWAY_TOKEN`. The gateway supports an OpenAI-compatible `/chat/completions` endpoint and is disabled by default. No provider call occurs until `AI_PROVIDER`, `AI_API_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` are configured.

Inputs are limited to machine status, spindle speed/load, vibration, coolant temperature, tool life, production count, alarm code, estimated OEE, and up to 30 vibration observations. Extra fields are rejected. The response is structured into summary, findings, and safe observational checks. Provider failure returns an error; there is no fabricated fallback. Successful requests are audit logged. AI output is advisory and must not be used as a safety decision or automatic maintenance authorization.

Example configuration:

```dotenv
AI_PROVIDER=openai-compatible
AI_API_BASE_URL=https://provider.example/v1
AI_API_KEY=<from-your-secret-manager>
AI_MODEL=<approved-model>
AI_GATEWAY_TOKEN=<long-random-service-token>
```

For a local provider, use an HTTPS endpoint where possible. The gateway allows `http://localhost`, `127.0.0.1`, or `ai-provider` for isolated local development only.
