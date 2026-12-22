# Problems and audit log

This is a living engineering log. It does not claim that the production or hackathon acceptance gates have passed.

| ID | Severity | Finding | Resolution / status |
|---|---|---|---|
| N-001 | P1 | Repository was empty, so no development branch or existing code was available. | Minimal bootstrap commit created on the default branch solely to permit creating `perez`; all application work is on `perez`. |
| N-002 | P1 | Specification pinned Gemini 2.0 Flash, which has been discontinued. | Model is configurable via `GEMINI_MODEL`; verify the selected supported Flash model against current Google model availability before enabling. |
| N-003 | P1 | Exactly-once SMS cannot be guaranteed across PostgreSQL and a third-party HTTP provider. | Transactional outbox, unique application keys, async worker, provider callbacks and an `uncertain` state implemented. Uncertain entries require SID/status reconciliation before manual retry. |
| N-004 | P1 | SQLite does not validate PostgreSQL row-lock semantics. | Opt-in PostgreSQL concurrency test added; it has not been executed against a provisioned test database. |
| N-005 | P1 | Seed contacts must never be real customer numbers without consent and control. | Seed script requires an operator-controlled E.164 number; verify all recipients before SMS. |
| N-006 | P1 | Live Twilio call, ConversationRelay handshake, outbound SMS and call-end callback have not been exercised. | Integration setup is documented; requires a purchased number, credentials, public HTTPS/WSS endpoint and controlled handsets. |
| N-007 | P1 | The 20-concurrent-call performance target has not been measured. | Load-test script and procedure exist; staging load run is still required. |
| N-008 | P1 | The visual hero uses locally authored SVG illustrations instead of licensed documentary photography. | No external image hotlinks; replace with locally stored licensed project photography before final cinematic submission. |
