# OWASP API Security Top 10 (2023) mapping

This mapping documents demonstrated controls and remaining scope. See the [official OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/).

| Category | Implemented control or scope | Evidence |
| --- | --- | --- |
| API1 Broken Object Level Authorization | Tenant and ticket relationship predicates across reads and writes, with composite foreign keys | Ticket, incident and admin tests. Live PostgreSQL returned 404 across tenants in both directions and rejected a foreign ticket owner. |
| API2 Broken Authentication | Argon2id, token claims, rotation, revocation and address budget | Identity tests and hashing |
| API3 Broken Object Property Level Authorization | Explicit fields, role-separated mutations, controlled output | Protected fields, safe response tests |
| API4 Unrestricted Resource Consumption | Bounded body, pagination and request budgets | Declared/streamed body, pagination and 429 tests |
| API5 Broken Function Level Authorization | Central role gates and scoped admin targets | Employee and admin denial tests |
| API6 Unrestricted Access to Sensitive Business Flows | Limits on auth and writes, gated user creation, closed record rules | Workflow and rate-limit tests. Per-tenant fraud controls are outside scope. |
| API7 Server Side Request Forgery | No server-side arbitrary URL fetch feature | Design review only. A future integration needs destination allowlists, egress filtering, redirect and DNS handling. |
| API8 Security Misconfiguration | Hardened default, loopback publishing, non-root API, restricted database role, explicit CORS and CSP | Container inspection, PostgreSQL role check, security header tests, and passive ZAP retest |
| API9 Improper Inventory Management | Versioned API, endpoint inventory and generated OpenAPI with local-only Swagger assets | Live local Swagger rendering, schema tests, and hardened 404 checks |
| API10 Unsafe Consumption of APIs | No application outbound data integration | Outside current scope. Future integrations need schema validation, deadlines and destination controls. |

[Runtime evidence](../examples/sanitized-reports/docker-postgres.json) · [Scanner evidence](../examples/sanitized-reports/security-scan-summary.json)
