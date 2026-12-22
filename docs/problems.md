# Problems and audit log

This is a living engineering log. It does not claim that production or hackathon acceptance gates have passed.

| ID | Severity | Finding | Resolution / status |
|---|---|---|---|
| N-001 | P1 | Repository was empty, so no development branch or existing code was available. | Minimal bootstrap commit created on the default branch solely to permit creating `perez`; all application work is on `perez`. |
| N-002 | P1 | The initial model selection was Gemini 2.0 Flash and later Gemini 2.5 Flash. | The default now uses `gemini-3.8-flash`; confirm actual account/region access and latency before enabling live calls. |
| N-003 | P1 | Exactly-once SMS cannot be guaranteed across PostgreSQL and a third-party HTTP provider. | Transactional outbox, unique application keys, background worker, provider callbacks and an `uncertain` state implemented. Ambiguous entries require SID/status reconciliation before manual retry. |
| N-004 | P1 | SQLite does not validate PostgreSQL row-lock semantics. | Opt-in PostgreSQL concurrency test added; it has not completed because GitHub Actions runner allocation failed before any test steps ran. |
| N-005 | P1 | Seed contacts must never be used as real customer numbers without consent and control. | Seed script requires an operator-controlled E.164 number; verify recipients before SMS. |
| N-006 | P1 | Live Twilio call, ConversationRelay handshake, outbound SMS and call-end callback have not been exercised. | Requires a purchased number, credentials, public HTTPS/WSS endpoint and controlled handsets. |
| N-007 | P1 | The 20-concurrent-call performance target has not been measured. | Load-test script and procedure exist; staging load run is still required. |
| N-008 | P1 | The visual hero uses locally authored SVG illustrations instead of licensed documentary photography. | No external image hotlinks; replace with licensed project photography before cinematic submission. |
| N-009 | P1 | The original no-match SMS alert path did not collect consent. | Changed to explicit opt-in; the alert row is created only after the driver says yes. |
| N-010 | P1 | Raw driver utterances were briefly stored in Redis session history. | Removed raw utterance history; Redis retains only structured search slots and short-lived replay fingerprints. |
| N-011 | P1 | Production API documentation would otherwise have been publicly exposed by FastAPI defaults. | Swagger, ReDoc and OpenAPI endpoints are now disabled outside development. |
| N-012 | P1 | GitHub Actions workflow jobs have not executed. | Two workflow runs returned failed jobs with no assigned runner (`runner_id=0`, no steps). No backend tests, frontend build, Alembic migration or Compose validation were executed; rerun after runner allocation is restored. |
