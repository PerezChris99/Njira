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
| N-012 | P1 | GitHub Actions workflow jobs did not execute. | Prior workflow runs failed before any step started (`runner_id=0`, empty steps). The repository owner requested removal of all CI workflows; the only workflow file was removed from the development branch. Manual release commands are documented in the README. No successful test/build/migration result is claimed. |
| N-013 | P1 | Twilio status callbacks could arrive out of order and regress a final SMS delivery state. | Added monotonic provider-status transitions; terminal states cannot be overwritten by stale progress callbacks, while uncertain rows can be reconciled by signed provider callbacks. |
| N-014 | P1 | Treating every non-429 HTTP error as safely retryable could duplicate SMS after an ambiguous provider-side failure. | HTTP 429 remains retryable; permanent 4xx rejections are parked as undelivered; HTTP 408, redirects and 5xx responses become uncertain and require reconciliation. |
| N-015 | P2 | Gemini client-construction errors happened outside the deterministic extraction fallback. | Client creation is now inside the fallback boundary, with a regression test proving deterministic extraction survives SDK initialization failure. |
| N-016 | P1 | Drivers had no application-level STOP/START path for opted-in load-alert SMS. | Added signed inbound keyword handling, persistent recipient suppression, alert deactivation, cancellation of unsent outbox messages, worker preflight checks and explicit re-enrollment guidance. |
| N-017 | P1 | Short driver answers could fail slot extraction or be assigned to the wrong location. | Added prompt-context-aware handling for standalone town and capacity replies, with regression tests. |
| N-018 | P1 | Same-day matching could return a load with a pickup time already in the past. | Matching now applies a current-time lower bound for the requested day, with a regression test. |
| N-019 | P1 | A no-match alert was route/capacity-scoped but not pickup-day-scoped. | Added a nullable pickup-date field and migration; legacy alerts are deactivated because their intended date cannot be inferred. New alerts match the requested EAT calendar day. |
| N-020 | P1 | Redis session-save failure after a successful DB operation could produce a spoken failure message for an already committed reservation. | Separated turn execution from post-turn Redis persistence; preserve the committed result and fail subsequent turns closed. |
| N-021 | P1 | Nginx location-level cache headers shadowed inherited security headers, and CSP allowed arbitrary network origins. | Removed location-level `add_header` overrides, used cache expiry directives, and narrowed `connect-src` to the configured API origin. |
| N-022 | P1 | The staging load-test script omitted the required signed WSS handshake. | Script now signs the exact WSS URL with the Twilio request validator and validates response quality. |
| N-023 | P1 | A claimed SMS row could still be submitted after STOP followed by START because the worker checked only the global opt-out. | Worker now rechecks the row's own state and opt-out immediately before submission; START cannot revive a pre-STOP claimed row. |
| N-024 | P1 | Admin API responses returned full caller and shipper phone numbers where the dashboard needed only masked identity or no number. | Call responses mask caller numbers at the API boundary; load read responses omit shipper phone and consent implementation detail. |
| N-025 | P1 | SMS outbox idempotency was implemented as read-then-insert and could race under concurrent producers. | Replaced with PostgreSQL/SQLite atomic `ON CONFLICT DO NOTHING` insert and winner retrieval. |
| N-026 | P1 | HTTP rate-limit counters used process-local memory and would not be shared across scaled API replicas. | Configured SlowAPI to use the shared Redis backend with no in-memory fallback; Redis outages fail closed. |
| N-027 | P2 | Load creation accepted identical origin and destination towns. | Added model-level route validation and a regression test rejecting same-town routes. |
