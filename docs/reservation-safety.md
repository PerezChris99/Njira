# Reservation safety

## Invariants
- A load is reservable only when its status is `open`.
- A reservation row is unique per load; one load cannot be booked by two drivers.
- The transaction selects the row with `FOR UPDATE SKIP LOCKED`, changes load status and inserts the reservation plus two SMS outbox rows atomically.
- A repeated call/load confirmation returns the same reservation instead of creating a second one.
- A failed/contended reservation is not reported as successful.

## Concurrency verification
The SQLite unit tests verify the state transition and duplicate-call path. SQLite does not implement PostgreSQL row-level `SKIP LOCKED` semantics, so it is not proof of concurrency safety. Before a public release, run the concurrent reservation test against PostgreSQL with at least two independent sessions and assert one reservation row per load.

## External SMS delivery
SMS rows use unique idempotency keys derived from reservation ID and recipient purpose. Outbox workers claim rows before sending. A process crash after Twilio accepts a message but before the message SID is committed has an uncertain outcome; exactly-once SMS cannot be claimed without provider-supported idempotency or reconciliation. Review failed/aged outbox rows before retrying manually.
