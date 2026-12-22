# Deployment

## Local Docker Compose
- `cp .env.example .env`, replace the local DB password, admin secret/hash and demo shipper number.
- `docker compose up --build`.
- `docker compose exec backend alembic upgrade head`.
- `docker compose exec backend python -m scripts.seed_loads`.
- Dashboard: `http://localhost:5173`; API: `http://localhost:8000`.

The frontend image is a production static build served by Nginx. `VITE_API_BASE_URL` is a build argument in `frontend/Dockerfile`; change it from its localhost default when building for a hosted API.

## Production checklist
- Run API, PostgreSQL and Redis as managed services or separately managed containers.
- Use TLS at the edge; route WebSocket upgrade requests to the API.
- Set a long random JWT secret and an admin password hash. Set `APP_ENV=production`.
- Set `PUBLIC_BASE_URL` to the exact public HTTPS origin; it is used to construct Twilio webhook and WSS signature targets.
- Set production Twilio credentials, a public phone number, the status callback URL, CORS origins and Gemini API key.
- Keep `TWILIO_VALIDATE_SIGNATURE=true`; set Redis persistence/high availability and PostgreSQL backups.
- Run Alembic migrations as a release step, not concurrently in every API worker.
- Use a least-privilege DB user; separate migration credentials from runtime credentials where possible.
- Monitor health, API errors, webhook response time, SMS outbox backlog, failed messages and DB pool saturation.
- Do not treat the application as approved for confidential or regulated production workloads until retention, incident response, access review, backups and provider terms are formally reviewed.

The repository does not deploy itself. Twilio numbers, ConversationRelay onboarding, production domains, external service credentials and hosted database/cache services must be supplied and tested by the operator.
