# Security and operational hardening

Implemented controls:
- Twilio signature validation for Voice webhooks and ConversationRelay WebSocket handshakes.
- SlowAPI request rate limiting for login and webhook routes, plus Redis-backed WebSocket connection throttling.
- JWT-protected dashboard/load/call/summary endpoints and bcrypt password verification.
- Pydantic request validation, international phone normalization and bounded pagination.
- SQLAlchemy bound parameters; no string-built SQL.
- Security headers including CSP, HSTS on HTTPS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy.
- Secret values are environment-only; no credentials are committed in the repository.
- Session persistence in Redis with development-only memory fallback.
- Transactional reservation and SMS outbox keys.
- Logs use Call SID only; caller numbers and spoken transcripts are not written to logs.

Before production:
- Replace all credentials and passwords; set `APP_ENV=production`.
- Set production CORS origins narrowly and terminate TLS with trusted proxy headers.
- Add a durable SMS outbox worker and a documented reconciliation procedure for ambiguous provider timeouts.
- Confirm Twilio geographic permissions, number capabilities, destination restrictions and budget limits.
- Configure log retention/redaction and never log raw prompt payloads.
- Conduct dependency, container, SAST, DAST and API authorization reviews.
- Verify PostgreSQL lock behavior using concurrent real-database tests.
- Review PII lawful basis, retention and deletion processes for Uganda/Kenya operations.
- Validate the CSP against the deployed dashboard asset strategy; avoid introducing unsafe inline script allowances.
- Add backups/restore drills, alerting, incident response, admin credential rotation and key rotation procedures.

A green local test suite is not certification, penetration testing or evidence of a production security assessment.
