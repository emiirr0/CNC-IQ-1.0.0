# Security and access control

CNC-IQ separates the read-only monitoring plane from machine safety and actuation. This release contains no CNC motion command API. Emergency stop and interlock behavior remains in the PLC and certified safety circuitry.

## Identity and roles

Set `AUTH_ENABLED=true` and configure `OIDC_ISSUER`, `OIDC_JWKS_URL`, and `OIDC_AUDIENCE` to use the organization's OpenID Connect provider. For production UI builds also set `VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`, and `VITE_OIDC_API_SCOPE`; register `https://<dashboard-host>/auth/callback` as an allowed redirect URI in the IdP. The dashboard uses Authorization Code with PKCE and keeps tokens in tab-scoped session storage. The API validates signed RS256 access tokens, issuer, audience, and time claims. It stores no user passwords. Map IdP roles to:

| Role | Access |
| --- | --- |
| `cnciq_viewer` | Read dashboards, telemetry and request read-only AI insights |
| `cnciq_operator` | Viewer access plus alarm acknowledgement |
| `cnciq_admin` | All current API operations |

For local development only, auth is disabled by default and routes act as a local administrator. Production Compose enables auth. Do not expose the development Compose stack to an untrusted network.

## Secrets and network

Never commit `.env`, IdP credentials, AI provider keys, database backups, or certificates. Production should use an organization secret manager and unique values for database credentials, simulator token, and `AI_GATEWAY_TOKEN`. The AI gateway and MySQL have no host ports in the production Compose overlay. Only Caddy serves public HTTP/HTTPS. Put the deployment behind a restricted industrial network/VPN and allowlist the needed source networks.

Simulation ingestion uses a separate shared token. The AI gateway uses a service token and validates a strict, bounded evidence schema. Provider calls require HTTPS except local development endpoints. AI text is advisory and can be wrong; it never reaches PLC registers.

## Operational prerequisites

Before production use, complete an organization security review, configure centralized identity and secrets, enforce TLS and firewall policy, set backup/restore objectives, monitor audit logs, scan built images and dependencies, and validate recovery. The OpenPLC sample is a monitoring example and is not a certified safety system.
