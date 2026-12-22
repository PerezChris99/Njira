# Backlog

## Release and demo blockers

| Priority | Item | Required evidence |
|---|---|---|
| P1 | Run the manual backend release checks, including migrations and all tests. | Full command output against the target commit and a dedicated PostgreSQL test database. |
| P1 | Prove simultaneous reservation safety with PostgreSQL sessions. | Passing two-session test and captured database/version details. |
| P1 | Run the frontend production build and Docker Compose image builds. | Successful npm build and successful API, worker and frontend image builds. |
| P1 | Obtain Twilio number, credentials, ConversationRelay enablement and destination approvals. | Controlled PSTN call, signed WSS handshake, callback and two-recipient SMS delivery evidence. |
| P1 | Verify SMS STOP/START behavior with Twilio Advanced Opt-Out enabled. | Inbound STOP disables active alerts and blocks queued/future messages; START removes global suppression but requires new alert opt-in. |
| P1 | Run the 20-call staging load test with signature validation enabled. | Measured p50/p95/p99, max latency, valid response count, error count and configuration. |
| P1 | Replace legal drafts with the operating entity's verified identity, address, support contact and reviewed terms. | Published privacy/terms/contact pages approved for the jurisdictions where service is operated. |
| P1 | Set and test retention, deletion, backup/restore and incident response. | Written schedules and successful restore/deletion drills. |
| P1 | Verify production proxy behavior, TLS, CORS, CSP and WebSocket routing. | External security-header/CSP scan and signed webhook/WSS round trip through the chosen edge. |
| P1 | Replace all sample shipper/driver data with controlled numbers and record a real demo. | Real call recording and two real test SMS records; no fabricated transaction/impact claims. |

## Commercial product gaps

| Priority | Item | Why it matters |
|---|---|---|
| P1 | Multi-company tenant isolation, organisation accounts, employee identities and RBAC. | Current dashboard uses one operator admin credential and is a single-operator deployment, not a multi-tenant SaaS product. |
| P1 | Documented consent evidence for shipper operational SMS and load publication. | Current consent is a posted boolean; it does not retain who consented, when, how, or the terms shown. |
| P1 | Personal-data retention, deletion/export and subject-request workflow. | Driver and shipper phone numbers and operational records currently have no enforced retention/deletion schedule. |
| P2 | Shipper self-service, listing ownership and scoped permissions. | Current operator posts and manages all inventory. |
| P2 | Load expiry, cancellation, reservation expiry and exception/refund/dispute process. | Only basic open/reserved/confirmed/cancelled states exist; there is no complete operational lifecycle or automatic expiry. |
| P2 | Operator controls for reconciling uncertain SMS, retry with safeguards, and audit who performed it. | Dashboard displays status but does not provide a supported reconciliation workflow. |
| P2 | Listing create idempotency and business audit history. | Retried requests can create duplicate loads and high-impact operator edits are not versioned/audited. |
| P2 | Metrics, alerting, structured traces and capacity planning. | Dashboard counts are not operational monitoring or an incident alerting system. |
| P2 | Localized spoken languages and expanded corridor coverage. | First release is a limited English-first town/currency set. |

Payment collection, GPS tracking, fleet-management features and mobile applications remain deliberately outside the first product scope until separately specified.
