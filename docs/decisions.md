# Architecture decisions

## DEC-001 — Development branch from an empty repository
The repository had no commits or refs. GitHub's Contents API only allowed the first commit on the configured default branch. A minimal default-branch bootstrap commit was therefore created to permit creating `perez`. All product implementation changes are committed to `perez`; `main` is reserved for final review/merge.

## DEC-002 — Gemini model lifecycle
The initial specification named Gemini 2.0 Flash, which shut down on 1 June 2026. The interim Gemini 2.5 Flash model is also retired/routed to a replacement as of December 2026. The default is now the stable `gemini-3.8-flash` model, and the model ID remains configurable through `GEMINI_MODEL`. Confirm account/region access and latency against the actual project API key before enabling live calls.

## DEC-003 — Bounded model responsibility
Gemini interprets explicit caller slots only. Deterministic parsing remains a fallback and takes precedence when it directly recognizes a field. Every model-provided location/date/capacity is validated; offers and booking facts are sourced only from PostgreSQL.

## DEC-004 — One timezone for the first corridor set
Dates spoken as “today”/“tomorrow” are interpreted in East Africa Time (Africa/Kampala, UTC+3). Dashboard-posted pickup times are also interpreted in EAT regardless of the operator's browser timezone. Persisted timestamps remain timezone-aware.

## DEC-005 — SMS outbox
SMS intent is persisted in the same transaction as reservation state. Delivery occurs after commit. Provider calls cannot be atomically committed with PostgreSQL; a crash after provider acceptance can have an ambiguous outcome, so the implementation does not claim exactly-once external delivery.

## DEC-006 — Local fallback boundary
Process-local session state is enabled only in development/test. Staging/production fail closed when Redis is not available.

## DEC-007 — Origin-market currency
Price ranking compares numeric amounts only within one currency. The first release uses the origin market's currency: Uganda-origin loads use UGX, Kenya-origin KES, Rwanda-origin RWF, and Tanzania-origin TZS. New towns require an explicit currency mapping before voice matching.

## DEC-008 — Corridor scope
Load posting and voice matching are limited to the configured city/corridor list. This avoids posting inventory that the first release cannot discover by voice.
