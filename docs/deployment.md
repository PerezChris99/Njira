# Deployment

## Local Docker Compose
- Copy `.env.example` to `.env`; replace DB password, admin secret/hash and demo shipper number.
- Configure `PUBLIC_BASE_URL` to the public HTTPS API origin for real Twilio callbacks; leave external integrations disabled for local-only use.
- Run `docker compose up --build`.
- API and frontend host ports bind to `127.0.0.1` by default. Put a TLS reverse proxy on the host in front of them; do not expose the raw HTTP ports publicly. For a platform ingress that must connect to a published host port, set the appropriate `*_BIND_HOST` deliberately and rely on the platform's HTTPS ingress.
- If a reverse proxy forwards client addresses, set `TRUSTED_PROXY_IPS` to its exact peer IPs. Njira trusts the first `X-Forwarded-For` address only when the immediate peer matches this allowlist. Ensure the proxy overwrites client-supplied forwarded headers.
- Compose runs the one-shot `migrate` service before the API and worker start; it applies all Alembic migrations to the configured database.
- Seed controlled demo inventory: `docker compose exec backend python -m scripts.seed_loads`.
- Dashboard: `http://localhost:5173`; API: `http://localhost:8000`.

The frontend image is a production static build served by Nginx. The Dockerfile expects `frontend/nginx.conf.template`. `VITE_API_BASE_URL` is a frontend build argument and `API_ORIGIN` is the matching runtime Content Security Policy allowlist entry; set both to the hosted API origin for a separately hosted API. The local defaults point to `http://localhost:8000`. CI workflows are intentionally absent. Keep the backend regression suite and release verification in the team's controlled release process. The `sms-worker` process polls the durable database outbox, submits messages to Twilio and records provider status callbacks. The `reservation-maintainer` process expires unconfirmed holds and releases eligible listings on the configured interval. Without Twilio credentials, SMS rows remain pending and no messages are sent.

## Production checklist
- Run API, PostgreSQL and Redis as managed services or separately managed containers.
- Run at least one `sms-worker` replica and one `reservation-maintainer` replica. Database row locks and transaction-scoped locks prevent duplicate SMS claims and duplicate hold expiry.
- Use TLS at the edge; route WebSocket upgrade requests to the API. Keep published service ports private or bound to loopback, and configure `TRUSTED_PROXY_IPS` for the exact proxy peers.
- Set a long random JWT secret, an admin password hash and a Fernet `MFA_ENCRYPTION_KEY`. Set `APP_ENV=production` and `MFA_REQUIRED_ROLES=owner` (add other roles only when required by the customer's access policy). Generate the MFA key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; keep it stable and back it up securely.
- Set `PUBLIC_BASE_URL` to the exact public HTTPS origin; it is used to construct Twilio webhook and WSS signature targets.
- Set production Twilio credentials, a public phone number, callback URL, CORS origins and a verified Gemini model.
- Ensure every owner completes MFA enrollment through the Account security page before using the operator workspace. Save the one-time recovery codes securely.
- Keep `TWILIO_VALIDATE_SIGNATURE=true`; set Redis persistence/high availability and PostgreSQL backups.
- Run Alembic migrations once as a release step; the Compose `migrate` service is a one-shot job and does not run inside API replicas.
- Use a least-privilege DB user; separate migration credentials from runtime credentials where possible.
- MFA enrollment and disable, password resets, role changes and account activation changes increment the operator token version so existing sessions are rejected on their next API request.
- Monitor `/api/operations/health` for uncertain/failed SMS, stale holds, disputes and long-running calls; also monitor API errors, webhook response time, provider callbacks and DB pool saturation.
- `RESERVATION_HOLD_MINUTES` defaults to 20 and applies to new unconfirmed holds. Set it to the agreed commercial policy; confirmed reservations are never expired by this worker.
- Configure `CALL_RETENTION_DAYS` and `SMS_RETENTION_DAYS` from the customer's approved retention schedule. They default to `0` (disabled); do not invent a period. The Oracle deployment runs `retention-worker` continuously and checks the policy daily. In environments without that service, run `docker compose exec backend python -m scripts.run_retention` only after the policy is approved. The job purges only old terminal call/SMS logs and writes an audit event; it never purges active calls, uncertain SMS, freight transactions, consent evidence or audit events.
- Use `/api/privacy/requests` to record privacy requests. Verify identity before using the access export or erasure actions. Erasure is blocked while the subject is attached to open, active or disputed freight work; STOP suppression records may be retained to prevent future unsolicited SMS.
- Reconcile `uncertain` SMS rows using Twilio's message status before any manual resend. Do not automatically retry an ambiguous timeout because Twilio may already have accepted it.
- Do not treat the application as approved for confidential or regulated production workloads until retention, incident response, access review, backups and provider terms are formally reviewed.

The repository does not deploy itself. Twilio numbers, ConversationRelay onboarding, production domains, external service credentials and hosted database/cache services must be supplied and tested by the operator.


## Free hosted deployment

A ready-to-configure Oracle Cloud Always Free topology is documented in [deployment-oracle-free.md](deployment-oracle-free.md). It uses an Oracle Ubuntu ARM64 VM for the API, workers, dashboard and Caddy reverse proxy, with Supabase Free PostgreSQL and Upstash Free Redis. Copy .env.oracle.example to .env.oracle on the VM and fill in provider credentials and connection strings. The deployment files contain no provider credentials and do not create cloud resources.

This is a best-effort hackathon / low-volume pilot configuration, not a production SLA. Oracle may reclaim idle free instances, Supabase Free may pause inactive projects, and the free database tier does not include the backup guarantees required for commercial freight data.
