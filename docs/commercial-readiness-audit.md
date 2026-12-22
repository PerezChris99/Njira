# Njira commercial-readiness audit

**Audit date:** 22 December 2026  
**Audited ref:** development branch `perez`  
**Product definition:** single-operator, voice-first return-load marketplace for the initial East African corridors.  
**Audit type:** source-level engineering and product-scope audit. This is not a runtime test report, independent penetration test, legal opinion or production certification.

## Executive assessment

Njira has a credible working application foundation: an authenticated operator dashboard, load posting and matching, Twilio ConversationRelay integration, Redis call sessions, PostgreSQL reservations, a transactional SMS outbox, status callbacks, opt-out handling, and deployment documentation. The core product workflow is represented in code.

It is **not yet a verified production release** and it is **not yet a multi-company SaaS product**. The most material remaining gaps are runtime evidence (real Twilio/Gemini/PostgreSQL/Docker/deployment), multi-tenant identity and isolation, recorded legal consent, data retention/deletion, and the full operational lifecycle around listings, reservations and provider exceptions.

A “100% correct” claim cannot be supported by a source-only review. Correctness depends on executing the full system against its real database, telephony provider, hosting edge and intended workload.

## Product comparison

| Final-product capability | Current implementation | Assessment |
|---|---|---|
| Driver calls a public business number | Twilio Voice webhook returns ConversationRelay TwiML | Implemented in source; number/webhook/handset not verified |
| Secure telephony handoff | Voice webhook and WSS signature validation | Implemented; chosen reverse-proxy behavior still needs live verification |
| Speech and turn-taking | ConversationRelay prompt events, final-turn gating and short reconnect replay cache | Implemented; real speech/reconnect behavior not verified |
| Extract origin, destination, capacity and date | Deterministic parser plus bounded Gemini extraction | Implemented; simple follow-up reply handling corrected; real Gemini account/model latency not verified |
| Match actual return loads | PostgreSQL-backed route/date/capacity search; no LLM-generated inventory | Implemented; today-pickup cutoff corrected; broader route and commercial rules still need validation |
| Reserve only after explicit driver confirmation | PostgreSQL row lock, unique reservation constraints, one transaction for load state/reservation/outbox | Implemented in source; PostgreSQL concurrency proof still missing |
| Inform driver and shipper | Transactional outbox, worker, provider callbacks, uncertainty state | Implemented; live delivery and failure reconciliation remain unverified |
| SMS preference/STOP handling | Signed inbound STOP/START route, persistent opt-out, alert deactivation and worker preflight | Implemented in source; Twilio Advanced Opt-Out and carrier behavior require staging verification |
| Operator dashboard | Login, load board/posting, calls, summary and SMS outbox | Implemented for one operator identity |
| Multiple businesses/companies | No tenant model or organisation-scoped data access; one configured admin identity | Not implemented; prevents multi-company SaaS sale as a shared hosted service |
| Commercial operations | Basic reservation and load status lifecycle | Partial; listing expiry, cancellation, reservation timeout and dispute handling missing |
| Privacy and governance | Draft legal pages, phone masking in API read models, STOP handling | Partial; retention, deletion, consent evidence and legal identity/contact are not complete |

## Engineering audit

### Corrected in this audit patch set

- Driver replies such as a standalone town or capacity are interpreted using the currently missing conversational slot.
- Same-day matching no longer offers inventory with a pickup timestamp earlier than the current time.
- Driver load-alert subscriptions are restricted to the exact requested pickup calendar date; old date-less subscriptions are disabled rather than widened.
- Successful database operations are no longer reported as failed merely because saving the Redis conversation cache fails afterward.
- SMS worker preflight checks both recipient suppression and the message row's current state; START cannot revive a message that STOP already cancelled or made uncertain.
- Outbox idempotency uses atomic conflict-safe insertion on PostgreSQL and SQLite instead of read-then-insert.
- Caller phone numbers are masked in the Call API response; shipper phone and consent-detail fields are removed from the Load read API response.
- Nginx cache directives no longer override inherited security headers; CSP network access is restricted to the configured API origin.
- The staging load-test script signs WSS handshakes and validates response quality.
- CI workflow definitions have been removed by owner request. Test suites remain in the repository and must be run manually.

### Important implementation boundaries and risks still present

- SMS cannot be made exactly-once across PostgreSQL and an external HTTP provider without provider-supported idempotency or reconciliation. Ambiguous outcomes must remain `uncertain`.
- An inbound STOP can prevent a message that has not yet been submitted. It cannot retract a provider request already in flight or an SMS already accepted by the carrier.
- Reservation row-lock correctness is PostgreSQL-specific; SQLite unit tests do not prove it.
- ConversationRelay WSS signatures and forwarded URL behavior must be verified through the actual hosting proxy. The application intentionally relies on `PUBLIC_BASE_URL` as canonical.
- Rate limiting is shared through Redis for HTTP routes and WebSocket connection counts; the source IP still depends on the address visible to the app, so proxy forwarding/trust must be configured and verified.
- The load alert model is now date-scoped, but legacy date-less alert rows are disabled by migration because their intended pickup date cannot be reconstructed.
- There is no operator workflow for investigating and reconciling an uncertain SMS in the dashboard; it is currently a status display plus out-of-band Twilio investigation.
- The current shipper SMS consent is a boolean assertion collected by the operator at listing time. It is not a durable consent record containing person, timestamp, wording/version, channel and provenance.
- A unique SMS outbox key protects message creation, but load creation itself has no client idempotency key; a retried post request may still create duplicate loads.
- The load-post schema now rejects same-town origin/destination pairs; route feasibility, geography and carrier/vehicle restrictions still require market rules.

## Security, privacy and compliance

**Implemented in source:** password hash verification, short-lived JWT, protected admin APIs, request validation, E.164 checks, signed Twilio webhook/WSS checks, request and socket rate limits, parameterized SQLAlchemy queries, CSP and security headers, Redis fail-closed behavior in production, and SMS opt-out state.

**Still required before external customer data:**

1. Define data controller/processor roles and complete Privacy, Terms and Contact pages with the real operating entity, contact details and jurisdiction-specific review.
2. Define retention periods for calls, phone numbers, loads, reservations and message metadata; implement scheduled deletion and verified data-subject request handling.
3. Record auditable shipper consent evidence, not only a checkbox boolean.
4. Conduct dependency, container, SAST/DAST, authorization and penetration testing against deployed staging.
5. Configure secrets rotation, access review, incident response, log retention/redaction, PostgreSQL backups and restore drills.
6. Validate applicable telecom/marketing and personal-data rules in every market actually served with local counsel.

## Deployment and runtime evidence

No current evidence is available in this repository audit proving:
- successful local or remote backend test execution after the latest patches;
- Alembic upgrade from an existing database through migration 0005 and `alembic check`;
- frontend production build;
- successful API, worker and frontend Docker builds;
- two independent PostgreSQL reservation sessions producing exactly one winner;
- live Twilio PSTN call, ConversationRelay WSS signature, reconnect, end callback, or driver/shipper SMS;
- working STOP/START carrier behavior through Twilio Advanced Opt-Out;
- real Gemini model availability and measured p95 extraction latency;
- 20 concurrent WSS sessions meeting the 1.5 second maximum response target;
- production hosting, backup/restore or alerting.

CI is intentionally absent. The previous Actions runs failed before any job step started because GitHub allocated no runner; that does not constitute a code test result.

## Manual release gate

Run the commands in the README against the exact candidate commit. In addition, provide a dedicated PostgreSQL test database for the two-session reservation test, run migration 0005 on a production-like blank and upgrade database, build all Docker images, and retain complete outputs.

Staging acceptance must record: commit SHA, deployment identifier, date/time, Twilio number/provider settings, Gemini model, database/cache versions, call result, callback result, SMS SIDs/statuses, reservation row, p50/p95/p99/max latency, error counts and STOP/START results.

## Commercial readiness verdict

**Current category: single-operator MVP / controlled pilot candidate, pending validation.**

It has enough implemented product surface to demonstrate the intended flow after staging setup and real provider verification. It is not yet appropriate to describe it as:
- a verified production system;
- an independently security-assessed product;
- a multi-tenant platform for multiple companies sharing one hosted deployment;
- a system proven to support 20 concurrent calls;
- a product with complete consent, privacy retention and data deletion governance.

The path to the intended final product is therefore not mainly more UI. It is proof of runtime correctness, safe operational lifecycle, tenant isolation and privacy/compliance controls.
