# Security and operational hardening

Implemented controls:
- Twilio signature validation for Voice webhooks and ConversationRelay WebSocket handshakes. `PUBLIC_BASE_URL` is the canonical external URL; arbitrary forwarded host/proto headers are not used to construct the signature target.
- SlowAPI request rate limiting for login and webhook routes, plus Redis-backed WebSocket connection throttling.
- JWT-protected dashboard/load/call/summary endpoints and bcrypt password verification.
- Pydantic request validation, E.164 shipper number validation and bounded pagination.
- SQLAlchemy bound parameters; no string-built SQL.
- API and Nginx security headers including CSP, HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy.
- Secret values are environment-only; no credentials are committed.
- Session persistence in Redis with development-only memory fallback.
- Transactional reservation and SMS outbox keys; shipper SMS consent is mandatory when a load is posted.
- Logs use Call SID only; caller numbers and spoken transcripts are not written to logs.

Before production:
- Replace all credentials and passwords; set `APP_ENV=production`.
- Set production CORS origins narrowly and terminate TLS using trusted proxy configuration.
- Add a durable SMS outbox worker and a documented reconciliation procedure for ambiguous provider timeouts.
- Confirm Twilio geographic permissions, number capabilities, destination restrictions and budget limits.
- Configure log retention/redaction and never log raw prompt payloads.
- Conduct dependency, container, SAST, DAST and API authorization reviews.
- Verify PostgreSQL lock behavior using concurrent real-database tests.
- Review PII lawful basis, retention and deletion processes for Uganda/Kenya operations.
- Validate the CSP against the deployed dashboard asset strategy; it currently allows the configured Google Fonts origin and dynamic inline styles.
- Add backups/restore drills, alerting, incident response, admin credential rotation and key rotation procedures.

A green local test suite is not certification, penetration testing or evidence of a production security assessment.
