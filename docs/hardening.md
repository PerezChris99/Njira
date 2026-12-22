# Security and operational hardening

Implemented controls in source:
- Twilio signature validation for Voice webhooks and ConversationRelay WebSocket handshakes. `PUBLIC_BASE_URL` is the canonical external URL; forwarded host/proto values are not trusted to construct the signature target.
- Shared Redis-backed SlowAPI request rate limiting for login and Voice webhook routes, plus Redis-backed WebSocket connection throttling. HTTP rate limits fail closed if Redis storage is unavailable.
- JWT-protected dashboard/load/call/summary endpoints and bcrypt password verification.
- Pydantic request validation, E.164 shipper phone validation, supported-town restrictions, distinct-town route validation, timezone-aware future pickup and bounded pagination.
- SQLAlchemy bound parameters; no string-built SQL.
- API and Nginx security headers including CSP, HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy. Nginx location cache directives use `expires` to preserve inherited server-level security headers.
- CSP `connect-src` is configured to the dashboard API origin rather than broad HTTP/HTTPS/WebSocket wildcards.
- Call API phone values are masked at the API boundary; load read responses omit shipper phone and internal consent detail.
- Secrets are environment-only; no credentials are committed.
- Session persistence in Redis with development-only memory fallback. Production booking fails closed when Redis session state is unavailable.
- Transactional reservation plus driver/shipper SMS outbox rows; shipper SMS consent is required before a load can be offered.
- SMS worker uses row-locked claims, atomic outbox idempotency keys, bounded retries after explicit Twilio rejection, callback reconciliation, STOP/START suppression and an `uncertain` state for ambiguous provider outcomes.
- Call telemetry failures are isolated from committed booking results, and WebSocket session-cache write failures fail subsequent turns closed without misreporting a completed database operation.
- Raw driver utterances are not intentionally retained in Redis or call logs.

## Before external production use
- Replace all credentials and passwords; set `APP_ENV=production`.
- Set CORS origins narrowly and terminate TLS at a trusted edge.
- Reconcile all `uncertain` SMS rows against Twilio before manual retries. The dashboard displays statuses but has no one-click reconciliation workflow.
- Confirm Twilio geographic permissions, number capabilities, destination restrictions, Advanced Opt-Out settings and budget limits.
- Configure log retention/redaction; never log raw prompt payloads.
- Conduct dependency, container, SAST, DAST and API authorization reviews.
- Verify PostgreSQL lock behavior with the opt-in concurrent test on a dedicated database.
- Record shipper consent provenance, not only a boolean assertion.
- Review PII lawful basis, retention and deletion procedures for every operating jurisdiction.
- Complete the legal identity, contact details, privacy and terms pages with local counsel.
- Add backups/restore drills, alerts, incident response, admin credential rotation and key rotation.
- Validate TLS, CORS, CSP and WSS routing through the real hosting edge.

A source-level implementation or passing test suite is not certification, penetration testing or proof of production security.
