# Commercial-readiness assessment

**Assessment date:** 22 December 2026  
**Current source audit:** [Code-level audit](code-audit.md)

This document is the product/commercial summary. The linked code audit is the authoritative, detailed review of the repository's current implementation and remaining engineering work.

## Current position

Njira is a hackathon prototype with a substantial single-operator core workflow: a driver calls, provides a route/capacity/pickup date, receives a database-backed offer, explicitly confirms a reservation, and triggers transactional SMS notifications to the driver and shipper. An operator can manage listings and reservation actions from the dashboard.

**Current classification: hackathon prototype / controlled demonstration candidate.** It is not a production-verified release and should not be represented as a fully commercial, multi-operator freight platform.

## What is implemented

- Twilio Voice and ConversationRelay voice entry, signed webhooks and WSS validation.
- Guided voice slot collection with deterministic parsing and bounded Gemini-assisted extraction.
- PostgreSQL route/capacity/date matching with the database as the only inventory source of truth.
- Explicit-confirmation reservation transaction with database locking and unique constraints.
- Idempotent load posting and SMS outbox creation.
- Driver alert opt-in, STOP/START suppression and worker preflight checks.
- Provider delivery callbacks, monotonic message states and SID-based Twilio reconciliation.
- Load confirmation/cancellation and an expired listing state.
- Authenticated single-operator React dashboard.
- Docker Compose runtime services and one-shot database migration service.

## What is not yet commercially complete

1. **Reservation operations:** no automatic reservation-hold timeout, completed/delivered state, no-show or dispute workflow.
2. **Consent evidence:** shipper consent is a boolean; there is no immutable consent ledger with exact wording/version, timestamp, channel and provenance.
3. **Identity and permissions:** one configured admin identity only; no employee accounts, RBAC, MFA or operator audit trail.
4. **Privacy lifecycle:** no implemented retention/deletion/export workflows or complete market-reviewed legal identity and policy content.
5. **Exceptional SMS handling:** an uncertain message with a provider SID can be reconciled; an ambiguous message with no SID needs a manual provider investigation. No blind resend is provided.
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
- Establish TLS, secrets management, backups/restore, monitoring, incident response, privacy retention and legal approvals.

No test, deployment or provider success is claimed by source inspection alone. See [the full code audit](code-audit.md) for implementation details and the exact remaining engineering work.
