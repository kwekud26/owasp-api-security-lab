# OWASP API Security Lab

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-ORM-D71F00) ![OWASP](https://img.shields.io/badge/OWASP-API%20Top%2010%202023-222222)

A multi-tenant help desk and security incident API for two fictional organizations, Meridian Health Systems and Northbridge Technologies. It demonstrates server-side tenant isolation, least-privilege role permissions, local audit evidence, and automated verification. The seed creates 16 users, 40 support tickets, 20 incidents and 50 audit events using synthetic content.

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

Open [local Swagger UI](http://127.0.0.1:8000/docs). Use `POST /api/v1/auth/login` with one entry from the generated `output/demo-credentials.json`. Use Swagger's **Authorize** button to set the returned access token. Try `GET /api/v1/tickets?limit=5` with the employee account and `GET /api/v1/incidents` with the security analyst or tenant administrator. Tenant administrators can inspect `GET /api/v1/admin/audit-events`. The Swagger page loads its UI assets from jsDelivr in local mode. Local development also exposes `/openapi.json`. Hardened mode disables both routes.

```powershell
# In a second PowerShell terminal, exercise the loopback service without printing secrets.
& ./.venv/Scripts/python.exe -m scripts.smoke_check
```

Demo credentials are generated once per fresh database and written to an ignored local file. Treat that file as private. A second seed run reuses existing records. For a fresh demonstration, select a new database path and credentials file.

## Docker and PostgreSQL

With Docker Engine and Compose installed, set `LAB_SIGNING_KEY` and `LAB_ENVIRONMENT` as above, then run:

```bash
docker compose up --build --wait
docker compose exec api python -m scripts.seed_database --credentials-file /srv/lab/data/demo-credentials.json
docker compose cp api:/srv/lab/data/demo-credentials.json ./output/demo-credentials.json
```

Create the local `output/` directory before copying the credential file. Compose binds the API to loopback, stores SQLite in a named volume and runs the API as a non-root user. For the optional PostgreSQL profile, generate a URL-safe value for `LAB_POSTGRES_PASSWORD`, then set `LAB_DATABASE_URL` to the psycopg URL built from that password. Start PostgreSQL before the API.

```bash
export LAB_POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export LAB_DATABASE_URL="postgresql+psycopg://lab:${LAB_POSTGRES_PASSWORD}@postgres:5432/helpdesk"
docker compose --profile postgres up -d --wait postgres
docker compose --profile postgres up --build --wait api
```

## Verification and scan commands

Use your activated virtual environment for the commands below, or replace `python` with the Windows virtual-environment executable.

```bash
mkdir -p output
python -m ruff check app scripts migrations tests
python -m pytest --cov=app --cov-report=term-missing --junitxml=output/tests.xml
python -m bandit -r app scripts migrations -f json -o output/bandit.json
python -m pip_audit --strict -f json -o output/pip-audit.json
gitleaks git --redact .
docker build --tag helpdesk-lab:ci .
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 helpdesk-lab:ci
bash scripts/zap_passive.sh
```

Local verification passed 76 tests with 96.07% application coverage. Bandit reported zero findings, pip-audit reported zero known vulnerabilities, and Gitleaks detected no leaks. Docker-based ZAP and Trivy execution is pending because Docker was unavailable on the local host. See [verified results and remediation](docs/SECURITY_ASSESSMENT.md), the [test matrix](docs/TEST_MATRIX.md), [sample audit evidence](examples/sanitized-reports/loopback-verification.json), and the [Swagger](examples/screenshots/swagger.png) and [test results](examples/screenshots/test-results.png) screenshots.

This lab uses a single-process rate limiter and a shared application-scoped database. Future work includes a shared quota service, PostgreSQL row-level security, phishing-resistant MFA, and external audit retention. No external business integrations are implemented.

## References and development

[OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) · [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/) · [PyJWT validation](https://pyjwt.readthedocs.io/en/stable/api.html) · [Alembic](https://alembic.sqlalchemy.org/en/latest/) · [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/)

OpenAI Codex assisted with implementation, testing and documentation. Verification results come from actual runs. See [responsible use](SECURITY.md).
