"""Exercise the running loopback demo and save an audit event without credentials."""

import json
from pathlib import Path

import httpx

API = "/api/v1"


def main():
    output = Path("output")
    credentials = json.loads((output / "demo-credentials.json").read_text(encoding="utf-8"))
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=5, trust_env=False) as client:
        client.get("/healthz").raise_for_status()
        document = client.get("/openapi.json").raise_for_status().json()

        def authenticate(role):
            email = f"{role}-1@meridian.example"
            profile = next(item for item in credentials if item["email"] == email)
            response = client.post(f"{API}/auth/login", json=profile)
            response.raise_for_status()
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        employee = authenticate("employee")
        tickets = client.get(f"{API}/tickets", headers=employee).raise_for_status().json()
        denied = client.get(f"{API}/incidents", headers=employee)
        if denied.status_code != 403:
            raise RuntimeError("Expected incident access to be denied for an employee")
        admin = authenticate("tenant-admin")
        incidents = client.get(f"{API}/incidents", headers=admin).raise_for_status().json()
        audit = client.get(f"{API}/admin/audit-events", headers=admin).raise_for_status().json()
        case = next(row for row in audit if row["request_id"] == denied.headers["X-Request-ID"])
    report = {
        "environment": "loopback SQLite with synthetic seed data",
        "openapi_paths": len(document["paths"]),
        "meridian_employee_visible_tickets": len(tickets),
        "meridian_employee_incident_status": denied.status_code,
        "meridian_admin_visible_incidents": len(incidents),
        "synthetic_audit_event": case,
    }
    (output / "loopback-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Loopback verification completed. See output/loopback-verification.json.")


if __name__ == "__main__":
    main()
