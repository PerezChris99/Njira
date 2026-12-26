# Commercial-readiness assessment

**Assessment date:** 24 December 2026  
**Current source audit:** [Code-level audit](code-audit.md)

This document is the product/commercial summary. The linked code audit is the authoritative, detailed review of the repository's current implementation and remaining engineering work.

## Current position

Njira is a hackathon prototype with a substantial single-operator core workflow: a driver calls, provides a route/capacity/pickup date, receives a database-backed offer, explicitly confirms a reservation, and triggers transactional SMS notifications to the driver and shipper. Operators can manage listings, reservation close-out and disputes; owners provision role-based staff accounts and review immutable audit/consent evidence. Verified privacy requests and configurable retention are also implemented.

**Current classification: advanced hackathon prototype / controlled-demonstration candidate, pending full validation.** It is not yet a customer pilot or production-verified release and should not be represented as 100% ready.

## What is implemented

- Twilio Voice and ConversationRelay voice entry, signed webhooks and WSS validation.
- Guided voice slot collection with deterministic parsing and bounded Gemini-assisted extraction.
- PostgreSQL route/capacity/date matching with the database as the only inventory source of truth.
- Explicit-confirmation reservation transaction with database locking and unique constraints.
- Idempotent load posting and SMS outbox creation.
- Driver alert opt-in, STOP/START suppression and worker preflight checks.
- Provider delivery callbacks, monotonic message states and SID-based Twilio reconciliation.
- Load confirmation/cancellation/expiry plus completed, no-show, dispute and dispute-resolution states.
- Time-bounded unconfirmed reservation holds, automatic expiry, safe load release/rebooking and participant notices.
- Operations health dashboard for SMS ambiguity/backlog, overdue holds, disputes and long-running calls.
- Database-backed operator accounts with owner/dispatcher/viewer/auditor role checks, owner account management, enforceable owner MFA and token-version session revocation.
- Append-only audit and consent evidence, including transparent legacy backfill.
- Verified privacy request intake, access export, guarded erasure and STOP suppression retention.
- Configurable retention cleanup for terminal call/SMS logs.
- Role-aware operator React dashboard with audit/consent and privacy case-management screens.
- Docker Compose runtime services and one-shot database migration service.

## What is not yet commercially complete

1. **Reservation operations:** automatic 20-minute unconfirmed-hold expiry is implemented. Dispatch SLA/escalation, proof-of-delivery and customer-visible shipment progress remain.
2. **Consent evidence:** new grants/withdrawals are ledgered; legacy evidence lacks original wording/provenance, and shipper permission remains an operator attestation rather than direct shipper capture.
3. **Identity and permissions:** role-based accounts, audit trail, enforceable owner MFA and token-version session revocation exist; enterprise SSO and formal access-review workflows remain.
4. **Privacy lifecycle:** verified export and guarded erasure exist; legal holds, provider-side deletion, market-reviewed legal identity/policies and customer-approved retention schedules remain.
5. **Exceptional SMS handling:** an uncertain message without a provider SID requires manual provider investigation. No blind resend is provided.
6. **Customer operations:** no finished customer provisioning, licensing, upgrade or rollback process for separate installations.
7. **Evidence:** backend tests, frontend build, Docker builds, migrations, real telephony, provider behavior and load performance still need to be executed and recorded.

A shared multi-company tenant model is not required for a dedicated installation per customer, but account roles, per-customer configuration, installation and upgrade processes still need to be defined for the chosen licensing model.

## Production acceptance

Before real customer data or production traffic:
- Run backend regression tests and frontend build checks on the exact release commit.
- Validate blank-database and upgrade migrations with PostgreSQL, including a legacy-data preflight.
- Prove competing reservations and same-call replay behavior using independent PostgreSQL sessions.
- Verify Twilio PSTN/WSS, callback signatures, reconnect handling, SMS delivery, STOP/START and provider reconciliation with controlled numbers.
- Measure Gemini extraction quality/latency and concurrent call performance in staging.
- Establish TLS, secrets management, backups/restore, monitoring, incident response, a customer-approved retention schedule and market-specific legal approvals.
- Validate migrations 0008/0009/0010/0011/0012 against a representative existing database and verify immutable audit/consent trigger behavior.
- Exercise operator role changes, password-reset/session-version revocation, disabled-account revocation, restricted MFA enrollment, TOTP replay rejection, one-use recovery codes, privacy export, erasure blocking for active loads and retained STOP suppression.

No test, deployment or provider success is claimed by source inspection alone. See [the full code audit](code-audit.md) for implementation details and the exact remaining engineering work.
