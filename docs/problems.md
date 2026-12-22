# Problems and audit log

This file records material findings and their current status. It is a living engineering log, not a claim that the complete production audit has passed.

| ID | Severity | Finding | Resolution / status |
|---|---|---|---|
| N-001 | P1 | Repository was empty, so there was no existing branch or codebase to continue from. | Minimal default-branch bootstrap commit created; implementation work moved to `perez`. |
| N-002 | P1 | Specification pinned Gemini 2.0 Flash, which has been discontinued. | Configurable Flash model default changed; verify model availability again before deployment. |
| N-003 | P1 | Exactly-once SMS cannot be guaranteed across PostgreSQL and a third-party HTTP provider without provider idempotency/reconciliation. | Transactional outbox and unique application keys implemented; ambiguous timeouts remain a documented operational risk. |
| N-004 | P1 | SQLite does not validate PostgreSQL row-lock semantics. | Unit tests cover sequential behavior; real concurrent PostgreSQL verification remains a release gate. |
| N-005 | P1 | Seed data and test phone values must not be used as production shipper contacts. | Seed script requires controlled operator-provided contacts; verify before any real SMS. |
