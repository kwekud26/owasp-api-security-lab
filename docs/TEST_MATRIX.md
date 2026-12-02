# Test matrix

The tests migrate and seed a temporary baseline, then copy it per test. Pytest parametrization covers distinct claims, endpoints, methods and boundary values.

| File | Controls covered |
| --- | --- |
| [Unit controls](../tests/unit/test_controls.py) | Argon2id, opaque digest representation, signing-key and CORS settings, seed idempotency, tenant foreign keys, uniqueness, DB status constraints |
| [Integration workflows](../tests/integration/test_workflows.py) | Health and local schema, secure defaults, identity response, ticket lifecycle and filtering, assigned analyst access, comments and audit activity, incident lifecycle, admin provisioning and role changes, per-tenant uniqueness |
| [Identity regressions](../tests/security/test_identity.py) | Token expiration, signature, audience, issuer, required claims, malformed auth, generic login errors, refresh rotation, replay revocation, logout, disabled accounts and safe fields |
| [Authorization regressions](../tests/security/test_authorization.py) | Ticket ownership, cross-tenant read/update/delete, incident isolation, scoped administration, functions, role and protected properties, foreign assignment, closure requirements |
| [Boundary regressions](../tests/security/test_boundaries.py) | Pagination, declared and streamed payload limits, rate limits, headers, CORS, safe errors, correlated audit evidence and SQL parameter binding |

The full suite passed 76 tests at 96.12% combined application line and branch coverage. [Test metrics](../examples/sanitized-reports/test-results.json)

| Runtime check | Verified result |
| --- | --- |
| Docker Desktop and Compose | WSL 2 backend. API and PostgreSQL healthy. API published only at `127.0.0.1:8000`. |
| API runtime | UID/GID 10001, read-only root, dropped capabilities, seccomp filtering, and `no-new-privileges`. |
| Alembic and seed | PostgreSQL revision `0001` at head, no schema drift. First seed created 16 users, repeat created zero. |
| Live PostgreSQL workflows | Health 200, unauthenticated identity 401, hardened docs and schema 404, and same-tenant comment 201 with durable persistence. |
| Two-tenant integration | Per-tenant ticket and incident lists were disjoint. Detail requests across tenants returned 404 both ways. Four audit records persisted. A composite foreign key rejected a foreign owner with SQLSTATE `23503`. |
| Container and HTTP scans | Both Trivy image gates exited 0. Passive ZAP reported one informational alert. |

[PostgreSQL verifier](../scripts/verify_postgres.py) · [Runtime report](../examples/sanitized-reports/docker-postgres.json) · [Scanner summary](../examples/sanitized-reports/security-scan-summary.json)
