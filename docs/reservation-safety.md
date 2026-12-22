# Reservation safety

## Invariants
- A load is offered only when open and when the shipper has explicitly authorized reservation SMS.
- A load is reservable only when its status is `open`.
- A reservation row is unique per load; one load cannot be booked by two drivers.
- The transaction selects the row with `FOR UPDATE SKIP LOCKED`, changes load status and inserts the reservation plus two SMS outbox rows atomically.
- A repeated call/load confirmation returns the same reservation instead of creating a second one.
- A failed/contended reservation is not reported as successful.
- Shipper confirmation changes both load and reservation states; repeating the confirmation is safe.

## Concurrency verification
The SQLite unit tests verify sequential behavior. SQLite does not implement PostgreSQL row-level `SKIP LOCKED` semantics, so it is not proof of concurrency safety. The opt-in test `tests/test_postgres_concurrency.py` runs two independent PostgreSQL sessions against the same test load. It requires a separate migrated test database supplied through `TEST_DATABASE_URL`; it must pass before claiming concurrency safety.

## External SMS delivery
SMS rows use unique idempotency keys derived from reservation ID and recipient purpose. Outbox workers claim rows before sending. A process crash after Twilio accepts a message but before the message SID is committed has an uncertain outcome; exactly-once SMS cannot be claimed without provider-supported idempotency or reconciliation. Review failed/aged outbox rows before retrying manually.

## Callback ordering and ambiguous responses
Signed Twilio status callbacks are applied monotonically: an old queued or sent event cannot overwrite a later delivered state, and read may advance a delivered message. An uncertain outbox row can be reconciled by a verified provider callback. HTTP 429 is treated as an explicit rejection and retried with backoff; HTTP 408, redirects and 5xx responses are parked as uncertain because retrying could duplicate a message. Permanent 4xx request rejections are not retried.
