# Architecture

```mermaid
flowchart LR
    client[Loopback API client or Swagger UI] --> guard[Request ID, size and rate limits]
    guard --> routes[FastAPI routes and explicit schemas]
    routes --> identity[JWT verification and current account]
    identity --> scope[Role checks and tenant-scoped queries]
    scope --> store[(SQLite or PostgreSQL)]
    routes --> audit[Structured audit events]
    audit --> store
    identity --> store
```

Meridian Health Systems and Northbridge Technologies share an API and database. Their records are fictional. Requests never select the resource tenant. At login, the organization slug locates the account alongside its email. After credential verification, the server derives the tenant from the persisted account.

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB
    Client->>API: Credentials and organization selector
    API->>DB: Locate account and check Argon2id hash
    API->>DB: Store digest of first refresh token
    API-->>Client: Signed access JWT and opaque refresh token
    Client->>API: Bearer access JWT
    API->>DB: Verify active account and session family
    API->>DB: Query permitted tenant records
    API-->>Client: Explicit response schema
    Client->>API: Refresh token
    API->>DB: Consume old token and insert replacement in one transaction
    API-->>Client: New token pair
```

## Database design

- A tenant owns users, tickets, incidents and audit events. Accounts are unique by tenant and normalized email. Each user references a role.
- Tickets reference a same-tenant owner and optional same-tenant assignee. Comments reference a same-tenant ticket and author. Deleting a closed ticket removes its comments while retaining audit evidence.
- Incidents reference a same-tenant investigator. The security analyst and tenant administrator roles act as the tenant's authorized incident team.
- Refresh records reference a same-tenant user and index the session family. A SHA-256 digest is the primary key. The random refresh credential is returned only when issuing a token pair.
- Audit data has separate indexes for tenant activity and resource activity. System events may have an unknown actor and tenant. The tenant audit endpoint returns tenant-scoped events.
- Alembic revision 0001 creates the schema. Composite foreign keys constrain ownership and assignment relationships. SQLite enables foreign-key enforcement on each connection.

The application data-access layer enforces authorization for reads. PostgreSQL row-level security would add defense in depth for a production deployment.
