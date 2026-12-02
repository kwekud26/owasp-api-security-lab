# Security assessment

Validation ran on December 1, 2026, on Windows using Docker Desktop with the WSL 2 Linux backend. The Compose integration checks used synthetic data and the passive scan used a disposable API. Scanner database timestamps use UTC.

| Check | Observed result |
| --- | --- |
| Docker Engine and Compose | Client and server 29.10.1, Compose v5.8.1. Both images built and both services became healthy. |
| API container | PID 1 ran as UID/GID 10001 with a read-only root, writable tmpfs at `/tmp`, zero effective and bounding capabilities, `no-new-privileges`, and seccomp filtering. The host port was bound to `127.0.0.1:8000`. |
| PostgreSQL container | PostgreSQL 17.12 ran as UID 70 with no published host port. Its health check authenticated as the restricted application role. |
| Application and migrations | Host `/healthz` returned 200. Alembic reached revision `0001` and found no new upgrade operations. The first seed run created 16 users and the repeat created zero. Hardened `/docs` and `/openapi.json` returned 404. Anonymous identity returned 401. |
| PostgreSQL tenant boundaries | Each tenant saw 20 tickets and 10 incidents. Own records returned 200 and foreign records returned 404 in both directions. A same-tenant comment returned 201 and persisted. Four correlated denials were written to PostgreSQL. Its composite foreign key rejected a foreign ticket owner with SQLSTATE `23503`. |
| Pytest and coverage | 76 passed, zero failed or skipped. Combined application line and branch coverage was 96.12% on Windows with Python 3.14.2. |
| Ruff, Bandit and dependency consistency | Ruff and `pip check` passed. Bandit reported zero findings and zero scan errors. |
| pip-audit | 71 installed packages audited, zero skips and zero known vulnerabilities reported. |
| Gitleaks | No leaks in the staged change or local Git history. |
| Trivy 0.77.0 | Zero findings across the final API and PostgreSQL image targets at every reported severity. Both High/Critical gates exited 0. |
| ZAP 2.17.1 | Four fixed unauthenticated GET requests observed in the disposable network. The final scan completed with one informational `Modern Web Application` alert and zero Low, Medium, or High alerts. |
| Workflow syntax and hosted CI | `actionlint` passed locally. See [GitHub Actions](https://github.com/kwekud26/owasp-api-security-lab/actions/workflows/security-ci.yml) for hosted results. |

## Findings and remediation

- **PostgreSQL privileges.** The original profile initialized its application account as a PostgreSQL superuser with database- and role-creation privileges. The revised profile uses separate administrator and application credentials. The API’s `lab` role owns the lab database for Alembic and has no superuser, role or database creation, replication, or RLS bypass flags. The database health check verifies those flags over an authenticated TCP connection.
- **Container packages.** Baseline Trivy reported 55 High package matches on the API image and 1 Critical plus 36 High matches on PostgreSQL. Several API matches repeated across Debian binary packages, and the reported setuptools entry came from pip’s bundled SBOM. The API now uses an updated Alpine base and removes pip from runtime after dependency validation. The PostgreSQL build applies available Alpine updates and replaces the old Go-based `gosu` with Alpine’s `su-exec`. The updated container still initializes fresh volumes and drops its server process to UID 70. Both final image IDs in the scan report match the running containers. No vulnerability suppression was used.
- **Local Swagger.** Baseline ZAP reported four Medium alert groups and one Low group on `/docs`. They covered missing CSP `base-uri` and `form-action`, inline scripts and styles, missing integrity on CDN resources, and cross-domain JavaScript. The app now serves same-origin Swagger UI 5.36.0, removes inline scripts and styles from its policy, and sets `base-uri` and `form-action` to `none`. The release archive was verified against npm’s published SHA-512 integrity value and ships with its upstream license and notice. Chrome verified that the UI loads and renders the API operations with external hosts blocked. The informational alert identifies Swagger as a JavaScript application. [Swagger UI release](https://www.npmjs.com/package/swagger-ui-dist/v/5.36.0)

The initial native assessment also verified UTC normalization on SQLite comment reads, the supported TestClient transport, and generic database-error handling with request correlation. [Native loopback verification](../examples/sanitized-reports/loopback-verification.json)

## Coverage and limitations

- The passive scan observed four unauthenticated GET requests to `/healthz`, `/docs`, `/openapi.json`, and `/api/v1/me` on the local-mode API. Authenticated flows and tenant isolation were verified through Pytest and the PostgreSQL verifier. Scan coverage is limited to the observed traffic. [ZAP passive scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/)
- The image findings are a snapshot of the Trivy database and recognized package targets. The scans cover Alpine packages and the API’s detected Python packages. The bundled browser assets and unrecognized components are outside that demonstrated coverage. [Trivy vulnerability scanning](https://trivy.dev/docs/dev/guide/scanner/vulnerability/)
- Tenant isolation is application-enforced. Composite foreign keys protect tenant relationships, and the lab operates without PostgreSQL row-level security. The database owner can modify the lab schema. The single-process limiter, loopback HTTP, locally managed secrets and audit retention, and lack of MFA reflect the lab deployment scope.

See the [runtime and tenant isolation report](../examples/sanitized-reports/docker-postgres.json), [scanner summary](../examples/sanitized-reports/security-scan-summary.json), and [test metrics](../examples/sanitized-reports/test-results.json). The [validation screenshot](../examples/screenshots/docker-validation.png) renders sanitized execution results. The [Swagger screenshot](../examples/screenshots/docker-swagger.png) shows the running UI.
