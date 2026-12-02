# Changelog

## Unreleased

- Verified Docker Desktop and Compose on WSL 2, including healthy services, non-root API execution, and loopback-only host publishing.
- Separated PostgreSQL administrator and application roles, added authenticated database health checks, and verified Alembic and cross-tenant isolation on PostgreSQL 17.12.
- Updated both image builds, removed the API’s runtime package installer, and replaced PostgreSQL’s vulnerable Go privilege helper. Both Trivy High/Critical gates passed.
- Bundled verified same-origin Swagger UI assets and tightened CSP. The scoped passive ZAP retest reported one informational alert.
- Reran 76 tests at 96.12% combined coverage plus Ruff, Bandit, pip-audit, and Gitleaks. Added sanitized reports and screenshots.

## 1.0.0

- Introduced a two-tenant help desk API with ticket, incident, administration and audit endpoints.
- Added Argon2id authentication, JWT validation, refresh rotation and revocation, tenant-scoped authorization and request budgets.
- Added Alembic migrations, fictional seed data, offline regression tests and security CI configuration.
