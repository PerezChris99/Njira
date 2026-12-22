# Architecture decisions

## DEC-001 — Development branch from an empty repository
The repository had no commits or refs. GitHub's Contents API only allowed the first commit on the configured default branch. A minimal bootstrap README commit was therefore created on `main` to permit creating `perez`. All product implementation changes are committed to `perez`; `main` is reserved for final review/merge.

## DEC-002 — Gemini model lifecycle
The requested Gemini 2.0 Flash model was discontinued on 1 June 2026. The SDK stays `google-genai`, while the default model is a configurable supported Flash model. The model ID must be rechecked before deployment and can be overridden via `GEMINI_MODEL`.

## DEC-003 — Bounded model responsibility
Gemini interprets explicit caller slots only. Deterministic parsing remains a fallback. Every model-provided location/date/capacity is validated; offers and booking facts are sourced only from PostgreSQL. This intentionally favors transactional correctness over unconstrained dialogue generation.

## DEC-004 — One timezone for the first corridor set
Dates spoken as “today”/“tomorrow” are interpreted in East Africa Time (Africa/Kampala, UTC+3), shared by the initial Uganda/Kenya corridor set. Persisted timestamps remain timezone-aware.

## DEC-005 — SMS outbox
SMS intent is persisted in the same transaction as reservation state. Delivery occurs after commit. Provider calls cannot be atomically committed with PostgreSQL; a crash after provider acceptance can have an ambiguous outcome, so the implementation does not claim exactly-once external delivery.

## DEC-006 — Local fallback boundary
Process-local session state is enabled only in development/test. Staging/production fail closed when Redis is not available.
