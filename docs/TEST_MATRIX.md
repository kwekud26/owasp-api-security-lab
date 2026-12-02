# Test matrix

The tests migrate and seed a temporary baseline, then copy it per test. Pytest parametrization covers distinct claims, endpoints, methods and boundary values.

| File | Controls covered |
| --- | --- |
| [Unit controls](../tests/unit/test_controls.py) | Argon2id, opaque digest representation, signing-key and CORS settings, seed idempotency, tenant foreign keys, uniqueness, DB status constraints |
| [Integration workflows](../tests/integration/test_workflows.py) | Health and local schema, secure defaults, identity response, ticket lifecycle and filtering, assigned analyst access, comments and audit activity, incident lifecycle, admin provisioning and role changes, per-tenant uniqueness |
| [Identity regressions](../tests/security/test_identity.py) | Token expiration, signature, audience, issuer, required claims, malformed auth, generic login errors, refresh rotation, replay revocation, logout, disabled accounts and safe fields |
| [Authorization regressions](../tests/security/test_authorization.py) | Ticket ownership, cross-tenant read/update/delete, incident isolation, scoped administration, functions, role and protected properties, foreign assignment, closure requirements |
| [Boundary regressions](../tests/security/test_boundaries.py) | Pagination, declared and streamed payload limits, rate limits, headers, CORS, safe errors, correlated audit evidence and SQL parameter binding |
