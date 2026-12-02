# OWASP API Security Lab

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-ORM-D71F00) ![OWASP](https://img.shields.io/badge/OWASP-API%20Top%2010%202023-222222)

A multi-tenant help desk and security incident API for two fictional organizations, Meridian Health Systems and Northbridge Technologies. It demonstrates server-side tenant isolation, least-privilege role permissions, local audit evidence, and automated verification. The seed creates 16 users, 40 support tickets, 20 incidents and 50 audit events using synthetic content.

## Verified results

| Check | Local result on December 1, 2026 |
| --- | --- |
| Automated tests | **76 passed, 96.12% combined line and branch coverage** |
| Static and dependency checks | Ruff passed. Bandit reported zero findings. pip-audit reported zero known vulnerabilities across 71 packages. Gitleaks reported zero leaks. |
| Docker and PostgreSQL | Both services were healthy under Docker Desktop with WSL 2. The API ran as non-root with a read-only root filesystem and all Linux capabilities dropped. PostgreSQL 17.12 passed Alembic and live tenant-isolation checks. |
| Trivy | Zero findings in the final scan targets for the API and PostgreSQL images. |
| OWASP ZAP | One informational alert and zero Low, Medium, or High alerts across four unauthenticated passive requests. |

ZAP observed `GET /healthz`, `GET /docs`, `GET /openapi.json`, and `GET /api/v1/me`. The application enforces tenant isolation through scoped queries and uses composite foreign keys for tenant relationships. PostgreSQL row-level security is outside the lab’s scope. The lab runs over loopback HTTP and uses a single-process rate limiter, locally managed credentials and audit retention, and no MFA. [Security assessment and limitations](docs/SECURITY_ASSESSMENT.md)

[Test metrics](examples/sanitized-reports/test-results.json) · [Docker and PostgreSQL verification](examples/sanitized-reports/docker-postgres.json) · [Sanitized scan summary](examples/sanitized-reports/security-scan-summary.json) · [GitHub Actions](https://github.com/kwekud26/owasp-api-security-lab/actions/workflows/security-ci.yml)

## Architecture

```mermaid
flowchart LR
    C[Client] --> G[Request guards]
    G --> A[FastAPI authorization and schemas]
    A --> R[Tenant-scoped repositories]
    R --> D[(SQLite or PostgreSQL)]
    A --> E[Structured audit events]
    E --> D
```

A login verifies an Argon2id password hash and issues a short-lived JWT and an opaque refresh token. Protected requests check the token and reload the current account and session family. Refresh rotates the credential and revokes the family on reuse. The tenant is derived from the verified account. ORM filters enforce read scope and composite database keys protect cross-tenant relationships.

| Role | Support tickets | Incidents | Administration |
| --- | --- | --- | --- |
| Employee | Own | | |
| Support analyst | Own or assigned | | |
| Security analyst | Own | Same tenant | |
| Tenant administrator | Same tenant | Same tenant | Same-tenant non-admin users and audit events |

The [architecture](docs/ARCHITECTURE.md) covers data relationships and token flow. See [security controls](docs/SECURITY_CONTROLS.md), the [STRIDE threat model](docs/THREAT_MODEL.md), [OWASP mapping](docs/OWASP_MAPPING.md), [API inventory](docs/API_INVENTORY.md) and [case studies](docs/SECURITY_CASE_STUDIES.md).

## Screenshots

![Running Swagger UI with the authentication and ticket endpoints expanded](examples/screenshots/docker-swagger.png)

![Sanitized Docker, PostgreSQL, regression, and security scan results](examples/screenshots/docker-validation.png)

## Windows PowerShell

Use a terminal in this directory. Python 3.14.2 was used for local verification. The constraints file pins the tested dependency versions.

```powershell
py -3.14 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pip==26.3
& $python -m pip install -r requirements.txt -r requirements-dev.txt
$env:LAB_SIGNING_KEY = & $python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:LAB_ENVIRONMENT = "local"
& $python -m alembic upgrade head
& $python -m scripts.seed_database
& $python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --no-server-header
```

## macOS or Linux

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip==26.3
python -m pip install -r requirements.txt -r requirements-dev.txt
export LAB_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export LAB_ENVIRONMENT=local
python -m alembic upgrade head
python -m scripts.seed_database
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --no-server-header
```

Open [local Swagger UI](http://127.0.0.1:8000/docs). Use `POST /api/v1/auth/login` with one entry from the generated `output/demo-credentials.json`. Use Swagger's **Authorize** button to set the returned access token. Try `GET /api/v1/tickets?limit=5` with the employee account and `GET /api/v1/incidents` with the security analyst or tenant administrator. Tenant administrators can inspect `GET /api/v1/admin/audit-events`. Local Swagger uses bundled, same-origin assets and reads `/openapi.json`. Hardened mode disables the UI, its assets and the schema endpoint.

```powershell
# In a second PowerShell terminal, exercise the loopback service without printing secrets.
& ./.venv/Scripts/python.exe -m scripts.smoke_check
```

Demo credentials are generated once per fresh database and written to an ignored local file. Treat that file as private. A second seed run reuses existing records. For a fresh demonstration, select a new database path and credentials file.

## Docker and PostgreSQL

With Docker Engine and Compose installed, set `LAB_SIGNING_KEY` as above. Compose defaults to `hardened`. Use `LAB_ENVIRONMENT=local` for the Swagger demo.

```bash
docker compose up --build --wait
docker compose exec api python -m scripts.seed_database --credentials-file /srv/lab/data/demo-credentials.json
mkdir -p output
docker compose cp api:/srv/lab/data/demo-credentials.json ./output/demo-credentials.json
```

Compose publishes the API on `127.0.0.1:8000` and keeps PostgreSQL on the Compose network. It runs the API as UID/GID 10001 with a read-only root filesystem, no Linux capabilities, and `no-new-privileges`. The optional PostgreSQL profile uses separate administrator and application credentials. The application role owns the lab database so it can run Alembic migrations, and has no PostgreSQL superuser, role-creation, or database-creation privilege. Start PostgreSQL before the API.

On Windows PowerShell, run these commands in the lab directory with the virtual environment created above:

```powershell
$python = ".\.venv\Scripts\python.exe"
$env:LAB_SIGNING_KEY = & $python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:LAB_POSTGRES_ADMIN_PASSWORD = & $python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:LAB_POSTGRES_PASSWORD = & $python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:LAB_DATABASE_URL = "postgresql+psycopg://lab:$($env:LAB_POSTGRES_PASSWORD)@postgres:5432/helpdesk"
$env:LAB_ENVIRONMENT = "hardened"
docker compose --profile postgres build --pull --no-cache
docker compose --profile postgres up -d --wait postgres
docker compose --profile postgres up -d --wait api
docker compose exec -T api python -m alembic upgrade head
docker compose exec -T api python -m alembic check
docker compose exec -T api python -m scripts.seed_database --credentials-file /srv/lab/data/demo-credentials.json
Get-Content scripts/verify_postgres.py -Raw | docker compose exec -T api python -
```

On macOS or Linux, use the signing key from the native setup above and run:

```bash
export LAB_POSTGRES_ADMIN_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export LAB_POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export LAB_DATABASE_URL="postgresql+psycopg://lab:${LAB_POSTGRES_PASSWORD}@postgres:5432/helpdesk"
export LAB_ENVIRONMENT=hardened
docker compose --profile postgres build --pull --no-cache
docker compose --profile postgres up -d --wait postgres
docker compose --profile postgres up -d --wait api
docker compose exec -T api python -m alembic upgrade head
docker compose exec -T api python -m alembic check
docker compose exec -T api python -m scripts.seed_database --credentials-file /srv/lab/data/demo-credentials.json
docker compose exec -T api python - < scripts/verify_postgres.py
```

The verifier adds a synthetic comment and confirms its persistence, then checks tenant boundaries and a database foreign key. PostgreSQL initializes the roles on an empty volume. If a volume was initialized by the earlier configuration, use a new Compose project name to validate a fresh database and retain the original volume. Reuse the same credentials across restarts of an initialized database.

## Verification and scan commands

Use your activated virtual environment for the commands below, or replace `python` with the Windows virtual-environment executable.

```bash
mkdir -p output
python -m ruff check app scripts migrations tests
python -m pytest --cov=app --cov-report=term-missing --junitxml=output/tests.xml
python -m bandit -r app scripts migrations -f json -o output/bandit.json
python -m pip_audit --strict -f json -o output/pip-audit.json
gitleaks git --redact .
docker build --pull --no-cache --tag helpdesk-lab:ci .
docker build --pull --no-cache --file postgres.Dockerfile --tag helpdesk-postgres:ci .
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 helpdesk-lab:ci
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 helpdesk-postgres:ci
bash scripts/zap_passive.sh
```

See the [test matrix](docs/TEST_MATRIX.md) for automated and runtime verification scope.

## References and development

[OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) · [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/) · [PyJWT validation](https://pyjwt.readthedocs.io/en/stable/api.html) · [Alembic](https://alembic.sqlalchemy.org/en/latest/) · [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/)

OpenAI Codex assisted with implementation, testing and documentation. Verification results come from actual runs. See [responsible use](SECURITY.md).
