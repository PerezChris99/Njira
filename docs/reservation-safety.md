# Reservation safety

## Invariants
- A load is offered only when open, fits the driver's declared capacity/route/date and has the shipper's required reservation-SMS consent.
- A load is reservable only when its status is `open`.
- A reservation row is unique per load; one load cannot be booked by two drivers.
- The reservation transaction locks the load with `FOR UPDATE SKIP LOCKED`, changes load status and inserts the reservation plus two SMS outbox rows atomically.
- A repeated call/load confirmation returns the same reservation instead of creating a second one.
- A failed/contended reservation is not reported as successful.
- Shipper confirmation changes both load and reservation states; repeating the confirmation is safe.
- Matching for the current EAT calendar day excludes pickup times that have already passed.
- A driver load alert is restricted to its exact pickup date and capacity/route.

## Concurrency verification
SQLite unit tests verify sequential behavior. SQLite does not implement PostgreSQL row-level `SKIP LOCKED` semantics, so it is not proof of concurrency safety. The opt-in `tests/test_postgres_concurrency.py` runs two independent PostgreSQL sessions against the same test load. It requires a separate migrated test database supplied through `TEST_DATABASE_URL`; it must pass before claiming concurrency safety.

## External SMS delivery
SMS rows use unique idempotency keys derived from reservation ID and recipient purpose. Enqueue is atomic on PostgreSQL/SQLite; worker claims use database row locks. A process crash after Twilio accepts a message but before the message SID is committed has an uncertain outcome; exactly-once delivery cannot be claimed without provider-supported idempotency or reconciliation. A signed provider callback can reconcile an uncertain row.

STOP deactivates alerts and cancels unsent rows. A row already submitted or in-flight cannot be recalled; it remains subject to provider status reconciliation. START removes global suppression but does not revive old alerts or previously claimed messages. The driver must separately opt into a new alert.

Review failed/aged/uncertain outbox rows before any manual retry.
