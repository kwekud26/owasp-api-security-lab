# Security assessment

Local verification ran on December 1, 2026, using Windows and Python 3.14.2 in a dedicated virtual environment. UTC timestamps can fall on the following calendar date.

| Check | Observed result |
| --- | --- |
| Dependency installation and pip check | Installed successfully. No broken requirements. |
| Ruff | Passed for application, scripts, migrations and tests. |
| Alembic | Initial SQLite upgrade succeeded. No schema drift detected by alembic check. |
| Seed | First run generated 16 users for two fictional tenants. Second run created zero users. Tests verified 40 tickets, 20 incidents and 50 initial audit events. |
| Pytest and coverage | 76 passed, zero failed. Combined line and branch coverage was 96.07% for application code. |
| Native Uvicorn and HTTPX | Verified health, generated OpenAPI, authenticated scoped ticket list, employee incident denial, admin incident list and audit correlation over loopback. |
| Bandit | Zero findings for application, scripts and migrations. |
| pip-audit | 71 installed packages audited, zero skips and zero known vulnerabilities reported. |
| Gitleaks | No leaks detected in the staged technical files or initial commit. |
| Workflow syntax | actionlint passed. Compose and ZAP YAML parsed. |
| Docker, PostgreSQL, Trivy image scan, passive ZAP | Pending runtime verification because Docker is absent on the local host. |
| Hosted GitHub Actions | Pending publication and an actual workflow run. |

## Findings and remediation

- The first full suite found inconsistent timezone output for newly written and retrieved comments. SQLite dropped the stored timezone marker. The response schema now normalizes stored UTC timestamps and the comment workflow test passes.
- The first TestClient run emitted a dependency deprecation warning. The development environment now includes Starlette's recommended HTTP transport. HTTPX is used for the native loopback smoke check.
- A database error regression confirms the API returns a generic error and logs a correlation ID. The injected test exception's contents are absent from the response and process log.
- The passive ZAP plan uses four fixed read requests in a disposable network, including the generated OpenAPI document. It covers unauthenticated HTTP behavior and response headers. Authentication, tenant isolation and business authorization are covered by Pytest. No ZAP or Trivy findings are available before a scan runs.

See the [sanitized loopback report](../examples/sanitized-reports/loopback-verification.json) and [test metrics](../examples/sanitized-reports/test-results.json).
