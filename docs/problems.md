# Problems and audit log

This is a living engineering log. It does not claim that production or hackathon acceptance gates have passed.

| ID | Severity | Finding | Resolution / status |
|---|---|---|---|
| N-001 | P1 | Repository was empty, so no development branch or existing code was available. | Minimal bootstrap commit created on the default branch solely to permit creating `perez`; all application work is on `perez`. |
| N-002 | P1 | Specification pinned Gemini 2.0 Flash, which has been discontinued. | Model is configurable via `GEMINI_MODEL`; verify the selected supported Flash model against current Google model availability before enabling. |
| N-003 | P1 | Exactly-once SMS cannot be guaranteed across PostgreSQL and a third-party HTTP provider. | Transactional outbox, unique application keys, background worker, provider callbacks and an `uncertain` state implemented. Ambiguous entries require SID/status reconciliation before manual retry. |
| N-004 | P1 | SQLite does not validate PostgreSQL row-lock semantics. | Opt-in PostgreSQL concurrency test added; it has not been executed against a provisioned test database. |
| N-005 | P1 | Seed contacts must never be used as real customer numbers without consent and control. | Seed script requires an operator-controlled E.164 number; verify recipients before SMS. |
| N-006 | P1 | Live Twilio call, ConversationRelay handshake, outbound SMS and call-end callback have not been exercised. | Requires a purchased number, credentials, public HTTPS/WSS endpoint and controlled handsets. |
| N-007 | P1 | The 20-concurrent-call performance target has not been measured. | Load-test script and procedure exist; staging load run is still required. |
| N-008 | P1 | The visual hero uses locally authored SVG illustrations instead of licensed documentary photography. | No external image hotlinks; replace with licensed project photography before cinematic submission. |
| N-009 | P1 | The original no-match SMS alert path did not collect consent. | Changed to explicit opt-in; the alert row is created only after the driver says yes. |
| N-010 | P1 | Raw driver utterances were briefly stored in Redis session history. | Removed raw utterance history; Redis retains only structured search slots and short-lived replay fingerprints. |
| N-011 | P1 | Production API documentation would otherwise have been publicly exposed by FastAPI defaults. | Swagger, ReDoc and OpenAPI endpoints are now disabled outside development. |
| N-012 | P1 | End-to-end test and production validation have not been run in the available session. | No test/build pass is claimed. Run backend tests, frontend production build, Docker Compose validation and staging/live acceptance before release. |
