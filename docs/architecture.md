# Architecture

## Runtime boundaries
- Twilio Voice owns the PSTN call and hands the conversation to ConversationRelay.
- `POST /twiml` validates the signed Twilio webhook and returns a WSS connection.
- `/ws` validates the handshake signature, consumes Relay setup/prompt/end events and emits text tokens.
- Redis stores per-call SessionState with a one-hour TTL. Process memory is permitted only in development.
- PostgreSQL is the marketplace source of truth and stores loads, reservations, calls, load alerts and SMS outbox records.
- Dedicated SMS, reservation-maintenance and retention workers process durable background work; configured retention deletes only eligible terminal call/SMS logs.
- Gemini interprets spoken slots under a strict timeout. Every slot is validated against allowed values and database constraints.
- The React dashboard uses a short-lived JWT to access admin APIs.

## Trust boundaries
Caller speech, model output, Twilio input and dashboard input are untrusted. No LLM response is used to fabricate a load or authorize a reservation. The database transaction is the only authority for load availability. Phone numbers are stored for transaction delivery but must not be emitted in logs.

## Failure model
Gemini failure falls back to deterministic extraction. Redis failure is a local-development-only in-memory fallback; production fails closed. Twilio SMS failures remain in the outbox for operator review/retry. A call-turn exception is converted into a spoken recovery message and a best-effort SMS callback.

## Data flow and consistency
A reservation row, status change and two outbound SMS outbox rows are written in one PostgreSQL transaction. The outbox is delivered after commit. A unique load reservation constraint and row lock prevent concurrent reservation of the same load. External SMS delivery is not part of the database transaction; a network timeout after Twilio accepts a message can leave delivery outcome uncertain. The outbox reduces duplicates but cannot guarantee exactly-once delivery across the provider boundary.
