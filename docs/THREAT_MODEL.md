# STRIDE threat model

## Assets and trust boundaries

Protect password hashes, the signing key, token families, ticket and incident content, tenant memberships, role assignments and audit evidence. The HTTP client crosses the API trust boundary. The API crosses a database boundary for queries and writes. Tenant boundaries exist inside the shared schema. An independent runtime boundary contains the disposable verification containers.

| STRIDE | Threat and impact | Mitigation | Residual risk |
| --- | --- | --- | --- |
| Spoofing | Forged or stale sessions could impersonate staff. | Argon2id, strict JWT checks, active family and account lookups, short access TTL and refresh rotation. | Password-based demo accounts lack phishing-resistant MFA. |
| Tampering | Unexpected fields or bad relationships could alter ownership or privileges. | Explicit request schemas, server-derived tenancy, ORM-bound queries and composite keys. | Privileged database access can bypass API checks. |
| Repudiation | An actor can dispute role or incident changes. | Correlated audit events committed alongside successful changes. | A database administrator can alter local evidence. |
| Information disclosure | An unauthorized read could reveal tenant records or credential material. | Tenant and relationship filtering, response schemas, generic errors and cache restrictions. | Authorized recipients can copy data. Application predicates remain important. |
| Denial of service | Oversized requests and repeated authentication consume resources. | Byte limits, bounded pagination, in-memory rate limits and bounded key tracking. | Distributed requests, connection exhaustion and sustained database growth need upstream controls. |
| Elevation of privilege | A user gains administration or changes their own entitlements. | Central role gates, managed target restrictions, approved assignable roles and session revocation on role changes. | An already compromised admin can act within granted tenant privileges. |
