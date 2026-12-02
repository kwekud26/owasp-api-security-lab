# Security controls

## Role permissions

| Capability | Employee | Support analyst | Security analyst | Tenant admin |
| --- | --- | --- | --- | --- |
| Create an owned ticket | Yes | Yes | Yes | Yes |
| Read or comment on an authorized ticket | Owned | Owned or assigned | Owned | Same tenant |
| Edit an open ticket description | Owned | Owned | Owned | Same tenant |
| Transition an open ticket | | Assigned | | Same tenant |
| Assign a ticket or delete a closed ticket | | | | Same tenant |
| Investigate and close incidents | | | Same tenant | Same tenant |
| Manage non-admin users and review audit events | | | | Same tenant |

## Identity

- pwdlib Argon2id protects stored passwords. Account creation enforces length and basic diversity. Unknown users are checked against a dummy hash. Authentication failures use a generic response.
- PyJWT enforces HS256, audience, issuer, expiration and required claims. The server reloads the current account and checks for a usable token family on every authorized request.
- Rotation consumes each opaque refresh token once and retains its original family expiration. Reuse revokes the family. Logout, account role changes and deactivation revoke sessions.
- The signing key is required and validated at startup. Generated demo secrets belong in a private local file or environment.

## Requests and audit

- Input models forbid unknown properties and output models enumerate fields. Protected identity and tenancy properties come from the authenticated account.
- Bounded body buffering handles declared and streamed request sizes. Address-based budgets cover total traffic, authentication and writes in a single process.
- CORS is disabled by default. Configured origins must be explicit. Security headers and correlation IDs are emitted on normal responses and errors. Swagger UI and schema exposure require local configuration.
- Structured events store outcome, UTC timestamp, event/request IDs and available actor and tenant IDs. A denied object lookup records a scoped denial for both absent and inaccessible objects. This avoids an extra cross-tenant existence lookup. A failed unauthenticated login may have no tenant or actor.
- Global audit records and per-tenant records use one datastore. The tenant audit API is tenant scoped. An operational deployment would need retention, integrity protection and an external event sink.

## CI and limitations

Ruff, tests, Bandit, pip-audit and Gitleaks gate the Python job. The image job builds without publishing, gates on high or critical Trivy findings, and uses a passive ZAP plan on a Docker network with no external route. Require both jobs in a GitHub ruleset and require pull-request reviews for changes to authorization and workflows. Keep CI report artifacts short-lived if adding richer telemetry. Current deployment uses one process and local storage. A distributed service needs a shared limiter, TLS termination, token/key lifecycle automation and operational monitoring.
