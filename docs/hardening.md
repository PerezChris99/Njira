# Security and operational hardening

Implemented controls:
- Twilio signature validation for Voice webhooks and ConversationRelay WebSocket handshakes. `PUBLIC_BASE_URL` is the canonical external URL; arbitrary forwarded host/proto values are not trusted to construct the signature target.
- SlowAPI request rate limiting for login and Voice webhook routes, plus Redis-backed WebSocket connection throttling.
- JWT-protected dashboard/load/call/summary endpoints and bcrypt password verification.
- Pydantic request validation, E.164 shipper number validation, supported-market town restrictions, timezone-aware future pickup and bounded pagination.
- SQLAlchemy bound parameters; no string-built SQL.
- API and Nginx security headers including CSP, HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy.
- Secrets are environment-only; no credentials are committed.
- Session persistence in Redis with development-only memory fallback. Production booking fails closed when Redis session state is unavailable.
- Transactional reservation plus two SMS outbox rows; shipper SMS consent is required at load-post time.
- SMS worker uses row-locked claims, bounded retries after explicit Twilio HTTP rejection, callback reconciliation and an `uncertain` state for ambiguous provider outcomes.
- Logs use Call SID only; caller numbers and raw speech transcripts are not intentionally written to logs.

Before production:
- Replace all credentials and passwords; set `APP_ENV=production`.
- Set CORS origins narrowly and terminate TLS at a trusted edge.
- Reconcile all `uncertain` SMS rows with Twilio before manual retries.
- Confirm Twilio geographic permissions, number capabilities, destination restrictions and budget limits.
- Configure log retention/redaction; never log raw prompt payloads.
- Conduct dependency, container, SAST, DAST and API authorization reviews.
- Verify PostgreSQL lock behavior with the opt-in concurrent test on a dedicated database.
- Review PII lawful basis, retention and deletion procedures for Uganda/Kenya operations.
- Validate CSP against the deployed dashboard asset strategy.
- Add backups/restore drills, alerts, incident response, admin credential rotation and key rotation.

A green local test suite is not certification, penetration testing or evidence of a production security assessment.
