# Architecture decisions

## DEC-001 — Development branch from an empty repository
The repository had no commits or refs. GitHub's Contents API only allowed the first commit on the configured default branch. A minimal default-branch bootstrap commit was therefore created to permit creating `perez`. All product implementation changes are committed to `perez`; `main` is reserved for final review/merge.

## DEC-002 — Gemini model lifecycle
The requested Gemini 2.0 Flash model was discontinued on 1 June 2026. The SDK stays `google-genai`, while the default model is a configurable supported Flash model. The current default is `gemini-3.8-flash`; verify model availability and account/region access again before deployment.

## DEC-003 — Bounded model responsibility
Gemini interprets explicit caller slots only. Deterministic parsing remains a fallback. Every model-provided location/date/capacity is validated; offers and booking facts are sourced only from PostgreSQL. This intentionally favors transactional correctness over unconstrained dialogue generation.

## DEC-004 — One timezone for the first corridor set
Dates spoken as “today”/“tomorrow” are interpreted in East Africa Time (Africa/Kampala, UTC+3), shared by the initial Uganda/Kenya corridor set. Persisted timestamps remain timezone-aware. Dashboard-posted pickup times are interpreted in the browser's local time zone and sent as ISO timestamps.

## DEC-005 — SMS outbox
SMS intent is persisted in the same transaction as reservation state. Delivery occurs after commit. Provider calls cannot be atomically committed with PostgreSQL; a crash after provider acceptance can have an ambiguous outcome, so the implementation does not claim exactly-once external delivery.

## DEC-006 — Local fallback boundary
Process-local session state is enabled only in development/test. Staging/production fail closed when Redis is not available.

## DEC-007 — Origin-market currency
Price ranking compares numeric amounts only within one currency. To make this safe without asking a driver for a currency, the first release uses the pickup/origin market's currency: Uganda-origin loads use UGX, Kenya-origin KES, Rwanda-origin RWF, and Tanzania-origin TZS. New origin towns require an explicit mapping before being enabled for voice matching.
