# API inventory

All business routes use `/api/v1`. The local generated OpenAPI document is available at `/openapi.json`. `/healthz` only reports connectivity. Local Swagger UI is available at `/docs`.

| Method | Path under /api/v1 | Access and ownership |
| --- | --- | --- |
| POST | /auth/login | Organization selector and valid active account credentials |
| POST | /auth/refresh | Valid current opaque refresh token |
| POST | /auth/logout | Authenticated account's current token family |
| GET | /me | Authenticated account |
| POST | /tickets | Authenticated caller becomes the owner |
| GET | /tickets | Authorized tickets with status and priority filters |
| GET | /tickets/{ticket_id} | Owner, assigned support analyst, or tenant admin |
| PATCH | /tickets/{ticket_id}/description | Owner or tenant admin of an open ticket |
| PATCH | /tickets/{ticket_id}/status | Assigned support analyst or tenant admin |
| PUT | /tickets/{ticket_id}/assignment | Tenant admin, active same-tenant support analyst as target |
| POST | /tickets/{ticket_id}/comments | Ticket reader, open ticket |
| GET | /tickets/{ticket_id}/comments | Ticket reader |
| GET | /tickets/{ticket_id}/activity | Ticket reader, limited event projection |
| DELETE | /tickets/{ticket_id} | Tenant admin, closed ticket only |
| POST | /incidents | Same-tenant security analyst or tenant admin |
| GET | /incidents | Same-tenant security analyst or tenant admin, status filter |
| GET | /incidents/{incident_id} | Same-tenant security analyst or tenant admin |
| PUT | /incidents/{incident_id} | Same-tenant security analyst or tenant admin, remediation required on close |
| GET | /admin/users | Tenant admin, same tenant |
| POST | /admin/users | Tenant admin, one of three non-admin roles |
| PUT | /admin/users/{user_id}/role | Tenant admin, same-tenant non-admin accounts |
| POST | /admin/users/{user_id}/deactivate | Tenant admin, same-tenant non-admin accounts |
| GET | /admin/audit-events | Tenant admin, same tenant |

Collections default to 20 records and cap pages at 50 with offset limited to 1,000. Ticket and incident transitions are terminal on close. Status codes include 401 for invalid authentication, 403 for disallowed functions, 404 for out-of-scope or absent resources, 409 for state conflicts, 413 for oversized bodies, 422 for invalid input and 429 for rate limits.
