# Deployment

## Local
- `cp .env.example .env`
- Set `POSTGRES_PASSWORD` in `.env` (the Compose default is only for isolated local development).
- Set `TWILIO_VALIDATE_SIGNATURE=false` only when testing locally without Twilio.
- `docker compose up --build`
- `docker compose exec backend alembic upgrade head`
- `docker compose exec backend python -m scripts.seed_loads`

## Production checklist
- Run API, PostgreSQL and Redis as managed services or separately managed containers.
- Use TLS at the edge; route WebSocket upgrade requests to the API.
- Set a long random JWT secret and an Argon2/bcrypt-compatible password hash for the dashboard admin.
- Set production Twilio credentials, public HTTPS base URL, allowed dashboard origins and Gemini API key.
- Keep `TWILIO_VALIDATE_SIGNATURE=true`; set Redis persistence/high availability and PostgreSQL backups.
- Run Alembic migrations as a release step, not concurrently in every API worker.
- Use a least-privilege database user; separate migration credentials from runtime credentials where possible.
- Monitor health, API error rate, webhook response time, SMS outbox backlog, failed messages and database pool saturation.
- Do not treat the application as approved for confidential or regulated production workloads until retention, incident response, access review, backups and provider terms are formally reviewed.

The repository does not deploy itself. Twilio numbers, production domains, external service credentials and a hosted database/cache must be supplied by the operator.
