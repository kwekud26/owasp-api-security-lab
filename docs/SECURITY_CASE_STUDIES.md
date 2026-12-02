# Security case studies

The regressions exercise the secure service and its expected behavior. Results refer to the local run recorded in the [assessment](SECURITY_ASSESSMENT.md).

| Weakness and root cause | Business impact | OWASP | Implemented control and passed regression | Remaining limitation |
| --- | --- | --- | --- | --- |
| A data-access query omits tenant criteria. | Another organization could see or change internal work. | API1 | Scope all lookups. Cross-tenant ticket, incident and administration tests verify denials. | Shared schema needs correct predicates. |
| Authorization verifies a tenant and overlooks ownership. | Coworkers could see restricted support cases. | API1 | Require ownership, assignment or tenant administration. Ticket owner tests check read, update and related records. | Visibility rules model a single support assignment. |
| Admin routes rely on authentication alone. | Employees could manage privileges or see audit events. | API5 | Require admin roles and protect existing administrators from API modification. Employee and self-management tests pass. | Bootstrap admin provisioning is an offline operation. |
| Update schemas bind privileged properties. | A caller could move data or gain privileges. | API3 | Forbid unexpected fields and resolve ownership server-side. Protected-property and admin-role tests pass. | Each new endpoint requires a schema review. |
| Token validation skips a required claim or reuses a revoked session. | A stale session could retain access. | API2 | Require signing algorithm, claims and active session family. Identity tests check invalid configuration, rotation, logout and deactivation. | User-held credentials and keys still require lifecycle controls. |
| Authentication and writes lack a request budget. | Controls can consume excessive compute or storage. | API4, API6 | Enforce group budgets, body limits and pagination. The 429 and streamed-body tests pass. | Single-process budget and no connection-level limits. |
| Responses expose internal record fields. | Credential material could escape the API. | API3 | Explicit response models and generic validation errors. Tests verify exact account fields and safe response bodies. | Login and refresh necessarily deliver a fresh token pair to the authenticated caller. |
| Login queries interpolate user-entered values. | Query structure could be altered and records exposed. | API8 | SQLAlchemy binds request values. The regression checks SQL text and parameters independently through the database event hook. | Apply the same discipline to future raw SQL and reporting features. |
